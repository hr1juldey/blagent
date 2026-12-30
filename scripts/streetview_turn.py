"""Turn a Google Maps photo sphere programmatically and save one screenshot per heading.

Drives the computer-use-linux MCP server over stdio (the same route his Hermes session uses):
  wl-copy URL (heading token replaced)  ->  Ctrl+L, Ctrl+V, Enter  ->  wait  ->  screenshot to file.
Usage (project venv):
  .venv/bin/python scripts/streetview_turn.py --url-file FILE --from-token '75y,206.28h,61.33t' \
      --tilt 61.33 --headings 20,80,140,206,260,320 --out out/film/streetview --prefix ps1 \
      --window-id 4027493501089656
"""
import argparse, base64, json, os, subprocess, sys, time

BIN = os.path.expanduser('~/.cargo/bin/computer-use-linux')
ENV = dict(os.environ, WAYLAND_DISPLAY='wayland-1', XDG_RUNTIME_DIR='/run/user/1000', DISPLAY=':1',
           XDG_CURRENT_DESKTOP='COSMIC', DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/1000/bus', XDG_SESSION_TYPE='wayland')


class Mcp:
    def __init__(self):
        self.p = subprocess.Popen([BIN, 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV, text=True, bufsize=1)
        self.n = 0
        self.rpc('initialize', {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'streetview_turn', 'version': '0.1'}})
        self.send({'jsonrpc': '2.0', 'method': 'notifications/initialized'})

    def send(self, obj):
        self.p.stdin.write(json.dumps(obj) + '\n'); self.p.stdin.flush()

    def rpc(self, method, params, timeout=120):
        self.n += 1; my = self.n
        self.send({'jsonrpc': '2.0', 'id': my, 'method': method, 'params': params})
        t0 = time.time()
        while time.time() - t0 < timeout:
            line = self.p.stdout.readline()
            if not line:
                if self.p.poll() is not None: raise RuntimeError('mcp server died')
                continue
            line = line.strip()
            if not line.startswith('{'): continue
            try: msg = json.loads(line)
            except Exception: continue
            if msg.get('id') == my: return msg
        raise TimeoutError(method)

    def call(self, name, args, timeout=120):
        r = self.rpc('tools/call', {'name': name, 'arguments': args}, timeout)
        if 'error' in r: raise RuntimeError(f'{name}: {r["error"]}')
        res = r.get('result', {})
        text = ' '.join(c.get('text', '') for c in res.get('content', []) if c.get('type') == 'text')
        return res, text


def wl_copy(text):
    subprocess.run(['wl-copy'], input=text, text=True, env=ENV, check=True)



def drag_mode(a, m):
    """Turn the photo sphere with mouse drags on the panorama (owner: turn with mouse drag on photo)."""
    os.makedirs(a.out, exist_ok=True)
    w = a.window_id
    try:
        m.call('activate_window', {'window_id': w}); time.sleep(1.0)
    except Exception as e:
        print('activate_window failed', e, flush=True)
    shot = 0
    for i in range(a.steps):
        r, text = m.call('drag', {'start_x': a.x0, 'start_y': a.y0, 'end_x': a.x0 - a.dx, 'end_y': a.y0})
        time.sleep(1.5)
        if (i + 1) % a.snap_every: continue
        path = os.path.join(a.out, f'{a.prefix}_turn{shot:02d}.jpg')
        if os.path.exists(path): os.remove(path)
        res, text = m.call('screenshot', {'format': 'jpeg', 'quality': 85, 'max_width': 1600, 'screenshot_file_path': path})
        print('DRAG', i, 'SHOT', shot, 'ok' if os.path.exists(path) else 'MISSING', (text or '')[:80].replace('\n', ' '), flush=True)
        shot += 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url-file', default='')
    ap.add_argument('--from-token', default='', help='the 75y,<h>h,<t>t fragment in the pasted URL')
    ap.add_argument('--tilt', type=float, default=0)
    ap.add_argument('--headings', default='')
    ap.add_argument('--out', required=True)
    ap.add_argument('--prefix', required=True)
    ap.add_argument('--window-id', type=int, required=True)
    ap.add_argument('--wait', type=float, default=6.0)
    ap.add_argument('--mode', choices=['url', 'drag'], default='url')
    ap.add_argument('--steps', type=int, default=6)
    ap.add_argument('--dx', type=int, default=600)
    ap.add_argument('--x0', type=int, default=2000)
    ap.add_argument('--y0', type=int, default=500)
    ap.add_argument('--snap-every', type=int, default=1)
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    if a.mode == 'drag':
        m = Mcp(); drag_mode(a, m); return
    url = open(a.url_file).read().strip()
    if a.from_token not in url: sys.exit('token not in url')
    os.makedirs(a.out, exist_ok=True)
    m = Mcp()
    for h in [float(x) for x in a.headings.split(',')]:
        hs = ('%g' % h)
        tok = f'75y,{hs}h,{a.tilt:g}t'
        new = url.replace(a.from_token, tok)
        wl_copy(new)
        w = a.window_id
        for key in ('Ctrl+L', 'Ctrl+V', 'Enter'):
            m.call('press_key', {'key': key, 'window_id': w}); time.sleep(0.4)
        time.sleep(a.wait)
        path = os.path.join(a.out, f'{a.prefix}_h{int(round(h)):03d}.jpg')
        if os.path.exists(path): os.remove(path)
        res, text = m.call('screenshot', {'format': 'jpeg', 'quality': 85, 'max_width': 1600, 'screenshot_file_path': path})
        print('SHOT', h, 'ok' if os.path.exists(path) else 'MISSING', (text or '')[:120].replace('\n', ' '), flush=True)


if __name__ == '__main__':
    main()
