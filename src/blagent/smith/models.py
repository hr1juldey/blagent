"""Model backends. Any OpenAI-compatible server (llama.cpp, Ollama, LM Studio, vLLM).
Each call is stateless: one card in, one JSON object out."""
import base64, json, re, shlex, subprocess, urllib.request


def parse(text):
    """first complete JSON object in a reply (small models add chatter and fences)"""
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.S)
    dec = json.JSONDecoder()
    for m in re.finditer(r'\{', text):
        try:
            return dec.raw_decode(text[m.start():])[0]
        except json.JSONDecodeError:
            pass
    raise ValueError('no JSON object found in the reply')


class OpenAI:
    def __init__(self, url, model, vision=True, key='none', timeout=600):
        self.url, self.model, self.vision, self.key, self.timeout = url.rstrip('/'), model, vision, key, timeout

    def __call__(self, card, error=None):
        text = card['text'] + (f'\nYour last reply was rejected: {error}' if error else '')
        content = [{'type': 'text', 'text': text}]
        if card['image'] and self.vision:
            b = base64.b64encode(open(card['image'], 'rb').read()).decode()
            content.append({'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}})
        body = dict(model=self.model, temperature=0.1 if not error else 0.5, max_tokens=1500,
                    messages=[{'role': 'user', 'content': content}],
                    response_format={'type': 'json_object'})
        req = urllib.request.Request(self.url + '/chat/completions', json.dumps(body).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        r = json.load(urllib.request.urlopen(req, timeout=self.timeout))
        return parse(r['choices'][0]['message']['content'])


class CLI:
    """A coding agent CLI as the decision module. The image is read by the agent's own file tool.
    The agent runs under ITS OWN login (nothing to store in the repo); the card goes in on stdin."""
    def __init__(s, cmd, timeout=600):
        s.cmd, s.timeout = cmd, timeout          # e.g. "claude -p --output-format json --max-turns 4"

    def __call__(s, card, error=None):
        text = (f'STEP {card["step"]}\n' if card.get('step') else '') + card['text'] \
            + (f'\nYour last reply was rejected: {error}' if error else '')      # the STEP line: as `next` shows it
        if card['image']:
            text += f'\nBefore answering, load the image file {card["image"]} with your file reading tool. Reply with ONE JSON object only.'
        try:
            r = subprocess.run(shlex.split(s.cmd), input=text, capture_output=True, text=True, timeout=s.timeout)
        except subprocess.TimeoutExpired as e:    # e.stderr is bytes (or None) even under text=True
            err = e.stderr if isinstance(e.stderr, str) else (e.stderr or b'').decode(errors='replace')
            raise RuntimeError(f'CLI {s.cmd} timed out after {s.timeout} s: {err[-300:]}') from e
        if r.returncode:
            raise RuntimeError(f'CLI {s.cmd} exited {r.returncode}: {r.stderr[-300:]}')
        try:
            out = json.loads(r.stdout)            # a CLI's JSON envelope (claude -p: {"result": "...", ...})
        except ValueError:
            out = None
        if isinstance(out, dict) and 'result' in out:
            return parse(out['result'])
        return parse(r.stdout)                    # a bare reply: think blocks and fences stripped


class Expert:
    """The no model exam (--backend blind, F3): every card is answered from the hand-read clicks in
    examples/reference_answers.py, the source the tests' expert spec is built from, so the validators, the critic,
    the build and the compare run with no model and no human. vision is False (it never opens a crop); blind tells
    run() that it answers image cards all the same. A rejected reply has no other form, so `error` is ignored."""
    vision = False
    blind = True

    def __call__(s, card, error=None):
        from blagent.smith.examples.reference_answers import card_answer   # lazy: that module imports steps (and the camera)
        return card_answer(card['step'], card['text'])
