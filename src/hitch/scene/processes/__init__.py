"""The weathering family: PROCESSES, one function a mechanism (the plan: docs/design/WEATHERING_FAMILY_PLAN.md).

A process never knows which material or object it serves. Its signature is the same for all of them:

    run(ctx, c) -> c          ctx: the compile context (node tree, helpers, the conditions, the shared sockets, the masks)
                              c:   the current colour socket (None for a process that starts a chain)
                              it returns the new colour socket and may leave masks in ctx.masks for later processes.

The order and the strengths come from a recipe (assets/recipes/*.yaml); the scene's facts from a conditions file
(assets/conditions/*.yaml). compile_material.compile() walks the recipe. Keep it shallow: a smaller model should be able
to read one process, one recipe and one conditions file and add the next case without reading the rest.
"""
import bpy

PROCESSES = {}


def process(name):
    def deco(fn):
        PROCESSES[name] = fn; fn.process_name = name; return fn
    return deco


class Ctx:
    """Everything a process may use. Built by compile_material.compile()."""

    def __init__(self, nt, conditions, grain_axis='z'):
        self.nt = nt; self.n = nt.nodes; self.L = nt.links; self.b = self.n['Principled BSDF']
        self.cond = conditions; self.grain_axis = grain_axis; self.made = []; self.masks = {}
        geo = self.n.new('ShaderNodeNewGeometry'); self.made.append(geo)
        self.pos = self.n.new('ShaderNodeSeparateXYZ'); self.L.new(geo.outputs['Position'], self.pos.inputs[0]); self.made.append(self.pos)
        self.nrm = self.n.new('ShaderNodeSeparateXYZ'); self.L.new(geo.outputs['Normal'], self.nrm.inputs[0]); self.made.append(self.nrm)
        self.tc = self.n.new('ShaderNodeTexCoord'); self.made.append(self.tc)

    # --- helpers: every node a process makes goes through these so the compile can frame and remove them as one ---
    def new(self, kind):
        x = self.n.new(kind); self.made.append(x); return x

    def noise(self, scale, detail=4.0, rough=0.6, vec=None):
        x = self.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = detail; x.inputs['Roughness'].default_value = rough
        self.L.new(vec if vec is not None else self.geo_pos(), x.inputs['Vector']); return x

    def geo_pos(self):
        g = self.new('ShaderNodeNewGeometry'); return g.outputs['Position']

    def wpos(self):
        """The world position, one socket shared by every process."""
        if not hasattr(self, '_wpos'):
            g = self.new('ShaderNodeNewGeometry'); self._wpos = g.outputs['Position']
        return self._wpos

    def nrm_vec(self):
        """The world normal vector (the separate XYZ is ctx.nrm)."""
        if not hasattr(self, '_nvec'):
            g = self.new('ShaderNodeNewGeometry'); self._nvec = g.outputs['Normal']
        return self._nvec

    def mapr(self, v, a, b_, c=0.0, d=1.0):
        x = self.new('ShaderNodeMapRange'); self.L.new(v, x.inputs['Value']); x.inputs['From Min'].default_value = a; x.inputs['From Max'].default_value = b_
        x.inputs['To Min'].default_value = c; x.inputs['To Max'].default_value = d; return x.outputs['Result']

    def stretch(self, fac, lo=0.44, hi=0.56):
        """A noise Fac lives in a narrow band about 0.5: stretch it to the full range or a ramp's stops are never reached."""
        return self.mapr(fac, lo, hi, 0.0, 1.0)

    def mul(self, a, k, add=0.0):
        x = self.new('ShaderNodeMath'); x.operation = 'MULTIPLY_ADD'; self.L.new(a, x.inputs[0]); x.inputs[1].default_value = k; x.inputs[2].default_value = add; return x.outputs['Value']

    def madd(self, v, k, base):
        x = self.new('ShaderNodeMath'); x.operation = 'MULTIPLY_ADD'; self.L.new(v, x.inputs[0]); x.inputs[1].default_value = k
        if hasattr(base, 'links'): self.L.new(base, x.inputs[2])
        else: x.inputs[2].default_value = base
        return x.outputs['Value']

    def mix(self, col, other, fac, blend='MIX'):
        x = self.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend; self.L.new(fac, x.inputs['Factor'])
        if isinstance(col, (tuple, list)): x.inputs[6].default_value = (*col, 1.0) if len(col) == 3 else col
        else: self.L.new(col, x.inputs[6])
        if isinstance(other, (tuple, list)): x.inputs[7].default_value = (*other, 1.0) if len(other) == 3 else other
        else: self.L.new(other, x.inputs[7])
        return x.outputs[2]

    def const(self, v):
        x = self.new('ShaderNodeValue'); x.outputs[0].default_value = v; return x.outputs[0]

    # --- the grain space: shared by every grain process ---
    def grain_space(self, across_scale, along_scale=0.06, wander=0.004):
        """Coordinates stretched along the fibre: per member where the network wrote `grain_dir`, else the object's fixed axis.
        Along the fibre the lookup is `along_scale` (1.2 m streaks at 0.06), across it `across_scale` (3 mm rings at 22, 1 mm
        fibres at 70). The ring spacing itself varies (0.75 to 1.25) with a slow noise, as real rings do."""
        if not hasattr(self, '_wcoord'):
            wc = self.new('ShaderNodeVectorMath'); wc.operation = 'ADD'
            wn2 = self.noise(6.0, 2.0, 0.5, self.wpos()); ws = self.new('ShaderNodeVectorMath'); ws.operation = 'SCALE'; self.L.new(wn2.outputs['Color'], ws.inputs[0]); ws.inputs['Scale'].default_value = wander
            self.L.new(self.wpos(), wc.inputs[0]); self.L.new(ws.outputs['Vector'], wc.inputs[1]); self._wcoord = wc   # WORLD position: an object's scale must never set the ring width (the deck planks, 30 Dec)
        if not hasattr(self, '_gdir'):
            gi = {'x': 0, 'y': 1, 'z': 2}[self.grain_axis]
            ax = self.new('ShaderNodeCombineXYZ'); [setattr(ax.inputs[i], 'default_value', 1.0 if i == gi else 0.0) for i in range(3)]
            ga = self.new('ShaderNodeAttribute'); ga.attribute_name = 'grain_dir'
            gl = self.new('ShaderNodeVectorMath'); gl.operation = 'LENGTH'; self.L.new(ga.outputs['Vector'], gl.inputs[0])
            ghas = self.new('ShaderNodeMath'); ghas.operation = 'GREATER_THAN'; self.L.new(gl.outputs['Value'], ghas.inputs[0]); ghas.inputs[1].default_value = 0.5
            gm = self.new('ShaderNodeMix'); gm.data_type = 'VECTOR'; self.L.new(ghas.outputs['Value'], gm.inputs['Factor']); self.L.new(ax.outputs['Vector'], gm.inputs[4]); self.L.new(ga.outputs['Vector'], gm.inputs[5])
            gnrm = self.new('ShaderNodeVectorMath'); gnrm.operation = 'NORMALIZE'; self.L.new(gm.outputs[1], gnrm.inputs[0]); self._gdir = gnrm
        along = self.new('ShaderNodeVectorMath'); along.operation = 'DOT_PRODUCT'; self.L.new(self._wcoord.outputs['Vector'], along.inputs[0]); self.L.new(self._gdir.outputs['Vector'], along.inputs[1])
        gs = self.new('ShaderNodeVectorMath'); gs.operation = 'SCALE'; self.L.new(self._gdir.outputs['Vector'], gs.inputs[0]); self.L.new(along.outputs['Value'], gs.inputs['Scale'])
        across = self.new('ShaderNodeVectorMath'); across.operation = 'SUBTRACT'; self.L.new(self._wcoord.outputs['Vector'], across.inputs[0]); self.L.new(gs.outputs['Vector'], across.inputs[1])
        sp = self.noise(2.0, 2.0, 0.5, self.wpos()); spm = self.mapr(sp.outputs['Fac'], 0.42, 0.58, 0.75, 1.25)
        amul = self.new('ShaderNodeMath'); amul.operation = 'MULTIPLY'; self.L.new(spm, amul.inputs[0]); amul.inputs[1].default_value = across_scale
        asc = self.new('ShaderNodeVectorMath'); asc.operation = 'SCALE'; self.L.new(across.outputs['Vector'], asc.inputs[0]); self.L.new(amul.outputs['Value'], asc.inputs['Scale'])
        als = self.new('ShaderNodeVectorMath'); als.operation = 'SCALE'; self.L.new(gs.outputs['Vector'], als.inputs[0]); als.inputs['Scale'].default_value = along_scale
        v = self.new('ShaderNodeVectorMath'); v.operation = 'ADD'; self.L.new(asc.outputs['Vector'], v.inputs[0]); self.L.new(als.outputs['Vector'], v.inputs[1])
        return v


def frame(ctx, label):
    f = ctx.n.new('NodeFrame'); f.label = label; f.use_custom_color = True
    for x in ctx.made: x.parent = f
    return f


# the processes register themselves on import
from hitch.scene.processes import wood  # noqa: E402,F401
