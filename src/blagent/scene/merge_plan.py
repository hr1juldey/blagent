"""Which placement actions one run takes. Nothing moves unless it is named; a hand edit in the file is sacred
(23 Dec: an automatic diff against a stale manifest re-seated 17 items the owner had not asked to move)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    kind: str  # import | move | remove | skip | missing
    item: str


def plan_actions(items, existing, remove=(), moved=(), reimport=(), missing=()):
    """items: iterable of (name, rel_path, loc, rz). existing: names present in the file as ITEM_<name>.
    remove, moved, reimport: names. missing: rel_paths absent on disk. Returns the ordered action list."""
    remove, moved, reimport, missing = set(remove), set(moved), set(reimport), set(missing)
    out = []
    for name, rel, _loc, _rz in items:
        if not rel or name in remove:
            out.append(Action("skip", name))
            continue
        if name in existing:
            out.append(Action("import" if name in reimport else "move" if name in moved else "skip", name))
            continue
        out.append(Action("missing" if rel in missing else "import", name))
    out += [Action("remove", n) for n in sorted(remove & existing)]
    return out
