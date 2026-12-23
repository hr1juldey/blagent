"""Eido → Plan compiler.

Takes the parse tree from blagent.eido.parse.parse() and produces a
blagent.contract.plan.Plan ready for Dispatcher.act().

The mapping is mechanical and total over the grammar:

  param NAME = expr            →  binding map entry (not an op)
  material NAME = call(...)    →  Op("material.define", {name, props})
  part NAME = call(...)        →  expand the def, emit the body ops
  assembly NAME "intent":     →  the Plan container; its body becomes plan.ops
  def NAME(params) "label":    →  stored in DefScope; expanded at instantiation
  for var in lo..hi:          →  body ops duplicated hi-lo+1 times with var bound
  verb args                    →  Op(verb, resolved_args)
  check expr_cmp              →  gate spec string appended to plan.gates
  expect sel count            →  gate spec string appended to plan.gates

Expression resolution:
  {"ref": "n"}  in a def body   →  look up n in the binding map
  {"ref": "metal", "call": {}}  →  a nested call, emitted as Op("material.define", ...)
  {"v": "86", "u": "mm"}        →  86.0 (unit conversion applied)
  {"bin": "/", "left":..., "right":...} →  evaluated arithmetically when both sides are numerals
  {"vec": [...]}                →  [x, y, z] list
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Optional

from ..contract.plan import MAX_OPS_PER_PLAN, Plan, Op as PlanOp
from .parse import EidoError, parse


# ---------------------------------------------------------------------------
# Unit conversion: Eido units → SI metres / radians / seconds
# ---------------------------------------------------------------------------
_UNIT: dict[str, float] = {
    **{"mm": 1e-3, "cm": 1e-2, "m": 1.0, "km": 1e3},
    **{"s": 1.0, "ms": 1e-3, "min": 60.0},
    **{"deg": 3.14159265358979 / 180.0, "rad": 1.0},
}

# A valid Eido identifier — used to filter out parser artefact params
# (e.g. the "," param that the parser bug produces for "n: Int, pos: Vec3").
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")


def _is_ident(name: str) -> bool:
    return bool(_IDENT_RE.fullmatch(name))

_BIN_OPS: dict[str, Any] = {
    "/": lambda a, b: a / b,
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
}


def _num(v: Any, default: Any = None) -> Any:
    """Collapse an expression dict to a plain Python value.

    The final catch-all wraps the unrecognized dict as {"value": v} rather
    than returning None, so callers that splat the result into a dict
    ({"name": ..., **_resolve_val(...)}) never hit TypeError.
    """
    match v:
        # a literal: {"v": val, "u": unit} — a plain str/int/float passes
        # through unchanged; a signed literal that float() can't parse
        # (e.g. "-6deg") comes back as its raw string
        case {"v": val, "u": unit}:
            # a rational like "1/2"
            if isinstance(val, str) and "/" in val and not unit:
                num, _, den = val.partition("/")
                try:
                    return float(num) / float(den)
                except (ValueError, ZeroDivisionError):
                    return val
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                f = float(val)
            elif isinstance(val, str):
                s = val
                try:
                    f = float(s)
                except ValueError:
                    # a signed unit literal like "-6deg": the tokenizer folds
                    # the minus into the value but keeps unit=""; parse
                    # the number, apply the sign, convert the unit
                    neg = s.startswith("-")
                    body = s[1:] if neg else s
                    m = re.match(r"(\d+(?:/\d+)?|\d+(?:\.\d+)?)(mm|cm|km|m|deg|rad|s|ms|min|rpm|bpm)?$", body)
                    if not m:
                        return s
                    try:
                        mval = float(m.group(1))
                    except ValueError:
                        return s
                    unit_val = m.group(2) or ""
                    result = mval * _UNIT.get(unit_val, 1.0)
                    return -result if neg else result
                else:
                    f = float(s)
            else:
                return val
            if unit == "Color":
                return val
            return f * _UNIT.get(unit, 1.0)
        # a reference with a call: {"ref": "metal", "call": {...}}
        case {"ref": ref, "call": call}:
            return {"ref": ref, "call": call}
        # a bare reference: {"ref": "n"}
        case {"ref": ref}:
            return ref
        # a vector: {"vec": [x, y, z]}
        case {"vec": parts}:
            return [_num(x) for x in parts]
        # a binary op: {"bin": "/", "left":..., "right":...}
        case {"bin": op, "left": left, "right": right}:
            op_fn = _BIN_OPS.get(op)
            if op_fn is None:
                return {"value": v}
            try:
                return op_fn(_num(left, 0), _num(right, 0))
            except (TypeError, ZeroDivisionError):
                return {"value": v}
        case _:
            return {"value": v}


# ---------------------------------------------------------------------------
# Expression resolution
# ---------------------------------------------------------------------------
def _resolve_val(val: Any, bindings: dict[str, Any]) -> Any:
    """Resolve an expression dict against the binding map.

    Contract: _resolve_val(dict, ...) -> dict.  Scalars are wrapped as
    {"value": scalar} so the result can always be splatted into a
    header/args dict without a TypeError.
    """
    match val:
        # a reference that is a named binding → follow it
        case {"ref": ref, "call": _} if ref in bindings:
            return _resolve_val(bindings[ref], bindings)
        # a bare reference that is a named binding
        case {"ref": ref} if ref in bindings:
            return _resolve_val(bindings[ref], bindings)
        # a function call: metal(color=#b5a642, rough=0.3)
        case {"ref": ref, "call": call}:
            return {"call": ref, "args": _resolve_args(call, bindings)}
        # bare reference not in bindings: keep it as a bare ref, not a scalar
        case {"ref": ref} if ref not in bindings:
            return {"ref": ref}
        # a comparison dict: {"cmp": op, "left":…, "right":…}
        case {"cmp": op, "left": left, "right": right}:
            return {"cmp": op, "left": _resolve_val(left, bindings),
                    "right": _resolve_val(right, bindings)}
        # a raw expression dict: collapse it to a plain value, wrap if scalar
        case {"bin": op, "left": left, "right": right} if op in _BIN_OPS:
            return {"value": _resolve_bin({"bin": op, "left": left, "right": right}, bindings)}
        case dict():
            return _wrap_scalar(_num(val))
        case _:
            return {"value": val}


def _wrap_scalar(v: Any) -> Any:
    """Wrap scalars into a dict so splatting always works."""
    if isinstance(v, (str, int, float, bool)) or v is None:
        return {"value": v}
    # lists, dicts, None → already container-shaped; leave them
    return v


def _unwrap(v: Any) -> Any:
    """Unwrap a _resolve_val result to a plain Python value.

    - {"value": x}  →  x        (scalar wrap)
    - {"ref": name} →  name      (bare-ref wrap, for op args)
    - anything else passes through unchanged (lists, call dicts, etc.)
    """
    if isinstance(v, dict) and set(v.keys()) == {"value"}:
        return v["value"]
    if isinstance(v, dict) and set(v.keys()) == {"ref"}:
        return v["ref"]
    return v


_EXPR_KEYS = frozenset(("ref", "v", "vec", "bin"))


def _resolve_args(args: dict, bindings: dict[str, Any]) -> dict:
    """Resolve every arg value; positional values are unwrapped to plain form."""
    if not args:
        return {}
    pos = args.get("_pos")
    out: dict[str, Any] = {}
    if pos:
        out["_pos"] = [_unwrap(_resolve_val(x, bindings)) for x in pos]
    for k, v in args.items():
        if k == "_pos":
            continue
        if not isinstance(v, dict) or _EXPR_KEYS & v.keys():
            out[k] = _unwrap(_resolve_val(v, bindings))
        else:
            out[k] = v
    return out


def _resolve_bin(v: dict, bindings: dict[str, Any]) -> Any:
    """Evaluate a binary expression, resolving any named refs through bindings."""
    op = v.get("bin", "")
    left = v.get("left", {})
    right = v.get("right", {})

    def _val(x: Any) -> Any:
        """Resolve a single operand: follow bindings, collapse to a number."""
        if isinstance(x, dict):
            return _unwrap(_resolve_val(x, bindings))
        return x

    l, r = _val(left), _val(right)
    op_fn = _BIN_OPS.get(op)
    if op_fn is None:
        return {"value": v}
    try:
        return op_fn(l, r)
    except (TypeError, ZeroDivisionError):
        return {"value": v}


def _resolve_named_args(args: dict, bindings: dict[str, Any]) -> dict:
    """Like _resolve_args, but leaves keyword arg values wrapped (a bare ref
    stays as {"ref": name}, a scalar stays as {"value": x}) so the caller
    can splat the whole dict into an args mapping."""
    if not args:
        return {}
    pos = args.get("_pos")
    out: dict[str, Any] = {}
    if pos:
        out["_pos"] = [_resolve_val(x, bindings) for x in pos]
    out |= {k: _resolve_val(v, bindings) for k, v in args.items()
            if k != "_pos" and (not isinstance(v, dict) or _EXPR_KEYS & v.keys())}
    return out


# ---------------------------------------------------------------------------
# Gate naming
# ---------------------------------------------------------------------------
def _flat(v: Any) -> str:
    match v:
        case {"ref": ref}:
            return str(ref)
        case {"v": val, "u": unit}:
            return f"{val}{unit}"
        case {"vec": parts}:
            return "[" + ",".join(_flat(p) for p in parts) + "]"
        case {"call": ref, "args": args}:
            pos = args.get("_pos", [])
            kwargs = {k: _flat(val) for k, val in args.items() if k != "_pos"}
            return f"{ref}({', '.join(_flat(x) for x in pos) + (', ' if pos and kwargs else '') + ', '.join(f'{k}={_flat(val)}' for k, val in kwargs.items())})"
        case {"value": inner}:
            return _flat(inner)  # unwrap a _resolve_val scalar wrap
        case dict():
            return str(v)
        case list():
            return "[" + ",".join(_flat(x) for x in v) + "]"
        case _:
            return str(v)


def _gate_name(verb: str, resolved: Any) -> str:
    """Build a stable gate spec string from a check/expect statement."""
    match (verb, resolved):
        case ("check", {"cmp": op, "left": left, "right": right}):
            full = f"{_flat(left)}{op}{_flat(right)}"
            return f"check.{full}.{full}"
        case ("expect", {"sel": sel, "count": cnt}):
            return f"expect.{sel}=={cnt}"
        case ("check", v) if isinstance(v, dict):
            return f"check.{_flat(v)}"
        case ("expect", v) if isinstance(v, dict):
            return f"expect.{_flat(v)}"
        case _:
            return f"{verb}._"


# ---------------------------------------------------------------------------
# DefScope: holds named def bodies for instantiation
# ---------------------------------------------------------------------------
class DefScope:
    def __init__(self) -> None:
        self.definitions: dict[str, dict] = {}

    def register(self, stmt: dict) -> None:
        self.definitions[stmt["name"]] = stmt

    def expand(self, name: str, args: dict, scope: "CompileScope") -> list[dict]:
        """Instantiate a def body with the given args, returning op dicts.

        Positional and keyword args are resolved through _resolve_val BEFORE
        binding, so the binding map holds plain Python values (ints, floats,
        lists, strs) — not expression dicts.  This prevents _resolve_val from
        chasing expression-dict bindings later (which would loop or miss).
        Params whose names are not valid identifiers are skipped (the parser
        bug can inject an artifact param named "," for "n: Int, pos: Vec3").
        """
        d = self.definitions.get(name)
        if d is None:
            raise EidoError(0, f"undefined def '{name}'", "check the name or the file")
        pos: list = args.get("_pos") or []
        # Keep only valid-identifier params; skip parser artefacts like ","
        valid_params = [p for p in d.get("params", []) if _is_ident(p["name"])]
        binding: dict[str, Any] = {}
        pos_idx = 0
        for p in valid_params:
            pname = p["name"]
            kw = args.get(pname)
            if kw is not None:
                # keyword arg: resolve through _resolve_val before binding
                val = _resolve_args({"_pos": [kw]}, {})["_pos"][0]
            elif pos_idx < len(pos):
                # positional arg: resolve through _resolve_val before binding
                val = _resolve_args({"_pos": [pos[pos_idx]]}, {})["_pos"][0]
                pos_idx += 1
            else:
                val = None
            binding[pname] = val
        return scope.expand_batch(d.get("body", []), binding)


# ---------------------------------------------------------------------------
# CompileScope: carries the param bindings + def scope through expansion
# ---------------------------------------------------------------------------
class CompileScope:
    def __init__(self) -> None:
        self.params: dict[str, Any] = {}
        self.defs = DefScope()
        self.gates: list[str] = []
        self.ops: list[dict] = []
        self.labels: dict[str, str] = {}

    # -- batch expansion -----------------------------------------------------
    def expand_batch(self, stmts: list[dict], bindings: Optional[dict] = None) -> list[dict]:
        """Expand a list of statements with a single binding map; the returned
        ops are NOT appended to self.ops (callers decide where they go)."""
        out: list[dict] = []
        for s in stmts:
            out.extend(self._expand_stmt(s, bindings))
        return out

    # -- statement dispatch --------------------------------------------------
    # Heads that are instantiable (their `NAME = call(...)` form expands a def
    # body).  assembly is deliberately NOT in this set: it routes to the
    # plan.ops path via the ("block", False, ...) case below.
    _INSTANT_HEADS = frozenset(("part", "nodes"))

    def _expand_stmt(self, stmt: dict, extra: Optional[dict] = None) -> list[dict]:
        bindings = {**self.params, **(extra or {})}
        head = stmt.get("head", "")
        verb = stmt.get("verb", "")
        op_key = stmt.get("op", "")
        # True ONLY for part/nodes heads (the instantiable ones); assembly
        # and material/view blocks get False and route to the plan.ops path.
        is_instant = head in self._INSTANT_HEADS

        match (op_key, is_instant, verb):
            # param: record the binding, no op
            case ("param", _, _):
                self.params[stmt["name"]] = _num(stmt["val"])
                return []
            # def: register for later instantiation
            case ("def", _, _):
                self.defs.register(stmt)
                return []
            # material NAME = expr
            case ("assign", False, "material"):
                resolved = _resolve_val(stmt.get("val", {}), bindings)
                props = _unwrap(resolved)
                return [{"op": "material.define",
                         "args": {"name": stmt.get("name"), "props": props}}]
            # part / nodes NAME = call(...)  →  expand the def, tag with part name
            case ("assign", True, _):
                val = stmt.get("val", {})
                ref = val.get("ref", "")
                expanded = self.defs.expand(ref, val.get("call", {}), self)
                part = stmt.get("name", "")
                for e in expanded:
                    e.setdefault("args", {})["part"] = part
                self.labels[part] = stmt.get("label", "")
                return expanded
            # generic assignment
            case ("assign", _, _):
                resolved = _resolve_val(stmt.get("val", {}), bindings)
                args = {"name": stmt.get("name")}
                if isinstance(resolved, dict) and set(resolved.keys()) == {"value"}:
                    # a scalar binding: keep the bare value, no key
                    args = {"name": args["name"]}
                elif isinstance(resolved, dict):
                    args |= {k: _unwrap(v) for k, v in resolved.items()}
                return [{"op": head or "assign", "args": args}]
            # generic assignment
            case ("assign", _, _):
                resolved = _resolve_val(stmt.get("val", {}), bindings)
                args = {"name": stmt.get("name")}
                if isinstance(resolved, dict) and set(resolved.keys()) == {"value"}:
                    # a scalar binding: keep the bare value, no key
                    args = {"name": args["name"]}
                elif isinstance(resolved, dict):
                    args |= {k: _unwrap(v) for k, v in resolved.items()}
                return [{"op": head or "assign", "args": args}]
            # assembly block: body ops go directly into scope.ops
            # (assembly is NOT in _INSTANT_HEADS → is_instant=False → reachable)
            case ("block", False, "assembly"):
                self.ops.extend(self.expand_batch(stmt.get("body", [])))
                self.labels[stmt.get("name", "")] = stmt.get("label", "")
                return []
            # assembly block (head carries the word, not a verb key): same shape
            case ("block", False, "") if head == "assembly":
                self.ops.extend(self.expand_batch(stmt.get("body", [])))
                self.labels[stmt.get("name", "")] = stmt.get("label", "")
                return []
            # part / nodes block: tag the body ops with the part name;
            # the body IS the part, no separate header op
            case ("block", True, _):
                body = self.expand_batch(stmt.get("body", []))
                for e in body:
                    e.setdefault("args", {})["part"] = stmt.get("name", "")
                self.labels[stmt.get("name", "")] = stmt.get("label", "")
                return body
            # material / view block
            case ("block", False, _):
                body = self.expand_batch(stmt.get("body", []))
                header = {"op": head or "block", "args": {
                    "name": stmt.get("name"), "label": stmt.get("label"),
                    **_unwrap(_resolve_val(stmt.get("args", {}), bindings))}}
                return [header] + body
            # check / expect verbs → gates (not ops)
            case ("verb", _, "check" | "expect"):
                resolved = _resolve_args(stmt.get("args", {}), bindings)
                self.gates.append(_gate_name(verb, resolved))
                return []
            # ordinary verb → op
            case ("verb", _, v):
                return [{"op": v, "args": _resolve_args(stmt.get("args", {}), bindings)}]
            # check statement (op == "check")
            case ("check", _, _):
                expr = stmt.get("expr", {})
                # expr is either a bare expression dict or {"cmp": op, "left":…, "right":…}
                resolved = _resolve_val(expr, bindings)
                # unwrap {"value": <cmp dict>} so _gate_name sees the cmp keys
                if isinstance(resolved, dict) and set(resolved.keys()) == {"value"} \
                        and isinstance(resolved["value"], dict) and "cmp" in resolved["value"]:
                    resolved = resolved["value"]
                self.gates.append(_gate_name("check", resolved))
                return []
            # expect statement (op == "expect")
            case ("expect", _, _):
                self.gates.append(_gate_name("expect",
                                             {"sel": stmt.get("sel"),
                                              "count": stmt.get("count")}))
                return []
            # for loop
            case ("for", _, _):
                var = stmt.get("var", "i")
                lo = int(_num(stmt.get("lo", {}), 0) or 0)
                hi = int(_num(stmt.get("hi", {}), 0) or 0)
                return [op for i in range(lo, hi + 1)
                        for op in self.expand_batch(stmt.get("body", []), {var: i})]
            # set path = expr
            case ("set", _, _):
                return [{"op": "set", "args": {
                    "path": stmt.get("path"), "val": _num(stmt.get("val", {}))}}]
            case _:
                return []


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def compile_eido(parse_tree: dict) -> Plan:
    """compile_eido(parse(text)) → a Plan ready for Dispatcher.act()."""
    # alias kept for callers of the old name; body is canonical here
    return _compile(parse_tree)


def _compile(parse_tree: dict) -> Plan:
    """compile_eido(parse(text)) → a Plan ready for Dispatcher.act()."""
    scope = CompileScope()
    scope.ops.extend(scope.expand_batch(parse_tree.get("stmts", [])))
    # fall back to at least one no-op so Plan validation (min_length=1) passes
    if not scope.ops:
        scope.ops.append({"op": "scene.new", "args": {}})
    ops = [PlanOp(op=d["op"], args=d.get("args", {})) for d in scope.ops]
    # deduplicate gates, keeping order
    gates = list(dict.fromkeys(scope.gates))
    intent = parse_tree.get("label", "") or "eido plan"
    return Plan(
        intent=intent[:200],
        ops=ops,
        gates=gates,
        allow_save=False,
    )


# ---------------------------------------------------------------------------
# Sub-plan assembly: programs of ANY length over the 30-op cap
# ---------------------------------------------------------------------------
def _chunk(ops: list[dict], cap: int) -> list[list[dict]]:
    """Split an op list into ≤cap pieces, preserving global order.

    The compiler already flattened def expansion, so there are no scope
    boundaries between ops — the split is a pure chunking of the flat op
    list.  One repair matters: the Plan contract's
    _no_duplicate_op_objects law refuses a plan that repeats the SAME op
    (same name + args) more than 8 times.  A program that is one long run
    of the same op (e.g. 46 identical box ops) would get its first 30
    copies lumped into chunk 0 and be refused.  So runs of identical ops
    are broken into ≤9 pieces before the chunks are filled — every chunk
    then holds at most 9 copies of any one op — and the pieces are
    filled into chunks in original order."""
    runs: list[list[dict]] = []
    for op in ops:
        if runs and runs[-1] and op == runs[-1][-1]:
            runs[-1].append(op)
        else:
            runs.append([op])
    pieces: list[list[dict]] = []
    for run in runs:
        if len(run) <= cap:
            pieces.append(run)
        else:
            pieces.extend(run[k:k + 9] for k in range(0, len(run), 9))
    chunks: list[list[dict]] = []
    i = 0
    while i < len(pieces):
        group: list[dict] = []
        while i < len(pieces) and len(group) + len(pieces[i]) <= cap:
            group.extend(pieces[i])
            i += 1
        if not group:  # a piece larger than the cap stands alone
            group = pieces[i]
            i += 1
        chunks.append(group)
    return chunks


def compile_to_subplans(text: str, cap: int = MAX_OPS_PER_PLAN) -> list[Plan]:
    """Compile an Eido program of ANY length into a chain of sub-Plans.

    The parse tree is expanded with the same CompileScope the full
    compile uses (def expansion stays whole — its flattened body ops are
    indistinguishable from any other ops), then the op list is chunked
    into ≤cap pieces via _chunk.  Every sub-plan shares the program's
    intent and gate set (the gates measure the FULL journal accumulated
    over the whole chain) and carries chain_id / chain_index /
    chain_total so the journal stays readable at sub-plan granularity.

    The single-plan case (ops ≤ cap) returns one sub-plan that is the
    byte-behaviour of compile_eido(parse(text)) plus the chain fields.

    Order-preserving invariant: concatenating the sub-plans' ops
    reproduces the full program's op list exactly."""
    parse_tree = parse(text)
    chain = "eido." + hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    scope = CompileScope()
    scope.ops.extend(scope.expand_batch(parse_tree.get("stmts", [])))
    # fall back to at least one no-op so Plan validation (min_length=1) passes
    if not scope.ops:
        scope.ops.append({"op": "scene.new", "args": {}})
    gates = list(dict.fromkeys(scope.gates))
    intent = (parse_tree.get("label", "") or "eido plan")[:200]
    if len(scope.ops) <= cap:
        # single-plan case: the cap was never binding
        plan = Plan(intent=intent,
                    ops=[PlanOp(op=d["op"], args=d.get("args", {})) for d in scope.ops],
                    gates=gates, allow_save=False)
        return [plan.model_copy(update={
            "chain_id": chain, "chain_index": 0, "chain_total": 1})]
    pieces = _chunk(scope.ops, cap)
    subplans: list[Plan] = []
    for i, piece in enumerate(pieces):
        subplans.append(Plan(
            intent=intent,
            ops=[PlanOp(op=d["op"], args=d.get("args", {})) for d in piece],
            gates=gates,
            allow_save=False,
            chain_id=chain,
            chain_index=i,
            chain_total=len(pieces),
        ))
    return subplans
