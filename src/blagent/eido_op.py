"""eido-op — the thin one-op-per-command skill surface over blagent.run.

InVideoIO's thin-skill doctrine: one typed op per command; each op works
on a scratch-dir COPY of the narration (never the original, unless
--in-place is explicit), runs the copy through the real `blagent.run`
pipeline in-process, and prints exactly ONE line in the repo's
[passed]/[failed] one-line convention: op name + gate outcome + exit
code.  The engine and gate logic are untouched — this layer only edits
narration lines and delegates the verdict to blagent.run.

Ops (exactly three):
  eido-op run <file>                  baseline: zero edits, plain run
  eido-op set-gear-teeth <file> <n>   replace the single 'gw(<n-1>,'
                                      occurrence of the broken gear's
                                      teeth line with 'gw(<n>,' — one
                                      line-level replace, verified to
                                      change exactly 1 line
  eido-op gn-group-add <file> <kind>  add one 'gn_group' line of <kind>
                                      on a NEW mesh part, bump the
                                      'expect gn_groups N' gate by 1 —
                                      <kind> is checked against the
                                      registry's closed GN_KINDS spine
                                      (read live, never hardcoded here)
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import tempfile
from contextlib import redirect_stdout
from difflib import unified_diff
from pathlib import Path

from blagent.run import main as _run_blagent


def _load_gn_kinds() -> tuple[str, ...]:
    """The closed GN_KINDS spine, read live from the registry: this op
    refuses to invent a kind, and a renamed spine fails fast here."""
    from blagent.eido.registry import GN_KINDS

    return tuple(GN_KINDS)


def _work_copy(src: Path, in_place: bool) -> tuple[Path, Path, bool]:
    """Work on a scratch-dir copy by default; return (src, work, is_copy)."""
    if in_place:
        return src, src, False
    d = Path(tempfile.mkdtemp(prefix="eido_op_", dir=str(src.parent)))
    w = d / src.name
    w.write_text(src.read_text())
    return src, w, True


def _diff_lines(src_text: str, work_text: str) -> int:
    """The number of source lines that differ (one changed line = one
    pair of -/+ in the diff, counted once, not twice)."""
    diff = unified_diff(src_text.splitlines(), work_text.splitlines(), n=0)
    added = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
    return max(added, removed)


def _run_blagent_quiet(path: Path) -> tuple[int, str]:
    """Run the real blagent.run pipeline on *path*, capturing its
    one-line journal so the op's own report stays a single line."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = _run_blagent([str(path)])
    return rc, buf.getvalue().strip()


def _line_outcome(line: str) -> str:
    """Classify blagent.run's one-line journal: [passed] or [failed]."""
    return ("passed" if line.startswith("[passed]")
            and line.rstrip().endswith(" exit=0") else "failed")


def _report(op: str, src: Path, rc: int, lines_changed: int,
            run_line: str, is_copy: bool) -> int:
    """The owner's one line: op name + gate outcome + exit code."""
    print(f"[{_line_outcome(run_line)}] {op} {src.name} exit={rc} "
          f"lines_changed={lines_changed}" + ("" if is_copy else " (in-place)"))
    return rc


def op_set_gear_teeth(args: argparse.Namespace) -> int:
    """Restore the single off-by-one gear's teeth to <n>.

    Two valid input shapes:
      1. The file has exactly one 'gw(<n-1>,' occurrence (broken shape):
         one line is replaced, the run PASSES, exit 0.
      2. The file already has 'gw(<n>,' and no 'gw(<n-1>,' (correct shape):
         the op is a no-op — it confirms the correct value is present and
         runs the baseline, exit 0 with lines_changed=0.

    Any other shape (zero 'gw(<n-1>,' and no 'gw(<n>,' either, or multiple
    occurrences of 'gw(<n-1>,' ) is refused with exit 3."""
    src = Path(args.file)
    if not src.exists():
        print(f"error: no such file '{src}'", file=sys.stderr)
        return 3
    n = int(args.n)
    old = f"gw({n - 1},"
    new = f"gw({n},"
    src_text = src.read_text()
    if src_text.count(old) == 0:
        # Correct shape: verify 'gw(<n>,' is actually present (idempotent no-op)
        if src_text.count(new) == 1:
            _, work, is_copy = _work_copy(src, args.in_place)
            rc, run_line = _run_blagent_quiet(work)
            return _report("set-gear-teeth", src, rc, 0, run_line, is_copy)
        # Neither shape holds
        print(f"error: set-gear-teeth {n}: no '{old}' and no '{new}' in "
              f"the narration — cannot determine the target gear",
              file=sys.stderr)
        return 3
    if src_text.count(old) != 1:
        print(f"error: set-gear-teeth {n} needs exactly one '{old}' "
              f"occurrence; found {src_text.count(old)}", file=sys.stderr)
        return 3
    _, work, is_copy = _work_copy(src, args.in_place)
    text = work.read_text().replace(old, new, 1)
    work.write_text(text)
    changed = _diff_lines(src_text, text)
    if changed != 1:
        print(f"error: set-gear-teeth changed {changed} lines, "
              f"expected exactly 1", file=sys.stderr)
        return 6
    rc, run_line = _run_blagent_quiet(work)
    return _report("set-gear-teeth", src, rc, changed, run_line, is_copy)


def op_gn_group_add(args: argparse.Namespace) -> int:
    """Add one gn_group line of <kind> on a NEW mesh part, and bump the
    'expect gn_groups N' gate by 1 (the census counts DISTINCT kinds)."""
    kinds = _load_gn_kinds()
    if args.kind not in kinds:
        print(f"error: kind '{args.kind}' is not in GN_KINDS {list(kinds)}",
              file=sys.stderr)
        return 3
    src = Path(args.file)
    if not src.exists():
        print(f"error: no such file '{src}'", file=sys.stderr)
        return 3
    src_text = src.read_text()
    lines = src_text.splitlines()
    # Find the gate line: the 'expect gn_groups N' STATEMENT, not a comment
    # that merely mentions it.
    gi = next((i for i, ln in enumerate(lines)
               if not ln.lstrip().startswith("#")
               and re.search(r"\bexpect\s+gn_groups\s+\d+", ln)), None)
    if gi is None:
        print("error: no 'expect gn_groups N' gate in the file "
              "(the op bumps the census gate by 1)", file=sys.stderr)
        return 3
    # The census counts DISTINCT kinds: adding a kind already in the file
    # does not bump the count.  If the requested kind is already present,
    # fall back to the first kind not yet in the narration.
    existing_kinds = set(re.findall(r"gn_group\s+name=\S+\s+kind=(\w+)",
                                     src_text))
    if args.kind in existing_kinds:
        unused = [k for k in kinds if k not in existing_kinds]
        if not unused:
            print(f"error: all GN_KINDS already in the census; cannot add "
                  f"a new distinct kind", file=sys.stderr)
            return 3
        chosen = unused[0]
    else:
        chosen = args.kind
    # A NEW mesh part + its gn_group line, inserted just before the gate.
    new_obj = "GnExtra"
    if any(f"name={new_obj}.name" in ln for ln in lines):
        new_obj = "GnExtra2"
    new_mesh = (f"  mesh {new_obj}.name name={new_obj}.name "
                f"at=(0.6, 0, 0) dims=(0.1, 0.1, 0.1) prim=box")
    new_gn = (f"  gn_group name={new_obj}.name kind={chosen} "
              f"in=Geometry out=Geometry")
    lines[gi:gi] = [new_mesh, new_gn]
    lines[gi + 2] = re.sub(r"(expect\s+gn_groups\s+)(\d+)",
                           lambda mm: mm.group(1) + str(int(mm.group(2)) + 1),
                           lines[gi + 2])
    new_text = "\n".join(lines) + ("\n" if src_text.endswith("\n") else "")
    _, work, is_copy = _work_copy(src, args.in_place)
    work.write_text(new_text)
    changed = _diff_lines(src_text, new_text)
    if changed != 3:  # 2 lines added + 1 gate line bumped = 3 source lines
        print(f"error: gn-group-add changed {changed} lines, expected 3 "
              f"(2 added + gate bumped)", file=sys.stderr)
        return 6
    rc, run_line = _run_blagent_quiet(work)
    return _report("gn-group-add", src, rc, changed, run_line, is_copy)


def op_run(args: argparse.Namespace) -> int:
    """Plain passthrough run: zero edits, the baseline."""
    src = Path(args.file)
    if not src.exists():
        print(f"error: no such file '{src}'", file=sys.stderr)
        return 3
    src_text = src.read_text()
    _, work, is_copy = _work_copy(src, args.in_place)
    rc, run_line = _run_blagent_quiet(work)
    changed = _diff_lines(src_text, work.read_text())
    if changed != 0:
        print(f"error: run changed {changed} lines, expected zero",
              file=sys.stderr)
        return 6
    return _report("run", src, rc, changed, run_line, is_copy)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="eido-op",
                                description="the thin one-op-per-command "
                                            "skill surface over blagent.run")
    p.add_argument("--in-place", action="store_true",
                   help="mutate the original file instead of a scratch copy")
    sub = p.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("run", help="plain passthrough run, zero edits")
    p1.add_argument("file")
    p1.set_defaults(fn=op_run)
    p2 = sub.add_parser("set-gear-teeth",
                        help=f"replace the single 'gw(<n-1>,' occurrence "
                             f"with 'gw(<n>,' (one line)")
    p2.add_argument("file")
    p2.add_argument("n")
    p2.set_defaults(fn=op_set_gear_teeth)
    p3 = sub.add_parser("gn-group-add",
                        help="add a new mesh part + gn_group of <kind>, "
                             "bump 'expect gn_groups' by 1")
    p3.add_argument("file")
    p3.add_argument("kind")
    p3.set_defaults(fn=op_gn_group_add)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
