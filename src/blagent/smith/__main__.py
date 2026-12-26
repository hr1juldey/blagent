"""python -m blagent.smith <cmd> PROJECT ...
  new PROJECT photo.jpg           start
  next PROJECT                    show the one open question (card + image path)
  answer PROJECT 'JSON'           reply to it (use @file.json to read a file)
  human PROJECT "words"           answer a question the model asked
  build PROJECT [--library x.blend]
  say PROJECT "words" --url U --model M     change the scene by talking
  run PROJECT --url U --model M [--blind] [--eyes-url U --eyes-model M] [--approve]   (--approve: stop before the
      build while an item's identity confidence is under 0.55 or a fix is pending: prints APPROVAL NEEDED and exits 2,
      the operator answers through `next` / `human` and runs again)
      or run PROJECT --backend openai:URL:MODEL[:KEY_ENV] | cli:COMMAND | blind   (KEY_ENV NAMES an environment
      variable holding the key, never the key itself; the CLI agent reads the crop with its own file tool;
      blind = the expert clicks from examples/reference_answers.py: no model, no human)
  run [...] --benchmark [--repeats N]   the six case benchmark (F4) runs before the project's first card and must
      pass every case every repeat (N, default 1); else the run stops with the failures printed; the record is
      out/smith/benchmark/<backend>.json (the cards' crops under crops/)
  new / run [...] --calib F,VPX,VPY,H   the fixed camera (focal px, vanishing point px, camera height m);
      w and h come from the photo, so no calibrate card is asked (the staircase: 850,325,390,1.35)
  damage [--seed N]                the photo flight's plaster fall stats and gate list (D4)
  shots PROJECT [hero,nosing,cloth,door] [--samples N]
      the hero stills of a built project: full_build's coloured scene, motivated light, one fitted camera per beat,
      every frame measured (fill, mean, range, clip) and gated -> PROJECT/shots/shot_<beat>.png, shots.json, shots.blend
"""
import argparse, json, os, re, sys
from blagent.smith import steps
from blagent.smith.models import CLI, Expert, OpenAI, parse


def calibrate(p, text):
    """--calib F,VPX,VPY,H: the operator's fixed camera, so the calibrate card is never asked.
    w and h are read from the photo itself (PIL); no model is involved."""
    from PIL import Image
    try:
        f, vx, vy, height = (float(x) for x in text.split(','))
    except ValueError:
        sys.exit(f'--calib wants F,VPX,VPY,H (four numbers), got {text!r}')
    w, h = Image.open(p.d['photo']).size
    p.spec['camera'] = dict(w=w, h=h, f=f, vx=vx, vy=vy, height=height)
    p.save()
    return p.spec['camera']


def backends(a):
    """brain, eyes (eyes = the model that reads the image cards) for say / run.
    --backend openai:URL:MODEL[:KEY_ENV]  any OpenAI compatible server; KEY_ENV NAMES an environment variable holding
                                           the key (a missing variable is an error; the key never enters the command line)
    --backend cli:COMMAND                 a coding agent CLI under its own login (F1); vision True: run() sends it the
                                           image cards and the agent loads the crop with its own file tool
    --backend blind                       the no model exam: models.Expert answers every card from the expert clicks
                                           in examples/reference_answers.py (--blind alone stays: a text-only model,
                                           the human types the image cards)
    no --backend: the --url / --model / --blind / --eyes-url / --eyes-model flags, as before."""
    if not a.backend:
        brain = OpenAI(a.url, a.model, vision=not a.blind)
        eyes = OpenAI(a.eyes_url or a.url, a.eyes_model) if a.eyes_model else brain
        return brain, eyes
    kind, _, rest = a.backend.partition(':')
    if kind == 'blind':
        brain = Expert()                   # F3: the exam runs with no model and no human; vision False, blind True
        return brain, brain
    if kind == 'cli':
        if not rest.strip():
            sys.exit('--backend cli:COMMAND wants the command to run')
        brain = CLI(rest)
        brain.vision = True
        return brain, brain
    if kind == 'openai':
        # the URL carries its http:// scheme (so its own colons are unambiguous); MODEL may carry an Ollama style tag
        m = re.fullmatch(r'(https?://[^\s/:]+(?::\d+)?(?:/[^\s:]*)*):(.+)', rest)
        if not m:
            sys.exit(f'--backend openai wants URL:MODEL[:KEY_ENV] with the URL as http(s)://..., got {rest!r}')
        url, model, key = m.group(1), m.group(2), 'none'
        k = re.fullmatch(r'(.+):([A-Z_][A-Z0-9_]*)', model)      # a trailing ENV_NAME is the key's variable
        if k:
            model, name = k.group(1), k.group(2)
            if name not in os.environ:
                sys.exit(f'--backend: environment variable {name} is not set (it must hold the key; '
                         'the key itself never goes on the command line)')
            key = os.environ[name]
        brain = OpenAI(url, model, key=key)
        return brain, brain
    sys.exit(f'--backend wants openai:URL:MODEL[:KEY_ENV], cli:COMMAND or blind, got {a.backend!r}')


def show(c, p):
    print(f'STEP {c["step"]}')
    print(c['text'])
    if c['image']:
        print('IMAGE:', c['image'])


def caller(c, brain, eyes):
    """the callable that answers card c: the image model for an image card, the brain for a text card, the human on
    stdin for an image card when the model has neither vision nor the blind expert's clicks (R5: run and the recovery
    both ask through it)"""
    model = eyes if c['image'] else brain
    if c['image'] and not model.vision and not getattr(model, 'blind', False):   # a text-only model: the human reads the crop
        human = input(c['text'] + f'\nLook at {c["image"]} and type the JSON\n> ')
        return lambda *_: parse(human)
    return model


RECOVER_MODEL = None      # R5: run() sets the backend that answers the fix cards (card, error) -> reply; None: no recovery


def do_build(p, library=None, samples=32):
    from blagent.smith import build
    rep = build.full_build(p.spec, p.d['photo'], p.root, library, samples, recover=True)   # R3: the walls are read
    if RECOVER_MODEL is not None:                    # R5: the fix cards, one per failure class, then the fixed build
        from blagent.smith import recover
        rep = recover.run(p, rep, RECOVER_MODEL, lambda: build.full_build(p.spec, p.d['photo'], p.root, library, samples, recover=True))
    steps.after_build(p, rep)       # also saves spec['last_colors'] for live edits
    s = rep['scores']
    print(f'built {rep["objects"]} items; mean overlap {sum(s.values()) / max(len(s), 1):.2f}; '
          f'{len(rep["findings"])} findings; {len(rep["errors"])} errors; edge_f1 {rep["compare"]["edge_f1"]:.4f}; '
          f'{sum(rep["seconds"].values()):.0f} s (render {rep["seconds"]["render"]} s)')
    for f in rep['findings']:
        print(f'  {f["id"]}: {f["code"]} {f["msg"]}')
    if rep.get('wall_line'):                                          # R3: the side walls against the photo
        print(rep['wall_line'])
        for side, v in rep['wall_moves'].items():
            print(f'  moved {side} for this build: x {v["lines"][0]["x_model"]:+.3f} -> {v["x"]:+.3f} '
                  f'(conf {v["conf"]:.2f}); room_m[{side}_adjusted] keeps the clicked value')
    print(rep.get('feature_line', 'features: none'))                  # R4: the room's features, derived and given
    if rep.get('wear_line'):                                          # R7: the walls' wear, read once and spent
        print(rep['wear_line'])
    print(rep.get('gate_line', 'gates: none (no gate ran)'))          # report only (R1): the geometry gate's rows
    for g in rep.get('gates', []):
        print(f'  {g["item"]}: {g["code"]} {g["value"]:.3f} m against {g["against"]} [{g["source"]}]')
    if rep.get('fixes') is not None:                                  # R5: every fix with its before and after
        from blagent.smith import recover
        print(recover.line(rep['fixes']) + f' ({rep.get("rebuilds", 0)} rebuild(s), the gate on the analytic boxes)')
        for fx in rep['fixes']:
            print(f'  {fx["card"]}: reply {json.dumps(fx["reply"])[:90] if fx["reply"] is not None else "none (default)"} '
                  f'-> {json.dumps(fx["edit"], default=str)[:110]} [{fx["outcome"]}; pairs {fx["before"]} -> {fx["after"]}]')
    for g in p.d.get('gave_up', []):                                   # F6: exhausted fix rounds are printed, never silent
        print(f'  GAVE UP on {g["id"]} after {g["rounds"]} fix rounds, it needs the human: {g["code"]} {g["msg"]}')
    for q in rep.get('questions', []) + rep.get('feature_questions', []):   # R3 / R4: the harness's own questions
        steps.ask(p, q)
        print(f'  QUESTION queued for the human ({q.get("wall") or q.get("feature")}): {q["q"]}')
    print('wrote', os.path.join(p.root, 'render.png'), 'scene.blend and', rep['compare_image'])


def apply_ops(p, ops):
    items = {i['id']: i for i in p.spec['items']}
    for o in ops:
        it = items.get(o.get('id'))
        if not it and o.get('id') not in ('floor', 'ceiling', 'left_wall', 'right_wall', 'back_wall', 'front_wall'):
            raise ValueError(f'no item {o.get("id")!r}')
        op = o['op']
        if op == 'color':
            p.spec.setdefault('colors', {})[o['id']] = [[max(0, min(1, c)) ** 2.2 for c in o['rgb']]]
            continue
        if not it:
            raise ValueError('room surfaces only support color')
        shift = lambda q, dx, dy: [q[0] + dx, q[1] + dy]
        if op == 'move':
            dx, dy = o.get('dx_px', 0), o.get('dy_px', 0)
            for k in ('box', 'first_step_box'):
                if k in it:
                    it[k] = shift(it[k][:2], dx, dy) + shift(it[k][2:], dx, dy)
            for k in ('top_left', 'top_right'):
                if k in it:
                    it[k] = shift(it[k], dx, dy)
            if 'bottom' in it:
                it['bottom'] += dy
            if 'points' in it:
                it['points'] = [shift(q, dx, dy) for q in it['points']]
        elif op == 'scale':
            f = float(o['factor'])
            if 'box' in it:
                a, b, c, d = it['box']
                m = (a + c) / 2                      # grow around the base centre
                it['box'] = [m - (m - a) * f, d - (d - b) * f, m + (c - m) * f, d]
            elif 'thick' in it:
                it['thick'] *= f
            elif 'bottom' in it:
                it['bottom'] = it['top_left'][1] + (it['bottom'] - it['top_left'][1]) * f
            else:
                raise ValueError('this item cannot be scaled; move its points instead')
        elif op == 'material':
            it['material'] = o['name']
        elif op == 'nearer':
            it['nudge'] = it.get('nudge', 0) - float(o['metres'])
        elif op == 'delete':
            p.spec['items'].remove(it)
            for other in p.spec['items']:
                if other.get('on') == it['id']:
                    other['on'] = 'floor'
        else:
            raise ValueError(f'unknown op {op!r}')
    p.save()


def say(p, text, model):
    mats = 'plaster concrete plastic metal wood fabric fabric_print wallpaper'
    card = dict(text=steps.SAY.format(items=', '.join(i['id'] for i in p.spec['items']), text=text, mats=mats),
                image=None)
    err = None
    for _ in range(3):
        try:
            r = model(card, err)
            if 'ask_human' in r:
                return r['ask_human']
            backup = json.dumps(p.d)
            try:
                apply_ops(p, r['ops'])
            except Exception:
                p.d = json.loads(backup); raise
            return f'applied {len(r["ops"])} change(s)'
        except (ValueError, KeyError, TypeError) as e:
            err = str(e)
    return 'I could not do that. Can you name the object and the change?'


def run(p, brain, eyes, library, approve=False):
    err, tries = None, 0
    while True:
        c = steps.with_notes(p, steps.next_card(p))
        if c['step'] == 'human':
            steps.human_reply(p, input(c['text'] + '\n> '))
            continue
        if c['step'] == 'build':
            if p.d['done']:
                return print('done:', p.root)
            if approve and steps.needs_approval(p):        # R2: the operator's pause before the build
                print(steps.request_approval(p))
                sys.exit(2)
            global RECOVER_MODEL
            RECOVER_MODEL = RECOVER_MODEL or (lambda card, err: caller(card, brain, eyes)(card, err))   # R5: the recovery
            do_build(p, library)
            continue
        call = caller(c, brain, eyes)
        try:
            steps.answer(p, c['step'], call(c, err))
            print('ok', c['step'])
            err, tries = None, 0
        except (ValueError, KeyError, TypeError, StopIteration) as e:
            # R4b: the reason is never empty (a bare StopIteration's str is ''; a KeyError names its key only)
            err = (f'missing field {e}' if isinstance(e, KeyError) else str(e)) \
                or f'{type(e).__name__}: the reply was refused without a reason'
            tries += 1
            print('rejected', c['step'], err)
            if tries >= 3:
                p.d['questions'].append(dict(step=c['step'], q=f'I failed 3 times ({err}). Help me?'))
                p.save(); err, tries = None, 0


def main():
    ap = argparse.ArgumentParser(prog='python -m blagent.smith', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices='new next answer human build say run check damage shots'.split())
    ap.add_argument('project', nargs='?')
    ap.add_argument('arg', nargs='?')
    ap.add_argument('--url', default='http://localhost:11434/v1')
    ap.add_argument('--model', default='local')
    ap.add_argument('--blind', action='store_true', help='model has no usable vision')
    ap.add_argument('--approve', action='store_true',
                    help='run: stop before the build on an item with conf under 0.55 or a pending fix (exit 2)')
    ap.add_argument('--eyes-url'), ap.add_argument('--eyes-model')
    ap.add_argument('--library'), ap.add_argument('--samples', type=int, default=32)
    ap.add_argument('--seed', type=int, default=1, help='damage: the plaster fall layout seed')
    ap.add_argument('--calib', help='new / run: the fixed camera F,VPX,VPY,H (focal px, vanishing point px, height m); '
                    'w and h come from the photo, so no calibrate card is asked')
    ap.add_argument('--backend', help='run / say: openai:URL:MODEL[:KEY_ENV] (KEY_ENV names the environment variable '
                    'holding the key), cli:COMMAND (a coding agent CLI; it reads the crop with its own file tool) or '
                    'blind (the expert clicks: no model, no human)')
    ap.add_argument('--repeats', type=int, default=1, help='run --benchmark: repeats per case (default 1)')
    ap.add_argument('--benchmark', action='store_true',
                    help='run: the six case benchmark (F4) first; it must pass every case every repeat, else the '
                         'run stops (exit 1) with the failures printed and recorded under out/smith/benchmark/')
    a = ap.parse_args()
    if a.cmd == 'check':
        from blagent.smith.check import check
        sys.exit(check())
    if a.cmd == 'damage':                                 # no project: the photo flight is damage.PHOTO
        from blagent.smith.damage import fall_stats, gates
        s = fall_stats(a.seed, reset=True)
        for key, val in s.items(): print(f'{key} {val}')
        print('gates', gates(s) or 'pass')
        return
    if a.cmd == 'new':
        p = steps.Project.new(a.project, a.arg)
        if a.calib:
            calibrate(p, a.calib)
            return print(f'created {a.project} with the fixed camera {a.calib} on the {p.d["w"]}x{p.d["h"]} photo')
        return print('created', a.project)
    p = steps.Project(a.project)
    if a.calib and a.cmd == 'run':
        calibrate(p, a.calib)
        print(f'fixed camera {a.calib} on the {p.d["w"]}x{p.d["h"]} photo')
    brain, eyes = backends(a)
    if a.cmd == 'next':
        show(steps.with_notes(p, steps.next_card(p)), p)
    elif a.cmd == 'answer':
        text = open(a.arg[1:]).read() if a.arg.startswith('@') else a.arg
        try:
            steps.answer(p, steps.next_card(p)['step'], parse(text))
            left = len([t for t in p.d['todo'] if not any(i['id'] == t['id'] for i in p.spec['items'])])
            print(f'accepted. photo parts scanned {p.d["tile"]}/6; objects still to point at: {left}')
        except (ValueError, KeyError, TypeError, StopIteration) as e:
            sys.exit(f'REJECTED: {str(e) or type(e).__name__}')      # R4b: never a silent rejection
    elif a.cmd == 'human':
        steps.human_reply(p, a.arg)
    elif a.cmd == 'build':
        do_build(p, a.library, a.samples)
    elif a.cmd == 'shots':                                          # the hero stills, measured (smith/shots.py)
        from blagent.smith import shots as _shots
        out = _shots.render_shots(p, os.path.join(p.root, 'shots'), samples=max(a.samples, 16),
                                  only=[s for s in (a.arg or '').split(',') if s])
        print(f"{out['passed']} of {out['beats']} hero shots pass the gate; {os.path.join(p.root, 'shots', 'shots.json')}")
    elif a.cmd == 'say':
        print(say(p, a.arg, brain))
    elif a.cmd == 'run':
        if a.benchmark:
            from blagent.smith import benchmark
            if a.repeats < 1:
                sys.exit('--repeats wants 1 or more')
            rep = benchmark.run(brain, a.repeats, eyes=eyes, photo=p.d['photo'])
            n = rep['repeats'] * len(rep['cases'])
            print(f'benchmark {rep["backend"]}: {len(rep["cases"])} cases x {rep["repeats"]} repeats, '
                  f'{n - len(rep["failures"])} passed, {len(rep["failures"])} failures, {rep["seconds"]} s; '
                  f'record {rep["path"]}')
            for cid, s in rep['per_case'].items():
                print(f'  {cid}: {s["passed"]}/{s["runs"]}')
            for f in rep['failures']:
                print(f'  FAILED {f["case"]} repeat {f["repeat"]}: {f["reason"]}')
            if not rep['passed']:
                print('benchmark failed: the run stops before the first card')
                sys.exit(1)
        run(p, brain, eyes, a.library, a.approve)


if __name__ == '__main__':
    main()
