"""THE AGENT LOOP (usage layer, never the kernel): a model + the instruction file + two tools + a stop.

    uv run blagent agent --task "a desk 1400 x 700 at 740, two pedestals, three drawers each" [--image ref.jpg]
                          [--model http://127.0.0.1:8188/v1] [--name bonsai2.5-27b] [--max-turns 12]
                          [--scripted turns.txt]      # harness test without a model

The model sees docs/AGENT_INSTRUCTION.md and the task. It writes a program; the harness runs
`blagent cycle` on it and returns the measured numbers; the model writes the program again or says
DONE. The model has NO tool that touches anything but its own pack file. The kernel freeze test runs
before and after. Everything lands in ~/.hermes/cache/scratch/make/agent_<stamp>/ (log.json, every
pack, every cycle output). This is what makes the layer an agent: instruction, tools, loop, stop.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # plugins -> blagent -> src -> repo root
INSTRUCTION = ROOT / "docs" / "AGENT_INSTRUCTION.md"
PACKS = ROOT / "src" / "blagent" / "isa" / "packs"
SCRATCH = Path.home() / ".hermes/cache/scratch/make"
ENV = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX")}
DONE = re.compile(r"^\s*DONE\b", re.M)
FENCE = re.compile(r"```(?:isa|ISA)?\s*\n(.*?)```", re.S)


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
    # the numbers a fix needs: WHICH seat reads WHAT, which parts float
    m = re.search(r"-> (isa_[A-Za-z0-9_]+)", out)
    if m:
        j = SCRATCH / (m.group(1) + "_cycle.json")
        if j.exists():
            d = json.loads(j.read_text())
            bad = ["SEAT FAIL %s: measured %s mm, declared %s mm" % (k, v["gap_mm"], v["seat_mm"])
                   for k, v in (d.get("seats") or {}).items() if not v.get("ok")]
            fl = ["FLOATING %s nearest %s gap %s mm" % (k, v.get("nearest"), v.get("gap_mm"))
                  for k, v in ((d.get("float_probe") or {}).get("floating") or {}).items()] if isinstance((d.get("float_probe") or {}).get("floating"), dict) else []
            text += "\n" + "\n".join(bad + fl)
    return ("round PASS" in out), text


def chat(model_url: str, name: str, messages: list, image: str | None, max_tokens: int = 12000) -> tuple[str, dict]:
    """The reply and its usage. The bonsai is a thinking model: it reasons first (reasoning_content,
    hidden from content) and then writes; a budget that fits only the program is cut inside it
    (21 Dec: 1,500 tokens = 3,200 characters of thinking and half a program). 12,000 holds both."""
    content = messages[-1]["content"]
    if image and messages[-1]["role"] == "user":
        b64 = Path(image).read_bytes()
        import base64
        mime = "image/jpeg" if image.lower().endswith((".jpg", ".jpeg")) else "image/png"
        content = [{"type": "text", "text": content},
                   {"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(b64).decode())}}]
    body = {"model": name, "messages": messages[:-1] + [{"role": "user", "content": content}],
            "temperature": 0.2, "max_tokens": max_tokens}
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
    return (msg.get("content") or ""), usage


def scripted_turns(path: str) -> list:
    txt = Path(path).read_text()
    return [t.strip() for t in re.split(r"^=== TURN\s*$", txt, flags=re.M) if t.strip()]


def run(task: str, image: str | None, model_url: str, name: str, max_turns: int, scripted: str | None, max_tokens: int = 12000) -> int:
    stamp = time.strftime("%H%M%S")
    out = SCRATCH / ("agent_" + stamp)
    out.mkdir(parents=True, exist_ok=True)
    log = {"task": task, "image": image, "model": (name if not scripted else "scripted"), "turns": []}
    freeze_before = kernel_freeze_ok()
    system = INSTRUCTION.read_text()
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "TASK: " + task}]
    turns = scripted_turns(scripted) if scripted else None
    verdict = "MAX TURNS"
    seen = set()
    for t in range(1, max_turns + 1):
        try:
            usage = {}
            if turns is not None:
                reply = turns[t - 1]
            else:
                reply, usage = chat(model_url, name, messages, image, max_tokens)
                if usage.get("reasoning"):
                    (out / ("turn_%02d_reasoning.md" % t)).write_text(usage.pop("reasoning"))
        except urllib.error.HTTPError as e:
            verdict = "MODEL HTTP %s: %s" % (e.code, e.read()[:300])
            break
        except Exception as e:  # the loop survives a bad reply; it is data
            reply = ""
            log["turns"].append({"turn": t, "model_error": repr(e)[:300]})
            if not turns:
                break
        (out / ("turn_%02d_reply.md" % t)).write_text(reply)
        if DONE.search(reply) and any(x.get("pass") for x in log["turns"]):
            verdict = "DONE"
            break
        pack_text = extract_pack(reply)
        entry = {"turn": t, "pack": None, "pass": False, "cycle": None, "usage": usage}
        if pack_text is None:
            entry["cycle"] = "NO PROGRAM IN REPLY (no ```isa block with .pack)"
            log["turns"].append(entry)
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "CYCLE RESULT: no program found. Output the whole program in one ```isa block."})
            continue
        key = hash(pack_text)
        pack = PACKS / ("agent_%s_t%02d_pack.isa" % (stamp, t))
        pack.write_text(pack_text)
        entry["pack"] = str(pack)
        ok, lines = cycle_lines(pack)
        entry["pass"], entry["cycle"] = ok, lines
        log["turns"].append(entry)
        (out / "log.json").write_text(json.dumps(log, indent=1))
        print("--- turn %d: %s | %s" % (t, "PASS" if ok else "FAIL", {k: usage.get(k) for k in ("completion_tokens", "reasoning_chars", "finish") if usage.get(k) is not None}))
        print(lines)
        if ok:
            verdict = "PASS"
            if turns is not None:
                break
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "CYCLE RESULT:\n" + lines + "\nThe program PASSES every gate. Reply DONE."})
            continue
        if key in seen:
            verdict = "NO PROGRESS (same program twice)"
            break
        seen.add(key)
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": "CYCLE RESULT:\n" + lines + "\nFix the PROGRAM (the frames and numbers), never the declared seats. Output the whole program again."})
    freeze_after = kernel_freeze_ok()
    log["verdict"] = verdict
    log["kernel_freeze"] = {"before": freeze_before, "after": freeze_after}
    (out / "log.json").write_text(json.dumps(log, indent=1))
    print("AGENT VERDICT: %s | turns %d | kernel frozen before %s after %s | log %s"
          % (verdict, len(log["turns"]), freeze_before, freeze_after, out))
    return 0 if verdict in ("DONE", "PASS") and freeze_after else 1


def add_parser(p):
    p.add_argument("--task", required=True, help="what to build, in words")
    p.add_argument("--image", help="reference image (jpg/png) shown to the model beside the task")
    p.add_argument("--model", default="http://127.0.0.1:8188/v1", help="OpenAI-compatible base URL")
    p.add_argument("--name", default="bonsai2.5-27b", help="model name the endpoint serves")
    p.add_argument("--max-turns", type=int, default=12)
    p.add_argument("--max-tokens", type=int, default=12000, help="reply budget: thinking + program (the bonsai thinks 2-3k tokens first)")
    p.add_argument("--scripted", help="harness test without a model: a file of replies separated by '=== TURN' lines")


def run_cli(a) -> int:
    return run(a.task, a.image, a.model, a.name, a.max_turns, a.scripted, a.max_tokens)


def register() -> None:
    from blagent import extensions
    extensions.register_command("agent", add_parser, run_cli,
                                help="the build agent: a model + the instruction file + the cycle, looped until PASS or the turn cap")
