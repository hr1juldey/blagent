"""P-code: the confined programmable layer (psychoscript lesson).

Psychoscript (anomalyco) proves the shape: model-written code on a VM
with NO ambient authority — no imports, no file/network/process, no
attribute access. The ONLY way the program touches Blender is host
functions the engine provides, and every host call is a catalog op:
validated, journaled, gate-checked, snapshot-covered.

Why blagent needs this (owner ruling: "make it general — we work with
ours, they work with theirs"): the Plan (list of ops) covers
deterministic authoring; generative work (grids, patterns, procedural
chaos, "psychedelic" scenes) needs COMPUTE — loops, conditionals,
math. P-code gives the model full programming expressiveness while
the contract holds: correctness still lives in the rails.

Rules (enforced structurally, all refusals carry line:col):
- Whitelisted statement/expression nodes only; everything else
  refuses at compile time.
- No imports, no attribute access, no lambdas, no comprehensions in
  v0 — plain names bound to host functions and locals.
- Fuel: max steps and max host calls; exceeding either aborts with
  the location (no runaway loops burning the session).
- Abort: caller-supplied flag checked between statements.
- Determinism: no randomness host, no time host; only math + catalog.
"""
from __future__ import annotations

import ast
from typing import Any, Callable, Optional

from ..contract.common import ExitCode, Refusal, RefusalError

MAX_STEPS = 100_000
MAX_HOST_CALLS = 200

_ALLOWED_STMT = (
    ast.Assign, ast.AugAssign, ast.If, ast.For, ast.While, ast.Expr,
    ast.Pass, ast.Break, ast.Continue,
)
_ALLOWED_EXPR = (
    ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.Name,
    ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.IfExp, ast.Subscript,
)
_SAFE_BUILTINS = ("range", "len", "min", "max", "abs", "round", "sum",
                  "enumerate", "zip", "sorted", "int", "float", "str")

HostFn = Callable[..., Any]


class Fuel(Exception):
    def __init__(self, msg: str, line: int):
        super().__init__(msg)
        self.line = line


class PCodeMachine:
    """Compiles and runs whitelisted Python-subset programs against a
    host-function table. The host IS the catalog; nothing else exists."""

    def __init__(self, host: dict[str, HostFn], max_steps: int = MAX_STEPS,
                 max_host_calls: int = MAX_HOST_CALLS):
        self.host = host
        self.max_steps = max_steps
        self.max_host_calls = max_host_calls
        self.steps = 0
        self.host_calls = 0
        self.host_log: list[tuple[str, tuple, dict]] = []
        self.aborted = False

    def abort(self) -> None:
        self.aborted = True

    # -- compile -----------------------------------------------------------
    def compile(self, src: str) -> ast.Module:
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            raise RefusalError(
                Refusal(code=ExitCode.INVALID, path=f"{e.lineno}:{e.offset}",
                        message=f"syntax error: {e.msg}")
            ) from None
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                raise RefusalError(self._refuse(node, "imports are refused: p-code has no ambient authority"))
            if isinstance(node, ast.Attribute):
                raise RefusalError(self._refuse(node, "attribute access is refused: call host functions by name"))
            if isinstance(node, (ast.FunctionDef, getattr(ast, "AsyncFunctionDef", ()))):
                raise RefusalError(self._refuse(node, "function definitions are refused in v0"))
            if isinstance(node, ast.stmt) and not isinstance(node, _ALLOWED_STMT):
                raise RefusalError(self._refuse(node, "statement not allowed in p-code"))
            if isinstance(node, ast.expr) and not isinstance(node, _ALLOWED_EXPR):
                raise RefusalError(self._refuse(node, "expression not allowed in p-code"))
        return tree

    def _refuse(self, node: ast.AST, why: str) -> Refusal:
        line = getattr(node, "lineno", 0)
        return Refusal(code=ExitCode.REFUSED, path=f"{line}",
                       message=f"p-code refusal at line {line}: {why}",
                       fix="use host functions, loops, and plain variables only")

    # -- run ----------------------------------------------------------------
    def run(self, src: str, seed: Optional[dict[str, Any]] = None) -> Any:
        tree = self.compile(src)
        env: dict[str, Any] = dict(self.host)
        env.update({k: v for k, v in (seed or {}).items() if _plain(v)})
        result = None
        for stmt in tree.body:
            self._tick(stmt)
            result = self._stmt(stmt, env)
        return result

    def _tick(self, node: ast.AST) -> None:
        if self.aborted:
            raise Fuel("aborted by caller", getattr(node, "lineno", 0))
        self.steps += 1
        if self.steps > self.max_steps:
            raise Fuel(f"step budget exceeded ({self.max_steps})", getattr(node, "lineno", 0))
        if self.host_calls > self.max_host_calls:
            raise Fuel(f"host-call budget exceeded ({self.max_host_calls})", getattr(node, "lineno", 0))

    def _stmt(self, node: ast.stmt, env: dict[str, Any]) -> Any:
        self._tick(node)
        if isinstance(node, ast.Assign):
            value = self._expr(node.value, env)
            for t in node.targets:
                if not isinstance(t, ast.Name):
                    raise RefusalError(self._refuse(node, "only plain-name assignment targets"))
                if t.id in self.host and t.id not in env or t.id in self.host and env.get(t.id) is self.host.get(t.id):
                    pass  # locals may shadow host names after first assignment
                env[t.id] = value
            return None
        if isinstance(node, ast.AugAssign):
            if not isinstance(node.target, ast.Name):
                raise RefusalError(self._refuse(node, "aug-assign target must be a plain name"))
            cur = env.get(node.target.id)
            value = self._expr(node.value, env)
            op = type(node.op).__name__
            env[node.target.id] = _binop_apply(op, cur, value, node)
            return None
        if isinstance(node, ast.If):
            if self._expr(node.test, env):
                for s in node.body:
                    self._stmt(s, env)
            else:
                for s in node.orelse:
                    self._stmt(s, env)
            return None
        if isinstance(node, (ast.For,)):
            it = self._expr(node.iter, env)
            for item in it:
                self._tick(node)
                if not isinstance(node.target, ast.Name):
                    raise RefusalError(self._refuse(node, "loop target must be a plain name"))
                env[node.target.id] = item
                broke = False
                for s in node.body:
                    if isinstance(s, ast.Break):
                        broke = True
                        break
                    if isinstance(s, ast.Continue):
                        break
                    r = self._stmt(s, env)
                    if r is not _NO_VALUE and isinstance(s, ast.Expr):
                        pass
                if broke:
                    break
            return None
        if isinstance(node, ast.While):
            guard = 0
            while self._expr(node.test, env):
                guard += 1
                self._tick(node)
                if guard > self.max_steps:
                    raise Fuel("while-loop guard exceeded", node.lineno)
                broke = False
                for s in node.body:
                    if isinstance(s, ast.Break):
                        broke = True
                        break
                    if isinstance(s, ast.Continue):
                        break
                    self._stmt(s, env)
                if broke:
                    break
            return None
        if isinstance(node, ast.Expr):
            return self._expr(node.value, env)
        if isinstance(node, (ast.Pass, ast.Break, ast.Continue)):
            return None
        raise RefusalError(self._refuse(node, "unhandled statement"))

    def _expr(self, node: ast.expr, env: dict[str, Any]) -> Any:
        self._tick(node)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float, str, bool, type(None))):
                return node.value
            raise RefusalError(self._refuse(node, f"constant type {type(node.value).__name__} refused"))
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            if node.id in _SAFE_BUILTINS:
                return _BUILTIN_IMPL[node.id]
            raise RefusalError(
                Refusal(code=ExitCode.REFUSED, path=f"{node.lineno}",
                        message=f"undefined name '{node.id}'",
                        fix=f"known hosts: {', '.join(sorted(self.host))}"))
        if isinstance(node, ast.BinOp):
            left = self._expr(node.left, env)
            right = self._expr(node.right, env)
            return _binop_apply(type(node.op).__name__, left, right, node)
        if isinstance(node, ast.UnaryOp):
            v = self._expr(node.operand, env)
            if isinstance(node.op, ast.Not):
                return not v
            if isinstance(node.op, ast.USub):
                return -v
            if isinstance(node.op, ast.UAdd):
                return +v
            raise RefusalError(self._refuse(node, "unary operator refused"))
        if isinstance(node, ast.BoolOp):
            vals = [self._expr(v, env) for v in node.values]
            return all(vals) if isinstance(node.op, ast.And) else any(vals)
        if isinstance(node, ast.Compare):
            left = self._expr(node.left, env)
            for op, comp in zip(node.ops, node.comparators):
                right = self._expr(comp, env)
                if not _compare_apply(type(op).__name__, left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.Call):
            fn = self._expr(node.func, env)
            args = [self._expr(a, env) for a in node.args]
            kwargs = {kw.arg: self._expr(kw.value, env) for kw in node.keywords if kw.arg}
            if fn in _BUILTIN_IMPL.values() or getattr(fn, "__name__", "") in _SAFE_BUILTINS:
                return fn(*args, **kwargs)
            if not callable(fn):
                raise RefusalError(self._refuse(node, "not callable"))
            self.host_calls += 1
            self.host_log.append((getattr(node.func, "id", "?"), tuple(args), dict(kwargs)))
            try:
                return fn(*args, **kwargs)
            except RefusalError:
                raise
            except Exception as e:
                raise RefusalError(
                    Refusal(code=ExitCode.REFUSED, path=f"{node.lineno}",
                            message=f"host call failed: {e}")) from None
        if isinstance(node, ast.List):
            return [self._expr(e, env) for e in node.elts]
        if isinstance(node, ast.Tuple):
            return tuple(self._expr(e, env) for e in node.elts)
        if isinstance(node, ast.Dict):
            return {self._expr(k, env): self._expr(v, env) for k, v in zip(node.keys, node.values) if k is not None}
        if isinstance(node, ast.IfExp):
            return self._expr(node.body, env) if self._expr(node.test, env) else self._expr(node.orelse, env)
        if isinstance(node, ast.Subscript):
            base = self._expr(node.value, env)
            key = self._expr(node.slice, env)
            try:
                return base[key]
            except Exception:
                raise RefusalError(self._refuse(node, f"subscript {key!r} failed")) from None
        raise RefusalError(self._refuse(node, "unhandled expression"))


_NO_VALUE = object()


def _plain(v: Any) -> bool:
    return isinstance(v, (int, float, str, bool, list, tuple, dict, type(None)))


def _binop_apply(op: str, a: Any, b: Any, node: ast.AST) -> Any:
    try:
        if op == "Add":
            return a + b
        if op == "Sub":
            return a - b
        if op == "Mult":
            return a * b
        if op == "Div":
            return a / b
        if op == "FloorDiv":
            return a // b
        if op == "Mod":
            return a % b
        if op == "Pow":
            return a ** b
    except Exception as e:
        raise RefusalError(
            Refusal(code=ExitCode.REFUSED, path=f"{getattr(node, 'lineno', 0)}",
                    message=f"arithmetic failed: {e}")) from None
    raise RefusalError(Refusal(code=ExitCode.REFUSED,
                               path=f"{getattr(node, 'lineno', 0)}",
                               message=f"operator {op} refused"))


def _compare_apply(op: str, a: Any, b: Any) -> bool:
    return {
        "Eq": a == b, "NotEq": a != b, "Lt": a < b, "LtE": a <= b,
        "Gt": a > b, "GtE": a >= b,
    }.get(op, False)


_BUILTIN_IMPL: dict[str, Any] = {
    "range": range, "len": len, "min": min, "max": max, "abs": abs,
    "round": round, "sum": sum, "enumerate": enumerate, "zip": zip,
    "sorted": sorted, "int": int, "float": float, "str": str,
}
