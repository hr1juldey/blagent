"""THE BUILD AGENT (usage layer, never the kernel): a full agent in the Hermes shape, narrowed to one job.

    uv run blagent agent --task "a desk 1400 x 700 at 740, two pedestals, three drawers each" [--image ref.jpg]
                          [--model http://127.0.0.1:8188/v1] [--name bonsai2.5-27b] [--max-turns 40]
                          [--session DIR]      resume a session (its messages) and continue
                          [--scripted FILE]    harness test without a model (protocol mode)

What it is: a system prompt (docs/AGENT_INSTRUCTION.md, short), four tools, a session, a stop.
The ONE difference from the main harness: its readout is exposed and steerable.
  <session>/transcript.md   the readable readout: every turn's reasoning size, reply, tool calls, results
  <session>/messages.json   the exact context the model carries (resume reads it)
  <session>/inbox.md        INJECTION: write an instruction here at any time; at its next turn the agent
                            receives it as a user message (the main harness steers the sub-harness)
  <session>/status.json     verdict, turns, tool calls, cycles passed, kernel freeze before/after
Tools: write_pack, run_cycle, read_file (docs/, packs, tests/, cycle JSONs), finish. Nothing else.
The model has no tool that touches anything but its own pack files. The kernel freeze test runs before
and after.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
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

TOOLS = [
    {"type": "function", "function": {
        "name": "write_pack",
        "description": "Write ONE program file: src/blagent/isa/packs/<name>_pack.isa. The text is the whole file. Overwrites your own pack of that name.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "pack name, lowercase letters digits underscore, e.g. desk"},
            "text": {"type": "string", "description": "the whole .isa program"}},
            "required": ["name", "text"]}}},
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

You have four tools: write_pack, run_cycle, read_file, finish. Decide your own course: read the
examples if you need them, write a program, run it, read the numbers, rewrite, run again, finish.
Rules: never ask for another tool; never touch anything but your own pack; the kernel is frozen.
At most %d tool calls. Instructions may arrive mid-run as user messages; obey the latest.
"""


def _uv(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["uv", "run", *args], cwd=str(cwd), env=ENV, capture_output=True, text=True)


def kernel_freeze_ok() -> bool:
    r = _uv("pytest", "-q", "tests/test_kernel_freeze.py")
    return "passed" in r.stdout and "failed" not in r.stdout


def extract_pack(text: str) -> str | None:
    blocks = [b for b in FENCE.findall(text) if ".pack " in b]
    return blocks[-1].strip() + "\n" if blocks else None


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
            bad = ["SEAT FAIL %s: measured %s mm, declared %s mm" % (k, v["gap_mm"], v["seat_mm"])
                   for k, v in (d.get("seats") or {}).items() if not v.get("ok")]
            text += "\n" + "\n".join(bad)
            text += "\nfull report: make/%s_cycle.json" % m.group(1)
    return ("round PASS" in out), text


def chat(model_url: str, name: str, messages: list, image: str | None, max_tokens: int, tools=None) -> tuple[dict, dict]:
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
    req = urllib.request.Request(model_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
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
    with (out / "transcript.md").open("a") as f:
        f.write("\n## %s\n\n%s\n" % (heading, body))


def run(task: str, image: str | None, model_url: str, name: str, max_turns: int, scripted: str | None,
        max_tokens: int = 12000, session: str | None = None) -> int:
    out = Path(session).resolve() if session else SCRATCH / ("agent_" + time.strftime("%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    inbox = out / "inbox.md"
    if not inbox.exists():
        inbox.write_text("")
    log = {"task": task, "image": image, "model": (name if not scripted else "scripted"), "turns": [], "tools": []}
    if session and (out / "log.json").exists():
        old = json.loads((out / "log.json").read_text())
        log["tools"] = old.get("tools", [])
        log["resumed_from"] = old.get("verdict")
    freeze_before = kernel_freeze_ok()
    system = INSTRUCTION.read_text() + (TOOLS_TEXT % MAX_TOOL_CALLS if not scripted else "")
    if session and (out / "messages.json").exists():
        messages = json.loads((out / "messages.json").read_text())
        messages[0] = {"role": "system", "content": system}
        messages.append({"role": "user", "content": "SESSION RESUMED. Continue the task; the work so far is in the context above."})
    else:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": "TASK: " + task}]
    (out / "transcript.md").open("a").write("\n# build agent session %s\n\nTASK: %s\n" % (out.name, task))
    verdict = "MAX TURNS"
    turns = scripted_turns(scripted) if scripted else None
    seen = set()
    inbox_seen = inbox.stat().st_size
    t = 0
    while t < max_turns and len(log["tools"]) < MAX_TOOL_CALLS:
        # the injection channel: new text in inbox.md becomes the next user message
        if inbox.stat().st_size != inbox_seen:
            txt = inbox.read_text()[inbox_seen:] if inbox.stat().st_size > inbox_seen else inbox.read_text()
            inbox_seen = inbox.stat().st_size
            messages.append({"role": "user", "content": "INSTRUCTION (injected by the main harness):\n" + txt.strip()})
            _transcript(out, "injected instruction (turn %d)" % (t + 1), txt.strip())
        t += 1
        t0 = time.time()
        try:
            if turns is not None:
                msg = {"role": "assistant", "content": turns[t - 1]}
                usage = {}
            else:
                msg, usage = chat(model_url, name, messages, image, max_tokens, None if turns is not None else TOOLS)
                reasoning = usage.pop("reasoning", "")
                if reasoning:
                    (out / ("turn_%03d_reasoning.md" % t)).write_text(reasoning)
        except urllib.error.HTTPError as e:
            verdict = "MODEL HTTP %s: %s" % (e.code, e.read()[:300]); break
        except IndexError:
            verdict = "SCRIPTED TURNS EXHAUSTED"; break
        except Exception as e:
            log["turns"].append({"turn": t, "model_error": repr(e)[:300]}); verdict = "MODEL ERROR"; break
        reply = msg.get("content") or ""
        calls = msg.get("tool_calls") or []
        (out / "messages.json").write_text(json.dumps(messages, indent=0))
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
            (out / "messages.json").write_text(json.dumps(messages, indent=0))
            (out / "log.json").write_text(json.dumps(log, indent=1))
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
    (out / "log.json").write_text(json.dumps(log, indent=1))
    (out / "messages.json").write_text(json.dumps(messages, indent=0))
    summary = "AGENT VERDICT: %s | turns %d | tool calls %d | cycles PASS %d of %d | kernel frozen before %s after %s | session %s" % (
        verdict, len(log["turns"]), len(log["tools"]), sum(1 for x in cycles if x.get("pass")), len(cycles), freeze_before, freeze_after, out)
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
    p.add_argument("--session", help="a session directory to resume (reads messages.json; its inbox.md stays the injection channel)")
    p.add_argument("--scripted", help="harness test without a model: a file of replies separated by '=== TURN' lines")


def run_cli(a) -> int:
    return run(a.task, a.image, a.model, a.name, a.max_turns, a.scripted, a.max_tokens, a.session)


def register() -> None:
    from blagent import extensions
    extensions.register_command("agent", add_parser, run_cli,
                                help="the build agent: a model + the instruction file + tools (write_pack, run_cycle, read_file, finish); readout in <session>/transcript.md, steering via <session>/inbox.md")
