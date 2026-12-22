"""One statement shape: verb name arguments, a block with a head, and a file.
The grammar is small by design — that is the RISC part. What makes the coverage
total is the registry it parses against, not the number of keywords.

    file   = "eidograph" INT NL { stmt }
    stmt   = simple NL | head ":" (simple NL | NL INDENT { stmt } DEDENT)
    head   = ("part"|"assembly"|"nodes"|"material"|"view") NAME [STRING] [args]
    simple = VERB args
             | "param" NAME "=" expr
             | "set" path "=" expr
             | "check" expr
             | "expect" sel count
    args   = [NAME "="] expr { "," [NAME "="] expr }
    expr   = NUMBER [UNIT] | NAME | path | "(" expr "," expr ")" | STRING

Units are part of the literal: 80mm, 30deg, 1/2, #b5a642. A bare number is a
dimensionless quantity and is only legal for counts, ratios and flags.
"""
from __future__ import annotations

import re

# One match = one literal: optional sign, a number (int / fraction / float),
# and an optional unit keyword. A bare #hex is a colour.
LIT_RE = re.compile(
    r"""^(?P<color>#[0-9a-fA-F]{6})
      |^(?P<num>\d+(?:/\d+)?|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?P<unit>mm|cm|km|m|deg|rad|s|ms|min|rpm|bpm)?""")

class GnlError(ValueError):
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
                    raise GnlError(i, "unterminated string", "close the quote")
                toks.append(Token("STRING", line[j+1:k], i)); j = k + 1; continue
            if ch.isspace():
                j += 1; continue
            if ch == "#":
                # try a colour literal first; if that fails, it is a comment
                m = re.match(r"#[0-9a-fA-F]{6}\b", line[j:])
                if m:
                    toks.append(Token("COLOR", m.group(0), i)); j += len(m.group(0)); continue
                break  # comment: rest of line ignored
            if ch in "(),=:.[]{}":
                toks.append(Token(ch, ch, i)); j += 1; continue
            m = LIT_RE.match(line[j:])
            if m:
                if m.group("color"):
                    toks.append(Token("COLOR", m.group("color"), i)); j += m.end(); continue
                num = m.group("num")
                unit = m.group("unit") or ""
                kind = "UNIT" if unit else "NUM"
                toks.append(Token(kind, num + unit, i))
                j += m.end(); continue
            m = re.match(r"[A-Za-z_][A-Za-z0-9_\.]*", line[j:])
            if m:
                toks.append(Token("NAME", m.group(0), i)); j += len(m.group(0)); continue
            raise GnlError(i, f"unexpected character {ch!r}", "remove it or quote it")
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
        if t.kind != kind or (val is not None and t.val != val):
            raise GnlError(t.line, f"expected {val or kind}, got {t.val!r}",
                           "check the statement shape: verb name arguments")
        return self.next()

    def maybe(self, kind: str, val=None):
        t = self.peek()
        if t.kind == kind and (val is None or t.val == val):
            return self.next()
        return None

    def parse_file(self) -> dict:
        while self.peek().kind in ("NL", "INDENT"):
            self.next()
        t = self.peek()
        if t.val != "eidograph":
            raise GnlError(t.line, "a file must start with 'eidograph'",
                           "add the version line: eidograph 1")
        self.next()
        ver = self.want("NUM")
        stmts = []
        while self.peek().kind not in ("EOF",):
            if self.peek().kind in ("NL", "INDENT"):
                self.next(); continue
            stmts.append(self.parse_stmt())
        return {"version": ver.val, "stmts": stmts}

    def parse_stmt(self) -> dict:
        t = self.peek()
        # skip INDENT/NL
        while self.peek().kind in ("INDENT", "NL"):
            self.next()
        t = self.peek()
        if t.kind == "NAME":
            word = t.val
            # a head word starts a block
            if word in ("part", "assembly", "nodes", "material", "view"):
                return self.parse_block(word)
            # param / set / check / expect
            if word == "param":
                self.next(); name = self.want("NAME")
                self.want("=")
                return {"op": "param", "name": name.val, "val": self.parse_expr()}
            if word == "set":
                self.next(); path = self.want("NAME")
                self.want("=")
                return {"op": "set", "path": path.val, "val": self.parse_expr()}
            if word == "check":
                self.next()
                return {"op": "check", "expr": self.parse_expr()}
            if word == "expect":
                self.next(); sel = self.want("NAME"); cnt = self.want("NUM")
                return {"op": "expect", "sel": sel.val, "count": int(cnt.val)}
            if word in ("use", "cut", "join", "hole", "shell", "inflate",
                        "subdivide", "mirror", "array", "scatter", "loft",
                        "bevel", "gear", "thread", "joint", "couple",
                        "drive", "material", "view", "check", "rig"):
                pass  # fall through to verb parsing
            # a verb: VERB [NAME =] expr { , ... }
            self.next()
            args = self.parse_args()
            return {"op": "verb", "verb": word, "args": args}
        if t.kind == "EOF":
            return {"op": "end"}
        raise GnlError(t.line, f"cannot parse statement starting with {t.val!r}")

    def parse_block(self, head: str) -> dict:
        # head NAME [intent string in quotes] [args] ":"
        self.next()  # the head word
        name = self.want("NAME")
        label = None
        if self.peek().kind == "NAME" and self.peek().val.startswith('"'):
            label = self.next().val.strip('"')
        args = self.parse_args()
        self.want(":")
        body = []
        while self.peek().kind not in ("EOF",):
            if self.peek().kind in ("NL", "INDENT"):
                self.next(); continue
            body.append(self.parse_stmt())
            if self.peek().kind in ("NL", "END"):
                break
        return {"op": "block", "head": head, "name": name.val,
                "label": label, "args": args, "body": body}

    def parse_args(self) -> dict:
        out = {}
        while self.peek().kind not in ("NL", "EOF", "INDENT", ":"):
            t = self.peek()
            if t.kind == "NAME":
                key = t.val
                if self.maybe("="):
                    self.next()
                    out[key] = self.parse_expr()
                    key = None
                if key is not None:
                    out[key] = None  # a bare name argument
            if self.peek().kind == ",":
                self.next()
                continue
            if self.peek().kind in ("NL", "EOF", "INDENT", ":"):
                break
            raise GnlError(t.line, f"expected an argument, got {t.val!r}")
        return out

    def parse_expr(self) -> dict:
        t = self.next()
        if t.kind in ("NUM", "UNIT"):
            m = re.match(r"(\d+(?:/\d+)?|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(mm|cm|m|km|deg|rad|s|ms|min|rpm|bpm)?$", t.val)
            val = t.val
            unit = ""
            if m:
                val, unit = m.group(1), (m.group(2) or "")
            return {"v": val, "u": unit}
        if t.kind == "COLOR":
            return {"v": t.val, "u": "Color"}
        if t.kind == "NAME":
            # a path: a.b.c
            return {"ref": t.val}
        if t.val == "(":
            parts = [self.parse_expr()]
            while self.maybe(","):
                parts.append(self.parse_expr())
            self.want(")")
            return {"vec": parts}
        raise GnlError(t.line, f"cannot parse expression {t.val!r}")

def parse(text: str) -> dict:
    return Parser(text).parse_file()
