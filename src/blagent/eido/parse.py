"""One statement shape: verb name arguments, a block with a head, and a file.
The grammar is small by design — that is the RISC part. What makes the coverage
total is the registry it parses against, not the number of keywords.

    file   = "eidograph" INT NL { stmt }
    stmt   = simple NL | head ":" (simple NL | NL INDENT { stmt } DEDENT)
    head   = ("part"|"assembly"|"nodes"|"material"|"view")
    simple = VERB [args]
             | "param" NAME "=" expr
             | "set"  path "=" expr
             | "check" expr_cmp
             | "expect" sel count
             | "def"  NAME "(params)" [STRING] ":" INDENT { stmt }
             | "for"  var "in" expr ".." expr ":" INDENT { stmt }
    args   = { [NAME "="] expr ["," ] }          # comma optional
    expr   = NUMBER [UNIT] | NAME | NAME "(call_args)"
             | "(" expr "," expr ")" | COLOR
             | primary { ("/"|"+"|"-"|"*") primary }
    expr_cmp = expr [ ("=="|"!="|"<="|">=") expr ]

`head NAME = expr` is an assignment (instantiation); `head NAME:` is a block.
Units are part of the literal: 80mm, 30deg, 1/2, 0.3, #b5a642.
A bare number is dimensionless and legal only for counts, ratios and flags.
"""
from __future__ import annotations

import re

# One match = one literal: optional sign, a number (int / fraction / float),
# and an optional unit keyword. A bare #hex is a colour.
LIT_RE = re.compile(
    r"""^(?P<color>#[0-9a-fA-F]{6})
      |^(?P<num>\d+(?:/\d+)?|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?P<unit>mm|cm|km|m|deg|rad|s|ms|min|rpm|bpm)?""")

class EidoError(ValueError):
    def __init__(self, line: int, msg: str, fix: str = ""):
        self.line, self.msg, self.fix = line, msg, fix
        super().__init__(f"E line {line}: {msg}" + (f"  fix: {fix}" if fix else ""))

class Token:
    __slots__ = ("kind", "val", "line")
    def __init__(self, kind, val, line):
        self.kind, self.val, self.line = kind, val, line

def tokenize(text: str) -> list[Token]:
    """A line-oriented tokenizer: statements are newline-terminated, blocks are
    two-space indents. Comments start with # at column 0 (a # mid-line is a
    colour, so it only opens a comment when it starts the line or follows whitespace)."""
    toks: list[Token] = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw
        # a whole-line comment: # at the start of the line (after any spaces),
        # but NOT when followed by 6 hex digits (that is a colour literal)
        stripped = line.lstrip()
        if stripped.startswith("#") and not re.match(r"^#[0-9a-fA-F]{6}\b", stripped):
            continue
        toks.append(Token("NL", i, i))
        j = 0
        indent = 0
        while j < len(line) and line[j] == " ":
            indent += 1; j += 1
        if indent:
            toks.append(Token("INDENT", indent, i))
        while j < len(line):
            ch = line[j]
            if ch == '"':
                k = j + 1
                while k < len(line) and line[k] != '"':
                    k += 1
                if k >= len(line):
                    raise EidoError(i, "unterminated string", "close the quote")
                toks.append(Token("STRING", line[j+1:k], i)); j = k + 1; continue
            if ch == ".":
                # a decimal point: the integer part was already emitted as a NUM,
                # so pop it and re-emit the whole 0.3 as one token
                k = j + 1
                while k < len(line) and line[k].isdigit():
                    k += 1
                frac = line[j+1:k]
                num_part = ""
                if toks and toks[-1].kind in ("NUM", "UNIT") and toks[-1].line == i:
                    num_part = toks[-1].val
                    toks.pop()
                m2 = re.match(r"(mm|cm|km|m|deg|rad|s|ms|min|rpm|bpm)", line[k:])
                unit = m2.group(1) if m2 else ""
                val = num_part + "." + frac + unit
                kind = "UNIT" if unit else "NUM"
                toks.append(Token(kind, val, i))
                j = k + len(unit); continue
            if ch.isspace():
                j += 1; continue
            if ch == "#":
                # try a colour literal first; if that fails, it is a comment
                m = re.match(r"#[0-9a-fA-F]{6}\b", line[j:])
                if m:
                    toks.append(Token("COLOR", m.group(0), i)); j += len(m.group(0)); continue
                break  # comment: rest of line ignored
            # two-char comparison operators before single-char ones
            two = line[j:j+2]
            if two in ("==", "!=", "<=", ">="):
                toks.append(Token(two, two, i)); j += 2; continue
            if ch in "(),=:<>[]{}+/":
                toks.append(Token(ch, ch, i)); j += 1; continue
            if ch == "-":
                # a minus sign: look ahead for a literal
                m = LIT_RE.match(line[j+1:])
                if m:
                    num = m.group("num") or ""
                    unit = m.group("unit") or ""
                    kind = "UNIT" if unit else "NUM"
                    toks.append(Token(kind, "-" + num + unit, i))
                    j += 1 + m.end(); continue
                # a bare minus is a sign for the next token; skip it
                j += 1; continue
            m = LIT_RE.match(line[j:])
            if m:
                if m.group("color"):
                    toks.append(Token("COLOR", m.group("color"), i)); j += m.end(); continue
                num = m.group("num")
                unit = m.group("unit") or ""
                kind = "UNIT" if unit else "NUM"
                # a negative sign before the literal
                if j > 0 and line[j-1] == "-":
                    toks.append(Token(kind, "-" + num + unit, i)); j += m.end(); continue
                toks.append(Token(kind, num + unit, i))
                j += m.end(); continue
            m = re.match(r"[A-Za-z_][A-Za-z0-9_\.]*", line[j:])
            if m:
                # hyphenated NAME: an object name like WGT-Armature_Bone.009
                # tokenizes as NAME(-)NAME; the tokenizer emits the bare
                # pieces and parse_args re-joins a run of NAME/(-)NAME
                # tokens when it sees no '=' after the NAME.
                toks.append(Token("NAME", m.group(0), i)); j += m.end()
                while j < len(line) and line[j] == "-":
                    j += 1
                    m2 = re.match(r"[A-Za-z_][A-Za-z0-9_\.]*", line[j:])
                    if m2:
                        toks.append(Token("NAME", m2.group(0), i))
                        j += m2.end()
                    else:
                        break
                continue
            raise EidoError(i, f"unexpected character {ch!r}", "remove it or quote it")
        toks.append(Token("END", "", i))
    toks.append(Token("EOF", "", -1))
    return toks

class Parser:
    def __init__(self, text: str):
        self.toks = tokenize(text)
        self.i = 0

    def peek(self) -> Token:
        return self.toks[self.i]

    def next(self) -> Token:
        t = self.toks[self.i]; self.i += 1; return t

    def want(self, kind: str, val=None) -> Token:
        t = self.peek()
        # Keyword words like `in` or `..` are tokenized as kind="NAME" but
        # val="in"/"..".  want("in") must therefore match on val, not kind.
        # All other calls use a token kind ("NAME", "NUM", "(" etc.) where
        # matching on kind is correct.
        KEYWORD_VALS = {"in", ".."}
        if kind in KEYWORD_VALS:
            if t.kind != "NAME" or t.val != kind:
                raise EidoError(t.line, f"expected {kind}, got {t.val!r}",
                               "check the statement shape: verb name arguments")
            return self.next()
        # normal: match on kind (and optionally on val)
        if t.kind != kind or (val is not None and t.val != val):
            raise EidoError(t.line, f"expected {val or kind}, got {t.val!r}",
                           "check the statement shape: verb name arguments")
        return self.next()

    def maybe(self, kind: str, val=None):
        t = self.peek()
        if t.kind == kind and (val is None or t.val == val):
            return self.next()
        return None

    def parse_file(self) -> dict:
        # Skip leading NL/INDENT, but only once, not a loop — a loop here plus
        # parse_block returning to NL means the same NL is consumed by two
        # callers and the position never advances past a certain point.
        t = self.peek()
        while t.kind in ("NL", "INDENT"):
            self.next()
            t = self.peek()
            if t.kind in ("EOF", "END"):
                break
        t = self.peek()
        if t.kind in ("EOF", "END"):
            return {"version": "1", "stmts": []}
        if t.val != "eidograph":
            raise EidoError(t.line, "a file must start with 'eidograph'",
                           "add the version line: eidograph 1")
        self.next()
        # skip NL between the keyword and the version number
        while self.peek().kind in ("NL", "INDENT"):
            self.next()
        ver = self.want("NUM")
        stmts = []
        guard = 0
        while self.peek().kind not in ("EOF",):
            guard += 1
            if guard >= 5000:
                raise EidoError(self.peek().line, "parse loop did not terminate",
                                "check the file for a malformed block")
            p = self.peek()
            if p.kind in ("NL", "INDENT", "END"):
                self.next(); continue
            s = self.parse_stmt()
            if s.get("op") != "end":
                stmts.append(s)
        return {"version": ver.val, "stmts": stmts}

    def parse_stmt(self) -> dict:
        # A statement starts on the current line (after any INDENT). It ends at
        # the END token or EOF. Never skip NL here — that is what caused the
        # infinite loop: parse_block and parse_stmt both consumed the same NL.
        p = self.peek()
        if p.kind in ("EOF", "END"):
            return {"op": "end"}
        if p.kind == "INDENT":
            self.next()
            p = self.peek()
        if p.kind in ("EOF", "END"):
            return {"op": "end"}
        if p.kind == "NAME":
            word = p.val
            # material / view / nodes: `NAME name = expr` is an assignment;
            # `NAME name:` is a block. Peek past the head word to decide.
            if word in ("material", "view", "nodes"):
                save_i = self.i
                self.next()  # consume the head word
                p2 = self.peek()
                if p2.kind == "NAME":
                    name2 = self.next()
                    if self.peek().kind == "=":
                        self.next()  # consume '='
                        expr = self.parse_expr()
                        return {"op": "assign", "head": word,
                                "name": name2.val, "val": expr}
                    # not an assignment: rewind for block parsing
                    self.i = save_i
                else:
                    self.i = save_i
                return self.parse_block(word)
            if word in ("part", "assembly", "nodes"):
                # `part NAME = expr` is an assignment (instantiation);
                # `part NAME:` is a block. Peek past the head word to decide.
                save_i = self.i
                self.next()  # consume the head word
                p2 = self.peek()
                if p2.kind == "NAME":
                    name2 = self.next()  # consume the part name
                    if self.peek().kind == "=":
                        # an assignment: part name = expr
                        self.next()  # consume '='
                        expr = self.parse_expr()
                        return {"op": "assign", "head": word,
                                "name": name2.val, "val": expr}
                    # otherwise fall through to block parsing:
                    # parse_block expects to be at the head word, so rewind
                    self.i = save_i
                else:
                    self.i = save_i
                return self.parse_block(word)
            if word == "def":
                self.next()  # consume "def"
                fname = self.want("NAME")
                self.want("(")
                params = []
                while self.peek().kind != ")":
                    if self.peek().kind == ",":
                        # comma: separator between params, skip it
                        self.next()
                        continue
                    pname = self.next().val
                    ptype = None
                    if self.peek().kind == ":":
                        self.next()
                        ptype = self.want("NAME").val
                    params.append({"name": pname, "type": ptype or "Any"})
                self.want(")")
                label = None
                if self.peek().kind == "STRING":
                    label = self.next().val
                self.want(":")
                body = self.parse_body()
                return {"op": "def", "name": fname.val, "params": params,
                        "label": label, "body": body}
            if word == "for":
                self.next()  # for
                var = self.want("NAME")
                self.want("in")
                # lo..hi is tokenized as a single NUM/UNIT value like "0..3".
                # parse_expr returns it as {"v": "0..3", "u": ""}; split on "..".
                lo_hi = self.parse_expr()
                if ".." in lo_hi.get("v", ""):
                    lo_str, hi_str = lo_hi["v"].split("..", 1)
                    lo = {"v": lo_str, "u": lo_hi.get("u", "")}
                    hi = {"v": hi_str, "u": lo_hi.get("u", "")}
                else:
                    lo = lo_hi
                    hi = {"v": "", "u": ""}
                # colon then indented body (use parse_body, same as def)
                self.want(":")
                body = self.parse_body()
                return {"op": "for", "var": var.val, "lo": lo, "hi": hi, "body": body}
            # param / set / check / expect — each consumes its keyword first
            if word == "param":
                self.next()          # consume "param"
                name = self.want("NAME")
                self.want("=")
                return {"op": "param", "name": name.val, "val": self.parse_expr()}
            if word == "set":
                self.next()          # consume "set"
                path = self.want("NAME")
                self.want("=")
                return {"op": "set", "path": path.val, "val": self.parse_expr()}
            if word == "check":
                self.next()          # consume "check"
                return {"op": "check", "expr": self.parse_expr_cmp()}
            if word == "expect":
                self.next()          # consume "expect"
                sel = self.want("NAME"); cnt = self.want("NUM")
                return {"op": "expect", "sel": sel.val, "count": int(cnt.val)}
            # consume the verb NAME
            self.next()
            # a call: NAME( args )
            if self.peek().kind == "(":
                self.next()  # consume '('
                args = self.parse_call_args()
                return {"op": "verb", "verb": word, "args": args, "call": True}
            # a verb with keyword args: VERB [NAME =] expr { , ... }
            args = self.parse_args()
            return {"op": "verb", "verb": word, "args": args}
        if p.kind in ("EOF", "END"):
            return {"op": "end"}
        raise EidoError(p.line, f"cannot parse statement starting with {p.val!r}")


    def parse_body(self) -> list:
        """The indented statements following a block head. Shared by parse_block,
        the def handler and the for handler, so the rule is stated once:
        a line that is not indented ends the block."""
        body = []
        guard = 0
        while self.i < len(self.toks):
            guard += 1
            if guard >= 5000:
                raise EidoError(self.peek().line, "body loop did not terminate",
                                "check indentation of the block body")
            tk = self.peek()
            if tk.kind in ("EOF", "END"):
                if tk.kind == "END":
                    self.next()   # end of the current line
                    continue
                break
            if tk.kind == "NL":
                # skip blank lines; the next NL's indent decides
                self.next()
                continue
            if tk.kind == "INDENT":
                self.next()
                body.append(self.parse_stmt())
                continue
            # a token at column 0 (NAME, or anything not INDENT): dedent, block over
            break
        return body

    def parse_block(self, head: str) -> dict:
        # head NAME [args] [STRING label] ":"
        # The label (if present) is the intent string and comes after args,
        # so: assembly clock "seconds, minutes and hours":
        # or: assembly clock m=2mm "seconds":
        self.next()  # the head word
        name = self.want("NAME")
        label = None
        args = self.parse_args()
        # an optional intent string after the args
        if self.peek().kind == "STRING":
            label = self.next().val
        self.want(":")
        body = self.parse_body()
        return {"op": "block", "head": head, "name": name.val,
                "label": label, "args": args, "body": body}

    def parse_call_args(self) -> dict:
        """Call arguments inside ( ... ). The caller has already consumed the
        opening '('. Two forms are accepted:
          keyword:  NAME = expr { , NAME = expr }
          positional: expr { , expr }
        A NAME immediately followed by '=' is a keyword arg; a NAME followed by
        anything else (a ref used as a positional value) is positional."""
        out = {}
        guard = 0
        while guard < 500:
            guard += 1
            t = self.peek()
            if t.kind == ")":
                self.next()
                break
            if t.kind in ("EOF", "END"):
                break
            # keyword arg: NAME = expr  (the '=' must be the very next token)
            if t.kind == "NAME":
                # check the token after NAME: is it '='?
                nxt = self.toks[self.i + 1] if self.i + 1 < len(self.toks) else None
                if nxt is not None and nxt.kind == "=":
                    key = self.next().val   # consume NAME
                    self.next()             # consume '='
                    out[key] = self.parse_expr()
                else:
                    # a bare NAME as a positional expression (a ref)
                    out.setdefault("_pos", []).append(self.parse_expr())
            else:
                out.setdefault("_pos", []).append(self.parse_expr())
            # separator
            if self.peek().kind == ",":
                self.next()
                continue
            # no comma: expect ')' now; if not, stop and let the caller handle it
            if self.peek().kind != ")":
                break
        return out

    def peek2_kind(self):
        """The kind of the token after the current peek, without consuming."""
        if self.i + 1 < len(self.toks):
            return self.toks[self.i + 1].kind
        return "EOF"

    def parse_args(self) -> dict:
        """Args follow a verb or block head. Two forms are accepted:
        space-separated  key = expr  key = expr ...
        comma-separated  key = expr , key = expr ...
        Both work; the comma is optional between args.  A bare NAME is a
        bare ref — but the hyphen-tokenizer split (NAME - NAME, an object
        name like WGT-Armature_Bone.009) emits the pieces back-to-back with
        no separator, so a run of bare NAME tokens is re-joined into one
        ref: 'WGT-Armature_Bone.009 name=... at=...' ->
        {'WGT-Armature_Bone.009': None, 'name': ..., 'at': ...}."""
        out = {}
        guard = 0
        while guard < 500:
            guard += 1
            t = self.peek()
            if t.kind in ("NL", "END", "EOF", "INDENT", ":"):
                break
            if t.kind == ",":
                self.next()
                continue
            if t.kind == "NAME":
                key = self.next().val
                if self.peek().kind == "=":
                    self.next()
                    out[key] = self.parse_expr()
                else:
                    # bare ref; re-join the hyphen-tokenizer split.  The
                    # continuation piece is the immediate next token (the
                    # hyphen was a separator the tokenizer skipped), so
                    # the re-join only fires when the NEXT NAME is NOT a
                    # keyword (i.e. the token after it is not '='): a
                    # 'bare NAME keyword' pair must not be merged, but
                    # 'WGT' immediately followed by 'Armature_Bone.009'
                    # (and then something other than '=') is one ref.
                    nxt = self.peek()
                    if nxt.kind == "NAME" and nxt.line == t.line \
                            and self.peek2_kind() != "=":
                        key = f"{key}-{nxt.val}"
                        self.next()
                    out[key] = None
            elif t.kind in ("NUM", "UNIT", "COLOR"):
                out.setdefault("_pos", []).append(self.parse_expr())
            else:
                break
            # after one arg: either ',' (optional) or the next key
            # continue the loop; the break conditions above stop it
        return out

    def _parse_one_expr(self) -> dict:
        """A primary expression: literal, ref, call, or vector."""
        t = self.next()
        if t.kind in ("NUM", "UNIT"):
            import re as _re
            m = _re.match(r"(\d+(?:/\d+)?|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(mm|cm|km|m|deg|rad|s|ms|min|rpm|bpm)?$", t.val)
            if m:
                return {"v": m.group(1), "u": m.group(2) or ""}
            return {"v": t.val, "u": ""}
        if t.kind == "COLOR":
            return {"v": t.val, "u": "Color"}
        if t.kind == "NAME":
            # a call: NAME( args )
            if self.peek().kind == "(":
                self.next()           # consume '('
                call_args = self.parse_call_args()
                return {"ref": t.val, "call": call_args}
            return {"ref": t.val}
        if t.val == "(":
            parts = [self._parse_one_expr()]
            while self.peek().kind == ",":
                self.next()
                parts.append(self._parse_one_expr())
            self.want(")")
            return {"vec": parts}
        raise EidoError(t.line, f"cannot parse expression {t.val!r}")

    def parse_expr(self) -> dict:
        """expr := primary { ('/' | '+' | '-' | '*') primary }
        Returns the primary dict as-is, or {"bin","op","left","right"}."""
        guard = 0
        while guard < 200:
            guard += 1
            t = self.peek()
            if t.kind in ("NUM", "UNIT", "COLOR", "NAME", "("):
                left = self._parse_one_expr()
                while True:
                    op = self.peek()
                    if op.kind in ("/", "+", "-", "*"):
                        self.next()
                        right = self._parse_one_expr()
                        left = {"bin": op.kind, "op": op.kind, "left": left, "right": right}
                    else:
                        break
                return left
            if t.kind in ("NL", "END", "EOF"):
                return {"v": "", "u": ""}
            raise EidoError(t.line, f"cannot parse expression starting with {t.val!r}", "add a value")

    def parse_expr_cmp(self) -> dict:
        """expr { (== | != | <= | >=) expr } — for check statements."""
        left = self.parse_expr()
        op = None
        right = None
        # the comparison operator is a two-char token: ==, !=, <=, >=
        if self.peek().kind in ("==", "!=", "<=", ">="):
            op = self.next().val
            right = self.parse_expr()
        if op is None:
            # bare expression, no comparison
            return left
        return {"cmp": op, "left": left, "right": right}


def parse(text: str) -> dict:
    return Parser(text).parse_file()


# Back-compat alias for the GNL -> Eido rename; old importers keep working.
GnlError = EidoError
