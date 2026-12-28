"""The room's housekeeping standard (the harness keeps its own context in files, so nothing rots with a session):
1. every change is a claim in claims.jsonl FIRST, applied from the file, never from a conversation;
2. every Blender-side snippet is self-contained: its own imports and paths, no name from an earlier call;
3. after every apply the scene is filed by rule (organize) and audited: a part without a claim is loose, a claim without a part is re-applied;
4. state.json is rewritten after every step: counts, vocabulary, focus, the last exchange, so a fresh agent reads the folder and knows the world;
5. the whole scene can be rebuilt from the files alone;
6. check() enforces 1, 2 and 4 (the scene's half of 3 and 5 is Blender-side: audit, rebuild);
7. the focus is a node of the tree; inside a focus the panel, the driver and any engine read and write only that subtree."""
import ast, builtins, json, os, pathlib, re, time

def read_claims(room):
    """claims.jsonl: append-only; every line a claim with an id and an element; ids unique (a repeated id is the same part moved, kept once, the last line wins); a last line
    with "superseded": true retires the claim (the append-only way to take a part back)"""
    p = pathlib.Path(room) / 'claims.jsonl'; out, seen = {}, set()
    if not p.exists(): return []
    for n, line in enumerate(p.read_text().splitlines(), 1):
        if not line.strip(): continue
        try: c = json.loads(line)
        except json.JSONDecodeError as e: raise ValueError(f'claims.jsonl line {n} is not JSON: {e}')
        if 'id' not in c: raise ValueError(f'claims.jsonl line {n} has no id: {line[:80]}')
        if c.get('superseded'): out.pop(c['id'], None); continue
        if 'on' not in c: raise ValueError(f'claims.jsonl line {n} has no element: {line[:80]}')
        seen.add(c['id']); out[c['id']] = dict(c, line=n)
    return list(out.values())

def append_claim(room, claim):
    p = pathlib.Path(room) / 'claims.jsonl'
    with open(p, 'a') as f: f.write(json.dumps(claim) + '\n')

def tree_paths(tree):
    """every node of the tree as a path: House, House/Long wing, House/Long wing/long_wall ..."""
    out = []
    def walk(node, path):
        out.append(path)
        for k, v in node.items(): walk(v, path + '/' + k)
    for root, sub in tree.items():
        out.append(root)
        for asm, masses in sub.items():
            out.append(f'{root}/{asm}')
            for m in masses: out.append(f'{root}/{asm}/{m}')
    return out

def subtree_masses(tree, focus):
    """the masses under a node of the tree ('House' = all; an assembly = its masses; a mass = itself)"""
    for root, sub in tree.items():
        if focus in (root, ''):
            return [m for masses in sub.values() for m in masses]
        for asm, masses in sub.items():
            if focus == f'{root}/{asm}' or focus == asm: return list(masses)
            for m in masses:
                if focus in (f'{root}/{asm}/{m}', m): return [m]
    raise ValueError(f'no node {focus!r} in the tree')

def scope(claims, masses):
    """the claims that sit on those masses (the focus's half of the world)"""
    return [c for c in claims if c['on'].split('/')[0] in masses]

def check_nodes(templates_text, catalog_path=None):
    """PRE-FLIGHT (the owner, 27 Dec: read the nodes' information before building, do not discover sockets by failing): every socket name the
    templates use must exist on its node type in the catalog pulled from Blender (room/node_catalog.json). Associates each `var = _mk(g, 'Type'`
    with the `var.inputs['X']` / `var.outputs['X']` used later in the same function, plus the fixed names inside the helper functions.
    Returns a list of problems; empty means safe to send."""
    import re, json, pathlib
    cat_path = pathlib.Path(catalog_path or pathlib.Path(__file__).parent / 'room' / 'node_catalog.json')
    cat = json.load(open(cat_path)) if cat_path.exists() else {}
    problems = []
    helper_types = {'_cube': 'GeometryNodeMeshCube', '_line': 'GeometryNodeMeshLine', '_inst': 'GeometryNodeInstanceOnPoints', '_math': 'ShaderNodeMath', '_lift': 'GeometryNodeSetPosition', '_xyz': 'ShaderNodeCombineXYZ'}
    # split into functions
    funcs = re.split(r'\n(?=def )', templates_text)
    for f in funcs:
        m = re.match(r'def (\w+)\(', f)
        if not m: continue
        fname = m.group(1)
        types = {m.group(1): m.group(2) for m in re.finditer(r"(\w+) = _mk\(g, '(\w+)'", f)}
        if fname in helper_types and not types:
            types = {'n' if re.search(r"\bn\.inputs\[", f) else 'x': helper_types[fname]}
        for var, typ in types.items():
            if typ not in cat or 'error' in cat[typ]: problems.append(f'{fname}: node type {typ} not in the catalog'); continue
            ins = {i[0] for k in cat[typ].values() for i in k.get('inputs', [])} | {i[1] for k in cat[typ].values() for i in k.get('inputs', [])}; outs = {o[0] for k in cat[typ].values() for o in k.get('outputs', [])} | {o[1] for k in cat[typ].values() for o in k.get('outputs', [])}   # a socket answers to its name or its identifier (the proximity node's target: name Geometry, identifier Target)
            for name in re.findall(r'\b' + re.escape(var) + r"\.inputs\['([^']+)'\]", f):        # the word boundary: a var that ends in another var's name (p in sep) must not answer for it
                if name not in ins: problems.append(f'{fname}: {typ} has no input "{name}" (has {sorted(ins)})')
            for name in re.findall(r'\b' + re.escape(var) + r"\.outputs\['([^']+)'\]", f):
                if name not in outs: problems.append(f'{fname}: {typ} has no output "{name}" (has {sorted(outs)})')
    return problems

def check_snippets(room, order=('apply_snippet.py', 'organize_snippet.py', 'templates_snippet.py', 'housekeeping_snippet.py'), allow=('bpy',)):
    """rule 2: each snippet's loaded names are its own imports, its own definitions, builtins, or the names of the snippets before it in the order"""
    problems, known = [], set(allow); room = pathlib.Path(room)
    for name in order:
        p = room / name
        if not p.exists(): continue
        src = p.read_text()
        try: tree = ast.parse(src)
        except SyntaxError as e: problems.append(f'{name}: syntax error line {e.lineno}: {e.msg}'); continue
        defined = set(dir(builtins)) | {a.asname or a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        defined |= {t.arg for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) for t in n.args.args + n.args.kwonlyargs + n.args.posonlyargs} | {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        defined |= {a.arg for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Lambda)) for a in (n.args.kwarg, n.args.vararg) if a is not None}
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store): defined.add(n.id)
            if isinstance(n, (ast.FunctionDef, ast.Lambda)) and not isinstance(n, ast.FunctionDef): defined |= {t.arg for t in n.args.args}
            if isinstance(n, ast.ExceptHandler) and n.name: defined.add(n.name)
            if isinstance(n, ast.comprehension):
                for t in ast.walk(n.target):
                    if isinstance(t, ast.Name): defined.add(t.id)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in defined and n.id not in known:
                problems.append(f'{name}: line {n.lineno} loads {n.id!r}, which it neither imports nor defines')
        known |= defined
    return problems

def write_state(room, vocabulary=(), last=None):
    """rule 4: the world in one file, for a fresh reader"""
    room = pathlib.Path(room); claims = read_claims(room)
    tree = json.load(open(room / 'tree.json')) if (room / 'tree.json').exists() else {}
    focus = json.load(open(room / 'focus.json')).get('focus', next(iter(tree), 'House')) if (room / 'focus.json').exists() else next(iter(tree), 'House')
    masses = subtree_masses(tree, focus) if tree else []
    by_mass = {}
    for c in scope(claims, masses): by_mass.setdefault(c['on'].split('/')[0], []).append(c['id'])
    state = dict(at=time.strftime('%Y-%m-%d %H:%M:%S'), focus=focus, masses_in_focus=masses, claims_total=len(claims), claims_in_focus=sum(len(v) for v in by_mass.values()),
                 parts_by_mass=by_mass, vocabulary=sorted(vocabulary), last=last, files=sorted(p.name for p in room.iterdir() if p.is_file()))
    (room / 'state.json').write_text(json.dumps(state, indent=1)); return state

def check(room, code=None, vocabulary=()):
    """rules 1, 2 and 4 on the state folder (and the code folder it names: default the package's room/); the scene's half (3, 5) is Blender-side"""
    room = pathlib.Path(room); problems = []; code = pathlib.Path(code) if code else pathlib.Path(__file__).parent / 'room'
    for f in ('model_parts.json', 'tree.json'):
        if not (room / f).exists(): problems.append(f'missing {f}')
    for f in ('room_blender.py', 'room_driver.py', 'apply_snippet.py', 'organize_snippet.py', 'housekeeping_snippet.py'):
        if not (code / f).exists(): problems.append(f'missing code {f}')
    try: claims = read_claims(room)
    except ValueError as e: problems.append(str(e)); claims = []
    problems += check_snippets(code)
    msg, st = room / 'message.json', room / 'state.json'
    if msg.exists():
        if not st.exists() or st.stat().st_mtime < msg.stat().st_mtime - 1: problems.append('state.json is older than the last message (rule 4)')
        if not (room / 'say.txt').exists() or (room / 'say.txt').stat().st_mtime < msg.stat().st_mtime - 1: problems.append('say.txt is older than the last message')
    return dict(ok=not problems, problems=problems, claims=len(claims))
