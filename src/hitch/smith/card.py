"""L0, the card keeper (docs/design/HITCH_HERMES_SPEC.md section 4): one GPU tenant at a time, the owner's Blender
never evicted, the safe stance after a failure, the failure classes. Nothing here decides: it executes rules.

The card's truth is the lease file runs/.card.json ({tenant, pid, since, mb, gpu}; written atomically; a lease whose
pid is dead is stale and swept on read), the process list (the owner's Blender is detected by its name, never by a
lease: it never asks) and nvidia-smi (free memory; the processes on the card). A CPU need takes no card: its lease
is returned and written only when no live lease exists, so a GPU acquire never waits on CPU work.

acquire(tenant, mb, need): the card is somebody's when the owner's Blender runs, or a live GPU lease of another
process exists, or the free memory is short. Then by rule: an evictable lease holder is evicted (its command, its
ready probe, then free >= mb); a never-evict holder (blender-owner) is waited for up to the timeout; a short card
with nobody's lease evicts the evictable tenants that are up. need "either" takes the GPU only when it is free at
once, else the CPU, and never evicts. The caller's pid owns the lease it returns.

safe(): kill nothing of the owner's; evict every tenant except blender-owner (magnitude restarted and awaited
ready, comfyui stopped when up); verify free >= 9000 MB; verify magnitude answers a one-token ping within 60 s
(cold load included); never raise; on any failure retry once, then return safe false with the reason.
"""
import fcntl
import json
import os
import re
import subprocess
import time
import calendar
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from hitch.scene import mini_yaml
from hitch.smith import ledger

ROOT = Path(__file__).resolve().parents[3]
TENANTS_FILE = ROOT / 'config' / 'tenants.yaml'
RUNS_DIR = Path(os.environ.get('HITCH_RUNS') or ROOT / 'runs')
SAFE_FREE_MB = 9000
NEEDS = ('gpu', 'cpu', 'either')
TENANT_FIELDS = ('mb', 'evict', 'ready', 'never_evict')


class CardError(RuntimeError):
    """the card could not be read or brought to a state (a command failed, a probe never answered)"""


class CardBusy(CardError):
    """the card is held and may not be taken by rule: the owner's Blender, or a holder that never lets go"""


@dataclass
class Lease:
    tenant: str
    pid: int
    since: str
    mb: int
    gpu: bool
    path: Path

    def dict(self) -> dict:
        return {'tenant': self.tenant, 'pid': self.pid, 'since': self.since, 'mb': self.mb, 'gpu': self.gpu}


def classify(stderr, exit_code) -> str:
    """4.7: oom | 503 | timeout | crash | ok, by patterns, in that order; exit 0 is ok whatever was printed"""
    if exit_code == 0:
        return 'ok'
    s = stderr or ''
    if 'CUDA out of memory' in s:
        return 'oom'
    if '503' in s or 'service is starting' in s:
        return '503'
    if 'TimeoutExpired' in s:
        return 'timeout'
    return 'crash'


now = ledger.now                                               # the ledger's clock: UTC, one spelling


def load_tenants(path=TENANTS_FILE) -> dict:
    t = mini_yaml.loads(Path(path).read_text())
    for name, cfg in t.items():
        missing = [k for k in TENANT_FIELDS if k not in (cfg or {})]
        if missing:
            raise CardError(f'{path}: tenant {name} lacks {missing}')
    return t


def process_names() -> list:
    """the comm name of every process on this box (the owner's Blender is a process named blender*)"""
    names = []
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            try:
                names.append((p / 'comm').read_text().strip())
            except OSError:
                pass
    return names


def _alive(pid: int) -> bool:
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (TypeError, ValueError):
        return False
    return True


def _http(url, method='GET', body=None, timeout=3.0):
    """(status, body bytes); status 0 when nobody answered"""
    headers = {'Content-Type': 'application/json'} if body is not None else {}
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError, ValueError):
        return 0, b''


def _age_seconds(since: str) -> float:
    try:
        return max(0.0, time.time() - calendar.timegm(time.strptime(since, '%Y-%m-%dT%H:%M:%SZ')))
    except (TypeError, ValueError):
        return 0.0


class Keeper:
    def __init__(self, runs_dir=None, tenants=None, nvidia_smi='nvidia-smi', procs=None, sleep=time.sleep,
                 log=print, poll=0.5, evict_timeout=60, ready_timeout=120, ping_timeout=60):
        self.runs_dir = Path(runs_dir or RUNS_DIR)
        self.tenants = load_tenants() if tenants is None else tenants
        self.nvidia_smi = nvidia_smi
        self.procs = procs or (lambda: process_names())
        self.sleep = sleep
        self.log = log or (lambda s: None)
        self.poll = poll
        self.evict_timeout = evict_timeout
        self.ready_timeout = ready_timeout
        self.ping_timeout = ping_timeout

    @property
    def lease_path(self) -> Path:
        return self.runs_dir / '.card.json'

    @property
    def lock_path(self) -> Path:
        return self.runs_dir / '.card.lock'

    def say(self, text: str) -> None:
        self.log(f'[card {time.strftime("%H:%M:%S")}] {text}')

    # ---- readings
    def _smi(self, *query) -> str:
        p = subprocess.run([self.nvidia_smi, *query], capture_output=True, text=True, timeout=30)
        if p.returncode != 0:
            raise CardError(f'{self.nvidia_smi} exited {p.returncode}: {p.stderr.strip()[:200]}')
        return p.stdout

    def memory(self):
        """(free, total) MB of the first GPU, from nvidia-smi"""
        out = self._smi('--query-gpu=memory.used,memory.total', '--format=csv,noheader,nounits')
        nums = re.findall(r'\d+', out.splitlines()[0]) if out.strip() else []
        if len(nums) < 2:
            raise CardError(f'nvidia-smi gave no memory reading: {out.strip()[:100]!r}')
        used, total = int(nums[0]), int(nums[1])
        return total - used, total

    def free_mb(self) -> int:
        return self.memory()[0]

    def tenant_mb(self, name: str) -> int:
        """the MB held on the card by processes whose name carries the tenant (nvidia-smi compute-apps)"""
        return sum(mb for proc, mb in self.holders() if name in proc.lower())

    def holders(self) -> list:
        """[(process name, MB)] of every process on the card, biggest first (the desktop's small ones included)"""
        out = self._smi('--query-compute-apps=process_name,used_memory', '--format=csv,noheader,nounits')
        rows = []
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 2 and parts[1].isdigit():
                rows.append((parts[0], int(parts[1])))
        return sorted(rows, key=lambda r: -r[1])

    def blender_running(self) -> bool:
        return any(n.startswith('blender') for n in self.procs())

    def ready(self, tenant: str) -> bool:
        url = (self.tenants.get(tenant) or {}).get('ready')
        return _http(url, timeout=3)[0] == 200 if url else True

    # ---- the lease
    def write_lease(self, d: dict) -> None:
        """atomically: a reader sees the whole file or the previous one, never a torn one"""
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.lease_path.with_name(f'.card.json.{os.getpid()}.tmp')
        with open(tmp, 'w') as f:
            json.dump(d, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.lease_path)

    def read_lease(self):
        """the live lease; a lease whose pid is dead is stale and swept"""
        try:
            text = self.lease_path.read_text()
        except FileNotFoundError:
            return None
        try:
            d = json.loads(text)
            pid, tenant = int(d['pid']), str(d['tenant'])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            self.say(f'lease file unreadable, dropped: {text[:80]!r}')
            self.lease_path.unlink(missing_ok=True)
            return None
        if not _alive(pid):
            self.say(f'stale lease {tenant} (pid {pid} dead) swept')
            self.lease_path.unlink(missing_ok=True)
            return None
        return Lease(tenant, pid, str(d.get('since', '')), int(d.get('mb') or 0), bool(d.get('gpu')), self.lease_path)

    def _lock(self):
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        f = open(self.lock_path, 'a+')
        fcntl.flock(f, fcntl.LOCK_EX)
        return f

    def _take(self, tenant, mb, gpu, record) -> Lease:
        lease = Lease(tenant, os.getpid(), ledger.now(), mb, gpu, self.lease_path)
        if record:
            self.write_lease(lease.dict())
        self.say(f'lease {tenant} pid {lease.pid} {"gpu" if gpu else "cpu"} {mb} MB')
        return lease

    # ---- probes and evictions
    def _await(self, probe, timeout, what: str) -> float:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if probe():
                return time.time() - t0
            self.sleep(self.poll)
        raise CardError(f'{what} not reached in {timeout:.0f} s')

    def evict(self, tenant: str) -> dict:
        """the tenant's evict command, then its ready probe (HTTP 200, or down after a stop); never on a never_evict"""
        cfg = self.tenants[tenant]
        if cfg.get('never_evict'):
            raise CardError(f'{tenant} is never evicted')
        cmd = list(cfg.get('evict') or [])
        t0 = time.time()
        if cmd:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.evict_timeout)
            if p.returncode != 0:
                raise CardError(f'evict {tenant}: {" ".join(cmd)} exited {p.returncode}: {p.stderr.strip()[:200]}')
        stopping = any('stop' in c for c in cmd)
        if cfg.get('ready'):
            probe = (lambda: not self.ready(tenant)) if stopping else (lambda: self.ready(tenant))
            self._await(probe, self.ready_timeout, f'{tenant} {"down" if stopping else "ready"}')
        r = {'tenant': tenant, 'command': cmd, 'seconds': round(time.time() - t0, 1)}
        self.say(f'evict {tenant}: {" ".join(cmd) or "nothing to run"}, {r["seconds"]} s')
        return r

    # ---- 4.3
    def acquire(self, tenant: str, mb=None, need='gpu', timeout=180) -> Lease:
        if need not in NEEDS:
            raise CardError(f'need {need!r} is not one of {NEEDS}')
        cfg = self.tenants.get(tenant)
        if cfg is None:
            if need != 'cpu':
                raise CardError(f'unknown tenant {tenant!r} (known: {", ".join(self.tenants)})')
            cfg = {}                                        # a CPU need takes no card: any tenant name
        if tenant == 'blender-owner':
            raise CardError('blender-owner takes no lease: it is detected by its process name and never evicted')
        mb = int(cfg.get('mb') or 0) if mb is None else int(mb)
        deadline = time.time() + timeout
        while True:
            with self._lock():
                holder = self.read_lease()
                mine = holder if holder and holder.pid == os.getpid() and holder.tenant == tenant else None
                if mine:
                    return mine                                               # re-entrant: the same holder
                holder_gpu = holder if holder and holder.gpu and not mine else None   # another tenant, any pid
                owner = self.blender_running()
                if need == 'either':
                    taken = owner or holder_gpu is not None
                    if not taken:
                        try:
                            taken = self.memory()[0] < mb
                        except CardError:
                            taken = True
                    return self._take(tenant, 0 if taken else mb, not taken, record=holder is None)
                if need == 'cpu':
                    return self._take(tenant, 0, False, record=holder is None)
                if owner:
                    if time.time() > deadline:
                        raise CardBusy(f'blender-owner holds the card (never evicted); need "either" takes the CPU')
                    self.say('blender-owner on the card: waiting')
                elif holder_gpu is not None:
                    if (self.tenants.get(holder_gpu.tenant) or {}).get('never_evict'):
                        if time.time() > deadline:
                            raise CardBusy(f'{holder_gpu.tenant} holds the card and is never evicted')
                        self.say(f'{holder_gpu.tenant} (pid {holder_gpu.pid}) holds the card: waiting')
                    elif (self.tenants.get(holder_gpu.tenant) or {}).get('evict'):
                        self.evict(holder_gpu.tenant)
                        holder_gpu = None
                    else:
                        if time.time() > deadline:
                            raise CardBusy(f'{holder_gpu.tenant} (pid {holder_gpu.pid}) holds the card')
                        self.say(f'{holder_gpu.tenant} (pid {holder_gpu.pid}) holds the card: waiting')
                else:
                    holder_gpu = None
                if holder_gpu is None and not owner:
                    try:
                        free, _total = self.memory()
                    except CardError as e:
                        raise CardBusy(str(e))
                    if free < mb:
                        # the card is short with nobody's lease: the evictable tenants that are up let go
                        evicted = 0
                        for name, cfg in self.tenants.items():
                            if cfg.get('evict') and not cfg.get('never_evict') \
                                    and (name == 'magnitude' or self.ready(name)):
                                self.evict(name)                # the acquirer's own idle model too: a clean card
                                evicted += 1
                        if not evicted and not self.blender_running():
                            raise CardBusy(f'the card is short for {tenant}: free {free} MB < {mb} MB, nothing to evict'
                                           f' (total {self.memory()[1]} MB)')
                        if self.memory()[0] < mb and not self.blender_running() \
                                and not [h for h in self.holders() if h[1] >= 500 and 'magnitude' not in h[0].lower()]:
                            raise CardBusy(f'the card cannot hold {tenant}: free {self.memory()[0]} MB of '
                                           f'{self.memory()[1]} MB after every eviction, {mb} MB wanted')
                        try:
                            self._await(lambda: self.memory()[0] >= mb, self.ready_timeout, f'free >= {mb} MB')
                        except CardError as e:
                            raise CardBusy(f'{e}; the card is short for {tenant} ({mb} MB)')
                    return self._take(tenant, mb, True, record=True)
            self.sleep(self.poll)

    def release(self, lease) -> None:
        """4.4: drop the lease when it is ours; nothing else (a tenant's keep-alive is its own)"""
        if lease is None:
            return
        with self._lock():
            holder = self.read_lease()
            if holder and holder.pid == lease.pid and holder.tenant == lease.tenant:
                self.lease_path.unlink(missing_ok=True)
                self.say(f'release {lease.tenant} pid {lease.pid}')
            else:
                self.say(f'release {lease.tenant}: not the lease on disk ({holder.tenant if holder else "none"}), nothing done')

    # ---- 4.5
    def _to_stance(self) -> None:
        for name, cfg in self.tenants.items():
            if name == 'blender-owner' or cfg.get('never_evict') or not cfg.get('evict'):
                continue
            if name == 'magnitude' or (cfg.get('ready') and self.ready(name)):
                self.evict(name)

    def _ping(self, ready_url: str, budget: float):
        """one chat-completion token through the service behind the ready URL; (seconds, completion tokens)"""
        base = ready_url.rsplit('/', 1)[0]
        status, body = _http(ready_url, timeout=max(budget, 1))
        if status != 200:
            raise CardError(f'{base}/models answered {status}')
        try:
            model = json.loads(body)['data'][0]['id']
        except (ValueError, KeyError, IndexError, TypeError):
            raise CardError(f'{base}/models names no model: {body[:120]!r}')
        payload = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': 'ping'}], 'max_tokens': 1,
                              'reasoning_effort': 'none'}).encode()
        status, body = _http(base + '/chat/completions', 'POST', payload, timeout=max(budget, 1))
        if status != 200:
            raise CardError(f'{base}/chat/completions answered {status}')
        try:
            return int(json.loads(body).get('usage', {}).get('completion_tokens', 0))
        except (ValueError, AttributeError, TypeError):
            return 0

    def safe(self) -> dict:
        for attempt in (1, 2):
            t0 = time.time()
            try:
                self._to_stance()
                free, _total = self.memory()
                if free < SAFE_FREE_MB:
                    raise CardError(f'free {free} MB < {SAFE_FREE_MB}')
                ready_s, tokens = None, None
                mag = self.tenants.get('magnitude') or {}
                if mag.get('ready'):
                    t1 = time.time()
                    self._await(lambda: self.ready('magnitude'), self.ping_timeout, 'magnitude ready')
                    left = self.ping_timeout - (time.time() - t1)
                    if left <= 0:
                        raise CardError(f'magnitude not ready in {self.ping_timeout:.0f} s')
                    tokens = self._ping(mag['ready'], left)
                    if time.time() - t1 > self.ping_timeout:
                        raise CardError(f'magnitude ping took {time.time() - t1:.0f} s > {self.ping_timeout:.0f} s')
                    ready_s = round(time.time() - t1, 1)
                r = {'safe': True, 'free_mb': free, 'magnitude_ready_s': ready_s, 'ping_tokens': tokens,
                     'attempt': attempt, 'seconds': round(time.time() - t0, 1), 'blender_running': self.blender_running()}
                self.say(f'safe: free {free} MB, magnitude ready in {ready_s} s, {r["seconds"]} s')
                return r
            except Exception as e:                                  # never raise
                reason = str(e) if isinstance(e, CardError) else f'{type(e).__name__}: {e}'
                self.say(f'safe: attempt {attempt} failed: {reason}')
        return {'safe': False, 'reason': reason, 'attempt': 2, 'seconds': round(time.time() - t0, 1),
                'blender_running': self.blender_running()}

    # ---- 4.6
    def status(self) -> dict:
        lease = self.read_lease()
        try:
            free, total = self.memory()
        except CardError:
            free = total = None
        try:
            holders = self.holders()
        except CardError:
            holders = None
        mag_mb = sum(mb for proc, mb in (holders or []) if 'magnitude' in proc.lower())
        model = None
        mag = self.tenants.get('magnitude') or {}
        if mag.get('ready'):
            code, body = _http(mag['ready'])
            if code == 200:
                try:
                    m = json.loads(body)['data'][0]
                    model = m.get('name') or m.get('id')
                except (ValueError, KeyError, IndexError, TypeError):
                    model = '(a model list without a model)'
        return {'tenant': lease.tenant if lease else None,
                'lease_pid': lease.pid if lease else None,
                'lease_age': round(_age_seconds(lease.since), 1) if lease else None,
                'lease_mb': lease.mb if lease else None,
                'lease_gpu': lease.gpu if lease else None,
                'free_mb': free, 'total_mb': total,
                'magnitude_model': model, 'magnitude_mb': mag_mb,
                'holders': [(proc, mb) for proc, mb in (holders or []) if mb >= 500],
                'comfyui_up': bool((self.tenants.get('comfyui') or {}).get('ready')) and self.ready('comfyui'),
                'blender_running': self.blender_running()}


KEEPER = Keeper()


def acquire(tenant, mb=None, need='gpu', timeout=180) -> Lease:
    return KEEPER.acquire(tenant, mb, need, timeout)


def release(lease) -> None:
    KEEPER.release(lease)


def safe() -> dict:
    return KEEPER.safe()


def status() -> dict:
    return KEEPER.status()
