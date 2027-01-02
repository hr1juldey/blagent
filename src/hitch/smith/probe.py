"""Probe one step alone on an existing run folder, by lever; never by rerunning the pipeline (owner, 2 Jan 2027:
"we cannot loop like this every time just because one step fails"). Eight church attempts on 2 Jan each redid cameras
and two model calls to learn one thing about SAM 3; this module makes that one row per lever, about two minutes each.

The ladder (in order, stop at the first ok): allocator (PYTORCH_CUDA_ALLOC_CONF), half-frames, six-prompts (the
vocabulary in chunks of 6 on the same session), cpu (CUDA_VISIBLE_DEVICES empty). Each lever runs in a child
process (the environment must be set before torch loads) through pipeline.sam3_under_keeper, which writes the
observe.sam3 ledger row with the lever in its readings. The lever that worked is written to <run>/sam3_lever.json
and printed with the environment a full run needs (the pipeline process must be started with it).

Usage (OSA's venv, PYTHONPATH=blagent/src):
  python -m hitch.smith.probe sam3 <run folder> [--levers allocator,half-frames,six-prompts,cpu]
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from hitch.smith import ledger

LEVERS = ('allocator', 'half-frames', 'six-prompts', 'cpu')


def env_for(lever: str) -> dict:
    e = {'PYTORCH_CUDA_ALLOC_CONF': 'expandable_segments:True', 'OMP_NUM_THREADS': '8', 'PROBE_LEVER': lever}
    if lever == 'cpu':
        e['CUDA_VISIBLE_DEVICES'] = ''
    return e


def limits_for(lever: str):
    """(share of the registered frames, prompt chunk)"""
    return {'allocator': (1.0, 6), 'half-frames': (0.5, 6), 'six-prompts': (0.5, 6), 'cpu': (1.0, 6)}[lever]


def vocabulary(run_dir: Path):
    """OSA's vocabulary reply: the agent/*/response.md holding a fenced JSON with 'prompts'."""
    for p in sorted((Path(run_dir) / 'agent').glob('*/response.md')):
        t = p.read_text()
        if '"prompts"' in t and '```json' in t:
            try:
                return json.loads(t.split('```json')[1].split('```')[0])['prompts']
            except (json.JSONDecodeError, KeyError, IndexError):
                continue
    raise FileNotFoundError(f'no vocabulary reply under {run_dir / "agent"}')


def ladder(run_dir: Path, run_lever, levers=LEVERS, log=print):
    """run_lever(lever) -> 'ok' | 'failed'. Stops at the first ok; records it. Returns the lever or None."""
    run_dir = Path(run_dir)
    for i, lever in enumerate(levers, start=1):
        log(f'[probe] lever {i}/{len(levers)}: {lever}')
        status = run_lever(lever)
        if status == 'ok':
            (run_dir / 'sam3_lever.json').write_text(json.dumps({'lever': lever, 'env': env_for(lever)}, indent=1))
            log(f'[probe] {lever} fits')
            return lever
    (run_dir / 'sam3_lever.json').write_text(json.dumps({'lever': None, 'env': {}}, indent=1))
    log('[probe] no lever fits: needs-decision')
    return None


def child(run_dir: Path, lever: str) -> int:
    """Runs SAM 3 alone on the run's cameras and vocabulary under the keeper, with the lever's limits."""
    sys.path.insert(0, '/home/riju279/Documents/code/OpenSceneAnything/src')
    from hitch.smith import card, pipeline
    import osa.segment as seg
    share, chunk = limits_for(lever)
    cams = json.loads((Path(run_dir) / 'cameras.json').read_text())
    views = cams.get('views', [])
    cams['views'] = views[:max(1, int(round(len(views) * share)))]
    prompts = vocabulary(run_dir)
    try:
        from transformers import Sam3VideoProcessor
        pipeline.chunk_text_prompts(Sam3VideoProcessor, size=chunk)
    except Exception:
        pass
    k = card.KEEPER
    seg.sam3 = pipeline.sam3_under_keeper(k, seg.sam3, run_dir, attempt=LEVERS.index(lever) + 1,
                                          extra={'lever': lever, 'prompt_chunk': chunk, 'frame_share': share})
    try:
        seg.sam3(run_dir, cams, prompts)
        return 0
    except Exception:
        return 1


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if len(argv) >= 3 and argv[0] == '_child':
        return child(Path(argv[1]), argv[2])
    ap_levers = LEVERS
    if '--levers' in argv:
        i = argv.index('--levers')
        ap_levers = tuple(argv[i + 1].split(','))
        del argv[i:i + 2]
    if len(argv) != 2 or argv[0] != 'sam3':
        print(__doc__)
        return 2
    run_dir = Path(argv[1]).resolve()
    if not (run_dir / 'cameras.json').exists():
        print(f'no cameras.json under {run_dir}: the run must have its observation step done'); return 2

    def run_lever(lever):
        cmd = [sys.executable, '-m', 'hitch.smith.probe', '_child', str(run_dir), lever]
        p = subprocess.run(cmd, env={**os.environ, **env_for(lever)}, cwd=str(run_dir))
        return 'ok' if p.returncode == 0 else 'failed'

    lever = ladder(run_dir, run_lever, ap_levers)
    if lever:
        print('environment for the full run:')
        for k, v in env_for(lever).items():
            if k != 'PROBE_LEVER':
                print(f'  {k}={v}')
    return 0 if lever else 1


if __name__ == '__main__':
    sys.exit(main())
