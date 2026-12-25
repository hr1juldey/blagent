"""THE STAIR AS ITS COMPONENTS, IN A READABLE GRAPH (owner, 25 Dec 2026: repeat zones, bigger instances, Indian bricks,
efficiency, readable network). Five frames: STEP (a Repeat Zone, one iteration per step) -> PLASTER SHELL (the body's
surface extruded inward 15 mm) + BRICK CORE (instances of ONE subdivided brick, modular 190 x 90 x 90 mm, 10 mm mortar,
courses of 100 mm, alternate courses staggered half a brick, only within one brick of an exposed face; D7: every brick is
jittered per instance, size +-1.5 mm a axis, turned +-0.5 degree, its exposed face +-0.5 mm proud or recessed, sx_bj its
random id, its corners chipped up to 0.5 mm by a 0.02 m noise) + SLAB (a dense
block with the exact distance rounding on its edges, the two-part section, the lip) -> DAMAGE (chips on the nosing
edges; the plaster fall is an OBJECT the stairs part hands in: the Fall Cutter input takes damage.build_fall_cutter's shell,
cut by its own EXACT difference after the chips, its pockets typed 6 by proximity) -> LAYERS (sx_depth by proximity, sx_brick
grid, sx_step, sx_part). Nothing intermediate is displayed.
Ported from sketch-bpy scripts/stairs_bricks_gn.py into a module: build_graph() makes the node group (with its
cement material) and stair_object() puts it on an object. The file, camera, viewport, save and render lines are not here.
Usage: g = build_graph(step_count=11); ob = stair_object(g, "stairs", (0, 0, 0))."""
import bpy


def _tag(id_):
    """build's tag (TAG='smith' on every datablock, so purge() can remove it), fetched lazily: build imports parts and
    parts will import this module (C2), so a module-level import would be circular when build is imported first (check.py)."""
    from .build import _tag
    return _tag(id_)


def N(t, kind, loc=(0, 0), frame=None, **kw):
    n = t.nodes.new(kind); n.location = loc
    if frame is not None: n.parent = frame
    for k, v in kw.items(): setattr(n, k, v)
    return n
def L(t, a, b): t.links.new(a, b)
def val(t, v, loc=(0, 0), frame=None):
    if isinstance(v, (int, float)):
        n = N(t, "ShaderNodeValue", loc, frame); n.outputs[0].default_value = float(v); return n.outputs[0]
    return v
def xyz(t, x, y, z, loc=(0, 0), frame=None):
    n = N(t, "ShaderNodeCombineXYZ", loc, frame)
    for i, v in enumerate((x, y, z)): L(t, val(t, v, (loc[0] - 160, loc[1] - 50 * i), frame), n.inputs[i])
    return n.outputs[0]
def math(t, op, a, b=None, c=None, loc=(0, 0), frame=None):
    n = N(t, "ShaderNodeMath", loc, frame, operation=op)
    for i, v in enumerate((a, b, c)):
        if v is not None: L(t, val(t, v, (loc[0] - 160, loc[1] - 50 * i), frame), n.inputs[i])
    return n.outputs[0]
def frame(t, label, loc, color):
    f = N(t, "NodeFrame", loc, label=label); f.label_size = 24; f.use_custom_color = True; f.color = color; return f


def build_graph(step_count=11, rise=0.175, tread=0.25, first_nosing_y=0.0, right_x=0.95, left_x_bottom=0.498, left_x_top=0.398, **rest):
    """the staircase as ONE GeometryNodeTree; the seven arguments are the interface defaults,
    **rest overrides any other socket by its snake_case name (slab=0.05, nosing_radius=0.02, ...)."""
    g = _tag(bpy.data.node_groups.new("SX_stairs_bricks", "GeometryNodeTree"))
    def sock(nm, typ, dv):
        s = g.interface.new_socket(name=nm, in_out="INPUT", socket_type=typ)
        if typ not in ("NodeSocketGeometry", "NodeSocketObject"): s.default_value = dv
        return s
    sock("Geometry", "NodeSocketGeometry", None)
    sockets = (("Step Count", "NodeSocketInt", step_count), ("Rise", "NodeSocketFloat", rise), ("Tread", "NodeSocketFloat", tread), ("First Nosing Y", "NodeSocketFloat", first_nosing_y),
               ("Right X", "NodeSocketFloat", right_x), ("Left X Bottom", "NodeSocketFloat", left_x_bottom), ("Left X Top", "NodeSocketFloat", left_x_top), ("Slab", "NodeSocketFloat", 0.045),
               ("Inset", "NodeSocketFloat", 0.012), ("Lip", "NodeSocketFloat", 0.03), ("Nosing Radius", "NodeSocketFloat", 0.02), ("Landing", "NodeSocketFloat", 0.54),
               ("Cell", "NodeSocketFloat", 0.024), ("Skin", "NodeSocketFloat", 0.015), ("Brick L", "NodeSocketFloat", 0.19), ("Brick W", "NodeSocketFloat", 0.09),
               ("Brick H", "NodeSocketFloat", 0.09), ("Mortar", "NodeSocketFloat", 0.01), ("Chip Seed", "NodeSocketInt", 7), ("Chip Scale", "NodeSocketFloat", 1.0),
               ("Chips per Nosing", "NodeSocketInt", 6), ("Fall Cutter", "NodeSocketObject", None), ("Has Cutter", "NodeSocketBool", False))
    keys = {nm.replace(" ", "_").lower() for nm, _, _ in sockets}; unknown = sorted(set(rest) - keys)
    if unknown: raise ValueError(f"build_graph: unknown socket(s) {unknown}; the socket names are {sorted(keys)}")
    for nm, typ, dv in sockets: sock(nm, typ, rest.get(nm.replace(" ", "_").lower(), dv))
    g.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = N(g, "NodeGroupInput", (-2600, 0)); go = N(g, "NodeGroupOutput", (3400, 0)); G = gi.outputs
    # ================= FRAME 1: STEP (a Repeat Zone; the iteration index IS the step) =================
    F_STEP = frame(g, "1 STEP  (repeat zone: one iteration per step)", (-1800, 900), (0.6, 0.3, 0.2))
    zout = N(g, "GeometryNodeRepeatOutput", (-600, 1500), F_STEP)
    try: zout.repeat_items.new("GEOMETRY", "Steps")
    except TypeError: zout.repeat_items.new(socket_type="GEOMETRY", name="Steps")
    zin = N(g, "GeometryNodeRepeatInput", (-1600, 1500), F_STEP)
    zin.pair_with_output(zout); L(g, G["Step Count"], zin.inputs["Iterations"])
    k = next(o for o in zin.outputs if "Iteration" in o.name or "Index" in o.name)                                             # the iteration index
    t = math(g, "DIVIDE", k, math(g, "MAXIMUM", math(g, "SUBTRACT", G["Step Count"], 1, loc=(-1500, 1300), frame=F_STEP), 1, loc=(-1400, 1300), frame=F_STEP), loc=(-1300, 1300), frame=F_STEP)
    left = math(g, "ADD", G["Left X Bottom"], math(g, "MULTIPLY", math(g, "SUBTRACT", G["Left X Top"], G["Left X Bottom"], loc=(-1300, 1200), frame=F_STEP), t, loc=(-1200, 1200), frame=F_STEP), loc=(-1100, 1250), frame=F_STEP)
    width = math(g, "SUBTRACT", G["Right X"], left, loc=(-1000, 1250), frame=F_STEP)
    top = math(g, "MULTIPLY", math(g, "ADD", k, 1, loc=(-1300, 1100), frame=F_STEP), G["Rise"], loc=(-1200, 1100), frame=F_STEP)
    y0 = math(g, "ADD", G["First Nosing Y"], math(g, "MULTIPLY", k, G["Tread"], loc=(-1300, 1000), frame=F_STEP), loc=(-1200, 1000), frame=F_STEP)
    last = N(g, "FunctionNodeCompare", (-1300, 900), F_STEP, data_type="INT", operation="EQUAL"); L(g, k, last.inputs["A"]); L(g, math(g, "SUBTRACT", G["Step Count"], 1, loc=(-1450, 850), frame=F_STEP), last.inputs["B"])
    depth = math(g, "ADD", G["Tread"], math(g, "MULTIPLY", last.outputs["Result"], G["Landing"], loc=(-1100, 900), frame=F_STEP), loc=(-1000, 900), frame=F_STEP)   # the last step carries the landing
    h_body = math(g, "SUBTRACT", top, G["Slab"], loc=(-1000, 1050), frame=F_STEP)
    def dense(size_xyz, loc, f, nx=24, ny=20, nz=4):                                                    # a dense block: constant vertex counts (the sockets take no field), a field size
        c = N(g, "GeometryNodeMeshCube", loc, f); L(g, size_xyz, c.inputs["Size"])
        c.inputs["Vertices X"].default_value = nx; c.inputs["Vertices Y"].default_value = ny; c.inputs["Vertices Z"].default_value = nz; return c.outputs["Mesh"]
    def translate(geo, loc_xyz, loc, f):
        tr = N(g, "GeometryNodeTransform", loc, f); L(g, geo, tr.inputs["Geometry"]); L(g, loc_xyz, tr.inputs["Translation"]); return tr.outputs["Geometry"]
    def store(geo, name, value, loc, f):
        st = N(g, "GeometryNodeStoreNamedAttribute", loc, f, data_type="FLOAT", domain="POINT"); st.inputs["Name"].default_value = name; L(g, geo, st.inputs["Geometry"]); L(g, val(g, value, (loc[0] - 150, loc[1] - 80), f) if not hasattr(value, "node") else value, st.inputs["Value"]); return st.outputs["Geometry"]
    # ---- PLASTER SHELL: the body's surface, extruded inward by the skin thickness (a closed 15 mm shell)
    F_SKIN = frame(g, "2 PLASTER SHELL  (body surface extruded inward)", (-600, 300), (0.2, 0.4, 0.7))
    body = dense(xyz(g, width, depth, h_body, (-600, 600), F_SKIN), (-400, 600), F_SKIN, 20, 12, 48)
    body = translate(body, xyz(g, math(g, "ADD", left, math(g, "MULTIPLY", width, 0.5, loc=(-700, 350), frame=F_SKIN), loc=(-600, 350), frame=F_SKIN), math(g, "ADD", math(g, "ADD", y0, G["Inset"], loc=(-700, 250), frame=F_SKIN), math(g, "MULTIPLY", depth, 0.5, loc=(-600, 250), frame=F_SKIN), loc=(-500, 250), frame=F_SKIN), math(g, "MULTIPLY", h_body, 0.5, loc=(-600, 150), frame=F_SKIN), (-300, 300), F_SKIN), (-200, 600), F_SKIN)
    # the skin is the OUTER block alone, one closed shell: nested shells break the boolean and the inner face added 100 k faces for nothing
    skin = body
    skin = store(skin, "sx_part", 0.0, (400, 600), F_SKIN); skin = store(skin, "sx_layer", 1.0, (600, 600), F_SKIN)
    # ---- BRICK CORE: instances of ONE subdivided brick on a staggered lattice, only within one brick of an exposed face
    F_BRICK = frame(g, "3 BRICK CORE  (one subdivided brick, staggered courses, shell band only)", (-600, -900), (0.7, 0.45, 0.2))
    brick = N(g, "GeometryNodeMeshCube", (-2200, -1400)); brick.inputs["Size"].default_value = (1.0, 1.0, 1.0); brick.inputs["Vertices X"].default_value = 8; brick.inputs["Vertices Y"].default_value = 4; brick.inputs["Vertices Z"].default_value = 4
    # D7 corner wear (the owner: the bricks are too perfect): sx_corner on the brick's vertices = -sign(p) x (2|x|)^2 (2|y|)^2 (2|z|)^2 on the
    # unit cube, i.e. a unit vector toward the brick's centre times a weight that is 1 at the 8 corners, 0 at every face centre and
    # falls along the edges; after the realize a 0.02 m noise moves each corner vertex INWARD (a chip, never a protrusion) by up to 0.5 mm
    bp = N(g, "ShaderNodeSeparateXYZ", (-2200, -1750)); L(g, N(g, "GeometryNodeInputPosition", (-2350, -1750)).outputs["Position"], bp.inputs[0])
    def sq(o, loc): return math(g, "POWER", math(g, "MULTIPLY", math(g, "ABSOLUTE", o, loc=(loc[0] - 300, loc[1])), 2.0, loc=(loc[0] - 150, loc[1])), 2.0, loc=loc)
    tx, ty, tz = sq(bp.outputs[0], (-1900, -1600)), sq(bp.outputs[1], (-1900, -1700)), sq(bp.outputs[2], (-1900, -1800))
    cw = math(g, "MULTIPLY", math(g, "MULTIPLY", tx, ty, loc=(-1750, -1650)), tz, loc=(-1600, -1650))
    def negsign(o, loc): return math(g, "MULTIPLY", math(g, "SIGN", o, loc=(loc[0] - 150, loc[1])), -1.0, loc=loc)
    cvec = xyz(g, math(g, "MULTIPLY", negsign(bp.outputs[0], (-1450, -1500)), cw, loc=(-1300, -1550)), math(g, "MULTIPLY", negsign(bp.outputs[1], (-1450, -1600)), cw, loc=(-1300, -1650)), math(g, "MULTIPLY", negsign(bp.outputs[2], (-1450, -1700)), cw, loc=(-1300, -1750)), (-1150, -1600))
    bcw = N(g, "GeometryNodeStoreNamedAttribute", (-1000, -1600), F_BRICK, data_type="FLOAT_VECTOR", domain="POINT"); bcw.inputs["Name"].default_value = "sx_corner"; L(g, brick.outputs["Mesh"], bcw.inputs["Geometry"]); L(g, cvec, bcw.inputs["Value"])
    course = math(g, "ADD", G["Brick H"], G["Mortar"], loc=(-1500, -1000), frame=F_BRICK)
    nx = math(g, "MAXIMUM", math(g, "FLOOR", math(g, "DIVIDE", width, math(g, "ADD", G["Brick L"], G["Mortar"], loc=(-1500, -1100), frame=F_BRICK), loc=(-1400, -1100), frame=F_BRICK), loc=(-1300, -1100), frame=F_BRICK), 1, loc=(-1200, -1100), frame=F_BRICK)
    ny = math(g, "MAXIMUM", math(g, "FLOOR", math(g, "DIVIDE", math(g, "ADD", depth, G["Inset"], loc=(-1500, -1200), frame=F_BRICK), math(g, "ADD", G["Brick W"], G["Mortar"], loc=(-1400, -1200), frame=F_BRICK), loc=(-1300, -1200), frame=F_BRICK), loc=(-1200, -1200), frame=F_BRICK), 1, loc=(-1100, -1200), frame=F_BRICK)
    nz = math(g, "MAXIMUM", math(g, "FLOOR", math(g, "DIVIDE", h_body, course, loc=(-1300, -1300), frame=F_BRICK), loc=(-1200, -1300), frame=F_BRICK), 1, loc=(-1100, -1300), frame=F_BRICK)
    count = math(g, "MULTIPLY", math(g, "MULTIPLY", nx, ny, loc=(-1000, -1150), frame=F_BRICK), nz, loc=(-900, -1150), frame=F_BRICK)
    lat = N(g, "GeometryNodeMeshLine", (-800, -1000), F_BRICK, mode="OFFSET"); L(g, count, lat.inputs["Count"])
    i = N(g, "GeometryNodeInputIndex", (-1000, -1400), F_BRICK).outputs[0]
    # D7 per brick jitter (the owner: the bricks are too perfect, variations wanted). One random value per point, keyed by the point's index
    # and STORED before the keep/delete below (a delete renumbers the index; a stored value stays with its brick): sx_bjv = the size jitter,
    # +-1.5 mm per axis; sx_bj = the brick's random id 0..1, which also sets its exposed face +-0.5 mm proud or recessed
    # the ID carries the step index: the repeat zone rebuilds this frame per step with the same lattice indices, so the index alone
    # would give every step's bricks the same jitter (135 distinct ids over 296 bricks)
    bid = math(g, "ADD", i, math(g, "MULTIPLY", k, 100000.0, loc=(-1150, -2350), frame=F_BRICK), loc=(-1050, -2350), frame=F_BRICK)
    rv = N(g, "FunctionNodeRandomValue", (-1000, -2400), F_BRICK, data_type="FLOAT_VECTOR"); L(g, bid, rv.inputs["ID"]); rv.inputs["Seed"].default_value = 71
    rv.inputs["Min"].default_value = (-0.0015, -0.0015, -0.0015); rv.inputs["Max"].default_value = (0.0015, 0.0015, 0.0015)
    sv = N(g, "GeometryNodeStoreNamedAttribute", (-800, -2300), F_BRICK, data_type="FLOAT_VECTOR", domain="POINT"); sv.inputs["Name"].default_value = "sx_bjv"; L(g, lat.outputs["Mesh"], sv.inputs["Geometry"]); L(g, next(o for o in rv.outputs if o.type == "VECTOR"), sv.inputs["Value"])
    rj = N(g, "FunctionNodeRandomValue", (-1000, -2550), F_BRICK, data_type="FLOAT"); L(g, bid, rj.inputs["ID"]); rj.inputs["Seed"].default_value = 73
    next(x for x in rj.inputs if x.name == "Min" and x.type == "VALUE").default_value = 0.0; next(x for x in rj.inputs if x.name == "Max" and x.type == "VALUE").default_value = 1.0
    sj = N(g, "GeometryNodeStoreNamedAttribute", (-600, -2300), F_BRICK, data_type="FLOAT", domain="POINT"); sj.inputs["Name"].default_value = "sx_bj"; L(g, sv.outputs["Geometry"], sj.inputs["Geometry"]); L(g, next(o for o in rj.outputs if o.type == "VALUE"), sj.inputs["Value"])
    bjv = N(g, "GeometryNodeInputNamedAttribute", (-400, -2400), F_BRICK, data_type="FLOAT_VECTOR"); bjv.inputs["Name"].default_value = "sx_bjv"
    bjxyz = N(g, "ShaderNodeSeparateXYZ", (-250, -2400), F_BRICK); L(g, bjv.outputs["Attribute"], bjxyz.inputs[0])
    bjd = N(g, "GeometryNodeInputNamedAttribute", (-400, -2550), F_BRICK, data_type="FLOAT"); bjd.inputs["Name"].default_value = "sx_bj"
    ix = math(g, "MODULO", i, nx, loc=(-850, -1300), frame=F_BRICK)
    iy = math(g, "MODULO", math(g, "FLOOR", math(g, "DIVIDE", i, nx, loc=(-1000, -1450), frame=F_BRICK), loc=(-900, -1450), frame=F_BRICK), ny, loc=(-800, -1450), frame=F_BRICK)
    iz = math(g, "FLOOR", math(g, "DIVIDE", i, math(g, "MULTIPLY", nx, ny, loc=(-1000, -1600), frame=F_BRICK), loc=(-900, -1600), frame=F_BRICK), loc=(-800, -1600), frame=F_BRICK)
    odd = math(g, "MODULO", iz, 2, loc=(-800, -1700), frame=F_BRICK)   # alternate courses: a HALF brick closes the course at the open (X negative) end, so every course has brick behind the skin there
    # the band: keep bricks touching the front (riser), the open side, or the top (under the slab); the rest is hollow
    keep = N(g, "FunctionNodeBooleanMath", (-600, -1500), F_BRICK, operation="OR")
    e_front = math(g, "LESS_THAN", iy, 1, loc=(-800, -1850), frame=F_BRICK)
    e_side = math(g, "MAXIMUM", math(g, "LESS_THAN", ix, 1, loc=(-900, -1920), frame=F_BRICK), math(g, "GREATER_THAN", ix, math(g, "SUBTRACT", nx, 2, loc=(-1000, -2000), frame=F_BRICK), loc=(-850, -2000), frame=F_BRICK), loc=(-750, -1950), frame=F_BRICK)   # BOTH flanks carry a brick column (owner: exposed bricks on both sides)
    e_top = math(g, "GREATER_THAN", iz, math(g, "SUBTRACT", nz, 2, loc=(-950, -1990), frame=F_BRICK), loc=(-800, -1990), frame=F_BRICK)
    L(g, math(g, "MAXIMUM", e_front, e_side, loc=(-650, -1880), frame=F_BRICK), keep.inputs[0]); L(g, e_top, keep.inputs[1])
    recess = math(g, "ADD", G["Skin"], 0.004, loc=(-900, -1250), frame=F_BRICK)                 # the brick face sits 19 mm in: behind the 15 mm skin, with a 2 mm mortar recess
    pitch = math(g, "ADD", G["Brick L"], G["Mortar"], loc=(-750, -1250), frame=F_BRICK)
    first_odd = math(g, "MULTIPLY", math(g, "MULTIPLY", odd, math(g, "LESS_THAN", ix, 1, loc=(-900, -1350), frame=F_BRICK), loc=(-800, -1350), frame=F_BRICK), pitch, loc=(-700, -1350), frame=F_BRICK)   # 1 on the half brick, else 0
    bl2 = math(g, "MULTIPLY", G["Brick L"], 0.5, loc=(-650, -1280), frame=F_BRICK)
    bx_full = math(g, "ADD", left, math(g, "ADD", recess, math(g, "ADD", math(g, "MULTIPLY", ix, pitch, loc=(-600, -1300), frame=F_BRICK), bl2, loc=(-500, -1300), frame=F_BRICK), loc=(-400, -1300), frame=F_BRICK), loc=(-300, -1300), frame=F_BRICK)   # brick face exactly at left + recess: the pocket floor (21 mm) sits 2 mm behind it, so the brick stands proud in the patch
    bx = math(g, "ADD", bx_full, math(g, "MULTIPLY", first_odd, math(g, "MULTIPLY", bl2, -0.5, loc=(-500, -1400), frame=F_BRICK), loc=(-400, -1400), frame=F_BRICK), loc=(-250, -1300), frame=F_BRICK)   # the half brick: centre a quarter length in, face at left + recess as well
    # drop bricks that overrun the closed (X positive) end: the real bond never lets a brick pass the face
    over = math(g, "GREATER_THAN", math(g, "ADD", bx, math(g, "MULTIPLY", math(g, "SUBTRACT", 1.0, first_odd, loc=(-500, -1500), frame=F_BRICK), math(g, "MULTIPLY", G["Brick L"], 0.5, loc=(-600, -1500), frame=F_BRICK), loc=(-450, -1500), frame=F_BRICK), loc=(-350, -1500), frame=F_BRICK), math(g, "SUBTRACT", math(g, "ADD", left, width, loc=(-600, -1600), frame=F_BRICK), recess, loc=(-450, -1600), frame=F_BRICK), loc=(-250, -1550), frame=F_BRICK)
    keep2 = N(g, "FunctionNodeBooleanMath", (-600, -1520), F_BRICK, operation="AND")
    L(g, keep.outputs[0], keep2.inputs[0]); L(g, math(g, "SUBTRACT", 1.0, over, loc=(-450, -1550), frame=F_BRICK), keep2.inputs[1])
    halflen = math(g, "SUBTRACT", math(g, "MULTIPLY", G["Brick L"], 0.5, loc=(-500, -1700), frame=F_BRICK), math(g, "MULTIPLY", first_odd, math(g, "MULTIPLY", G["Brick L"], 0.25, loc=(-600, -1750), frame=F_BRICK), loc=(-450, -1750), frame=F_BRICK), loc=(-350, -1700), frame=F_BRICK)   # the half brick's half length
    by = math(g, "ADD", math(g, "ADD", math(g, "ADD", y0, G["Inset"], loc=(-800, -1400), frame=F_BRICK), recess, loc=(-700, -1400), frame=F_BRICK), math(g, "MULTIPLY", math(g, "ADD", iy, 0.5, loc=(-600, -1400), frame=F_BRICK), math(g, "ADD", G["Brick W"], G["Mortar"], loc=(-500, -1400), frame=F_BRICK), loc=(-400, -1400), frame=F_BRICK), loc=(-300, -1400), frame=F_BRICK)
    bz = math(g, "MULTIPLY", math(g, "ADD", iz, 0.5, loc=(-600, -1500), frame=F_BRICK), course, loc=(-450, -1500), frame=F_BRICK)
    pts = N(g, "GeometryNodeSetPosition", (-200, -1000), F_BRICK); L(g, sj.outputs["Geometry"], pts.inputs["Geometry"]); L(g, xyz(g, bx, by, bz, (-300, -1200), F_BRICK), pts.inputs["Position"])
    dl = N(g, "GeometryNodeDeleteGeometry", (0, -1000), F_BRICK, domain="POINT"); L(g, pts.outputs["Geometry"], dl.inputs["Geometry"]); L(g, math(g, "LESS_THAN", keep2.outputs[0], 0.5, loc=(-100, -1100), frame=F_BRICK), dl.inputs["Selection"])
    # D7: the brick's exposed (X negative) face stays at left + recess whatever its size jitter (the bricklayer sets the face; the far end and
    # the other two axes take the size change, so the mortar joints vary +-0.75 mm) and sits (sx_bj - 0.5) mm proud or recessed; the
    # exposed face is 18.5..19.5 mm behind the skin, under the chiselled pocket floor's 19.7 mm (damage.CHISEL_FLOOR), so it always shows
    ptsj = N(g, "GeometryNodeSetPosition", (100, -1100), F_BRICK); L(g, dl.outputs["Geometry"], ptsj.inputs["Geometry"])
    fjit = math(g, "ADD", math(g, "MULTIPLY", bjxyz.outputs[0], 0.5, loc=(-100, -2400), frame=F_BRICK), math(g, "MULTIPLY", math(g, "SUBTRACT", bjd.outputs["Attribute"], 0.5, loc=(-100, -2550), frame=F_BRICK), 0.001, loc=(50, -2550), frame=F_BRICK), loc=(200, -2475), frame=F_BRICK)
    L(g, xyz(g, fjit, 0.0, 0.0, (350, -2450), F_BRICK), ptsj.inputs["Offset"])
    pts2 = N(g, "GeometryNodeStoreNamedAttribute", (200, -1000), F_BRICK, data_type="FLOAT", domain="POINT"); pts2.inputs["Name"].default_value = "sx_layer"; L(g, ptsj.outputs["Geometry"], pts2.inputs["Geometry"]); L(g, val(g, 0.5, (100, -1150), F_BRICK), pts2.inputs["Value"])   # 0.5 = the brick band
    ins = N(g, "GeometryNodeInstanceOnPoints", (400, -1000), F_BRICK); L(g, pts2.outputs["Geometry"], ins.inputs["Points"]); L(g, bcw.outputs["Geometry"], ins.inputs["Instance"])
    # D7: the size takes the +-1.5 mm jitter per axis; the brick turns +-0.5 degree (0.0087266 rad) about its own z, random per point
    sadd = N(g, "ShaderNodeVectorMath", (400, -1250), F_BRICK, operation="ADD"); L(g, xyz(g, math(g, "ADD", halflen, halflen, loc=(250, -1250), frame=F_BRICK), G["Brick W"], G["Brick H"], (300, -1200), F_BRICK), sadd.inputs[0]); L(g, bjv.outputs["Attribute"], sadd.inputs[1])
    L(g, sadd.outputs["Vector"], ins.inputs["Scale"])
    rr = N(g, "FunctionNodeRandomValue", (100, -2700), F_BRICK, data_type="FLOAT"); L(g, bid, rr.inputs["ID"]); rr.inputs["Seed"].default_value = 72
    next(x for x in rr.inputs if x.name == "Min" and x.type == "VALUE").default_value = -0.0087266; next(x for x in rr.inputs if x.name == "Max" and x.type == "VALUE").default_value = 0.0087266
    reul = N(g, "ShaderNodeCombineXYZ", (250, -2700), F_BRICK); L(g, next(o for o in rr.outputs if o.type == "VALUE"), reul.inputs[2])
    rrot = N(g, "FunctionNodeEulerToRotation", (400, -2700), F_BRICK); L(g, reul.outputs[0], rrot.inputs[0]); L(g, rrot.outputs[0], ins.inputs["Rotation"])
    real = N(g, "GeometryNodeRealizeInstances", (600, -1000), F_BRICK); L(g, ins.outputs["Instances"], real.inputs["Geometry"])
    # D7 corner wear, per brick different (the noise reads the realized position): Offset = sx_corner x noise colour x 0.5 mm, a chip toward the centre
    cattr = N(g, "GeometryNodeInputNamedAttribute", (600, -1400), F_BRICK, data_type="FLOAT_VECTOR"); cattr.inputs["Name"].default_value = "sx_corner"
    wn = N(g, "ShaderNodeTexNoise", (600, -1600), F_BRICK); wn.inputs["Scale"].default_value = 50.0; wn.inputs["Detail"].default_value = 2.0; L(g, N(g, "GeometryNodeInputPosition", (450, -1600), F_BRICK).outputs["Position"], wn.inputs["Vector"])   # 50 per metre = 0.02 m
    wm = N(g, "ShaderNodeVectorMath", (800, -1500), F_BRICK, operation="MULTIPLY"); L(g, cattr.outputs["Attribute"], wm.inputs[0]); L(g, wn.outputs["Color"], wm.inputs[1])
    ws = N(g, "ShaderNodeVectorMath", (950, -1500), F_BRICK, operation="SCALE"); L(g, wm.outputs["Vector"], ws.inputs[0]); ws.inputs["Scale"].default_value = 0.0005
    wear = N(g, "GeometryNodeSetPosition", (1100, -1000), F_BRICK); L(g, real.outputs["Geometry"], wear.inputs["Geometry"]); L(g, ws.outputs["Vector"], wear.inputs["Offset"])
    core = N(g, "GeometryNodeStoreNamedAttribute", (800, -1000), F_BRICK, data_type="FLOAT", domain="POINT"); core.inputs["Name"].default_value = "sx_part"; L(g, wear.outputs["Geometry"], core.inputs["Geometry"]); L(g, val(g, 2.0, (700, -1150), F_BRICK), core.inputs["Value"])
    # ---- SLAB: one dense block with the exact distance rounding (q = clamp(pos, +-(half - r)); new = q + normalize(pos - q) * r)
    F_SLAB = frame(g, "4 SLAB  (dense block, exact distance rounding, the two-part section, the lip)", (-600, -2400), (0.2, 0.6, 0.3))
    slab_w = math(g, "ADD", width, G["Lip"], loc=(-1500, -2300), frame=F_SLAB)
    slab = dense(xyz(g, slab_w, math(g, "ADD", depth, G["Inset"], loc=(-1500, -2400), frame=F_SLAB), G["Slab"], (-1300, -2300), F_SLAB), (-1100, -2300), F_SLAB, 24, 20, 4)
    half = xyz(g, math(g, "MULTIPLY", slab_w, 0.5, loc=(-1300, -2600), frame=F_SLAB), math(g, "MULTIPLY", math(g, "ADD", depth, G["Inset"], loc=(-1450, -2700), frame=F_SLAB), 0.5, loc=(-1300, -2700), frame=F_SLAB), math(g, "MULTIPLY", G["Slab"], 0.5, loc=(-1300, -2800), frame=F_SLAB), (-1100, -2650), F_SLAB)
    inner = xyz(g, math(g, "MAXIMUM", math(g, "SUBTRACT", math(g, "MULTIPLY", slab_w, 0.5, loc=(-1300, -3000), frame=F_SLAB), G["Nosing Radius"], loc=(-1150, -3000), frame=F_SLAB), 0.0, loc=(-1000, -3000), frame=F_SLAB), math(g, "MAXIMUM", math(g, "SUBTRACT", math(g, "MULTIPLY", math(g, "ADD", depth, G["Inset"], loc=(-1450, -3100), frame=F_SLAB), 0.5, loc=(-1300, -3100), frame=F_SLAB), G["Nosing Radius"], loc=(-1150, -3100), frame=F_SLAB), 0.0, loc=(-1000, -3100), frame=F_SLAB), math(g, "MAXIMUM", math(g, "SUBTRACT", math(g, "MULTIPLY", G["Slab"], 0.5, loc=(-1300, -3200), frame=F_SLAB), G["Nosing Radius"], loc=(-1150, -3200), frame=F_SLAB), 0.0, loc=(-1000, -3200), frame=F_SLAB), (-800, -3000), F_SLAB)
    p0 = N(g, "GeometryNodeInputPosition", (-1300, -3300), F_SLAB).outputs["Position"]
    def vclamp(v, lo, hi, loc, f):                                                   # a VECTOR clamp, componentwise: the Clamp node is scalar and would collapse the vector to one float
        sv, slo, shi = N(g, "ShaderNodeSeparateXYZ", (loc[0] - 300, loc[1]), f), N(g, "ShaderNodeSeparateXYZ", (loc[0] - 300, loc[1] - 150), f), N(g, "ShaderNodeSeparateXYZ", (loc[0] - 300, loc[1] - 300), f)
        L(g, v, sv.inputs[0]); L(g, lo, slo.inputs[0]); L(g, hi, shi.inputs[0]); outs = []
        for i in range(3):
            outs.append(math(g, "MINIMUM", math(g, "MAXIMUM", sv.outputs[i], slo.outputs[i], loc=(loc[0] - 150, loc[1] - 100 * i), frame=f), shi.outputs[i], loc=(loc[0], loc[1] - 100 * i), frame=f))
        return xyz(g, outs[0], outs[1], outs[2], (loc[0] + 150, loc[1]), f)
    neg_inner = N(g, "ShaderNodeVectorMath", (-900, -3200), F_SLAB, operation="SCALE"); L(g, inner, neg_inner.inputs[0]); neg_inner.inputs["Scale"].default_value = -1.0
    cl = vclamp(p0, neg_inner.outputs["Vector"], inner, (-600, -3000), F_SLAB)
    sub = N(g, "ShaderNodeVectorMath", (-450, -3000), F_SLAB, operation="SUBTRACT"); L(g, p0, sub.inputs[0]); L(g, cl, sub.inputs[1])
    nrm = N(g, "ShaderNodeVectorMath", (-300, -3000), F_SLAB, operation="NORMALIZE"); L(g, sub.outputs["Vector"], nrm.inputs[0])
    scl = N(g, "ShaderNodeVectorMath", (-150, -3000), F_SLAB, operation="SCALE"); L(g, nrm.outputs["Vector"], scl.inputs[0]); L(g, G["Nosing Radius"], scl.inputs["Scale"])
    addv = N(g, "ShaderNodeVectorMath", (0, -3000), F_SLAB, operation="ADD"); L(g, cl, addv.inputs[0]); L(g, scl.outputs["Vector"], addv.inputs[1])
    rs = N(g, "GeometryNodeSetPosition", (150, -2300), F_SLAB); L(g, slab, rs.inputs["Geometry"]); L(g, addv.outputs["Vector"], rs.inputs["Position"])
    slab_t = translate(rs.outputs["Geometry"], xyz(g, math(g, "ADD", math(g, "SUBTRACT", left, G["Lip"], loc=(0, -2500), frame=F_SLAB), math(g, "MULTIPLY", slab_w, 0.5, loc=(150, -2500), frame=F_SLAB), loc=(300, -2500), frame=F_SLAB), math(g, "ADD", y0, math(g, "MULTIPLY", math(g, "ADD", depth, G["Inset"], loc=(150, -2600), frame=F_SLAB), 0.5, loc=(300, -2600), frame=F_SLAB), loc=(450, -2600), frame=F_SLAB), math(g, "SUBTRACT", top, math(g, "MULTIPLY", G["Slab"], 0.5, loc=(300, -2700), frame=F_SLAB), loc=(450, -2700), frame=F_SLAB), (350, -2400), F_SLAB), (600, -2300), F_SLAB)
    slab_s = N(g, "GeometryNodeStoreNamedAttribute", (800, -2300), F_SLAB, data_type="FLOAT", domain="POINT"); slab_s.inputs["Name"].default_value = "sx_part"; L(g, slab_t, slab_s.inputs["Geometry"]); L(g, val(g, 1.0, (700, -2400), F_SLAB), slab_s.inputs["Value"])
    slab_s2 = N(g, "GeometryNodeStoreNamedAttribute", (1000, -2300), F_SLAB, data_type="FLOAT", domain="POINT"); slab_s2.inputs["Name"].default_value = "sx_layer"; L(g, slab_s.outputs["Geometry"], slab_s2.inputs["Geometry"]); L(g, val(g, 1.0, (900, -2400), F_SLAB), slab_s2.inputs["Value"])
    # ---- accumulate the step: previous steps + this step's three components; the step index rides along
    step_join = N(g, "GeometryNodeJoinGeometry", (1250, 800), F_STEP)
    L(g, zin.outputs["Steps"], step_join.inputs["Geometry"]); L(g, skin, step_join.inputs["Geometry"]); L(g, core.outputs["Geometry"], step_join.inputs["Geometry"]); L(g, slab_s2.outputs["Geometry"], step_join.inputs["Geometry"])
    step_idx = N(g, "GeometryNodeStoreNamedAttribute", (1450, 800), F_STEP, data_type="FLOAT", domain="POINT"); step_idx.inputs["Name"].default_value = "sx_step"
    L(g, step_join.outputs["Geometry"], step_idx.inputs["Geometry"])
    L(g, math(g, "ADD", math(g, "MULTIPLY", math(g, "GREATER_THAN", N(g, "GeometryNodeInputNamedAttribute", (1250, 600), F_STEP, data_type="FLOAT").outputs["Attribute"] if False else 0.0, 0.0, loc=(1300, 600), frame=F_STEP), 0.0, loc=(1400, 600), frame=F_STEP), k, loc=(1550, 600), frame=F_STEP), step_idx.inputs["Value"])
    L(g, step_idx.outputs["Geometry"], zout.inputs["Steps"])
    # ================= FRAME 5: DAMAGE (chips on the nosing edges) and FRAME 6: LAYERS =================
    F_DMG = frame(g, "5 DAMAGE  (four context masks: chip on nosings, spall on worn nosings, crack at slab corners, abrasion on trodden fronts)", (1000, -1200), (0.7, 0.2, 0.2))
    def per_nosing(count_each, seed_base, loc):                                           # a point set with a slot per point along each nosing; index maths give step, slot, left, width
        pc = math(g, "MULTIPLY", G["Step Count"], count_each, loc=loc, frame=F_DMG)
        pl = N(g, "GeometryNodeMeshLine", (loc[0] + 150, loc[1]), F_DMG, mode="OFFSET"); L(g, pc, pl.inputs["Count"])
        pi = N(g, "GeometryNodeInputIndex", (loc[0], loc[1] - 300), F_DMG).outputs[0]
        kk = math(g, "FLOOR", math(g, "DIVIDE", pi, count_each, loc=(loc[0] + 100, loc[1] - 300), frame=F_DMG), loc=(loc[0] + 200, loc[1] - 300), frame=F_DMG)
        tt = math(g, "DIVIDE", kk, math(g, "MAXIMUM", math(g, "SUBTRACT", G["Step Count"], 1, loc=(loc[0] + 100, loc[1] - 400), frame=F_DMG), 1, loc=(loc[0] + 200, loc[1] - 400), frame=F_DMG), loc=(loc[0] + 300, loc[1] - 400), frame=F_DMG)
        lk = math(g, "ADD", G["Left X Bottom"], math(g, "MULTIPLY", math(g, "SUBTRACT", G["Left X Top"], G["Left X Bottom"], loc=(loc[0] + 200, loc[1] - 500), frame=F_DMG), tt, loc=(loc[0] + 300, loc[1] - 500), frame=F_DMG), loc=(loc[0] + 400, loc[1] - 500), frame=F_DMG)
        wk = math(g, "SUBTRACT", G["Right X"], lk, loc=(loc[0] + 500, loc[1] - 500), frame=F_DMG)
        return pi, kk, lk, wk, pl
    def rnd(pi, lo, hi, seed_extra, loc):
        r = N(g, "FunctionNodeRandomValue", loc, F_DMG, data_type="FLOAT"); L(g, pi, r.inputs["ID"]); L(g, math(g, "ADD", G["Chip Seed"], seed_extra, loc=(loc[0] - 150, loc[1] - 100), frame=F_DMG), r.inputs["Seed"])
        fmin = next(x for x in r.inputs if x.name == "Min" and x.type == "VALUE"); fmax = next(x for x in r.inputs if x.name == "Max" and x.type == "VALUE"); fmin.default_value = lo; fmax.default_value = hi
        return next(o for o in r.outputs if o.type == "VALUE")
    def falloff(d, length, loc):                                                    # a smoothstep mix factor: 1 at zero distance, 0 at 'length'
        mr = N(g, "ShaderNodeMapRange", loc, F_DMG, interpolation_type="SMOOTHSTEP"); L(g, d, mr.inputs["Value"]); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = length; mr.inputs["To Min"].default_value = 1.0; mr.inputs["To Max"].default_value = 0.0
        return mr.outputs["Result"]
    def near_pts(geo, loc):                                                        # distance from the current points to the nearest point of another set
        pr = N(g, "GeometryNodeProximity", loc, F_DMG, target_element="POINTS"); L(g, geo, pr.inputs["Geometry"]); L(g, N(g, "GeometryNodeInputPosition", (loc[0] - 150, loc[1] - 150), F_DMG).outputs["Position"], pr.inputs["Sample Position"]); return pr.outputs["Distance"]
    def points(kind, count_each, radius, shape_z, on_top, which_steps, seed_base, loc):
        """one context's POINTS with sx_r (radius), sx_z (shape) and sx_t (type) as attributes; no geometry yet"""
        pi, kk, lk, wk, pl = per_nosing(count_each, seed_base, loc)
        slot = math(g, "MODULO", pi, count_each, loc=(loc[0], loc[1] - 700), frame=F_DMG)
        jit = math(g, "MULTIPLY", math(g, "SUBTRACT", rnd(pi, 0.0, 1.0, seed_base + 1, (loc[0], loc[1] - 800)), 0.5, loc=(loc[0] + 100, loc[1] - 800), frame=F_DMG), 0.4, loc=(loc[0] + 200, loc[1] - 800), frame=F_DMG)
        slotf = math(g, "ADD", slot, math(g, "ADD", 0.5, jit, loc=(loc[0] + 300, loc[1] - 750), frame=F_DMG), loc=(loc[0] + 350, loc[1] - 720), frame=F_DMG)
        slotx = math(g, "DIVIDE", slotf, count_each, loc=(loc[0] + 400, loc[1] - 700), frame=F_DMG)
        rx = math(g, "ADD", lk, math(g, "MULTIPLY", wk, slotx, loc=(loc[0] + 500, loc[1] - 700), frame=F_DMG), loc=(loc[0] + 600, loc[1] - 700), frame=F_DMG)
        ry = math(g, "ADD", G["First Nosing Y"], math(g, "ADD", math(g, "MULTIPLY", kk, G["Tread"], loc=(loc[0] + 400, loc[1] - 900), frame=F_DMG), rnd(pi, -0.004, 0.004, seed_base + 2, (loc[0] + 400, loc[1] - 1000)), loc=(loc[0] + 500, loc[1] - 900), frame=F_DMG), loc=(loc[0] + 600, loc[1] - 900), frame=F_DMG)
        rz = math(g, "SUBTRACT", math(g, "MULTIPLY", math(g, "ADD", kk, 1, loc=(loc[0] + 400, loc[1] - 1100), frame=F_DMG), G["Rise"], loc=(loc[0] + 500, loc[1] - 1100), frame=F_DMG), rnd(pi, 0.0, 0.012, seed_base + 3, (loc[0] + 400, loc[1] - 1200)), loc=(loc[0] + 600, loc[1] - 1100), frame=F_DMG)
        if on_top: rz = math(g, "ADD", math(g, "MULTIPLY", math(g, "ADD", kk, 1, loc=(loc[0] + 400, loc[1] - 1300), frame=F_DMG), G["Rise"], loc=(loc[0] + 500, loc[1] - 1300), frame=F_DMG), rnd(pi, 0.0, 0.08, seed_base + 4, (loc[0] + 400, loc[1] - 1400)), loc=(loc[0] + 600, loc[1] - 1300), frame=F_DMG)
        if kind == 4.0:                                                                                                   # a crack lives at the real junction: the body's front (inset behind the nosing), under the slab
            ry = math(g, "ADD", ry, G["Inset"], loc=(loc[0] + 700, loc[1] - 900), frame=F_DMG); rz = math(g, "SUBTRACT", rz, G["Slab"], loc=(loc[0] + 700, loc[1] - 1100), frame=F_DMG)
        sp = N(g, "GeometryNodeSetPosition", (loc[0] + 800, loc[1]), F_DMG); L(g, pl.outputs["Mesh"], sp.inputs["Geometry"]); L(g, xyz(g, rx, ry, rz, (loc[0] + 700, loc[1] - 600), F_DMG), sp.inputs["Position"])
        pick = rnd(kk, 0.0, 1.0, seed_base + 6, (loc[0] + 400, loc[1] - 1600)); keep = math(g, "LESS_THAN", pick, which_steps, loc=(loc[0] + 600, loc[1] - 1600), frame=F_DMG)
        dl = N(g, "GeometryNodeDeleteGeometry", (loc[0] + 950, loc[1]), F_DMG, domain="POINT"); L(g, sp.outputs["Geometry"], dl.inputs["Geometry"]); L(g, math(g, "SUBTRACT", 1.0, keep, loc=(loc[0] + 800, loc[1] - 1600), frame=F_DMG), dl.inputs["Selection"])
        rad = math(g, "MULTIPLY", rnd(pi, radius[0], radius[1], seed_base + 5, (loc[0] + 400, loc[1] - 1500)), G["Chip Scale"], loc=(loc[0] + 600, loc[1] - 1500), frame=F_DMG)
        pts = dl.outputs["Geometry"]
        for nm, v in (("sx_r", rad), ("sx_z", val(g, shape_z, (loc[0] + 600, loc[1] - 1700), F_DMG)), ("sx_t", val(g, kind, (loc[0] + 600, loc[1] - 1800), F_DMG)), ("sx_m", val(g, 0.0, (loc[0] + 600, loc[1] - 1900), F_DMG))):
            st = N(g, "GeometryNodeStoreNamedAttribute", (loc[0] + 1100 + 150 * len(nm), loc[1] - 300), F_DMG, data_type="FLOAT", domain="POINT"); st.inputs["Name"].default_value = nm; L(g, pts, st.inputs["Geometry"]); L(g, v, st.inputs["Value"]); pts = st.outputs["Geometry"]
        return pts
    def attr(nm, loc):
        n = N(g, "GeometryNodeInputNamedAttribute", loc, F_DMG, data_type="FLOAT"); n.inputs["Name"].default_value = nm; return n.outputs["Attribute"]
    def set_attr(geo, nm, v, loc):
        st = N(g, "GeometryNodeStoreNamedAttribute", loc, F_DMG, data_type="FLOAT", domain="POINT"); st.inputs["Name"].default_value = nm; L(g, geo, st.inputs["Geometry"]); L(g, v, st.inputs["Value"]); return st.outputs["Geometry"]
    # ---- the three contexts as point sets, THEN THE MIX: each context feels the others through proximity and smoothstep mix factors
    P_chip = points(1.0, 6, (0.005, 0.035), 1.0, False, 1.0, 0, (1000, -1300))
    P_spall = points(2.0, 2, (0.04, 0.08), 0.45, True, 0.3, 10, (1000, -2400))
    P_crack = points(4.0, 2, (0.012, 0.02), 2.5, False, 0.4, 20, (1000, -3500))
    # a chip near a spall grows (the flake's edge crumbles) and becomes a composite type 1 + 0.5 m
    d_cs = near_pts(P_spall, (2200, -1300)); m_chip = falloff(d_cs, 0.08, (2350, -1300))
    P_chip = set_attr(P_chip, "sx_r", math(g, "MULTIPLY", attr("sx_r", (2200, -1450)), math(g, "ADD", 1.0, math(g, "MULTIPLY", m_chip, 0.8, loc=(2450, -1400), frame=F_DMG), loc=(2550, -1450), frame=F_DMG), loc=(2650, -1450), frame=F_DMG), (2750, -1300))
    P_chip = set_attr(P_chip, "sx_t", math(g, "ADD", 1.0, math(g, "MULTIPLY", m_chip, 0.5, loc=(2450, -1550), frame=F_DMG), loc=(2550, -1550), frame=F_DMG), (2900, -1300))
    # a spall near a crack extends along it (scale y grows) and becomes 2 + 0.25 m
    d_sc = near_pts(P_crack, (2200, -2400)); m_spall = falloff(d_sc, 0.05, (2350, -2400))
    P_spall = set_attr(P_spall, "sx_z", math(g, "MULTIPLY", attr("sx_z", (2200, -2550)), math(g, "ADD", 1.0, math(g, "MULTIPLY", m_spall, 0.6, loc=(2450, -2500), frame=F_DMG), loc=(2550, -2550), frame=F_DMG), loc=(2650, -2550), frame=F_DMG), (2750, -2400))
    P_spall = set_attr(P_spall, "sx_t", math(g, "ADD", 2.0, math(g, "MULTIPLY", m_spall, 0.25, loc=(2450, -2650), frame=F_DMG), loc=(2550, -2650), frame=F_DMG), (2900, -2400))
    # cull: where two cutters would overlap, the bigger event owns the spot (crack yields to chip and spall; chip yields to a spall within its reach)
    d_cc = near_pts(P_chip, (2200, -3500)); d_cp = near_pts(P_spall, (2200, -3650))
    crack_keep = math(g, "MULTIPLY", math(g, "GREATER_THAN", d_cc, 0.04, loc=(2350, -3500), frame=F_DMG), math(g, "GREATER_THAN", d_cp, 0.06, loc=(2350, -3650), frame=F_DMG), loc=(2500, -3575), frame=F_DMG)
    dc = N(g, "GeometryNodeDeleteGeometry", (2650, -3500), F_DMG, domain="POINT"); L(g, P_crack, dc.inputs["Geometry"]); L(g, math(g, "SUBTRACT", 1.0, crack_keep, loc=(2550, -3750), frame=F_DMG), dc.inputs["Selection"])
    chip_keep = math(g, "GREATER_THAN", d_cs, math(g, "ADD", attr("sx_r", (2200, -3800)), 0.03, loc=(2350, -3800), frame=F_DMG), loc=(2500, -3800), frame=F_DMG)
    dch = N(g, "GeometryNodeDeleteGeometry", (2650, -1300), F_DMG, domain="POINT"); L(g, P_chip, dch.inputs["Geometry"]); L(g, math(g, "SUBTRACT", 1.0, chip_keep, loc=(2550, -3950), frame=F_DMG), dch.inputs["Selection"])
    # ---- ONE merged cutter set: spheres per point with the mixed radius and shape, then ONE difference (no overlaps).
    # The plaster fall (type 6) is not placed here any more (D5): the stairs part builds it as an OBJECT (damage.build_fall_cutter:
    # the exposed skin where an exposure field x warped noise passes the threshold) and hands it to the group's Fall Cutter input;
    # it gets its own EXACT difference after the chips' and the LAYERS frame types its pockets by proximity to it.
    allp = N(g, "GeometryNodeJoinGeometry", (2850, -2200), F_DMG); L(g, dch.outputs["Geometry"], allp.inputs["Geometry"]); L(g, P_spall, allp.inputs["Geometry"]); L(g, dc.outputs["Geometry"], allp.inputs["Geometry"])
    ico = N(g, "GeometryNodeMeshIcoSphere", (2850, -2500), F_DMG); ico.inputs["Radius"].default_value = 1.0; ico.inputs["Subdivisions"].default_value = 2
    ins = N(g, "GeometryNodeInstanceOnPoints", (3000, -2200), F_DMG); L(g, allp.outputs["Geometry"], ins.inputs["Points"]); L(g, ico.outputs["Mesh"], ins.inputs["Instance"]); r_x = attr("sx_r", (2900, -2500))
    L(g, xyz(g, r_x, math(g, "MULTIPLY", r_x, math(g, "ADD", 1.0, attr("sx_m", (2900, -2450)), loc=(3000, -2450), frame=F_DMG), loc=(3050, -2480), frame=F_DMG), math(g, "MULTIPLY", r_x, attr("sx_z", (2900, -2700)), loc=(3000, -2650), frame=F_DMG), (2950, -2600), F_DMG), ins.inputs["Scale"])   # sx_m reads 0 on every remaining context: y = sx_r
    rot = N(g, "FunctionNodeRandomValue", (3000, -2800), F_DMG, data_type="FLOAT_VECTOR"); L(g, N(g, "GeometryNodeInputIndex", (2900, -2800), F_DMG).outputs[0], rot.inputs["ID"]); rot.inputs["Seed"].default_value = 38
    rot.inputs["Min"].default_value = (0.0, 0.0, 0.0); rot.inputs["Max"].default_value = (6.283, 0.0, 0.0)   # an irregular turn about the flank normal
    ri = N(g, "GeometryNodeRotateInstances", (3100, -2500), F_DMG); L(g, ins.outputs["Instances"], ri.inputs["Instances"]); L(g, rot.outputs["Value"], ri.inputs["Rotation"]); ri.inputs["Local Space"].default_value = True
    cr = N(g, "GeometryNodeRealizeInstances", (3150, -2200), F_DMG); L(g, ri.outputs["Instances"], cr.inputs["Geometry"])
    cutters = set_attr(cr.outputs["Geometry"], "sx_t", attr("sx_t", (3000, -2350)), (3300, -2200))
    def cut(geo_in, cutter_geo, loc):
        d = N(g, "GeometryNodeMeshBoolean", loc, F_DMG, operation="DIFFERENCE", solver="EXACT"); L(g, geo_in, d.inputs["Mesh 1"]); L(g, cutter_geo, d.inputs["Mesh 2"])   # Float cannot see the nested shells (bricks inside the plaster box)
        d.inputs["Self Intersection"].default_value = True; d.inputs["Hole Tolerant"].default_value = True; return d.outputs["Mesh"]
    sep = N(g, "GeometryNodeSeparateGeometry", (2350, -300), F_DMG, domain="POINT"); L(g, zout.outputs["Steps"], sep.inputs["Geometry"]); L(g, math(g, "GREATER_THAN", attr("sx_part", (2250, -200)), 1.5, loc=(2350, -150), frame=F_DMG), sep.inputs["Selection"])   # bricks out of the boolean: they are only revealed, never cut
    diff = cut(sep.outputs[1], cutters, (2500, -400))   # output 1 = skin + slab; output 0 = the brick core
    # THE PLASTER FALL (type 6): the cutter is an OBJECT on the group's Fall Cutter input (set by the stairs part: damage.build_fall_cutter,
    # a shell +2 mm outside the skin to 21 mm inside, in the stair's frame). Its own EXACT difference sits after the chips'; the bricks
    # were separated out above, so they stand proud in the pockets and are never cut. Has Cutter False passes the chips' result through
    # unchanged: the Object Info of None is empty geometry, and the proximity that types the pockets would read 0 without the switch.
    oi = N(g, "GeometryNodeObjectInfo", (2450, -150), F_DMG); L(g, G["Fall Cutter"], oi.inputs["Object"]); oi.transform_space = "RELATIVE"
    fc = cut(diff, oi.outputs["Geometry"], (2650, -400))
    fsw = N(g, "GeometryNodeSwitch", (2800, -400), F_DMG, input_type="GEOMETRY"); L(g, G["Has Cutter"], fsw.inputs["Switch"]); L(g, diff, fsw.inputs["False"]); L(g, fc, fsw.inputs["True"])
    # ABRASION: no cutter; the trodden front band of every tread is dished 2 mm and typed 3
    ab = N(g, "GeometryNodeSetPosition", (2950, -400), F_DMG); L(g, fsw.outputs["Output"], ab.inputs["Geometry"])
    sxy = N(g, "ShaderNodeSeparateXYZ", (2850, -600), F_DMG); L(g, N(g, "GeometryNodeInputPosition", (2750, -600), F_DMG).outputs["Position"], sxy.inputs[0])
    fr = math(g, "FRACT", math(g, "DIVIDE", math(g, "SUBTRACT", sxy.outputs[1], G["First Nosing Y"], loc=(2750, -700), frame=F_DMG), G["Tread"], loc=(2850, -700), frame=F_DMG), loc=(2950, -700), frame=F_DMG)
    bandm = math(g, "MULTIPLY", math(g, "LESS_THAN", fr, 0.28, loc=(3050, -700), frame=F_DMG), math(g, "GREATER_THAN", fr, 0.0, loc=(3050, -650), frame=F_DMG), loc=(3150, -700), frame=F_DMG)   # the first 70 mm behind each nosing
    topz = math(g, "SUBTRACT", sxy.outputs[2], math(g, "MULTIPLY", math(g, "FLOOR", math(g, "DIVIDE", sxy.outputs[2], G["Rise"], loc=(2850, -800), frame=F_DMG), loc=(2950, -800), frame=F_DMG), G["Rise"], loc=(3050, -800), frame=F_DMG), loc=(3150, -800), frame=F_DMG)
    ontop = math(g, "LESS_THAN", topz, 0.003, loc=(3250, -800), frame=F_DMG)
    abm = math(g, "MULTIPLY", bandm, ontop, loc=(3300, -750), frame=F_DMG)
    dish = math(g, "MULTIPLY", math(g, "MULTIPLY", abm, math(g, "SUBTRACT", 0.28, fr, loc=(3400, -750), frame=F_DMG), loc=(3450, -750), frame=F_DMG), -0.025, loc=(3500, -750), frame=F_DMG)   # 7 mm deep at the nosing, fading to 0 at 70 mm
    L(g, xyz(g, sxy.outputs[0], sxy.outputs[1], math(g, "ADD", sxy.outputs[2], dish, loc=(3600, -700), frame=F_DMG), (3500, -600), F_DMG), ab.inputs["Position"])
    pre = N(g, "GeometryNodeStoreNamedAttribute", (2900, -300), F_DMG, data_type="FLOAT", domain="POINT"); pre.inputs["Name"].default_value = "sx_dtype"; L(g, ab.outputs["Geometry"], pre.inputs["Geometry"]); L(g, math(g, "MULTIPLY", abm, 3.0, loc=(2800, -200), frame=F_DMG), pre.inputs["Value"])   # typed from the ORIGINAL position, before the dish moves it
    ab = N(g, "GeometryNodeSetPosition", (2950, -400), F_DMG); L(g, pre.outputs["Geometry"], ab.inputs["Geometry"])
    F_LAY = frame(g, "6 LAYERS AND DETAIL  (depth, damage type, brick grid; stones instanced only inside real cuts)", (2600, 1200), (0.4, 0.3, 0.6))
    prox = N(g, "GeometryNodeProximity", (2700, 1500), F_LAY, target_element="FACES"); L(g, zout.outputs["Steps"], prox.inputs["Geometry"])
    pos = N(g, "GeometryNodeInputPosition", (2600, 1400), F_LAY).outputs["Position"]; L(g, pos, prox.inputs["Sample Position"])
    pr_cut = N(g, "GeometryNodeProximity", (2700, 1300), F_LAY, target_element="FACES"); L(g, cutters, pr_cut.inputs["Geometry"]); L(g, pos, pr_cut.inputs["Sample Position"])
    exposed = math(g, "LESS_THAN", pr_cut.outputs["Distance"], 0.0005, loc=(2850, 1500), frame=F_LAY)   # a cut face lies on a cutter's surface
    cut_only = exposed                                                                                                     # a cut face lies on a cutter; the dish is not a cut
    shallow = math(g, "LESS_THAN", prox.outputs["Distance"], 0.03, loc=(2850, 1340), frame=F_LAY)                                          # the aggregate skin: the first 25 mm; deeper is the brick core
    sd = N(g, "GeometryNodeStoreNamedAttribute", (2900, 1700), F_LAY, data_type="FLOAT", domain="POINT"); sd.inputs["Name"].default_value = "sx_depth"; L(g, pre.outputs["Geometry"], sd.inputs["Geometry"]); L(g, prox.outputs["Distance"], sd.inputs["Value"])
    # the damage type: the context whose points are nearest owns the face (1 chip, 2 spall, 4 crack); the shapes already carry the mix
    def near(geo, loc):
        pr = N(g, "GeometryNodeProximity", loc, F_LAY, target_element="POINTS"); L(g, geo, pr.inputs["Geometry"]); L(g, pos, pr.inputs["Sample Position"]); return pr.outputs["Distance"]
    def near_valid(geo, loc):                                                      # proximity to an EMPTY set returns 0, which would read as 'nearest'; an empty context is pushed to infinity
        d = near(geo, loc); ok = math(g, "GREATER_THAN", d, 0.0, loc=(loc[0] + 150, loc[1] - 120), frame=F_LAY)
        return math(g, "ADD", math(g, "MULTIPLY", d, ok, loc=(loc[0] + 300, loc[1] - 60), frame=F_LAY), math(g, "MULTIPLY", math(g, "SUBTRACT", 1.0, ok, loc=(loc[0] + 300, loc[1] - 160), frame=F_LAY), 1000.0, loc=(loc[0] + 450, loc[1] - 160), frame=F_LAY), loc=(loc[0] + 600, loc[1] - 100), frame=F_LAY)
    d1, d2, d4 = near_valid(dch.outputs["Geometry"], (2700, 1900)), near_valid(P_spall, (2700, 2200)), near_valid(dc.outputs["Geometry"], (2700, 2500))
    m12 = math(g, "LESS_THAN", d1, d2, loc=(2850, 1950), frame=F_LAY); dmin = math(g, "ADD", math(g, "MULTIPLY", m12, d1, loc=(2950, 1950), frame=F_LAY), math(g, "MULTIPLY", math(g, "SUBTRACT", 1.0, m12, loc=(2950, 2000), frame=F_LAY), d2, loc=(3050, 2000), frame=F_LAY), loc=(3150, 1975), frame=F_LAY)
    t12 = math(g, "ADD", math(g, "MULTIPLY", m12, 1.0, loc=(2950, 2050), frame=F_LAY), math(g, "MULTIPLY", math(g, "SUBTRACT", 1.0, m12, loc=(2950, 2100), frame=F_LAY), 2.0, loc=(3050, 2100), frame=F_LAY), loc=(3150, 2075), frame=F_LAY)
    m4 = math(g, "LESS_THAN", d4, dmin, loc=(3250, 1975), frame=F_LAY)
    typ34 = math(g, "ADD", math(g, "MULTIPLY", m4, 4.0, loc=(3350, 2025), frame=F_LAY), math(g, "MULTIPLY", math(g, "SUBTRACT", 1.0, m4, loc=(3350, 1925), frame=F_LAY), t12, loc=(3450, 1975), frame=F_LAY), loc=(3550, 2000), frame=F_LAY)
    typ_exposed = math(g, "MULTIPLY", typ34, cut_only, loc=(3650, 1900), frame=F_LAY)
    dtype = math(g, "MAXIMUM", typ_exposed, attr("sx_dtype", (3650, 1800)), loc=(3750, 1850), frame=F_LAY)   # 3 abrasion (stored earlier), 1/2/4 the cut context
    # the plaster fall pockets: typed 6 and sx_part 0 (plaster) where the cut result lies on the Fall Cutter's faces (within 0.5 mm),
    # the graph's own mechanism for its cutters and the only typing that survives EXACT (it carries no POINT attribute off the
    # cutter). Proximity to an EMPTY cutter reads 0 everywhere, so Has Cutter gates it.
    pr_fall = N(g, "GeometryNodeProximity", (2700, 1100), F_LAY, target_element="FACES"); L(g, oi.outputs["Geometry"], pr_fall.inputs["Geometry"]); L(g, pos, pr_fall.inputs["Sample Position"])
    on_fall = N(g, "FunctionNodeBooleanMath", (3000, 1100), F_LAY, operation="AND"); L(g, math(g, "LESS_THAN", pr_fall.outputs["Distance"], 0.0005, loc=(2850, 1100), frame=F_LAY), on_fall.inputs[0]); L(g, G["Has Cutter"], on_fall.inputs[1])
    dtype = math(g, "MAXIMUM", dtype, math(g, "MULTIPLY", on_fall.outputs[0], 6.0, loc=(3750, 1750), frame=F_LAY), loc=(3850, 1850), frame=F_LAY)
    st = N(g, "GeometryNodeStoreNamedAttribute", (3100, 1700), F_LAY, data_type="FLOAT", domain="POINT"); st.inputs["Name"].default_value = "sx_dtype"; L(g, sd.outputs["Geometry"], st.inputs["Geometry"]); L(g, dtype, st.inputs["Value"])
    sp0 = N(g, "GeometryNodeStoreNamedAttribute", (3200, 1700), F_LAY, data_type="FLOAT", domain="POINT"); sp0.inputs["Name"].default_value = "sx_part"; L(g, st.outputs["Geometry"], sp0.inputs["Geometry"]); sp0.inputs["Value"].default_value = 0.0; L(g, on_fall.outputs[0], sp0.inputs["Selection"])   # the pocket faces are plaster (sx_part 0)
    sxyz = N(g, "ShaderNodeSeparateXYZ", (2700, 2300), F_LAY); L(g, pos, sxyz.inputs[0])
    stg = math(g, "MULTIPLY", math(g, "FLOOR", math(g, "DIVIDE", sxyz.outputs[2], 0.1, loc=(2800, 2450), frame=F_LAY), loc=(2900, 2450), frame=F_LAY), 0.1, loc=(3000, 2450), frame=F_LAY)
    fx = math(g, "FRACT", math(g, "DIVIDE", math(g, "ADD", sxyz.outputs[0], stg, loc=(3100, 2350), frame=F_LAY), 0.2, loc=(3200, 2350), frame=F_LAY), loc=(3300, 2350), frame=F_LAY)
    fz = math(g, "FRACT", math(g, "DIVIDE", sxyz.outputs[2], 0.1, loc=(3100, 2250), frame=F_LAY), loc=(3200, 2250), frame=F_LAY)
    def ins(f, loc): return math(g, "MULTIPLY", math(g, "GREATER_THAN", f, 0.05, loc=loc, frame=F_LAY), math(g, "LESS_THAN", f, 0.95, loc=(loc[0], loc[1] - 80), frame=F_LAY), loc=(loc[0] + 150, loc[1]), frame=F_LAY)
    brickf = math(g, "MULTIPLY", ins(fx, (3350, 2350)), ins(fz, (3350, 2250)), loc=(3700, 2300), frame=F_LAY)
    sb = N(g, "GeometryNodeStoreNamedAttribute", (3300, 1700), F_LAY, data_type="FLOAT", domain="POINT"); sb.inputs["Name"].default_value = "sx_brick"; L(g, sp0.outputs["Geometry"], sb.inputs["Geometry"]); L(g, brickf, sb.inputs["Value"])
    # DETAIL ONLY WHERE THE DAMAGE IS REAL: stones instanced on the exposed faces, density by depth; nowhere else
    dps = N(g, "GeometryNodeDistributePointsOnFaces", (3500, 1700), F_LAY, distribute_method="RANDOM"); L(g, sb.outputs["Geometry"], dps.inputs["Mesh"])
    not_brick = math(g, "LESS_THAN", N(g, "GeometryNodeInputNamedAttribute", (3450, 1280), F_LAY, data_type="FLOAT").outputs["Attribute"] if False else attr("sx_part", (3450, 1280)), 1.5, loc=(3600, 1280), frame=F_LAY)
    chip_types = math(g, "MULTIPLY", math(g, "GREATER_THAN", dtype, 0.5, loc=(3450, 1180), frame=F_LAY), math(g, "LESS_THAN", dtype, 4.5, loc=(3450, 1100), frame=F_LAY), loc=(3600, 1140), frame=F_LAY)   # stones belong to chip, spall and crack faces only: never to the fall patches (they show bricks)
    L(g, math(g, "MULTIPLY", math(g, "MULTIPLY", math(g, "MULTIPLY", math(g, "MULTIPLY", cut_only, 900.0, loc=(3450, 1550), frame=F_LAY), shallow, loc=(3650, 1500), frame=F_LAY), not_brick, loc=(3750, 1400), frame=F_LAY), chip_types, loc=(3850, 1300), frame=F_LAY), dps.inputs["Density"])
    stone_r = N(g, "FunctionNodeRandomValue", (3550, 1350), F_LAY, data_type="FLOAT"); L(g, N(g, "GeometryNodeInputIndex", (3450, 1350), F_LAY).outputs[0], stone_r.inputs["ID"]); stone_r.inputs["Seed"].default_value = 3
    smin = next(x for x in stone_r.inputs if x.name == "Min" and x.type == "VALUE"); smax = next(x for x in stone_r.inputs if x.name == "Max" and x.type == "VALUE"); smin.default_value = 0.0012; smax.default_value = 0.003
    stone = N(g, "GeometryNodeMeshIcoSphere", (3550, 1250), F_LAY); stone.inputs["Subdivisions"].default_value = 1; L(g, next(o for o in stone_r.outputs if o.type == "VALUE"), stone.inputs["Radius"])
    sins = N(g, "GeometryNodeInstanceOnPoints", (3750, 1400), F_LAY); L(g, dps.outputs["Points"], sins.inputs["Points"]); L(g, stone.outputs["Mesh"], sins.inputs["Instance"])
    stones = N(g, "GeometryNodeRealizeInstances", (3900, 1400), F_LAY); L(g, sins.outputs["Instances"], stones.inputs["Geometry"])
    stones_t = N(g, "GeometryNodeStoreNamedAttribute", (4050, 1400), F_LAY, data_type="FLOAT", domain="POINT"); stones_t.inputs["Name"].default_value = "sx_dtype"; L(g, stones.outputs["Geometry"], stones_t.inputs["Geometry"]); stones_t.inputs["Value"].default_value = 5.0   # 5 = aggregate stone
    final = N(g, "GeometryNodeJoinGeometry", (4250, 1500), F_LAY); L(g, sb.outputs["Geometry"], final.inputs["Geometry"]); L(g, stones_t.outputs["Geometry"], final.inputs["Geometry"]); L(g, sep.outputs[0], final.inputs["Geometry"])   # the brick core joins after the cut
    sm = N(g, "GeometryNodeSetShadeSmooth", (4400, 1500), F_LAY); L(g, final.outputs["Geometry"], sm.inputs["Geometry"]); L(g, sm.outputs["Geometry"], go.inputs["Geometry"])
    # the material goes ON THE GEOMETRY too: the evaluated object's slots are rebuilt by Geometry Nodes and come back empty (every face rendered default grey)
    m = cement_material()
    setm = N(g, "GeometryNodeSetMaterial", (4550, 1500), F_LAY); L(g, sm.outputs["Geometry"], setm.inputs["Geometry"]); setm.inputs["Material"].default_value = m; L(g, setm.outputs["Geometry"], go.inputs["Geometry"])
    return g


# ================= THE MATERIAL: SX_cement_v3, reads the parts and the damage types (the owner, 25 Dec: the seen flank must carry the content) =================
def cement_material():
    """SX_cement_v3: a fresh tagged material every call (task E1 moves this builder into materials.py)"""
    m = _tag(bpy.data.materials.new("SX_cement_v3")); m.use_nodes = True; nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    def MN(kind, loc, **kw):
        n = nt.nodes.new(kind); n.location = loc
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def ML(a, b): nt.links.new(a, b)
    def mixc(fac, a, b, loc):                                                         # colour mix: fac 0 = a, 1 = b
        n = MN("ShaderNodeMix", loc, data_type="RGBA"); ML(fac, n.inputs[0])
        for slot, v in ((6, a), (7, b)):
            if isinstance(v, tuple): n.inputs[slot].default_value = v
            else: ML(v, n.inputs[slot])
        return n.outputs[2]
    def mixf(fac, a, b, loc):
        n = MN("ShaderNodeMix", loc, data_type="FLOAT"); ML(fac, n.inputs[0])
        for slot, v in ((2, a), (3, b)):
            if isinstance(v, (int, float)): n.inputs[slot].default_value = v
            else: ML(v, n.inputs[slot])
        return n.outputs[0]
    def A(nm, loc): n = MN("ShaderNodeAttribute", loc, attribute_name=nm); return n.outputs["Fac"]
    def mth(op, a, b, loc):
        n = MN("ShaderNodeMath", loc, operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: ML(v, n.inputs[i])
        return n.outputs[0]
    posn = MN("ShaderNodeNewGeometry", (-2400, 0)).outputs["Position"]
    def noise(scale, loc, detail=2.0):
        n = MN("ShaderNodeTexNoise", loc); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; ML(posn, n.inputs["Vector"]); return n.outputs["Fac"]
    blotch = noise(2.6, (-2200, 300), 3.0); grain = noise(260.0, (-2200, -300), 2.0); brickvar = noise(5.5, (-2200, 500), 1.0)
    vor = MN("ShaderNodeTexVoronoi", (-2200, -600), feature="F1"); vor.inputs["Scale"].default_value = 125.0; ML(posn, vor.inputs["Vector"]); agg = vor.outputs["Distance"]
    part = A("sx_part", (-2200, 900)); dtype = A("sx_dtype", (-2200, 1100)); depth = A("sx_depth", (-2200, 1300))
    # base: plaster, blotched toward a dirt tone
    plaster = mixc(blotch, (0.29, 0.27, 0.24, 1), (0.21, 0.19, 0.165, 1), (-1900, 300))
    slab = mixc(grain, (0.26, 0.255, 0.25, 1), (0.2, 0.195, 0.19, 1), (-1900, 100))
    brick = mixc(brickvar, (0.33, 0.16, 0.10, 1), (0.24, 0.12, 0.085, 1), (-1900, -100))
    is_slab = mth("GREATER_THAN", part, 0.5, (-2000, 800)); is_brick = mth("GREATER_THAN", part, 1.5, (-2000, 700))
    col = mixc(is_slab, plaster, slab, (-1700, 300)); col = mixc(is_brick, col, brick, (-1500, 300))
    rough = mixf(is_slab, 0.86, 0.88, (-1700, -200)); rough = mixf(is_brick, rough, 0.93, (-1500, -200))
    bumpf = grain
    # damage types, in order: 6 fall rim (raw plaster), 1 chip (aggregate), 2 spall (mortar tone), 4 crack (dark), 3 abrasion (worn, lighter, smooth), 5 stones (grey grit)
    def is_t(t, loc): return mth("GREATER_THAN", dtype, t - 0.25, loc) if t == 6 else mth("COMPARE", dtype, t, loc) if False else MN("ShaderNodeMath", loc, operation="COMPARE").outputs[0]
    def type_mask(t, loc):
        n = MN("ShaderNodeMath", loc, operation="COMPARE"); ML(dtype, n.inputs[0]); n.inputs[1].default_value = t; n.inputs[2].default_value = 0.3; return n.outputs[0]
    t6, t1, t2, t4, t3, t5 = type_mask(6, (-2000, 600)), type_mask(1, (-2000, 500)), type_mask(2, (-2000, 400)), type_mask(4, (-2000, 300)), type_mask(3, (-2000, 200)), type_mask(5, (-2000, 100))
    col = mixc(t6, col, (0.34, 0.315, 0.28, 1), (-1300, 300))
    aggregate = mixc(mth("GREATER_THAN", agg, 0.22, (-1900, -600)), (0.17, 0.165, 0.16, 1), (0.3, 0.28, 0.25, 1), (-1700, -600))
    col = mixc(t1, col, aggregate, (-1100, 300)); rough = mixf(t1, rough, 0.92, (-1300, -200)); bumpf = mixf(t1, bumpf, mixf(mth("GREATER_THAN", agg, 0.22, (-1700, -800)), 0.0, 1.0, (-1500, -800)), (-1100, -600))
    col = mixc(t2, col, mixc(grain, (0.25, 0.2, 0.16, 1), (0.2, 0.16, 0.13, 1), (-1500, -900)), (-900, 300)); rough = mixf(t2, rough, 0.94, (-1100, -200))
    col = mixc(t4, col, (0.055, 0.05, 0.045, 1), (-700, 300)); rough = mixf(t4, rough, 0.95, (-900, -200))
    col = mixc(t3, col, mixc(grain, (0.3, 0.285, 0.26, 1), (0.27, 0.255, 0.23, 1), (-1500, -1000)), (-500, 300)); rough = mixf(t3, rough, 0.7, (-700, -200))
    col = mixc(t5, col, mixc(grain, (0.2, 0.19, 0.18, 1), (0.31, 0.295, 0.27, 1), (-1500, -1100)), (-300, 300)); rough = mixf(t5, rough, 0.55, (-500, -200))
    # a fresh cut is a touch darker at its floor (depth reads how far in we are)
    col = mixc(mth("MULTIPLY", mth("MINIMUM", mth("MULTIPLY", depth, 25.0, (-1900, -1200)), 1.0, (-1800, -1200)), mth("GREATER_THAN", dtype, 0.5, (-1800, -1300)), (-1700, -1250)), col, (0.19, 0.18, 0.16, 1), (-100, 300))
    ML(col, bsdf.inputs["Base Color"]); ML(rough, bsdf.inputs["Roughness"]); bsdf.inputs["Specular IOR Level"].default_value = 0.35
    bmp = MN("ShaderNodeBump", (-100, -300)); bmp.inputs["Strength"].default_value = 0.25; bmp.inputs["Distance"].default_value = 0.0015; ML(bumpf, bmp.inputs["Height"]); ML(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# ---- the object: a tagged carrier mesh carrying the graph as a NODES modifier; the geometry is whatever the graph makes
def stair_object(g, name, location=(0, 0, 0)):
    """a mesh object named `name` in the scene collection with node group g on a NODES modifier at `location`;
    the mesh and the object are tagged like every datablock build() makes."""
    me = _tag(bpy.data.meshes.new(name)); me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    ob = _tag(bpy.data.objects.new(name, me)); bpy.context.scene.collection.objects.link(ob); md = ob.modifiers.new("SX_stairs_bricks", "NODES"); md.node_group = g
    ob.location = location
    return ob
