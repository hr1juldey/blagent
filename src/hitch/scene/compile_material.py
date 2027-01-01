"""COMPILE: a recipe and the scene's conditions -> the framed node graph on a material.

    compile('own_wood_v', recipe='oak_weathered', conditions='house', grain_axis='z')

Pixel parity with the case scripts of 29 and 30 Dec 2026 is the acceptance test: the same processes in the same order with
the same numbers produce the same nodes. Idempotent: a second compile replaces the first frame.
"""
import os
import bpy
from hitch.scene.processes import PROCESSES, Ctx, frame
try:
    import yaml
    def _loads(text): return yaml.safe_load(text)
except ImportError:                      # Blender's own Python has no PyYAML: the files are kept to the subset mini_yaml reads
    from hitch.scene.mini_yaml import loads as _loads

ROOT = os.path.join(os.path.dirname(__file__), '..', '..', '..')


def load_yaml(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return _loads(f.read())


def conditions(name, **overrides):
    """The scene's facts, flattened (climate knobs at the top level) and overridden per material (ground_z, hand, algae)."""
    cond = load_yaml('assets', 'conditions', name + '.yaml') if isinstance(name, str) else dict(name)
    cond.update(cond.get('climate', {})); cond.update(overrides); return cond


def compile(mat_name, recipe='oak_weathered', cond=None, grain_axis='z', label=None, debug=None, **overrides):
    """cond: a conditions dict (see conditions()); overrides: ground_z, hand, algae, silver per material.
    debug: a mask key ('silver', 'torn', 'grime', 'dust', 'rot', 'slime', 'damp', 'polish') -> the material renders that mask alone."""
    rec = load_yaml('assets', 'recipes', recipe + '.yaml') if isinstance(recipe, str) else recipe
    cond = conditions(cond or 'house', **overrides)
    ctx = Ctx(bpy.data.materials[mat_name].node_tree, cond, grain_axis)
    b, nt = ctx.b, ctx.nt
    # idempotent: a second compile replaces the first frame; the base colour is set anew below
    for f in [x for x in ctx.n if x.type == 'FRAME' and x.label.startswith('weathering:')]:
        for x in [y for y in ctx.n if y.parent == f]: ctx.n.remove(x)
        ctx.n.remove(f)
    for sock in ('Base Color', 'Roughness', 'Coat Weight'):
        for l in list(b.inputs[sock].links): nt.links.remove(l)
    entries = ([rec['base']] if rec.get('base') else []) + rec.get('processes', [])
    withs = rec.get('with', {}); names = []; c = None
    for e in entries:
        nm = e if isinstance(e, str) else e['process']; names.append(nm)
        if nm not in PROCESSES: raise KeyError(f'unknown process {nm}; known: {sorted(PROCESSES)}')
        extra = {k: v for k, v in e.items() if k != 'process'} if isinstance(e, dict) else {}
        c = PROCESSES[nm](ctx, c, **{**(withs.get(nm) or {}), **extra})
    if c is not None: nt.links.new(c, b.inputs['Base Color'])
    frame(ctx, label or 'weathering: ' + ', '.join(n for n in names if n != 'surface.roughness') + ', roughness')
    if debug:   # the check's basis: render one mask alone (Emission) to see where a layer lands; None -> blue
        outn = [x for x in ctx.n if x.type == 'OUTPUT_MATERIAL' and x.is_active_output][0]
        em = ctx.n.new('ShaderNodeEmission'); s = ctx.masks.get(debug)
        if s is not None: nt.links.new(s, em.inputs['Color'])
        else: em.inputs['Color'].default_value = (0.0, 0.0, 1.0, 1.0)
        nt.links.new(em.outputs[0], outn.inputs['Surface'])
    return {'material': mat_name, 'recipe': recipe if isinstance(recipe, str) else 'inline', 'processes': names, 'nodes': len(ctx.made), 'masks': sorted(ctx.masks)}
