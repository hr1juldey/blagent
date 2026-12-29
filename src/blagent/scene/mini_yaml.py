"""A reader for the small YAML the conditions and recipe files use (Blender's own Python has no PyYAML).

Supported: `key: value`, nested maps by two-space indent, lists with `- item`, flow maps `{a: 1, b: [1, 2]}`, flow lists,
`#` comments, scalars as int, float, bool, null or text. Nothing else: keep the files this simple on purpose, so a smaller
model can read and write them without a library.
"""
import re


def _scalar(s):
    s = s.strip()
    if s in ('null', '~', ''): return None
    if s in ('true', 'True'): return True
    if s in ('false', 'False'): return False
    try:
        return int(s) if re.fullmatch(r'[-+]?\d+', s) else float(s)
    except ValueError:
        return s.strip('"\'')


def _flow(s):
    s = s.strip()
    if s.startswith('{'):
        out, body = {}, s[1:s.rindex('}')]
        for part in _split(body):
            k, v = part.split(':', 1); out[k.strip()] = _flow(v)
        return out
    if s.startswith('['):
        return [_flow(p) for p in _split(s[1:s.rindex(']')])] if s[1:-1].strip() else []
    return _scalar(s)


def _split(s):
    """Split on commas that are not inside brackets or quotes."""
    parts, depth, cur, q = [], 0, '', None
    for ch in s:
        if q: cur += ch; q = None if ch == q else q; continue
        if ch in '"\'': q = ch; cur += ch; continue
        if ch in '[{': depth += 1
        if ch in ']}': depth -= 1
        if ch == ',' and depth == 0: parts.append(cur); cur = ''
        else: cur += ch
    if cur.strip(): parts.append(cur)
    return parts


def _strip_comment(line):
    out, q = '', None
    for ch in line:
        if q: out += ch; q = None if ch == q else q; continue
        if ch in '"\'': q = ch; out += ch; continue
        if ch == '#': break
        out += ch
    return out.rstrip()


def loads(text):
    lines = [(len(l) - len(l.lstrip(' ')), _strip_comment(l).strip()) for l in text.splitlines() if _strip_comment(l).strip()]
    pos = [0]

    def parse(indent):
        if pos[0] >= len(lines): return None
        is_list = lines[pos[0]][1].startswith('- ')
        out = [] if is_list else {}
        while pos[0] < len(lines):
            ind, body = lines[pos[0]]
            if ind < indent: break
            if ind > indent: raise ValueError(f'unexpected indent at: {body}')
            if is_list:
                item = body[2:]
                if ':' in item and not item.startswith(('{', '[')) and not item.startswith('"'):
                    # a list of maps: "- name: x" -> map with the first key on this line, the rest nested
                    d = {}
                    k, v = item.split(':', 1); d[k.strip()] = _flow(v)
                    pos[0] += 1
                    if pos[0] < len(lines) and lines[pos[0]][0] > ind:
                        d.update(parse(lines[pos[0]][0]))
                    out.append(d)
                else:
                    out.append(_flow(item)); pos[0] += 1
            else:
                k, v = body.split(':', 1); k = k.strip(); v = v.strip()
                pos[0] += 1
                if v: out[k] = _flow(v)
                elif pos[0] < len(lines) and lines[pos[0]][0] > ind:
                    out[k] = parse(lines[pos[0]][0])
                else:
                    out[k] = None
        return out
    return parse(lines[0][0]) if lines else {}
