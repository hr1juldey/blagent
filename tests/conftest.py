from __future__ import annotations

import hashlib
import copy

import pytest

from blagent.contract.gates import CORE_GEOMETRY_PACK, CONTACT_PACK
from blagent.engine.gates import GateEngine
from blagent.engine.dispatch import Dispatcher
from blagent.ops import build_p0_registry


class _Ref:
    def __init__(self, snapshot_id, state_hash, label):
        self.snapshot_id, self.state_hash, self.label = snapshot_id, state_hash, label


class FakeSceneStore:
    """In-memory SceneStore: same protocol the Blender bridge will
    implement. Mutations are dicts; state_hash covers everything.
    Supports object creation (mutate auto-creates unknown names), so
    Eido geometry ops can run against it headlessly."""

    def __init__(self, objects: dict | None = None, create_on_mutate: bool = True):
        self.objects = objects or {}
        self.saved = False
        self.save_path = ""
        self.snapshots: list[dict] = []
        self.last_journal: dict | None = None  # the executor attaches it
        self.create_on_mutate = create_on_mutate  # Eido ops need object creation

    def state_hash(self) -> str:
        return hashlib.md5(repr(sorted(self.objects.items())).encode()).hexdigest()[:12]

    def snapshot(self, label: str = "") -> _Ref:
        self.snapshots.append(copy.deepcopy(self.objects))
        from blagent.contract.journal import SnapshotRef
        return SnapshotRef(snapshot_id=f"snap{len(self.snapshots)}", state_hash=self.state_hash(),
                           label=label)

    def rollback(self, ref) -> None:
        # snap ids are 1-based positions into the snapshot stack
        idx = int(ref.snapshot_id[4:]) - 1
        self.objects = copy.deepcopy(self.snapshots[idx])

    def save(self, path: str) -> None:
        self.saved = True
        self.save_path = path

    def digest_summary(self) -> dict:
        return {"n_objects": len(self.objects)}

    def resolve(self, selector: dict) -> list[str]:
        kind = selector.get("kind", "named")
        value = selector.get("value")
        if kind == "named":
            return [n for n in self.objects if n == value]
        if kind == "kind":
            return [n for n, o in self.objects.items() if o.get("kind") == value]
        return []

    def mutate(self, object_name: str, change: dict) -> None:
        # creation protocol: an Eido geometry op may name a part that does
        # not exist yet; the store materializes it instead of refusing.
        # (create_on_mutate=False restores the original KeyError behavior)
        if object_name not in self.objects:
            if not self.create_on_mutate:
                raise KeyError(object_name)
            self.objects[object_name] = {}
        self.objects[object_name].update(change)
        # truthful fake: sinking below the floor = penetration in mm
        loc = self.objects[object_name].get("location")
        if loc is not None and loc[2] < 0 and object_name != "Floor":
            self.objects[object_name]["penetration"] = -loc[2] * 1000.0
        else:
            self.objects[object_name].pop("penetration", None)

    def read(self, object_name: str) -> dict:
        return dict(self.objects[object_name])

    def observe(self, scope: str):
        from blagent.contract.observation import Delta, Observation
        return Observation(state_hash=self.state_hash(), scope=scope or "scene",
                           summary=f"{len(self.objects)} objects",
                           deltas=[Delta(field=f"{scope}.state", change="probed")])

    # -- fake gate inputs --------------------------------------------------
    def penetration(self) -> float:
        """Worst penetration across objects (mm), caused by mutations."""
        return max((o.get("penetration", 0.0) for o in self.objects.values()), default=0.0)


def penetration_predicate(gate, store):
    val = store.penetration()
    return (val, None, "worst" if val > 0 else None)


@pytest.fixture
def store():
    return FakeSceneStore(objects={
        "Cube": {"kind": "mesh", "location": [0.0, 0.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
        "Floor": {"kind": "mesh", "location": [0.0, -1.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
    })


@pytest.fixture
def dispatcher(store):
    packs = [CORE_GEOMETRY_PACK, CONTACT_PACK]
    engine = GateEngine(packs, store)
    engine.register_predicate("mesh_penetration", penetration_predicate)
    return Dispatcher(store=store, registry=build_p0_registry(), gate_engine=engine, packs=packs)
