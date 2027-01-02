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
import os
import sys
import time
import traceback
from pathlib import Path

from hitch.smith import card, ledger

SAM3_MB = 9000
PROMPT_CHUNK = 6                                   # SAM 3 detection masks per call (see chunk_text_prompts)
MAG_MB = None                                        # the tenant's own figure (config/tenants.yaml: measured, not guessed)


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


def sam3_under_keeper(k, sam3, run_dir, attempt=1, extra=None, tenant='sam3', mb=SAM3_MB, need='gpu'):
    """the wrapped osa.segment.sam3: acquire('sam3'), run, empty the cache, release, safe(); one ledger row either
    way (actor hitch: OSA's code under our rule); the exception, when there is one, is re-raised for OSA to see.
    After the stance the card is taken back for magnitude (OSA's next model calls), held by main() until the end"""
    run_dir = Path(run_dir)

    def wrapped(root, cams, prompts, *a, **kw):
        t0 = time.time()
        lease = k.acquire(tenant, mb, need=need)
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
            if extra:
                readings.update(extra)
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


def chunk_text_prompts(proc_cls, size: int = 6):
    """SAM 3's text-conditioned detection allocates one mask per (prompt, instance) at 1008 x 1008 fp32 = 4.07 MB
    on the first frame: 24 church prompts with dozens of instances each asked for one block of 4.42 GB on 2 Jan 2027
    (six attempts in runs/evidence/2027-01-02-T2-osa-church-local/notes.md). The vocabulary is added to the SAME
    session in chunks of `size` prompts, so the block is a quarter and OSA's track merging by (owner, id) sees the
    union. Nothing in transformers or OSA is changed: the class attribute is wrapped for this process."""
    original = proc_cls.add_text_prompt

    def chunked(self, sess, text):
        texts = list(text) if isinstance(text, (list, tuple)) else [text]
        for i in range(0, len(texts), size):
            original(self, sess, texts[i:i + size])

    proc_cls.add_text_prompt = chunked
    return original


def learned_under_keeper(k, fallback_solve, run_dir, weights=None, tenant='mapanything', mb=8000):
    """the wrapped osa.cameras.solve: the learned observation (MAP-Anything) in OSA's own cameras.json
    convention, under the keeper (owner, 2 Jan 2027: COLMAP is retired as the observation; "align it
    with point cloud alignment"; nothing about a room's size in the code). One ledger row either way.
    HITCH_CAMERAS=colmap keeps OSA's own solve (the fallback)."""
    from hitch.smith import observe_learned as ol
    run_dir = Path(run_dir)

    def wrapped(root, frames, mask_dir=None, min_parallax=30.0, focal=None, seed=0):
        t0 = time.time()
        lease = k.acquire(tenant, mb, need='gpu')
        k.say(f'the learned observation loads on {len(frames)} frames')
        status, error = 'ok', None
        try:
            fr = [{'name': f['name'], 't': float(f['t']), 'path': str(Path(root) / 'raw' / f['name'])} for f in frames]
            out = ol.run(root, fr, weights=weights or ol.WEIGHTS, log=k.say, minibatch=1)   # the chunking: ol.chunking (arguments, HITCH_CHUNK, the measured default)
        except Exception as e:
            tb = traceback.format_exc()
            status, error = 'failed', f'{card.classify(tb, 1)}: {type(e).__name__}: {str(e)[:300]}'
            raise
        finally:
            _empty_cuda_cache()
            k.release(lease)
            d = (out.get('diagnostics') if status == 'ok' else None) or {}
            al = d.get('chunk_alignment') or []
            res = sorted(a.get('median', 0) for a in al)
            ledger.append(run_dir / 'ledger.jsonl',
                          ledger.row(run_dir.name, 'observe.learned', tenant, actor='hitch', status=status,
                                     seconds=round(time.time() - t0, 1), gpu=lease.gpu, error=error,
                                     readings={'frames': len(frames), 'registered': d.get('registered'),
                                               'residual_median_m': res[len(res) // 2] if res else None,
                                               'residual_max_m': max((a.get('max', 0) for a in al), default=None),
                                               'jumps': len(d.get('trajectory_jumps') or []), 'loop': d.get('loop')}))
        return out
    return wrapped


def inline_config_file(argv, run_dir) -> list:
    """OSA's --config takes a JSON FILE path, and the one-command law (owner, 2 Jan 2027) records the
    config inline: attempt ma-1 of 2027-01-02-T3-room-osa died on FileNotFoundError for the literal JSON.
    An inline JSON object is written beside the run's ledger (config.inline.json) and OSA gets the path;
    anything that is not a JSON object (a real path) passes through untouched."""
    argv = list(argv)
    for i, a in enumerate(argv):
        val = None
        if a == '--config' and i + 1 < len(argv):
            val = argv[i + 1]
        elif a.startswith('--config='):
            val = a.split('=', 1)[1]
        if val is not None and val.lstrip().startswith('{'):
            try:
                json.loads(val)
            except json.JSONDecodeError:
                continue                       # not an inline JSON object: OSA judges it as a path
            p = Path(run_dir) / 'config.inline.json'
            p.write_text(val)
            if a == '--config':
                argv[i + 1] = str(p)
            else:
                argv[i] = f'--config={p}'
            return argv
    return argv


def main(argv=None, keeper=None) -> int:
    """OSA's CLI with its observation steps under the keeper. The card is magnitude's for the whole run
    (the model calls are its GPU use) unless HITCH_MODEL_GPU=0 (a remote endpoint), acquired at the
    start by rule, released at the end after the safe stance. Exit code: OSA's."""
    argv = sys.argv[1:] if argv is None else list(argv)
    run_dir = run_dir_of(argv)
    k = keeper or card.KEEPER
    model_on_card = os.environ.get('HITCH_MODEL_GPU', '1') == '1'
    try:
        lease = k.acquire('magnitude' if model_on_card else 'pipeline', MAG_MB,
                          need='gpu' if model_on_card else 'cpu')
    except card.CardBusy as e:                              # the card is the owner's: a row for the human, nothing runs
        ledger.append(run_dir / 'ledger.jsonl',
                      ledger.row(run_dir.name, 'card.acquire', 'card', actor='hitch', status='needs-decision',
                                 gpu=True, error=f'card busy: {e}'))
        raise
    import osa.segment as seg
    segmenter = os.environ.get('HITCH_SEGMENTER', 'mirage')   # measured 2 Jan: SAM 3's video model does not fit a 12 GB
    if segmenter == 'mirage':                                 # card on a scene with many objects; Mirage (CPU, 22 MB) does
        from hitch.smith import segment_mirage
        seg.sam3 = sam3_under_keeper(k, segment_mirage.mirage_segment, run_dir, tenant='colmap', mb=0, need='cpu',
                                     extra={'segmenter': 'mirage'})
    else:
        seg.sam3 = sam3_under_keeper(k, seg.sam3, run_dir, extra={'segmenter': 'sam3'})   # OSA's pipeline calls segment.sam3 through the module
        try:
            from transformers import Sam3VideoProcessor
            chunk_text_prompts(Sam3VideoProcessor, size=PROMPT_CHUNK)
        except Exception:                                     # no transformers here (tests): nothing to chunk
            pass
    from osa.cli import main as osa_main
    if os.environ.get('HITCH_CAMERAS', 'mapanything') != 'colmap':   # the learned observation; colmap is the fallback
        try:
            import osa.cameras as cam
            local = Path('/home/riju279/Documents/code/OpenSceneAnything/weights/map-anything')
            cam.solve = learned_under_keeper(k, cam.solve, run_dir, weights=str(local) if (local / 'config.json').exists() else None)
        except ImportError:                                    # no cameras module here (tests): nothing to wrap
            pass
    t0 = time.time()
    status, error = 'ok', None
    try:
        code = osa_main(inline_config_file(argv, run_dir))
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
