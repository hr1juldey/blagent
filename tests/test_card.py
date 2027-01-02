"""L0, the card keeper (docs/design/HITCH_HERMES_SPEC.md section 4.9): fake tenants, a fake probe server on a random
port, a fake nvidia-smi via a path override. T1 to T10 as the spec numbers them."""
import http.server
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from hitch.smith import card

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHILD_ENV = dict(os.environ, PYTHONPATH='src')

# the fake evict commands: a python one-liner writing "used total" into the nvidia-smi file and 1/0 into a state file
EVICT_MAG = 'import pathlib,sys; pathlib.Path(sys.argv[1]).write_text("500 12288\\n"); pathlib.Path(sys.argv[2]).write_text("1")'
EVICT_COMFY = 'import pathlib,sys; pathlib.Path(sys.argv[1]).write_text("0")'


class Fake(http.server.BaseHTTPRequestHandler):
    """GET <mag>/models and POST <mag>/chat/completions answer 200 while the magnitude state file says 1;
    GET <comfy>/system_stats answers 200 while the comfyui state file says 1; everything else 503."""
    mag_state = comfy_state = None
    hits = []

    def _state(self):
        if '/system_stats' in self.path:
            return self.comfy_state
        return self.mag_state

    def _answer(self, up, body):
        self.send_response(200 if up else 503)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        Fake.hits.append(('GET', self.path))
        try:
            up = self._state().read_text().strip() == '1'
        except OSError:
            up = False
        body = json.dumps({'data': [{'id': 'fake-model'}]}).encode() if self.path.endswith('/models') else b'{}'
        self._answer(up, body)

    def do_POST(self):
        Fake.hits.append(('POST', self.path))
        n = int(self.headers.get('Content-Length') or 0)
        self.rfile.read(n)
        try:
            up = self.mag_state.read_text().strip() == '1'
        except OSError:
            up = False
        body = json.dumps({'choices': [{'message': {'content': 'x'}}], 'usage': {'completion_tokens': 1}}).encode()
        self._answer(up, body)

    def log_message(self, *_):
        pass


@pytest.fixture
def box(tmp_path):
    """a keeper on a fake card: files stand for the card's memory and the services' state"""
    used, apps = tmp_path / 'used', tmp_path / 'apps'
    used.write_text('11435 12288\n')
    apps.write_text('magnitude-inference, 10562\n')
    smi = tmp_path / 'nvidia-smi'
    smi.write_text(f'#!/bin/sh\ncase "$*" in *compute-apps*) cat {apps};; *) cat {used};; esac\n')
    smi.chmod(0o755)
    mag_state, comfy_state = tmp_path / 'mag', tmp_path / 'comfy'
    mag_state.write_text('0')
    comfy_state.write_text('1')
    stop_comfy = tmp_path / 'stop_comfyui'                   # the evict command of a service that is stopped
    stop_comfy.write_text(f'#!/bin/sh\nexec "{sys.executable}" -c \'{EVICT_COMFY}\' "{comfy_state}"\n')
    stop_comfy.chmod(0o755)
    Fake.mag_state, Fake.comfy_state, Fake.hits = mag_state, comfy_state, []
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    base = f'http://127.0.0.1:{port}'
    tenants = {
        'magnitude': {'mb': 11500, 'evict': [sys.executable, '-c', EVICT_MAG, str(used), str(mag_state)],
                      'ready': f'{base}/inference/v1/models', 'never_evict': False},
        'sam3': {'mb': 9000, 'evict': [], 'ready': None, 'never_evict': False},
        'comfyui': {'mb': 7000, 'evict': [str(stop_comfy)], 'ready': f'{base}/system_stats', 'never_evict': False},
        'blender-owner': {'mb': 0, 'evict': [], 'ready': None, 'never_evict': True},
        'a': {'mb': 1000, 'evict': [], 'ready': None, 'never_evict': False},
        'b': {'mb': 1000, 'evict': [], 'ready': None, 'never_evict': False},
    }
    lines = []
    k = card.Keeper(runs_dir=tmp_path / 'runs', tenants=tenants, nvidia_smi=str(smi), procs=lambda: [],
                    sleep=lambda s: time.sleep(min(s, 0.02)), log=lines.append, poll=0.02,
                    ready_timeout=5, ping_timeout=5)
    k.box = dict(used=used, apps=apps, mag_state=mag_state, comfy_state=comfy_state, lines=lines, smi=str(smi),
                 port=port, hits=Fake.hits)
    yield k
    srv.shutdown()


def _alive_pid():
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
    time.sleep(0.3)
    return p


def test_t1_acquire_evicts_the_other_tenant_and_awaits_its_probe(box):
    k = box
    k.write_lease({'tenant': 'magnitude', 'pid': os.getpid(), 'since': card.now(), 'mb': 11500, 'gpu': True})
    t0 = time.time()
    lease = k.acquire('sam3', 9000, need='gpu')
    assert lease.tenant == 'sam3' and lease.gpu is True and lease.mb == 9000 and lease.pid == os.getpid()
    assert k.box['mag_state'].read_text() == '1', 'the evict command ran'
    assert ('GET', '/inference/v1/models') in k.box['hits'], 'the ready probe was awaited'
    on_disk = json.loads(k.lease_path.read_text())
    assert on_disk['tenant'] == 'sam3' and on_disk['pid'] == os.getpid() and on_disk['gpu'] is True
    assert time.time() - t0 < 5
    assert any('evict magnitude' in l for l in k.box['lines'])


def test_t2_blender_owner_is_never_evicted_and_need_either_takes_the_cpu(box):
    k = box
    k.procs = lambda: ['blender', 'python3']
    with pytest.raises(card.CardBusy):
        k.acquire('sam3', 9000, need='gpu', timeout=0.3)
    assert k.box['mag_state'].read_text() == '0', 'nothing evicted while the owner works'
    lease = k.acquire('sam3', 9000, need='either', timeout=0.3)
    assert lease.gpu is False and lease.mb == 0 and lease.tenant == 'sam3'
    on_disk = json.loads(k.lease_path.read_text())
    assert on_disk['gpu'] is False and on_disk['mb'] == 0, 'a CPU lease is written as CPU: it holds no card'
    # the owner's lease on disk is a never-evict holder too: waited for, never evicted, CardBusy for a GPU need
    k.write_lease({'tenant': 'blender-owner', 'pid': os.getpid(), 'since': card.now(), 'mb': 0, 'gpu': True})
    k.procs = lambda: []
    with pytest.raises(card.CardBusy):
        k.acquire('magnitude', 11500, need='gpu', timeout=0.2)
    assert k.acquire('sam3', 9000, need='either', timeout=0.2).gpu is False
    assert json.loads(k.lease_path.read_text())['tenant'] == 'blender-owner', 'the CPU lease replaced nothing'


def test_t3_a_stale_lease_with_a_dead_pid_is_swept(box):
    k = box
    k.box['used'].write_text('500 12288\n')
    p = _alive_pid()
    p.kill()
    p.wait()
    k.write_lease({'tenant': 'sam3', 'pid': p.pid, 'since': card.now(), 'mb': 9000, 'gpu': True})
    t0 = time.time()
    lease = k.acquire('magnitude', 11500, need='gpu', timeout=5)
    assert lease.tenant == 'magnitude' and time.time() - t0 < 3, 'no wait for a dead holder'
    assert any('stale' in l for l in k.box['lines'])
    assert k.status()['tenant'] == 'magnitude'


def test_t4_safe_reaches_the_stance_and_reports_seconds(box):
    k = box
    r = k.safe()
    assert r['safe'] is True and r['free_mb'] == 12288 - 500 and r['attempt'] == 1, (r, k.box['lines'])
    assert r['magnitude_ready_s'] >= 0 and r['magnitude_ready_s'] < 60
    assert k.box['mag_state'].read_text() == '1' and k.box['comfy_state'].read_text() == '0', 'comfyui stopped'
    assert ('POST', '/inference/v1/chat/completions') in k.box['hits'], 'the one-token ping was sent'
    assert r['ping_tokens'] == 1


def test_t5_safe_returns_false_after_a_failed_retry_and_never_raises(tmp_path):
    used = tmp_path / 'used'
    used.write_text('500 12288\n')
    smi = tmp_path / 'nvidia-smi'
    smi.write_text(f'#!/bin/sh\ncat {used}\n')
    smi.chmod(0o755)
    tenants = {'magnitude': {'mb': 11500, 'evict': ['false'], 'ready': 'http://127.0.0.1:1/inference/v1/models',
                             'never_evict': False}}
    k = card.Keeper(runs_dir=tmp_path / 'runs', tenants=tenants, nvidia_smi=str(smi), procs=lambda: [],
                    sleep=lambda s: time.sleep(min(s, 0.02)), log=lambda s: None, ready_timeout=0.1, ping_timeout=0.1)
    t0 = time.time()
    r = k.safe()                                           # an evict command that fails: a reason, never a raise
    assert r['safe'] is False and r['attempt'] == 2 and 'exited 1' in r['reason']
    assert time.time() - t0 < 10
    k.tenants['magnitude']['evict'] = ['true']
    r = k.safe()                                           # a service that never answers its probe
    assert r['safe'] is False and r['attempt'] == 2 and 'magnitude ready' in r['reason']
    k.tenants['magnitude']['evict'] = ['sleep', '30']
    k.evict_timeout = 0.2
    r = k.safe()                                           # a command that hangs: timed out, a reason
    assert r['safe'] is False and 'TimeoutExpired' in r['reason']


def test_t5b_safe_is_false_when_the_card_stays_short(box):
    k = box
    k.tenants['magnitude']['evict'] = ['true']             # the restart runs but unloads nothing here
    k.box['mag_state'].write_text('1')
    r = k.safe()
    assert r['safe'] is False and r['attempt'] == 2 and '9000' in r['reason'], r


def test_t6_classify_on_the_fixtures():
    assert card.classify('torch.cuda.OutOfMemoryError: CUDA out of memory. Tried to allocate 700 MiB', 1) == 'oom'
    assert card.classify('openai.InternalServerError: Error code: 503 - Local inference service is starting', 1) == '503'
    assert card.classify('service is starting', 1) == '503'
    assert card.classify('subprocess.TimeoutExpired: Command timed out after 900 seconds', -9) == 'timeout'
    assert card.classify('Traceback (most recent call last): ValueError: bad', 1) == 'crash'
    assert card.classify('Killed', -9) == 'crash'
    assert card.classify('CUDA out of memory in a warning only', 0) == 'ok'


CHILD = r'''
import json, sys, time
from hitch.smith import card
runs, smi, tenants, tenant, hold, need, timeout = sys.argv[1:]
k = card.Keeper(runs_dir=runs, tenants=json.loads(tenants), nvidia_smi=smi, poll=0.05, log=lambda s: None)
t0 = time.time()
lease = k.acquire(tenant, 1000, need=need, timeout=float(timeout))
print(json.dumps({'tenant': lease.tenant, 'gpu': lease.gpu, 'waited': round(time.time() - t0, 2)}), flush=True)
time.sleep(float(hold))
k.release(lease)
'''


def _child(k, tenant, hold, need='gpu', timeout=10):
    return subprocess.Popen([sys.executable, '-u', '-c', CHILD, str(k.runs_dir), k.box['smi'],
                             json.dumps(k.tenants), tenant, str(hold), need, str(timeout)],
                            cwd=ROOT, env=CHILD_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_t7_two_processes_the_second_waits_and_gets_the_lease_after_release(box):
    k = box
    k.box['used'].write_text('1000 12288\n')
    a = _child(k, 'a', 1.2)
    time.sleep(0.4)
    b = _child(k, 'b', 0.1, timeout=10)
    out_a, err_a = a.communicate(timeout=20)
    out_b, err_b = b.communicate(timeout=20)
    assert a.returncode == 0 and b.returncode == 0, (err_a, err_b)
    ra, rb = json.loads(out_a.strip()), json.loads(out_b.strip())
    assert ra['tenant'] == 'a' and ra['waited'] < 0.5
    assert rb['tenant'] == 'b' and rb['waited'] >= 0.5, (ra, rb)
    assert k.status()['tenant'] is None, 'both released'


def test_t8_need_either_picks_the_gpu_when_free(box):
    k = box
    k.box['used'].write_text('1000 12288\n')
    lease = k.acquire('sam3', 9000, need='either')
    assert lease.gpu is True and lease.mb == 9000
    k.release(lease)
    k.box['used'].write_text('4000 12288\n')
    assert k.acquire('sam3', 9000, need='either').gpu is False        # 8288 free < 9000: CPU, no eviction
    assert k.box['mag_state'].read_text() == '0'


def test_t8b_an_acquiring_tenant_evicts_its_own_idle_model(box):
    """magnitude's model sits on the card under keep-alive with no lease; magnitude itself asks for the card: its
    idle model is unloaded (restart), the card is verified free, then the lease is taken (a run starts clean)"""
    k = box
    k.tenants['magnitude']['mb'] = 10600                 # measured on this box (free tops at about 11400)
    lease = k.acquire('magnitude', need='gpu')
    assert lease.tenant == 'magnitude' and lease.gpu is True and lease.mb == 10600
    assert k.box['mag_state'].read_text() == '1', 'restarted (unloaded) by its own acquire'
    assert k.memory()[0] >= 10600 and json.loads(k.lease_path.read_text())['tenant'] == 'magnitude'

def test_t9_the_lease_file_is_atomic_under_concurrent_writers(box):
    k = box
    writer = r'''
import sys, time
from hitch.smith import card
k = card.Keeper(runs_dir=sys.argv[1], tenants={'a': {}, 'b': {}, 'c': {}, 'd': {}}, nvidia_smi=sys.argv[2], log=lambda s: None)
for i in range(40):
    k.write_lease({'tenant': sys.argv[3], 'pid': 1, 'since': card.now(), 'mb': i, 'gpu': True})
'''
    procs = [subprocess.Popen([sys.executable, '-c', writer, str(k.runs_dir), k.box['smi'], t], cwd=ROOT, env=CHILD_ENV)
             for t in 'abcd']
    reads, bad = 0, []
    while any(p.poll() is None for p in procs):
        try:
            json.loads(k.lease_path.read_text())
            reads += 1
        except FileNotFoundError:
            pass
        except (json.JSONDecodeError, AssertionError) as e:
            bad.append(repr(e))
    assert all(p.wait() == 0 for p in procs)
    assert reads > 20 and bad == [], bad[:3]
    left = sorted(p.name for p in k.runs_dir.glob('.card.*'))
    assert left == ['.card.json'], left                              # no tmp left behind


def test_t10_status_without_a_lease(box):
    k = box
    s = k.status()
    assert s['tenant'] is None and s['lease_age'] is None and s['lease_pid'] is None
    assert s['free_mb'] == 12288 - 11435 and s['total_mb'] == 12288
    assert s['magnitude_model'] is None and s['comfyui_up'] is True and s['blender_running'] is False
    assert s['magnitude_mb'] == 10562
    k.box['mag_state'].write_text('1')
    assert k.status()['magnitude_model'] == 'fake-model'
    k.procs = lambda: ['blender']
    assert k.status()['blender_running'] is True


def test_the_tenants_file_parses_to_the_spec_and_the_blender_is_detected_by_name():
    t = card.load_tenants()
    assert set(t) == {'magnitude', 'sam3', 'comfyui', 'colmap', 'blender-owner'}
    assert t['magnitude']['mb'] == 10600 and t['magnitude']['evict'] == ['systemctl', '--user', 'restart', 'magnitude']
    assert t['magnitude']['ready'] == 'http://127.0.0.1:10100/inference/v1/models'
    assert t['sam3'] == {'mb': 9000, 'evict': [], 'ready': None, 'never_evict': False}
    assert t['comfyui']['start'] == ['systemctl', '--user', 'start', 'comfyui']
    assert t['blender-owner']['never_evict'] is True
    assert card.Keeper(procs=lambda: ['blender', 'sh']).blender_running() is True
    assert card.Keeper(procs=lambda: ['blender-launcher']).blender_running() is True
    assert card.Keeper(procs=lambda: ['python3', 'systemd']).blender_running() is False
    names = card.process_names()
    assert isinstance(names, list) and names and all(isinstance(n, str) for n in names)
