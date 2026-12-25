"""B3: the OpenAI-compatible backend against a fake server (stdlib http.server on a thread)."""
import json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from blagent.smith import models

REPLY = {"choices": [{"message": {"content": "<think>x</think>{\"a\": 1}"}}]}


def test_fake_openai_server_round_trip():
    assert models.parse('<think>x</think>```json\n{"a":1}\n```') == {"a": 1}
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen['path'] = self.path
            seen['auth'] = self.headers.get('Authorization')
            seen['body'] = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            out = json.dumps(REPLY).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):  # keep pytest output quiet
            pass

    srv = HTTPServer(('127.0.0.1', 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        url = f'http://127.0.0.1:{srv.server_address[1]}'
        out = models.OpenAI(url, 'fake', vision=False, key='none')(dict(text='t', image=None))
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=5)
    assert out == {'a': 1}
    assert seen['path'] == '/chat/completions' and seen['auth'] == 'Bearer none'
    assert seen['body']['model'] == 'fake' and seen['body']['messages'][0]['content'] == [{'type': 'text', 'text': 't'}]
