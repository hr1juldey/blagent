"""Job queue. prepare() is sliced and must not touch the live scene; apply() is one slice."""
import time
from collections import deque

class Executor:
    def __init__(self, locked, selected, rev, push_undo, budget=0.05, clock=time.perf_counter):
        self.locked, self.selected, self.rev, self.push_undo = locked, selected, rev, push_undo
        self.budget, self.clock, self.q, self.log = budget, clock, deque(), []

    def submit(self, job_id, prepare, apply, targets=(), expect=None, permit=()):
        """expect: {target: rev} read when the intent was made."""
        self.q.append(dict(id=job_id, gen=prepare(), apply=apply, targets=set(targets),
                           expect=dict(expect or {}), permit=set(permit), ready=False))

    def cancel(self, job_id=None):
        for j in [j for j in self.q if job_id in (None, j["id"])]:
            j["gen"].close()
            self.q.remove(j)
            self.log.append((j["id"], "cancelled"))

    def tick(self):
        """Call from bpy.app.timers. Returns seconds until next call."""
        if not self.q:
            return 0.05
        j, start = self.q[0], self.clock()
        try:
            while not j["ready"] and self.clock() - start < self.budget:
                try:
                    next(j["gen"])
                except StopIteration:
                    j["ready"] = True
                    return 0.01
            if not j["ready"] or self.locked():
                return 0.01 if not j["ready"] else 0.05
            if (self.selected() & j["targets"]) - j["permit"]:
                return 0.05
            if any(self.rev(n) != r for n, r in j["expect"].items()):
                self._done("stale")
                return 0.01
            j["apply"]()
            self.push_undo(f"agent:{j['id']}")
            self._done("applied")
        except Exception as e:
            self._done(f"error: {e!r}")
        return 0.01

    def _done(self, status):
        self.log.append((self.q.popleft()["id"], status))
