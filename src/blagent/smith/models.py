"""Model backends. Any OpenAI-compatible server (llama.cpp, Ollama, LM Studio, vLLM).
Each call is stateless: one card in, one JSON object out."""
import base64, json, re, urllib.request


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
