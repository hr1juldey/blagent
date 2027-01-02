"""The program agent: a model writes and runs a measurement program through a shell, turn by turn.

Protocol, as code-vision-bench's simple agent (github.com/hokindeng/code-vision-bench, Apache-2.0): each reply is
ONE shell command, or `LOOK <path>` to see a picture, or `DONE`. The model sees up to four previews first; its
program reads every frame. No learned models, no network, no package installs: the rule of code-vision-model.com.

The client is any callable chat(messages, **kw) -> (text, usage). MagnitudeClient below speaks to Magnitude's
OpenAI-compatible endpoint with images as data URLs and the effort table's default for the kind 'program'.
"""
import base64
import json
import mimetypes
import time
import urllib.request
from pathlib import Path

RULE = """You write programs for one video and one task. Each turn reply with exactly ONE thing:
- one shell command on one line (it runs where the footage is; its output comes back to you), or
- LOOK <path> to see a picture (the initial previews or your own), or
- DONE when the artifact is written and checked.
Rules: Python, NumPy, SciPy, Pillow and OpenCV are available; classical algorithms only; no learned vision
models, no network, no package installs, no prose-only answers. A program is a task-specific measurement made of
classical operations with the scene's values written into it. First write a complete valid candidate, then improve
it. Keep commands short; read compact previews, not large grids."""

ARTIFACTS = {'trajectory': ('trajectory.npy', 'one number or xyz per frame: the camera path, in pixels or metres, '
                            'relative to the first frame'),
             'depth': ('depth.npy', 'one value per frame (mean depth) or one array per frame, metric'),
             'masks': ('masks.npz', 'boolean arrays named by instance and frame: masks[instance][frame]')}


def instruction(kind: str, frames: int, size, footage: str, artifact: str, extra: str = '') -> str:
    name, what = ARTIFACTS[kind]
    return (f"Task: recover the {kind} of this footage.\nFootage: {frames} frames of {size[0]}x{size[1]} pixels in "
            f"{footage} (png, sorted by name); the previews in {footage}/../ are only a few evenly spaced frames.\n"
            f"Deliverable: write {artifact} ({what}). Then check it loads and has the right length, and reply DONE.\n"
            f"Use only classical operations: pyramidal Lucas-Kanade or phase correlation for motion, splines for "
            f"smoothing, dynamic programming for boundaries; write the scene's values you measure into the program.\n"
            f"To see a picture reply LOOK <path>; when the artifact is written and checked reply DONE.\n"
            f"Your check when no reference exists: warp frame t+1 by your predicted step (both signs) and compare the mean "
            f"absolute gray difference with the unwarped one on a central crop; the share of that change your path "
            f"explains is your score. Report it in your last command's output before DONE.\n{extra}").strip()


class Shell:
    """Runs a command where the footage is; reads a file's bytes (pictures for LOOK)."""
    def __init__(self, cwd, log=None):
        import subprocess
        self.cwd, self.log = str(cwd), log
        self._sp = subprocess

    def run(self, cmd, cwd=None, timeout=600):
        t0 = time.time()
        p = self._sp.run(cmd, shell=True, cwd=cwd or self.cwd, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout + ('\n' + p.stderr if p.stderr else ''))[-6000:]
        if self.log:
            with open(self.log, 'a') as f:
                f.write(json.dumps({'cmd': cmd, 'exit': p.returncode, 'seconds': round(time.time() - t0, 2)}) + '\n')
        return p.returncode, f"[exit {p.returncode}, {time.time() - t0:.1f}s]\n{out}"

    def read(self, path):
        p = Path(path)
        return p.read_bytes() if p.is_file() else None


def parse_tool_call(reply: str):
    """Qwen's native tool-call syntax written as text: <tool_call><function=NAME><parameter=VALUE>...
    The model emits it although no tool was declared (seen 2 Jan 2027 on Room.mp4: 37 identical LOOK calls).
    Returns (name, value) or None."""
    import re
    m = re.search(r'<function=([\w.-]+)\s*>', reply)
    if not m or '<tool_call>' not in reply:
        return None
    name = m.group(1)
    p = re.search(r'<parameter=(.*?)</parameter>', reply, re.S)
    if not p:
        return name, ''
    body = p.group(1).strip()
    head, _, rest = body.partition('>')
    return name, (rest.strip() if rest.strip() else head.strip())      # NAME>value, or the value alone


def loop(chat, model: str, text, shell, max_turns: int = 40, system: str = RULE, messages=None, **kw) -> dict:
    messages = messages if messages is not None else [{'role': 'system', 'content': system}, {'role': 'user', 'content': text}]
    turns, done, usage = 0, False, {}
    seen, repeats = None, 0
    for _ in range(max_turns):
        reply, u = chat(messages, model=model, **kw)
        turns += 1
        for k, v in (u or {}).items():
            if isinstance(v, (int, float)):
                usage[k] = usage.get(k, 0) + v
        reply = (reply or '').strip()
        repeats = repeats + 1 if reply == seen else 0
        seen = reply
        if repeats == 2:                                      # the same reply three times: a nudge, once
            messages += [{'role': 'assistant', 'content': reply},
                         {'role': 'user', 'content': 'That is not one of the three forms. Reply with exactly one '
                                                    'shell command on one line (no tool_call tags), or LOOK <path>, or DONE.'}]
            continue
        if repeats >= 5:
            break
        call = parse_tool_call(reply)
        if call:
            name, value = call
            if 'look' in name.lower() or value.lower().endswith(('.png', '.jpg', '.jpeg')):
                reply = 'LOOK ' + value
            else:
                reply = value
        if reply == 'DONE':
            done = True
            break
        if reply.startswith('LOOK '):
            path = reply[5:].strip()
            data = shell.read(path)
            if data is None:
                answer = f"This picture cannot be read: {path}"
            else:
                kind = mimetypes.guess_type(path)[0] or 'image/png'
                answer = [{'type': 'image_url', 'image_url': {'url': f"data:{kind};base64,{base64.b64encode(data).decode()}"}}]
        else:
            answer = shell.run(reply)
            if isinstance(answer, tuple):                 # (exit code, text) from a shell
                answer = answer[1]
        messages += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': answer}]
    return {'turns': turns, 'done': done, 'messages': messages, 'stopped_by': 'repeats' if repeats >= 5 else None, **usage}


class MagnitudeClient:
    """The local model through Magnitude's OpenAI-compatible endpoint (urllib only)."""
    def __init__(self, base='http://127.0.0.1:10100/inference/v1', timeout=1800):
        self.base, self.timeout = base.rstrip('/'), timeout

    def chat(self, messages, model: str, effort: str = 'low', max_tokens: int = 4096, temperature: float = 0.2):
        body = {'model': model, 'messages': messages, 'max_tokens': max_tokens, 'temperature': temperature,
                'reasoning_effort': effort}
        req = urllib.request.Request(self.base + '/chat/completions', json.dumps(body).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Bearer local'})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.load(r)
        msg = d['choices'][0]['message']
        return msg.get('content') or '', d.get('usage', {})


if __name__ == '__main__':
    import argparse
    import numpy as np
    from hitch.smith import programs
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kind', choices=sorted(ARTIFACTS))
    ap.add_argument('--footage', type=Path, required=True, help='the folder of png frames')
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--model', default='hf:magnitudedev/Qwen4-35B-A3B-Magnitude/EQ2/Qwen4-35B-A3B-EQ2-00001-of-00002.gguf')
    ap.add_argument('--max-turns', type=int, default=40)
    ap.add_argument('--truth', type=Path)
    ap.add_argument('--resume', type=Path, help='a transcript.json of an earlier run: continue its conversation')
    ap.add_argument('--effort', default='medium', help='reasoning effort for the program kind (effort table: author level)')
    a = ap.parse_args()
    frames = sorted(a.footage.glob('*.png'))
    a.footage, a.work = a.footage.resolve(), a.work.resolve()        # the shell's cwd is the work dir: absolute paths only
    import cv2
    h, w = cv2.imread(str(frames[0])).shape[:2]
    a.work.mkdir(parents=True, exist_ok=True)
    (a.work / 'previews').mkdir(exist_ok=True)
    previews = []
    for i in np.linspace(0, len(frames) - 1, 4).astype(int):          # small previews: four full frames cost 115K tokens
        im = cv2.imread(str(frames[i]))
        h, w = im.shape[:2]
        small = cv2.resize(im, (int(w * 512 / h), 512), interpolation=cv2.INTER_AREA)
        p = a.work / 'previews' / frames[i].name
        cv2.imwrite(str(p), small)
        previews.append(p)
    text = instruction(a.kind, len(frames), (w, h), a.footage, a.work / programs.ARTIFACTS[a.kind],
                       extra='Previews: ' + ', '.join(str(p) for p in previews))
    client, t0 = MagnitudeClient(), time.time()
    shell = Shell(a.work, a.work / 'commands.jsonl')
    if a.resume:
        old = json.loads(a.resume.read_text())
        r = loop(client.chat, a.model, None, shell, a.max_turns, messages=old['messages'], effort=a.effort)
        r['resumed_from'] = str(a.resume)
        r['turns_before'] = old.get('turns', 0)
    else:
        r = loop(client.chat, a.model, text, shell, a.max_turns, effort=a.effort)
    r['seconds'] = round(time.time() - t0, 1)
    (a.work / 'transcript.json').write_text(json.dumps(r, indent=1))
    print(json.dumps({k: v for k, v in r.items() if k != 'messages'}, indent=1))
