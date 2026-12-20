"""THE BUILD AGENT (usage layer, never the kernel): a full agent in the Hermes shape, narrowed to one job.

    uv run blagent agent --task "a desk 1400 x 700 at 740, two pedestals, three drawers each" [--image ref.jpg]
                          [--model http://127.0.0.1:8188/v1] [--name bonsai2.5-27b] [--max-turns 40]
                          [--session DIR]      resume a session (its messages) and continue
                          [--scripted FILE]    harness test without a model (protocol mode)

What it is: a system prompt (docs/AGENT_INSTRUCTION.md, short), four tools, a session, a stop.
The ONE difference from the main harness: its readout is exposed and steerable.
  uv run blagent agent --task "..." --serve [--port 9844]     the agent as a served process
  uv run blagent agent-ctl --read 0 | --inject "instruction" | --status | --stop | --save PATH

THE READOUT AND THE INBOX ARE IN MEMORY (owner, 21 Dec: "in a buffer, not on disk, and that buffer
will be directly controlled by you through Hermes in an agent to agent protocol"). The transcript
buffer holds every turn record (reply, tool calls, results); the inbox buffer holds instructions the
main harness injects; the loop drains the inbox before each model call. Nothing is written to disk
unless `save` asks for it. Agent-to-agent protocol: JSON lines over TCP on 127.0.0.1:9844 (the
project's bridge convention: 9841 live Blender, 9842 second window, 9843 worker, 9844 the agent).
  {"op":"status"}                      -> {running, turn, tool_calls, cycles_pass, cycles, verdict}
  {"op":"read","since":N}              -> {next, entries:[{i, kind, head, body}...]}   the readout
  {"op":"inject","text":"..."}         -> {queued}   delivered as the next user message
  {"op":"stop"}                        -> {stopping}  the loop ends after the current turn
  {"op":"save","path":"..."}           -> {saved, entries}   the only disk write
Tools: write_pack, patch_pack (one span, the fix tool), run_cycle, read_file (docs/, packs, tests/, cycle JSONs), finish.
The model has no tool that touches anything but its own pack files. The kernel freeze test runs before
and after.
"""
from __future__ import annotations

import collections
import json
import os
import re
import socketserver
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # plugins -> blagent -> src -> repo root
INSTRUCTION = ROOT / "docs" / "AGENT_INSTRUCTION.md"
PACKS = ROOT / "src" / "blagent" / "isa" / "packs"
SCRATCH = Path.home() / ".hermes/cache/scratch/make"
ENV = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX")}
FENCE = re.compile(r"```(?:isa|ISA)?\s*\n(.*?)```", re.S)
NAME_OK = re.compile(r"^[a-z0-9_]{1,40}$")
MAX_TOOL_CALLS = 60
AGENT_PORT = 9844


class Buffer:
    """The agent's readout and inbox, in memory. The transcript is a list of records; the inbox a queue."""
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = []
        self.inbox = collections.deque()
        self.state = {"running": False, "turn": 0, "tool_calls": 0, "cycles_pass": 0, "cycles": 0, "verdict": None}
        self.stop_requested = False

    def add(self, kind, head, body):
        with self.lock:
            self.entries.append({"i": len(self.entries), "kind": kind, "head": head, "body": body})

    def read(self, since):
        with self.lock:
            return self.entries[since:]

    def inject(self, text):
        with self.lock:
            self.inbox.append(text)

    def take_inbox(self):
        with self.lock:
            out = list(self.inbox)
            self.inbox.clear()
            return out

    def set(self, **kw):
        with self.lock:
            self.state.update(kw)


BUF = Buffer()


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            try:
                req = json.loads(line.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                self.wfile.write(b'{"error":"not json"}\n'); continue
            op = req.get("op")
            if op == "status":
                res = dict(BUF.state)
            elif op == "read":
                since = int(req.get("since", 0))
                es = BUF.read(since)
                res = {"next": since + len(es), "entries": es[-int(req.get("limit", 200)):]}
            elif op == "inject":
                BUF.inject(req.get("text", ""))
                res = {"queued": len(BUF.inbox)}
            elif op == "stop":
                BUF.stop_requested = True
                res = {"stopping": True}
            elif op == "save":
                path = Path(req["path"]).expanduser()
                path.write_text("\n".join("## %s\n\n%s\n" % (e["head"], e["body"]) for e in BUF.read(0)))
                res = {"saved": str(path), "entries": len(BUF.read(0))}
            else:
                res = {"error": "ops: status read inject stop save"}
            self.wfile.write((json.dumps(res) + "\n").encode())


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(port: int):
    srv = _Server(("127.0.0.1", port), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

TOOLS = [
    {"type": "function", "function": {
        "name": "write_pack",
        "description": "Write ONE program file: src/blagent/isa/packs/<name>_pack.isa. The text is the whole file. Overwrites your own pack of that name.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "pack name, lowercase letters digits underscore, e.g. desk"},
            "text": {"type": "string", "description": "the whole .isa program"}},
            "required": ["name", "text"]}}},
    {"type": "function", "function": {
        "name": "patch_pack",
        "description": "Change ONE span of a pack you wrote: old_text must occur exactly once in the file and is replaced by new_text. Use this for every fix; rewrite the whole file only for a new object. Returns a unified diff.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "the pack name"},
            "old_text": {"type": "string", "description": "the exact existing span (a line or a few lines)"},
            "new_text": {"type": "string", "description": "the replacement"}},
            "required": ["name", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "design",
        "description": "THE BUILD PROTOCOL (docs/BUILD_PROTOCOL.md): answer Q2 the part tree and Q3/Q4 every leaf's residence and size with a source; this tool checks the answers (refusing the leaf and the missing question) and writes the pack, then runs the cycle and returns its numbers. tree: lines 'name = child + child' (a group) or 'name = box' / 'name = revolve' (a leaf). residences: one line per leaf 'LEAF in PARENT at DX DY DZ size SX SY SZ KIND \"cite\"' (PARENT is a leaf or root; a box frame is its centre) or 'LEAF in PARENT at DX DY DZ size profile R Z R Z ... KIND \"cite\"' (a revolved profile; its frame is the base plane); add 'gap N' before KIND for a clearance. KIND: MEASURED | DERIVED | OWNER | STANDARD.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "the pack name (lowercase, digits, underscore)"},
            "tree": {"type": "string", "description": "Q2: the decomposition, one line per part"},
            "residences": {"type": "string", "description": "Q3+Q4: one line per leaf: parent, offset, size, source, citation"}},
            "required": ["name", "tree", "residences"]}}},
    {"type": "function", "function": {
        "name": "run_cycle",
        "description": "Build and measure a pack you wrote: runs `blagent cycle` (assemble, compile, make round with every gate). Returns the round verdict (PASS/FAIL), clashes, floating parts, every failing seat with its measured gap, the gates, and the path of the full JSON.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "the pack name you passed to write_pack"}},
            "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a text file: the instruction (docs/AGENT_INSTRUCTION.md), the worked examples (src/blagent/isa/packs/table_pack.isa, chair_pack.isa, flange_joint.isa), a test, or a cycle report JSON (make/<program>_cycle.json). Paths are relative to the repository or start with make/.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "e.g. src/blagent/isa/packs/table_pack.isa or make/isa_desk_cycle.json"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "finish",
        "description": "End the run. Call it when the program passes every gate (or when you decide it cannot) with a two-line summary of the object's numbers.",
        "parameters": {"type": "object", "properties": {
            "summary": {"type": "string", "description": "what was built and its measured numbers, or why it cannot be"}},
            "required": ["summary"]}}},
]

TOOLS_TEXT = """
## Your interface

You have five tools: write_pack, patch_pack, run_cycle, read_file, finish. Decide your own course: read the
examples if you need them, write a program, run it, read the numbers, rewrite, run again, finish.
Rules: never ask for another tool; never touch anything but your own pack; the kernel is frozen.
At most %d tool calls. Instructions may arrive mid-run as user messages; obey the latest.
Working style: think briefly; do not deliberate on dimensions, pick STANDARD values and cite them.
Write a complete first program early, run it, and refine from the measured numbers.
"""


def _uv(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["uv", "run", *args], cwd=str(cwd), env=ENV, capture_output=True, text=True)


def kernel_freeze_ok() -> bool:
    r = _uv("pytest", "-q", "tests/test_kernel_freeze.py")
    return "passed" in r.stdout and "failed" not in r.stdout


def extract_pack(text: str) -> str | None:
    blocks = [b for b in FENCE.findall(text) if ".pack " in b]
    return blocks[-1].strip() + "\n" if blocks else None


def _fix_hint(a: str, ba: list, b: str, bb: list) -> str:
    """The fix stated by the numbers: per axis, how far the boxes are apart and which way A must move
    to meet B (a face seat: two axes overlap, the third closes). Harness text, never a kernel edit."""
    parts, move = [], []
    for ax, i in zip("xyz", (0, 2, 4)):
        alo, ahi, blo, bhi = ba[i], ba[i + 1], bb[i], bb[i + 1]
        gap = max(blo - ahi, alo - bhi, 0.0)
        if gap > 0:
            sign = -1 if alo >= bhi else 1
            move.append("%s %+.1f" % (ax, sign * gap))
        parts.append("%s A %g..%g B %g..%g%s" % (ax, alo, ahi, blo, bhi, ("" if gap == 0 else " apart %.1f" % gap)))
    return "  fix: %s %s [mm] | %s %s [mm] | %s | move %s by (%s) to meet %s, keep the other axes overlapping" % (
        a, " ".join("%s %g..%g" % (ax, ba[i], ba[i + 1]) for ax, i in zip("xyz", (0, 2, 4))),
        b, " ".join("%s %g..%g" % (ax, bb[i], bb[i + 1]) for ax, i in zip("xyz", (0, 2, 4))),
        "; ".join(parts), a, ", ".join(move) if move else "0, 0, 0 (they overlap in every axis: the gap is not a box gap)", b)


def cycle_lines(pack: Path) -> tuple[bool, str]:
    rel = str(pack.relative_to(ROOT))
    r = _uv("blagent", "cycle", rel)
    out = (r.stdout or "") + (r.stderr or "")
    keep = [ln for ln in out.splitlines()
            if ln.startswith(("cycle ", "round ", "exact ", "declared ", "gates ", "delta ", "MISPLACED", "  "))
            or "refused" in ln or "Error" in ln or "error" in ln]
    text = "\n".join(keep[:40]) if keep else out[-1500:]
    m = re.search(r"-> (isa_[A-Za-z0-9_]+)", out)
    if m:
        j = SCRATCH / (m.group(1) + "_cycle.json")
        if j.exists():
            d = json.loads(j.read_text())
            census = {}
            for ck, cb in (d.get("census") or {}).items():
                if isinstance(cb, (list, tuple)) and len(cb) >= 7:
                    census[ck.split(": ", 1)[-1]] = [round(float(x) * 1000, 1) for x in cb[1:7]]   # mm: xmin xmax ymin ymax zmin zmax
            bad = []
            for k, v in (d.get("seats") or {}).items():
                if v.get("ok"):
                    continue
                bad.append("SEAT FAIL %s: measured %s mm, declared %s mm" % (k, v["gap_mm"], v["seat_mm"]))
                a, b = k.split("|", 1)
                if a in census and b in census:
                    bad.append(_fix_hint(a, census[a], b, census[b]))
            text += "\n" + "\n".join(bad)
            text += "\nfull report: make/%s_cycle.json" % m.group(1)
    return ("round PASS" in out), text


THINKING_BUDGET = 4096   # owner's number (21 Dec); the bonsai deliberated 11,463 tokens on one turn and never wrote; the server closes the thinking at the cap and makes it answer


def chat(model_url: str, name: str, messages: list, image: str | None, max_tokens: int, tools=None,
         thinking_budget: int = THINKING_BUDGET, api_key_env: str | None = None, thinking: str = "budget") -> tuple[dict, dict]:
    """The message and its usage. The bonsai is a thinking model: it reasons first (reasoning_content,
    hidden from content) and then writes; a budget that fits only the program is cut inside it
    (21 Dec: 1,500 tokens = 3,200 characters of thinking and half a program). 12,000 holds both."""
    msgs = list(messages)
    if image and msgs[-1]["role"] == "user" and isinstance(msgs[-1].get("content"), str):
        import base64
        b64 = Path(image).read_bytes()
        mime = "image/jpeg" if image.lower().endswith((".jpg", ".jpeg")) else "image/png"
        msgs[-1] = {"role": "user", "content": [
            {"type": "text", "text": msgs[-1]["content"]},
            {"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(b64).decode())}}]}
    body = {"model": name, "messages": msgs, "temperature": 0.2, "max_tokens": max_tokens}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
        if thinking == "budget" and thinking_budget > 0:
            body["thinking_budget"] = thinking_budget   # NInfer extension: a positive per-request cap on the thinking block
        elif thinking != "budget":
            body["thinking"] = {"type": thinking}       # z.ai: off | low | high | max (glm-5.4 always thinks; 'off' is accepted)
    headers = {"Content-Type": "application/json"}
    if api_key_env and os.environ.get(api_key_env):
        headers["Authorization"] = "Bearer " + os.environ[api_key_env]
    req = urllib.request.Request(model_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=1800) as resp:
        data = json.loads(resp.read())
    msg = data["choices"][0]["message"]
    usage = dict(data.get("usage") or {})
    usage["finish"] = data["choices"][0].get("finish_reason")
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    usage["reasoning_chars"] = len(reasoning)
    usage["reasoning"] = reasoning
    return msg, usage


def scripted_turns(path: str) -> list:
    return [t.strip() for t in re.split(r"^=== TURN\s*$", Path(path).read_text(), flags=re.M) if t.strip()]


def _pack_path(name: str) -> Path | None:
    return PACKS / (name + "_pack.isa") if NAME_OK.match(name or "") else None


def _read_allowed(path: str) -> Path | None:
    p = path.strip().lstrip("./")
    if p.startswith("make/"):
        q = (SCRATCH / p[5:]).resolve()
        return q if str(q).startswith(str(SCRATCH.resolve())) and q.is_file() else None
    q = (ROOT / p).resolve()
    allowed = [ROOT / "docs", PACKS, ROOT / "tests", ROOT / "README.md"]
    if any(str(q).startswith(str(a)) for a in allowed) and q.is_file():
        return q
    return None


def tool_exec(call: dict, log: dict, out: Path) -> str:
    fn = call["function"]["name"]
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
    except json.JSONDecodeError:
        return "ERROR: arguments are not JSON"
    if fn == "write_pack":
        p = _pack_path(args.get("name", ""))
        if p is None:
            return "ERROR: name must be lowercase letters, digits, underscore (1-40)"
        text = args.get("text", "")
        if ".pack " not in text:
            return "ERROR: the text has no .pack header line; write the whole program"
        p.write_text(text)
        (out / ("pack_%s_%03d.isa" % (args["name"], len(log["tools"]) + 1))).write_text(text)
        log["tools"].append({"tool": "write_pack", "name": args["name"], "bytes": len(text)})
        return "wrote %s (%d bytes, %d lines)" % (p.relative_to(ROOT), len(text), text.count("\n"))
    if fn == "design":
        from blagent.plugins.design import design, Refused
        try:
            d = design(args.get("name", ""), args.get("tree", ""), args.get("residences", ""))
        except Refused as e:
            log["tools"].append({"tool": "design", "name": args.get("name"), "refused": str(e)})
            return "DESIGN REFUSED (answer the question, call design again): %s" % e
        p = _pack_path(args.get("name", ""))
        (out / ("pack_%s_%03d.isa" % (args["name"], len(log["tools"]) + 1))).write_text(d["text"])
        ok, lines = cycle_lines(p)
        log["tools"].append({"tool": "design", "name": args["name"], "leaves": d["leaves"], "seats": d["seats"], "pass": ok, "cycle": lines})
        return "design ok: %d leaves, %d seats -> %s\n%s" % (d["leaves"], d["seats"], d["pack"], lines)
    if fn == "patch_pack":
        p = _pack_path(args.get("name", ""))
        if p is None or not p.exists():
            return "ERROR: no pack of that name; write_pack it first"
        old, new = args.get("old_text", ""), args.get("new_text", "")
        text = p.read_text()
        n = text.count(old)
        if n != 1:
            return "ERROR: old_text occurs %d times in the pack (must be exactly once); include more context" % n
        import difflib
        p.write_text(text.replace(old, new))
        diff = "".join(difflib.unified_diff(text.splitlines(True), p.read_text().splitlines(True), "before", "after", n=1))
        log["tools"].append({"tool": "patch_pack", "name": args["name"], "diff": diff})
        return "patched %s\n%s" % (p.relative_to(ROOT), diff[:3000])
    if fn == "run_cycle":
        p = _pack_path(args.get("name", ""))
        if p is None or not p.exists():
            return "ERROR: no pack of that name; write_pack it first"
        t0 = time.time()
        ok, lines = cycle_lines(p)
        log["tools"].append({"tool": "run_cycle", "name": args["name"], "pass": ok, "seconds": round(time.time() - t0, 1), "cycle": lines})
        return lines
    if fn == "read_file":
        q = _read_allowed(args.get("path", ""))
        if q is None:
            return "ERROR: path not readable here; allowed: docs/, src/blagent/isa/packs/, tests/, make/<report>_cycle.json"
        text = q.read_text(errors="replace")
        log["tools"].append({"tool": "read_file", "path": args["path"], "bytes": len(text)})
        limit = 24000
        return text[:limit] + ("\n... [truncated, %d chars total]" % len(text) if len(text) > limit else "")
    if fn == "finish":
        log["tools"].append({"tool": "finish", "summary": args.get("summary", "")})
        return "FINISHED"
    return "ERROR: unknown tool %s" % fn


def _transcript(out: Path, heading: str, body: str) -> None:
    BUF.add("record", heading, body)


def run(task: str, image: str | None, model_url: str, name: str, max_turns: int, scripted: str | None,
        max_tokens: int = 12000, session: str | None = None, thinking_budget: int = THINKING_BUDGET, api_key_env: str | None = None,
        thinking: str = "budget") -> int:
    out = SCRATCH / ("agent_" + time.strftime("%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    log = {"task": task, "image": image, "model": (name if not scripted else "scripted"), "turns": [], "tools": []}
    freeze_before = kernel_freeze_ok()
    system = INSTRUCTION.read_text() + (TOOLS_TEXT % MAX_TOOL_CALLS if not scripted else "")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "TASK: " + task}]
    BUF.add("task", "task", task)
    BUF.set(running=True, turn=0, tool_calls=0, cycles_pass=0, cycles=0, verdict=None, task=task)
    verdict = "MAX TURNS"
    turns = scripted_turns(scripted) if scripted else None
    seen = set()
    t = 0
    while t < max_turns and len(log["tools"]) < MAX_TOOL_CALLS:
        if BUF.stop_requested:
            verdict = "STOPPED BY THE MAIN HARNESS"; break
        # the injection channel: instructions in the inbox buffer become the next user messages
        for txt in BUF.take_inbox():
            messages.append({"role": "user", "content": "INSTRUCTION (injected by the main harness):\n" + txt.strip()})
            _transcript(out, "injected instruction (turn %d)" % (t + 1), txt.strip())
        t += 1
        BUF.set(turn=t)
        t0 = time.time()
        try:
            if turns is not None:
                msg = {"role": "assistant", "content": turns[t - 1]}
                usage = {}
            else:
                msg, usage = chat(model_url, name, messages, image, max_tokens, None if turns is not None else TOOLS, thinking_budget, api_key_env, thinking)
                reasoning = usage.pop("reasoning", "")
                if reasoning:
                    (out / ("turn_%03d_reasoning.md" % t)).write_text(reasoning)
        except urllib.error.HTTPError as e:
            verdict = "MODEL HTTP %s: %s" % (e.code, e.read()[:300]); break
        except IndexError:
            verdict = "SCRIPTED TURNS EXHAUSTED"; break
        except Exception as e:
            log["turns"].append({"turn": t, "model_error": repr(e)[:300]})
            BUF.add("error", "model error (turn %d)" % t, repr(e)[:600])
            print("MODEL ERROR (turn %d): %s" % (t, repr(e)[:600]))
            verdict = "MODEL ERROR"; break
        reply = msg.get("content") or ""
        calls = msg.get("tool_calls") or []
        dt = time.time() - t0
        head = "turn %d | %.0f s | %s" % (t, dt, {k: usage.get(k) for k in ("completion_tokens", "reasoning_chars", "finish") if usage.get(k) is not None})
        _transcript(out, head, (reply or "(no text)") + ("\n\nTOOL CALLS: " + ", ".join(c["function"]["name"] for c in calls) if calls else ""))
        print("--- " + head)
        if reply:
            print(reply[:600])
        log["turns"].append({"turn": t, "usage": usage, "tool_calls": [c["function"]["name"] for c in calls], "seconds": round(dt, 1)})
        if calls:
            messages.append({"role": "assistant", "content": reply or None, "tool_calls": calls})
            finished = False
            for c in calls:
                result = tool_exec(c, log, out)
                if result == "FINISHED":
                    finished, verdict, result = True, "FINISHED", "run finished"
                messages.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": result})
                _transcript(out, "tool %s -> %s" % (c["function"]["name"], c["function"]["arguments"][:120].replace("\n", " ")), result[:3000])
                print("    %s -> %s" % (c["function"]["name"], result[:300].replace("\n", " | ")))
            BUF.set(tool_calls=len(log["tools"]), cycles=sum(1 for x in log["tools"] if x.get("tool") == "run_cycle"),
                    cycles_pass=sum(1 for x in log["tools"] if x.get("tool") == "run_cycle" and x.get("pass")))
            if finished:
                break
            continue
        # protocol mode (scripted harness test): one ```isa block a turn
        pack_text = extract_pack(reply)
        if pack_text is None:
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "CYCLE RESULT: no program found. Output the whole program in one ```isa block."})
            continue
        key = hash(pack_text)
        pack = PACKS / ("agent_%s_t%03d_pack.isa" % (out.name.replace("agent_", ""), t))
        pack.write_text(pack_text)
        ok, lines = cycle_lines(pack)
        log["tools"].append({"tool": "run_cycle", "name": pack.stem, "pass": ok, "cycle": lines})
        print(lines)
        _transcript(out, "cycle (protocol)", lines)
        if ok:
            verdict = "PASS"; break
        if key in seen:
            verdict = "NO PROGRESS (same program twice)"; break
        seen.add(key)
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": "CYCLE RESULT:\n" + lines + "\nFix the PROGRAM (the frames and numbers), never the declared seats. Output the whole program again."})
    freeze_after = kernel_freeze_ok()
    cycles = [x for x in log["tools"] if x.get("tool") == "run_cycle"]
    log["verdict"] = verdict
    log["kernel_freeze"] = {"before": freeze_before, "after": freeze_after}
    BUF.set(running=False, verdict=verdict, tool_calls=len(log["tools"]), cycles=len(cycles), cycles_pass=sum(1 for x in cycles if x.get("pass")))
    summary = "AGENT VERDICT: %s | turns %d | tool calls %d | cycles PASS %d of %d | kernel frozen before %s after %s | buffer entries %d" % (
        verdict, len(log["turns"]), len(log["tools"]), sum(1 for x in cycles if x.get("pass")), len(cycles), freeze_before, freeze_after, len(BUF.read(0)))
    print(summary)
    _transcript(out, "verdict", summary)
    return 0 if verdict in ("PASS", "FINISHED") and freeze_after else 1


def add_parser(p):
    p.add_argument("--task", required=True, help="what to build, in words")
    p.add_argument("--image", help="reference image (jpg/png) shown to the model beside the task")
    p.add_argument("--model", default="http://127.0.0.1:8188/v1", help="OpenAI-compatible base URL")
    p.add_argument("--name", default="bonsai2.5-27b", help="model name the endpoint serves")
    p.add_argument("--max-turns", type=int, default=40)
    p.add_argument("--max-tokens", type=int, default=12000, help="reply budget: thinking + program (the bonsai thinks 2-3k tokens first)")
    p.add_argument("--serve", action="store_true", help="hold the readout and inbox in memory and answer the agent-to-agent protocol on --port")
    p.add_argument("--port", type=int, default=AGENT_PORT)
    p.add_argument("--thinking-budget", type=int, default=THINKING_BUDGET, help="per-request cap on the thinking block (0 = off; the local NInfer server only)")
    p.add_argument("--api-key-env", help="environment variable holding a bearer token for --model (never printed)")
    p.add_argument("--thinking", choices=["budget", "off", "low", "high", "max"], default="budget",
                   help="budget: the NInfer thinking cap (--thinking-budget); off/low/high/max: the z.ai thinking level")
    p.add_argument("--scripted", help="harness test without a model: a file of replies separated by '=== TURN' lines")


def run_cli(a) -> int:
    if a.serve:
        serve(a.port)
    rc = run(a.task, a.image, a.model, a.name, a.max_turns, a.scripted, a.max_tokens,
             thinking_budget=a.thinking_budget, api_key_env=a.api_key_env, thinking=a.thinking)
    if a.serve:
        print("agent done; buffer held on port %d until Ctrl+C" % a.port)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
    return rc


def ctl_parser(p):
    p.add_argument("--port", type=int, default=AGENT_PORT)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--status", action="store_true")
    g.add_argument("--read", type=int, metavar="SINCE", help="transcript entries since index SINCE")
    g.add_argument("--inject", metavar="TEXT", help="put an instruction into the agent's inbox buffer")
    g.add_argument("--stop", action="store_true")
    g.add_argument("--save", metavar="PATH", help="write the transcript to a file (the only disk write)")


def run_ctl(a) -> int:
    import socket
    op = ("status" if a.status else "read" if a.read is not None else "inject" if a.inject is not None
          else "stop" if a.stop else "save")
    req = {"op": op}
    if op == "read": req["since"] = a.read
    if op == "inject": req["text"] = a.inject
    if op == "save": req["path"] = a.save
    with socket.create_connection(("127.0.0.1", a.port), timeout=10) as s:
        s.sendall((json.dumps(req) + "\n").encode())
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(1 << 20)
            if not chunk:
                break
            data += chunk
    res = json.loads(data.decode() or "{}")
    if op == "read":
        for e in res.get("entries", []):
            print("[%d] %s\n%s\n" % (e["i"], e["head"], e["body"][:4000]))
        print("next: %s" % res.get("next"))
    else:
        print(json.dumps(res)[:2000])
    return 0


def register() -> None:
    from blagent import extensions
    extensions.register_command("agent", add_parser, run_cli,
                                help="the build agent: a model + the instruction file + tools (write_pack, run_cycle, read_file, finish); readout and inbox in memory over the agent-to-agent socket with --serve")
    extensions.register_command("agent-ctl", ctl_parser, run_ctl,
                                help="drive a served build agent: --status, --read SINCE, --inject TEXT, --stop, --save PATH")
