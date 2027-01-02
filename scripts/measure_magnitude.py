"""Measure a Magnitude model through its OpenAI-compatible endpoint: time to first token, decode tok/s, usage.
Usage: python measure_magnitude.py [--model ID] [--image path] [--prompt-file f] [--max-tokens N] [--repeat N]
Streams the completion and times the first token and the rest; prints one line per repeat and the medians.
"""
import argparse, json, time, urllib.request, base64, os, statistics, sys

ap = argparse.ArgumentParser()
ap.add_argument('--model', default='hf:magnitudedev/Qwen4-35B-A3B-Magnitude/EQ2/Qwen4-35B-A3B-EQ2-00001-of-00002.gguf')
ap.add_argument('--base', default='http://127.0.0.1:10100/inference/v1')
ap.add_argument('--image', default='')
ap.add_argument('--prompt', default='Write a Python function that fits a plane to 3D points with numpy and returns the normal and offset. Then explain it in three sentences.')
ap.add_argument('--prompt-file', default='')
ap.add_argument('--max-tokens', type=int, default=400)
ap.add_argument('--repeat', type=int, default=2)
ap.add_argument('--label', default='')
ap.add_argument('--save', default='')
ap.add_argument('--reasoning', default='', help='reasoning_effort for the request (low, medium, high, ...), or none')
ap.add_argument('--no-think', action='store_true', help='send chat_template_kwargs enable_thinking false')
ap.add_argument('--kind', default='', help='a step kind from hitch.smith.effort (extract, author, judge, plan...): sets thinking and effort from the table')
ap.add_argument('--failed-checks', type=int, default=0, help='how many of the step\'s own checks failed before this attempt (escalates one level each)')
a = ap.parse_args()
if a.prompt_file:
    a.prompt = open(a.prompt_file).read()
content = [{'type': 'text', 'text': a.prompt}]
if a.image:
    b = base64.b64encode(open(a.image, 'rb').read()).decode()
    content.append({'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + b}})
body = {'model': a.model, 'messages': [{'role': 'user', 'content': content if a.image else a.prompt}],
        'max_tokens': a.max_tokens, 'stream': True, 'stream_options': {'include_usage': True}}
if a.reasoning:
    body['reasoning_effort'] = a.reasoning
if a.kind:
    from hitch.smith import effort
    body.update(effort.request_extra(a.kind, a.failed_checks))
    print(f'effort table: kind {a.kind} -> {effort.effort_for(a.kind, a.failed_checks)[0]}, max_tokens {body["max_tokens"]}')
if a.no_think:
    body['chat_template_kwargs'] = {'enable_thinking': False}
rows = []
for r in range(a.repeat):
    t0 = time.perf_counter(); ttft = None; n = 0; usage = {}; text = []
    req = urllib.request.Request(a.base + '/chat/completions', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer x'})
    with urllib.request.urlopen(req, timeout=1800) as resp:
        for line in resp:
            line = line.decode().strip()
            if not line.startswith('data:'):
                continue
            d = line[5:].strip()
            if d == '[DONE]':
                break
            try:
                ev = json.loads(d)
            except json.JSONDecodeError:
                continue
            if ev.get('usage'):
                usage = ev['usage']
            ch = (ev.get('choices') or [{}])[0]
            delta = ch.get('delta') or {}
            piece = delta.get('content') or delta.get('reasoning_content')
            if piece:
                if ttft is None:
                    ttft = time.perf_counter() - t0
                n += 1; text.append(piece if delta.get('content') else '')
    t1 = time.perf_counter()
    dec = usage.get('completion_tokens', n); prompt_toks = usage.get('prompt_tokens', 0)
    rate = dec / (t1 - t0 - ttft) if (t1 - t0 - ttft) > 0 else 0
    rows.append((ttft, t1 - t0, dec, prompt_toks, rate))
    print(f'{a.label} run {r+1}: ttft {ttft:.2f}s  total {t1-t0:.1f}s  prompt {prompt_toks}  completion {dec}  '
          f'decode {rate:.1f} tok/s  reasoning_tokens {usage.get("completion_tokens_details", {}).get("reasoning_tokens", "-")}')
    print('   first 160 chars: ' + ''.join(text)[:160].replace('\n', ' '))
    if a.save:
        open(a.save, 'w').write(''.join(text))
if len(rows) > 1:
    print(f'{a.label} medians: ttft {statistics.median(x[0] for x in rows):.2f}s  decode {statistics.median(x[4] for x in rows):.1f} tok/s')
