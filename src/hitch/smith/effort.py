"""Reasoning effort per step kind (owner, 2 Jan 2027: "make the reasoning effort dynamic ... so that we don't over
reason or under reason"). One table, used by every caller of a local model (the smith's backends, the measure
script, the walker). A step names its kind; the effort follows from the kind and from the step's own checks:
a failed check escalates one level, a clean pass stays. Nothing here talks to a model.

Levels, lowest to highest: 'off' (thinking disabled), 'low', 'medium', 'high'. A model that has no thinking
toggle gets the effort string only; a model that has no effort setting gets the toggle only (see request_extra).
"""
KINDS = {
    # kind: (start level, max level, max_tokens, why)
    'extract':   ('off',    'low',   4000, 'a manifest, a table, a summary: the answer is in the material'),
    'author':    ('low',    'medium', 6000, 'one bounded generator from a brief: a little thought, then code'),
    'measure':   ('off',    'low',   2000, 'a number read from a file or a render: no deliberation'),
    'judge':     ('medium', 'high',  3000, 'a comparison with a verdict: must weigh two renders'),
    'plan':      ('high',   'high',  5000, 'the owner planning components and briefs: the unbounded task'),
    'revise':    ('high',   'high',  5000, 'the owner listing defects and choosing the next revision'),
    'debug':     ('high',   'high',  6000, 'a failing build or a wrong number: find the cause'),
}
LEVELS = ['off', 'low', 'medium', 'high']


def effort_for(kind, failed_checks=0):
    """The level a step starts at and the level it may reach. failed_checks: how many of the step's own checks
    (format, contract, parse) it has failed so far; each failure moves one level up, never past the kind's max."""
    if kind not in KINDS:
        raise KeyError(f'unknown step kind {kind!r}; known: {sorted(KINDS)}')
    start, cap, max_tokens, why = KINDS[kind]
    i = min(LEVELS.index(start) + max(0, int(failed_checks)), LEVELS.index(cap))
    return LEVELS[i], max_tokens, why


def request_extra(kind, failed_checks=0, model_has_toggle=True, model_has_effort=True):
    """The request fields for the level: the OpenAI-compatible body extras a caller merges in."""
    level, max_tokens, why = effort_for(kind, failed_checks)
    extra = {'max_tokens': max_tokens}
    if model_has_toggle:
        extra['chat_template_kwargs'] = {'enable_thinking': level != 'off'}
    if model_has_effort and level != 'off':
        extra['reasoning_effort'] = level
    return extra


def escalate(kind, failed_checks):
    """True when another attempt is allowed at the next level (the step's checks failed again)."""
    level, _, _ = effort_for(kind, failed_checks)
    cap = KINDS[kind][1]
    return LEVELS.index(level) < LEVELS.index(cap)
