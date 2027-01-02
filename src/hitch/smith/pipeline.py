"""OSA's pipeline under the keeper (docs/design/HITCH_HERMES_SPEC.md task 1.4): the handoff wrapper of 2 Jan (a scratch
script) dies here. Nothing in OSA is changed. This module is OSA's entry point in OSA's venv and wraps
osa.segment.sam3 the way the wrapper did, but by rule: the keeper takes the card for sam3 (acquire evicts Magnitude
and awaits the card), the step runs, the torch cache is emptied, the lease is released, and the keeper brings the
card to the safe stance (Magnitude restarted, awaited, pinged) before OSA's next model call. Every step is a ledger
row in the run folder, which is the parent of OSA's -o folder (runs/evidence/<run-id>/ with osa/ inside).

Usage (OSA's venv, the same arguments as osa.cli):
  cd OpenSceneAnything && env -u PYTHONPATH PYTHONPATH=/home/riju279/Documents/code/blagent/src OMP_NUM_THREADS=8 \\
      .venv/bin/python -m hitch.smith.pipeline input/Room.mp4 -o <run folder>/osa --provider openai ...
Exit code: OSA's. A failed step is a ledger row with its class (oom | 503 | timeout | crash) from the keeper.
"""
import json
import sys
import time
import traceback
from pathlib import Path

from hitch.smith import card, ledger

SAM3_MB = 9000
MAG_MB = 11500


def run_dir_of(argv) -> Path:
    """the run folder: the parent of OSA's -o / --out folder (default 'run')"""
    argv = list(argv)
    out = 'run'
    for i, a in enumerate(argv):
        if a in ('-o', '--out') and i + 1 < len(argv):
            out = argv[i + 1]
        elif a.startswith('--out='):
            out = a.split('=', 1)[1]
    return Path(out).resolve().parent


def _empty_cuda_cache() -> None:
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


def _instances(root) -> int:
    """how many instances SAM 3 wrote (OSA's instances.json is a list); 0 when it is not there"""
    try:
        return len(json.loads((Path(root) / 'instances.json').read_text()))
    except Exception:
        return 0


def sam3_under_keeper(k, sam3, run_dir, attempt=1):
    """the wrapped osa.segment.sam3: acquire('sam3'), run, empty the cache, release, safe(); one ledger row either
    way (actor hitch: OSA's code under our rule); the exception, when there is one, is re-raised for OSA to see.
    After the stance the card is taken back for magnitude (OSA's next model calls), held by main() until the end"""
    run_dir = Path(run_dir)

    def wrapped(root, cams, prompts, *a, **kw):
        t0 = time.time()
        lease = k.acquire('sam3', SAM3_MB, need='gpu')
        k.say(f'SAM 3 loads on {len((cams or {}).get("views", []))} frames')
        status, error = 'ok', None
        try:
            sam3(root, cams, prompts, *a, **kw)
        except Exception as e:
            tb = traceback.format_exc()
            status, error = 'failed', f'{card.classify(tb, 1)}: {type(e).__name__}: {str(e)[:300]}'
            raise
        finally:
            _empty_cuda_cache()
            k.release(lease)
            readings = {'frames': len((cams or {}).get('views', [])), 'seconds': round(time.time() - t0, 1),
                        'gpu': lease.gpu}
            if status == 'ok':
                readings['instances'] = _instances(root)
            s = k.safe()
            readings['safe'] = s
            ledger.append(run_dir / 'ledger.jsonl',
                          ledger.row(run_dir.name, 'observe.sam3', 'sam3', actor='hitch', status=status,
                                     seconds=readings['seconds'], attempt=attempt, gpu=True, threads=8,
                                     readings=readings, error=error))
            if status == 'ok':
                k.acquire('magnitude', MAG_MB, need='gpu')          # the model calls that follow: the card is magnitude's again
    return wrapped


def main(argv=None, keeper=None) -> int:
    """OSA's CLI with its SAM 3 step under the keeper. The card is magnitude's for the whole run (the model calls are
    its GPU use): acquired at the start by rule, released at the end after the safe stance. Exit code: OSA's."""
    argv = sys.argv[1:] if argv is None else list(argv)
    run_dir = run_dir_of(argv)
    k = keeper or card.KEEPER
    try:
        lease = k.acquire('magnitude', MAG_MB, need='gpu')
    except card.CardBusy as e:                              # the card is the owner's: a row for the human, nothing runs
        ledger.append(run_dir / 'ledger.jsonl',
                      ledger.row(run_dir.name, 'card.acquire', 'card', actor='hitch', status='needs-decision',
                                 gpu=True, error=f'card busy: {e}'))
        raise
    import osa.segment as seg
    seg.sam3 = sam3_under_keeper(k, seg.sam3, run_dir)    # OSA's pipeline calls segment.sam3 through the module
    from osa.cli import main as osa_main
    t0 = time.time()
    status, error = 'ok', None
    try:
        code = osa_main(argv)
        return int(code or 0)
    except SystemExit as e:
        status = 'ok' if (e.code in (None, 0)) else 'failed'
        error = None if status == 'ok' else f'system exit {e.code}'
        raise
    except Exception as e:
        status, error = 'failed', f'{card.classify(traceback.format_exc(), 1)}: {type(e).__name__}: {str(e)[:300]}'
        raise
    finally:
        if error is None or card.classify(error, 1) != 'oom':
            k.safe()
        k.release(lease)
        ledger.append(run_dir / 'ledger.jsonl',
                      ledger.row(run_dir.name, 'pipeline.osa', 'osa', actor='osa', status=status,
                                 seconds=time.time() - t0, gpu=True, error=error))


if __name__ == '__main__':
    sys.exit(main())
