"""SKILLS INDEX: the context-management entry point of the skill tree under skills/ (owner, 28 Dec 2026: real-world learnings
packaged so they are LOADABLE AT THE RIGHT MOMENT, indexed and searchable, and their gates CODE-ENFORCED in skill_gates.py).

One canonical home: skills/index.json next to the lessons (skills/materials/*.md). This module reads it and answers three
questions without a side channel (no environment variable, no network, no other file):

  skills.for_task('claim-author')   the minimal ORDERED set of lessons for a stage, each with its file, gate ids and line count,
                                     plus a hint text (<= 600 chars) a model card or an agent turn can inject as is
  skills.for_task(['bump', 'denoiser'])   ... or for free tags: every lesson whose triggers, title or when_to_load match,
                                     ranked by matches (then by lesson order), at most `limit`
  skills.load('bump-physics')       the lesson's markdown text (numbered rules, each with its number and unit, the fault it
                                     prevents, the gate id that enforces it and how to apply it)
  skills.search('periodic curtains')  ranked lesson ids by a text match over id, title, triggers, when_to_load and the body
  skills.lesson_for_gate('G_BUMP_SLOPE')   the lesson a failing gate row names (skill_gates.GATES[id]['lesson'] must exist)

Documented call for the harness (wiring into models.py's cards is deferred: nothing in models.py or matclaim.py changes):

    from blagent.smith import skills, skill_gates
    card = skills.for_task('claim-author')            # {'stage', 'lessons': [{id, title, file, gates, lines}], 'hint', 'chars'}
    body = skills.load(card['lessons'][0]['id'])      # the rules themselves
    rows = skill_gates.run_claim(claim, scene)        # the gates that can fail
    print(skill_gates.line(rows))                     # '3 gate findings: G_BUMP_SLOPE 1, ...'
    lesson = skills.lesson_for_gate(rows[0]['gate'])  # the lesson to load for the first failure

Every threshold lives in skill_gates.py as a module constant; the lessons cite the constant and the gate id, never a
number of their own that the code does not know (tests/smith/test_skill_gates.py keeps the two in step).
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[3]          # src/blagent/smith/skills.py -> the repo root
INDEX = ROOT / 'skills' / 'index.json'
HINT_MAX_CHARS = 600
DEFAULT_LIMIT = 5
_INDEX = None


def index():
    """the parsed index.json (read once per process; the file is the truth)"""
    global _INDEX
    if _INDEX is None:
        _INDEX = json.loads(INDEX.read_text())
    return _INDEX


def reload():
    global _INDEX
    _INDEX = None
    return index()


def lessons():
    """[{id, title, file, triggers, when_to_load, gates, ...}] in lesson order"""
    return index()['lessons']


def ids():
    return [l['id'] for l in lessons()]


def lesson(lid):
    """one lesson's index entry"""
    for l in lessons():
        if l['id'] == lid:
            return l
    raise KeyError(f'{lid!r} is not a lesson; the lessons are {ids()}')


def path(lid):
    """the lesson file's path (inside the repo: skills/materials/<file>)"""
    return ROOT / index().get('root', 'skills/materials') / lesson(lid)['file']


def load(lid):
    """the lesson's markdown text"""
    return path(lid).read_text()


def gates_of(lid):
    return list(lesson(lid).get('gates') or [])


def lesson_for_gate(gate_id):
    """the lesson a gate's row names: the index entry whose gates include it (the gate's own GATES[...]['lesson'] must agree;
    test_skill_gates keeps them in step)"""
    for l in lessons():
        if gate_id in (l.get('gates') or []):
            return l['id']
    raise KeyError(f'{gate_id!r} is taught by no lesson in {INDEX}')


def stages():
    return dict(index()['stages'])


def _words(s):
    return set(re.findall(r'[a-z0-9_]+', str(s).lower()))


def _score(l, q):
    """how many query words hit the lesson's id, title, triggers and when_to_load (a hit on a trigger counts double)"""
    qw = _words(q)
    if not qw:
        return 0
    trig = _words(' '.join(l.get('triggers') or []))
    rest = _words(' '.join([l['id'], l.get('title', ''), l.get('when_to_load', '')]))
    return 2 * len(qw & trig) + len(qw & rest)


def for_task(kind_or_tags, limit=DEFAULT_LIMIT):
    """the lessons to load for a stage name ('claim-author', 'weathering', 'lighting', 'qa-render', 'geometry',
    'shader-compile', 'stone', 'timber' ...) or for free tags (a string of words, or a list of them).
    -> {'stage', 'lessons': [{id, title, file, gates, lines}], 'hint', 'chars'}: ordered, at most `limit`, nothing else
    needed to apply them (the hint states the rules in one line each, the bodies carry the numbers)"""
    st = stages()
    key = str(kind_or_tags).strip().lower().replace(' ', '-').replace('_', '-')
    if isinstance(kind_or_tags, str) and key in st:
        order = st[key]
        stage = key
    elif isinstance(kind_or_tags, str) and key in st.get('aliases', {}):
        stage = st['aliases'][key]
        order = st[stage]
    else:
        q = kind_or_tags if isinstance(kind_or_tags, str) else ' '.join(map(str, kind_or_tags))
        rank = sorted(((l['id'], _score(l, q)) for l in lessons()), key=lambda x: -x[1])     # stable: ties keep lesson order
        stage = 'tags'
        order = [lid for lid, s in rank if s > 0]
    out, chars = [], 0
    for lid in order[:limit]:
        l = lesson(lid)
        out.append(dict(id=lid, title=l['title'], file=l['file'], gates=list(l.get('gates') or []), lines=len(load(lid).splitlines())))
    hint = index().get('hints', {}).get(stage, '')
    return dict(stage=stage, lessons=out, hint=hint, chars=sum(len(load(x['id'])) for x in out))


def search(query, limit=DEFAULT_LIMIT):
    """ranked lesson ids for a free-text query over the index fields AND the lesson bodies (a trigger hit outranks a body hit)"""
    q = _words(query)
    if not q:
        return []
    scored = []
    for l in lessons():
        body = _words(load(l['id']))
        scored.append((len(q & body) + 10 * _score(l, ' '.join(q)), l['id']))
    return [lid for s, lid in sorted(scored, key=lambda x: (-x[0], ids().index(x[1]))) if s > 0][:limit]


def hint(stage):
    return index().get('hints', {}).get(stage, '')
