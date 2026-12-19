// house_v3.js — THE WHOLE HOUSE AS ONE GEOMETRY NODE GROUP.
// The plan (vault/house_plan_v3.json) becomes ONE base mesh: wall runs as
// edges, openings / rooms / furniture as points with attributes. ONE node
// group turns that data into the house: walls swept along the runs and
// unioned into one solid, openings cut by Mesh Boolean, floors and
// ceilings instanced per room, furniture instanced and realized, material
// index per part. No object carries a scale: every dimension is mesh data
// or a node input (Wall Height, Wall Thickness) — retune, never rebuild.
// Lights and cameras are the only other objects.
const plan = JSON.parse(fs.read('house_plan_v3.json'));
const H = plan.wall_height, T = plan.wall_thickness;

// ---------------------------------------------------------------- materials
const mats = plan.materials.map((m) => {
  const mt = D.materials.new(m.name); mt.use_nodes = true;
  const b = mt.node_tree.nodes.get("Principled BSDF");
  b.inputs["Base Color"].default_value = [m.rgb[0], m.rgb[1], m.rgb[2], 1];
  b.inputs["Roughness"].default_value = m.rough;
  b.inputs["Metallic"].default_value = m.metal;
  if (m.alpha !== undefined) { b.inputs["Alpha"].default_value = m.alpha; mt.blend_method = "BLEND"; }
  if (m.transmission !== undefined) b.inputs["Transmission Weight"].default_value = m.transmission;
  if (m.emission !== undefined) {
    b.inputs["Emission Color"].default_value = [...m.emission, 1];
    b.inputs["Emission Strength"].default_value = m.emission_strength ?? 5;
  }
  return mt;
});

// ---------------------------------------------------------------- base mesh = the plan
// vertex kinds: 0 wall vertex (edges = runs), 1 opening, 2 room, 3 furniture
const V = [], E = [];
const kind = [], w = [], sill = [], head = [], rot = [], glass = [];
const sx = [], sy = [], sz = [], zb = [], mat = [];
function push(k, x, y, z, a) {
  const i = V.length; V.push([x, y, z]);
  kind.push(k); w.push(a?.w ?? 0); sill.push(a?.sill ?? 0); head.push(a?.head ?? 0);
  rot.push(a?.rot ?? 0); glass.push(a?.glass ?? 0); sx.push(a?.sx ?? 0); sy.push(a?.sy ?? 0);
  sz.push(a?.sz ?? 0); zb.push(a?.zb ?? 0); mat.push(a?.mat ?? 0);
  return i;
}
for (const r of plan.walls) {          // centreline runs, lifted off the floor
  const a = push(0, r[0], r[1], 0.0, null), b = push(0, r[2], r[3], 0.0, null);
  E.push([a, b]);
}
for (const o of plan.openings) push(1, o.cx, o.cy, 0.0, { w: o.w, sill: o.sill, head: o.head, rot: o.rot, glass: o.kind === "window" ? 1 : 0 });
for (const r of plan.rooms) {          // room centre + size -> floor + ceiling
  const [x0, y0, x1, y1] = r.rect;
  push(2, (x0 + x1) / 2, (y0 + y1) / 2, 0.0, { sx: x1 - x0, sy: y1 - y0, mat: r.mat });
}
for (const f of plan.furniture) push(3, f.at[0], f.at[1], f.at[2], { sx: f.size[0], sy: f.size[1], sz: f.size[2], rot: f.rot, mat: f.mat });

const base = D.meshes.new("HousePlan");
base.from_pydata(V, E, []);
const F32 = (arr) => new Float32Array(arr);
const I32 = (arr) => new Int32Array(arr);
function attr(name, type, arr) {
  const a = base.attributes.new({ name, type, domain: "POINT" });
  a.data.foreach_set("value", type === "INT" ? I32(arr) : F32(arr));
}
attr("kind", "INT", kind);
attr("w", "FLOAT", w); attr("sill", "FLOAT", sill); attr("head", "FLOAT", head);
attr("rot", "FLOAT", rot); attr("glass", "INT", glass);
attr("sx", "FLOAT", sx); attr("sy", "FLOAT", sy); attr("sz", "FLOAT", sz);
attr("mat", "INT", mat);
const house = D.objects.new("House", base);
C.scene.collection.objects.link(house);
for (const m of mats) base.materials.append(m);
// The plan mesh is the MATERIAL CARRIER (swept/instanced geometry carries
// no material list — measured 19 Dec): it is joined first with a 'carrier'
// tag stored just before the join, so its slots lead the merged list, and
// its vertices are deleted right after the merge.

// ---------------------------------------------------------------- node group
const t = D.node_groups.new("HouseGN", "GeometryNodeTree");
t.interface.new_socket({ name: "Geometry", in_out: "INPUT", socket_type: "NodeSocketGeometry" });
t.interface.new_socket({ name: "Geometry", in_out: "OUTPUT", socket_type: "NodeSocketGeometry" });
const sH = t.interface.new_socket({ name: "Wall Height", in_out: "INPUT", socket_type: "NodeSocketFloat" }); sH.default_value = H;
const sT = t.interface.new_socket({ name: "Wall Thickness", in_out: "INPUT", socket_type: "NodeSocketFloat" }); sT.default_value = T;
const sC = t.interface.new_socket({ name: "Ceiling", in_out: "INPUT", socket_type: "NodeSocketBool" }); sC.default_value = (params && params.ceiling !== undefined) ? params.ceiling : true;

const N = (type, name, props) => {
  const n = t.nodes.new(type); if (name) n.name = name; n.label = name || type;
  if (props) for (const [k, v] of Object.entries(props)) n[k] = v;
  return n;
};
const L = (a, ao, b, bi) => t.links.new(typeof ao === "number" ? a.outputs[ao] : a.outputs.get(ao), typeof bi === "number" ? b.inputs[bi] : b.inputs.get(bi));
const named = (name, dtype) => { const n = N("GeometryNodeInputNamedAttribute", "attr_" + name, { data_type: dtype }); n.inputs["Name"].default_value = name; return n; };
const math = (op, a, b, name) => { const n = N("ShaderNodeMath", name || op, { operation: op }); if (a !== null) n.inputs[0].default_value = a; if (b !== null) n.inputs[1].default_value = b; return n; };
const xyz = (name) => N("ShaderNodeCombineXYZ", name || "xyz");
// material index is carried as a named FACE attribute through the join
// (a Join with mixed branches flattened material_index to 0 — measured
// 19 Dec) and set ONCE after the join
const storeMI = (name) => { const n = N("GeometryNodeStoreNamedAttribute", name, { data_type: "INT", domain: "FACE" }); n.inputs["Name"].default_value = "mi"; return n; };

const gi = N("NodeGroupInput", "plan"), go = N("NodeGroupOutput", "house");
const isKind = (k, name) => { const n = N("FunctionNodeCompare", name, { operation: "EQUAL", data_type: "INT" }); L(named("kind", "INT"), "Attribute", n, "A"); n.inputs["B"].default_value = k; return n; };
const keepKind = (k, name) => {   // geometry reduced to one vertex kind
  const n = N("GeometryNodeDeleteGeometry", name, { domain: "POINT", mode: "ALL" });
  L(gi, "Geometry", n, "Geometry");
  const ne = N("FunctionNodeBooleanMath", name + "_ne", { operation: "NOT" });
  L(isKind(k, name + "_is"), "Result", ne, 0);
  L(ne, "Boolean", n, "Selection");
  return n;
};
const kKind = named("kind", "INT");

// ---- walls: runs -> curves -> swept profile (T x H) -> fill caps -> union
const wallPts = keepKind(0, "wall_runs");
const m2c = N("GeometryNodeMeshToCurve", "runs_to_curves"); L(wallPts, "Geometry", m2c, "Mesh");
const quad = N("GeometryNodeCurvePrimitiveQuadrilateral", "wall_profile");   // RECTANGLE
L(gi, "Wall Thickness", quad, "Width"); L(gi, "Wall Height", quad, "Height");
const prof = N("GeometryNodeTransform", "profile_up");
const hx = math("MULTIPLY", null, 0.5, "half_height"); L(gi, "Wall Height", hx, 0);
L(quad, "Curve", prof, "Geometry");
// the profile's local Y maps to world -Z on a flat XY run (measured:
// walls went 0..-H), so the rectangle is shifted by -H/2 to stand up
const hxneg = math("MULTIPLY", null, -1.0, "half_height_neg"); L(hx, "Value", hxneg, 0);
const profT = xyz("profile_shift"); L(hxneg, "Value", profT, "Y"); L(profT, "Vector", prof, "Translation");
const c2m = N("GeometryNodeCurveToMesh", "sweep_walls");
L(m2c, "Curve", c2m, "Curve"); L(prof, "Geometry", c2m, "Profile Curve"); c2m.inputs["Fill Caps"].default_value = true;
// union the overlapping corner shells into one solid (self-intersection)
const uni = N("GeometryNodeMeshBoolean", "walls_union", { operation: "UNION", solver: "EXACT" });
L(c2m, "Mesh", uni, 0); L(c2m, "Mesh", uni, 1); uni.inputs["Self Intersection"].default_value = true;

// ---- openings: cutter boxes from the opening points
const opPts = keepKind(1, "opening_points");
const cube = N("GeometryNodeMeshCube", "unit_cube"); cube.inputs["Size"].default_value = [1, 1, 1];
const opScale = xyz("opening_scale");
L(named("w", "FLOAT"), "Attribute", opScale, "X");
const t4 = math("MULTIPLY", null, 4.0, "thick_x4"); L(gi, "Wall Thickness", t4, 0); L(t4, "Value", opScale, "Y");
const oh = math("SUBTRACT", null, null, "open_h"); L(named("head", "FLOAT"), "Attribute", oh, 0); L(named("sill", "FLOAT"), "Attribute", oh, 1); L(oh, "Value", opScale, "Z");
const eul = xyz("opening_euler"); L(named("rot", "FLOAT"), "Attribute", eul, "Z");
const e2r = N("FunctionNodeEulerToRotation", "opening_rot"); L(eul, "Vector", e2r, "Euler");
const iop = N("GeometryNodeInstanceOnPoints", "openings_as_boxes");
L(opPts, "Geometry", iop, "Points"); L(cube, "Mesh", iop, "Instance"); L(e2r, "Rotation", iop, "Rotation"); L(opScale, "Vector", iop, "Scale");
const spos = N("GeometryNodeSetPosition", "opening_points_lift");
const oh2 = math("MULTIPLY", null, 0.5, "open_h_half"); L(oh, "Value", oh2, 0);          // (head - sill) / 2
const oc = math("ADD", null, null, "open_c"); L(named("sill", "FLOAT"), "Attribute", oc, 0); L(oh2, "Value", oc, 1);   // sill + h/2
const lift = xyz("opening_lift"); L(oc, "Value", lift, "Z");
L(opPts, "Geometry", spos, "Geometry"); L(lift, "Vector", spos, "Offset");
const iop2 = N("GeometryNodeInstanceOnPoints", "openings_as_boxes_at_height");
L(spos, "Geometry", iop2, "Points"); L(cube, "Mesh", iop2, "Instance"); L(e2r, "Rotation", iop2, "Rotation"); L(opScale, "Vector", iop2, "Scale");
const reaOp = N("GeometryNodeRealizeInstances", "openings_real"); L(iop2, "Instances", reaOp, "Geometry");
const cut = N("GeometryNodeMeshBoolean", "walls_cut", { operation: "DIFFERENCE", solver: "EXACT" });
L(uni, "Mesh", cut, 0); L(reaOp, "Geometry", cut, 1); cut.inputs["Self Intersection"].default_value = true;
// the wall sweep marks its faces SMOOTH and the boolean leaves n-gons —
// together they smear gradients across the walls (measured: 104 of 148
// wall faces smooth) — walls are flat shaded at the source
const wallFlat = N("GeometryNodeSetShadeSmooth", "walls_flat_shaded"); wallFlat.inputs["Shade Smooth"].default_value = false;
L(cut, "Mesh", wallFlat, "Geometry");
const wallMat = storeMI("walls_material");
L(wallFlat, "Geometry", wallMat, "Geometry"); wallMat.inputs["Value"].default_value = 1;

// ---- rooms: floor + ceiling slabs
const roomPts = keepKind(2, "room_points");
const roomScale = xyz("room_scale"); L(named("sx", "FLOAT"), "Attribute", roomScale, "X"); L(named("sy", "FLOAT"), "Attribute", roomScale, "Y"); roomScale.inputs["Z"].default_value = 0.05;
// positions are set on the POINTS before instancing: a Translate
// Instances lift is multiplied by the instance scale (measured: the
// ceiling sat at 0.14 m instead of 2.8)
const spf = N("GeometryNodeSetPosition", "floor_points_down"); L(roomPts, "Geometry", spf, "Geometry"); spf.inputs["Offset"].default_value = [0, 0, -0.025];
const irf = N("GeometryNodeInstanceOnPoints", "floor_slabs_at_height"); L(spf, "Geometry", irf, "Points"); L(cube, "Mesh", irf, "Instance"); L(roomScale, "Vector", irf, "Scale");
const rf = N("GeometryNodeRealizeInstances", "floor_real"); L(irf, "Instances", rf, "Geometry");
const fm = storeMI("floor_material"); L(rf, "Geometry", fm, "Geometry"); L(named("mat", "INT"), "Attribute", fm, "Value");
const cz = math("ADD", null, 0.025, "ceil_z"); L(gi, "Wall Height", cz, 0);
const czv = xyz("ceiling_lift"); L(cz, "Value", czv, "Z");
const spc = N("GeometryNodeSetPosition", "ceiling_points_up"); L(roomPts, "Geometry", spc, "Geometry"); L(czv, "Vector", spc, "Offset");
const ic = N("GeometryNodeInstanceOnPoints", "ceiling_slabs"); L(spc, "Geometry", ic, "Points"); L(cube, "Mesh", ic, "Instance"); L(roomScale, "Vector", ic, "Scale"); L(gi, "Ceiling", ic, "Selection");   // the Ceiling input is live
const rc = N("GeometryNodeRealizeInstances", "ceiling_real"); L(ic, "Instances", rc, "Geometry");
const cm = storeMI("ceiling_material"); L(rc, "Geometry", cm, "Geometry"); cm.inputs["Value"].default_value = 2;

// ---- furniture: boxes from the furniture points, material by index
const furPts = keepKind(3, "furniture_points");
const furScale = xyz("furniture_scale"); L(named("sx", "FLOAT"), "Attribute", furScale, "X"); L(named("sy", "FLOAT"), "Attribute", furScale, "Y"); L(named("sz", "FLOAT"), "Attribute", furScale, "Z");
const feul = xyz("furniture_euler"); L(named("rot", "FLOAT"), "Attribute", feul, "Z");
const fe2r = N("FunctionNodeEulerToRotation", "furniture_rot"); L(feul, "Vector", fe2r, "Euler");
const ifu = N("GeometryNodeInstanceOnPoints", "furniture_boxes");
L(furPts, "Geometry", ifu, "Points"); L(cube, "Mesh", ifu, "Instance"); L(fe2r, "Rotation", ifu, "Rotation"); L(furScale, "Vector", ifu, "Scale");
const rfz = N("GeometryNodeRealizeInstances", "furniture_real"); L(ifu, "Instances", rfz, "Geometry");
const fm2 = storeMI("furniture_material"); L(rfz, "Geometry", fm2, "Geometry"); L(named("mat", "INT"), "Attribute", fm2, "Value");

// ---- join
const join = N("GeometryNodeJoinGeometry", "house_join");
// the plan mesh carries the material slots; swept/instanced geometry
// carries none (measured: Join then flattens indices to 0) — so the
// EMPTIED plan mesh (materials only, no loose vertices) is the FIRST
// join input and every material index maps onto the slot list
const slotCarry = N("GeometryNodeStoreNamedAttribute", "slots_carrier", { data_type: "INT", domain: "POINT" });
slotCarry.inputs["Name"].default_value = "carrier"; slotCarry.inputs["Value"].default_value = 1;
L(gi, "Geometry", slotCarry, "Geometry");
L(wallMat, "Geometry", join, 0); L(fm, "Geometry", join, 0); L(cm, "Geometry", join, 0); L(fm2, "Geometry", join, 0);
// join merges material lists in REVERSE link order (measured) — the
// carrier is linked LAST so its 24 slots take indices 0..23
L(slotCarry, "Geometry", join, 0);
const allFlat = N("GeometryNodeSetShadeSmooth", "house_flat_shaded"); allFlat.inputs["Shade Smooth"].default_value = false;
L(join, "Geometry", allFlat, "Geometry");
const dropCarrier = N("GeometryNodeDeleteGeometry", "drop_carrier_vertex", { domain: "POINT", mode: "ALL" });
const isCarrier = N("FunctionNodeCompare", "is_carrier", { operation: "EQUAL", data_type: "INT" });
L(named("carrier", "INT"), "Attribute", isCarrier, "A"); isCarrier.inputs["B"].default_value = 1;
L(allFlat, "Geometry", dropCarrier, "Geometry"); L(isCarrier, "Result", dropCarrier, "Selection");
const miAfter = N("GeometryNodeSetMaterialIndex", "material_index_after_join");
L(dropCarrier, "Geometry", miAfter, "Geometry");
const miAttr = named("mi", "INT"); L(miAttr, "Attribute", miAfter, "Material Index");
L(miAfter, "Geometry", go, "Geometry");

const mod = house.modifiers.new("HouseGN", "NODES"); mod.node_group = t;

// ---------------------------------------------------------------- world, lights, cameras
const w0 = D.worlds.new("World"); C.scene.world = w0; w0.use_nodes = true;
const bg = w0.node_tree.nodes.get("Background");
bg.inputs[0].default_value = [0.55, 0.65, 0.8, 1]; bg.inputs[1].default_value = 0.55;
function aim(ob, target) {
  const d = Vector(target).sub(Vector(ob.location.toArray()));
  ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler();
}
for (const li of plan.lights) {
  bpy.ops.object.light_add({ type: li.type, location: li.at });
  const l = C.active_object; l.name = li.name; l.data.energy = li.energy;
  if (li.color) l.data.color = li.color;
  if (li.type === "AREA") { l.data.size = li.size; aim(l, li.target); }
  if (li.type === "SUN") { l.data.angle = li.angle ?? 0.02; aim(l, li.target); }
  if (li.type === "POINT") l.data.shadow_soft_size = li.radius ?? 0.1;
}
for (const ci of plan.cameras) {
  bpy.ops.object.camera_add({ location: ci.at });
  const c = C.active_object; c.name = ci.name; aim(c, ci.target); c.data.lens = 22;
}
C.scene.camera = D.objects.get(plan.cameras[0].name);
C.scene.render.engine = "BLENDER_EEVEE";
C.scene.render.resolution_x = 576; C.scene.render.resolution_y = 1024;
C.scene.view_settings.exposure = -0.35;
try { C.scene.view_settings.look = "AgX - Medium High Contrast"; } catch (e) {}

// ---------------------------------------------------------------- verify: no object scale, one house mesh
const scales = [];
for (const ob of D.objects) {
  const s = ob.scale; if (Math.abs(s[0] - 1) > 1e-6 || Math.abs(s[1] - 1) > 1e-6 || Math.abs(s[2] - 1) > 1e-6) scales.push(ob.name);
}
let me = base;
try { const dg = C.evaluated_depsgraph_get(); me = house.evaluated_get(dg).data; } catch (e) {}
return {
  objects: D.objects.length, house_objects: 1, lights: plan.lights.length, cameras: plan.cameras.length,
  objects_with_scale: scales, plan_vertices: V.length, wall_runs: E.length,
  evaluated: { verts: me.vertices.length, polys: me.polygons.length, materials: me.materials.length },
  node_group: t.name, nodes: t.nodes.length,
};
