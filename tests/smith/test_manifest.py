"""R2: one capability manifest per part (src/hitch/smith/capabilities/<part>.json) pinned to the registry (parts.PARTS:
the same ids, the same needs and opts, every executor resolves to the part's own function), match() ranks parts by
their intent tags, and `run --approve` stops before the build on an item whose identity confidence is under 0.55 (or on
a pending fix): it prints APPROVAL NEEDED and exits 2, the operator answers through the human step, which approves the
listed items; without the flag, or at 0.55 or more (1.0 when the reply gave no conf), the run builds at once."""
import pytest
from hitch.smith import capabilities, parts, steps
from hitch.smith import __main__ as cli

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
FIELDS = 'id title intent_tags inputs preconditions outputs executor validators risk creative_controls failure_modes'.split()
STAIRS_FAILURES = ['EXACT drops POINT attributes off a cutter', 'sx_step unusable on the evaluated mesh',
                   'a plain material slot evaluates empty on a GN object', 'slot cutters make a lattice']


def _project(root, conf):
    """a project whose only item, block, was located with identity confidence `conf` (None: the reply gave none)"""
    p = steps.Project.new(str(root), PHOTO)
    p.spec['camera'] = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
    p.save()
    steps.answer(p, 'room', dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none',
                                 wall_material='plaster'))
    steps.answer(p, 'inventory', dict(objects=[dict(id='block', kind='block', about=[300, 700])]))
    for _ in range(5):                                     # the fixed 2 x 3 tile grid asks inventory six times
        steps.answer(p, 'inventory', dict(objects=[]))
    a = dict(box=[250, 650, 350, 700], on='floor')
    if conf is not None:
        a['conf'] = conf
    steps.answer(p, 'locate:block', a)
    return p


def test_manifests_are_pinned_to_the_registry_and_approve_pauses_before_build(tmp_path, monkeypatch, capsys):
    ms = capabilities.load()
    assert len(ms) == len(parts.PARTS) == 17 and set(ms) == set(parts.PARTS)   # 17 since the roof (27 Dec 2026)
    for name, m in ms.items():
        assert m['id'] == name and all(f in m for f in FIELDS)
        assert m['inputs']['needs'] == parts.PARTS[name]['needs'] and m['inputs']['opts'] == parts.PARTS[name]['opts']
        fn = getattr(parts, m['executor'], None)
        assert callable(fn) and fn is parts.PARTS[name]['fn']            # the executor is the part's own function
        assert m['intent_tags'] and m['preconditions'] and m['outputs'] and m['validators']
    assert ms['stairs']['failure_modes'] == STAIRS_FAILURES
    assert not any(ms[n]['failure_modes'] for n in ms if n != 'stairs')
    assert sum('damage.gates' in v for v in ms['stairs']['validators']) == 7   # count, spread, size, lattice, exposure, brick, chisel
    assert all('projected_box' in ' '.join(ms[n]['validators']) and 'idmap' in ' '.join(ms[n]['validators'])
               for n in ms if n != 'stairs')
    assert [m['id'] for m in capabilities.match('a bucket by the stairs')] == ['bucket', 'stairs']   # a tie, by id
    assert capabilities.match('the stair steps', k=1)[0]['id'] == 'stairs' and capabilities.match('zzz qqq') == []

    built = []
    monkeypatch.setattr(cli, 'do_build',
                        lambda p, library=None, samples=32: (built.append(p.root), p.d.__setitem__('done', True)))
    p = _project(tmp_path / 'low', 0.4)
    with pytest.raises(SystemExit) as e:
        cli.run(p, None, None, None, approve=True)
    assert e.value.code == 2 and 'APPROVAL NEEDED: block\n' in capsys.readouterr().out
    assert built == [] and not p.d['done'] and p.d['questions'][0]['q'].startswith('APPROVAL NEEDED: block')
    assert steps.next_card(p)['step'] == 'human'                         # the operator answers through the human step
    steps.human_reply(p, 'ok, it is a crate')
    assert p.d['approved'] == ['block'] and steps.needs_approval(p) == []
    cli.run(p, None, None, None, approve=True)
    assert built == [p.root] and 'done:' in capsys.readouterr().out
    q = _project(tmp_path / 'noflag', 0.4)
    cli.run(q, None, None, None)                                          # without --approve the low conf item builds
    assert built[-1] == q.root
    for conf in (None, 0.55, 0.9):
        r = _project(tmp_path / f'c{conf}', conf)
        assert r.spec['items'][0]['conf'] == (1.0 if conf is None else conf)   # no conf given means 1.0
        cli.run(r, None, None, None, approve=True)
        assert built[-1] == r.root
    s = _project(tmp_path / 'fix', 0.9)
    s.d['fixes']['block'] = dict(pending=True, n=1, code='MISMATCH', msg='x', about=[300, 700])
    s.save()
    assert steps.needs_approval(s) == ['block'] and steps.next_card(s)['step'] == 'fix'
    with pytest.raises(ValueError, match='conf'):
        _project(tmp_path / 'bad', 'sure')                                # conf is a number 0..1 or absent
