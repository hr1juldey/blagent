"""Capability manifests: one JSON per part in capabilities/ naming what the part needs, what it builds, which
validators judge it, its risk, what the reply may choose and how it fails, so a card can list parts by intent (match)
and an operator reads a part's contract without the code. The registry is the truth: every file carries its part's
needs and opts verbatim and tests/smith/test_manifest.py pins the files to parts.PARTS; failure_modes are filled from
the PITFALLS lines that name the part (G2), today the stairs' four."""
import json
import os
import re

DIR = os.path.join(os.path.dirname(__file__), 'capabilities')
FIELDS = ('id', 'title', 'intent_tags', 'inputs', 'preconditions', 'outputs', 'executor', 'validators', 'risk',
          'creative_controls', 'failure_modes')
_CACHE = None


def load():
    """{part id: manifest} read from capabilities/*.json, once per process (the files are package data)"""
    global _CACHE
    if _CACHE is None:
        _CACHE = {}
        for fn in sorted(os.listdir(DIR)):
            if not fn.endswith('.json'):
                continue
            with open(os.path.join(DIR, fn), encoding='utf-8') as stream:
                m = json.load(stream)
            missing = [f for f in FIELDS if f not in m]
            if missing:
                raise ValueError(f'capabilities/{fn}: manifest {m.get("id")!r} lacks {missing}')
            _CACHE[m['id']] = m
    return dict(_CACHE)


def _words(text):
    return re.findall(r'[a-z0-9_]+', text.lower())


def match(text, k=3, manifests=None):
    """the k manifests whose intent_tags occur in `text`, most tags first (ties by id), each carrying its score: a tag
    of several words counts when all its words are in the text. Simple token overlap, no stemming."""
    words = set(_words(text))
    scored = []
    for m in (load() if manifests is None else manifests).values():
        s = sum(1 for tag in m['intent_tags'] if set(_words(tag)) <= words)
        if s:
            scored.append((-s, m['id'], m))
    return [dict(m, score=-s) for s, _, m in sorted(scored, key=lambda t: t[:2])[:k]]
