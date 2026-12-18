// Audioroom + balcony, built as SOLIDS through Baku (bpy-style JS).
// One script.run; failed runs roll back by default.
const X = 12.0; // the balcony parks beside the audio room

function box(name, size, at) {
  bpy.ops.mesh.primitive_cube_add({ size: 1, location: at });
  const ob = C.active_object;
  ob.name = name;
  ob.data.name = name;
  ob.data.transform(Matrix.Diagonal([size[0], size[1], size[2], 1]));
  return ob;
}
function bool(target, cutter, op) {
  const m = target.modifiers.new("bool", "BOOLEAN");
  m.operation = op; m.solver = "EXACT"; m.object = cutter;
  bpy.ops.object.modifier_apply({ modifier: m.name },
                                { active_object: target });
  D.objects.remove(cutter, { do_unlink: true });
}
function mat(name, rgb, rough, metal) {
  const m = D.materials.new(name); m.use_nodes = true;
  const b = m.node_tree.nodes.get("Principled BSDF");
  b.inputs["Base Color"].default_value = [rgb[0], rgb[1], rgb[2], 1];
  b.inputs["Roughness"].default_value = rough;
  b.inputs["Metallic"].default_value = metal;
  return m;
}
function aim(ob, target) {
  const d = Vector(target).sub(Vector(ob.location.toArray()));
  ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler();
}

// ---- materials (one material = visual + acoustic spec, blagent law)
const plaster = mat("wall_plaster", [0.82, 0.80, 0.76], 0.9, 0);
const concrete = mat("concrete_block_coarse", [0.55, 0.55, 0.53], 0.92, 0);
const wood = mat("wood_panel_hollow", [0.42, 0.27, 0.13], 0.7, 0);
const metal = mat("rail_metal", [0.25, 0.26, 0.28], 0.35, 0.9);

// ---- audio room: hollow shell = solid minus solid
const shell = box("shell", [8, 4, 3], [4, 2, 1.5]);
bool(shell, box("inner", [7.8, 3.8, 2.9], [4, 2, 1.5]), "DIFFERENCE");
shell.data.materials.append(concrete);
const part = box("part", [0.1, 3.8, 2.9], [3.5, 2, 1.5]);
bool(part, box("door", [0.3, 1.2, 2.1], [3.5, 1.5, 1.15]), "DIFFERENCE");
part.data.materials.append(wood);

// ---- balcony (the attached open structure)
const wall = box("B_Wall", [4, 0.2, 3], [2 + X, 0.1, 1.5]);
bool(wall, box("B_Door", [0.9, 0.4, 2.1], [2 + X, 0.1, 1.05]), "DIFFERENCE");
wall.data.materials.append(plaster);
const slab = box("B_Slab", [3, 1.5, 0.15], [2 + X, 0.95, -0.075]);
slab.data.materials.append(concrete);
const rail = box("B_Rail", [3, 0.05, 0.05], [2 + X, 1.675, 1.025]);
bool(rail, box("B_L", [0.05, 1.5, 0.05], [0.525 + X, 0.95, 1.025]), "UNION");
bool(rail, box("B_R", [0.05, 1.5, 0.05], [3.475 + X, 0.95, 1.025]), "UNION");
for (const x of [0.525, 3.475])
  bool(rail, box("B_P", [0.05, 0.05, 1.02], [x + X, 1.675, 0.51]), "UNION");
for (let i = 1; i < 24; i++)
  bool(rail, box("B_b", [0.025, 0.025, 1.02],
                 [0.55 + i * 0.12 + X, 1.675, 0.51]), "UNION");
for (let i = 1; i < 12; i++)
  for (const x of [0.525, 3.475])
    bool(rail, box("B_b", [0.025, 0.025, 1.02],
                   [x + X, 0.2 + i * 0.125, 0.51]), "UNION");
rail.data.materials.append(metal);

// ---- light: a world has light (embodiment law)
const w = D.worlds.new("World"); C.scene.world = w;
w.use_nodes = true;
w.node_tree.nodes.get("Background").inputs[0].default_value =
  [0.28, 0.30, 0.34, 1];
w.node_tree.nodes.get("Background").inputs[1].default_value = 0.6;
bpy.ops.object.light_add({ type: "SUN", location: [12, -6, 10] });
const sun = C.active_object; sun.name = "Sun";
sun.data.energy = 4; aim(sun, [4, 2, 0]);
for (const [nm, loc, tgt, e] of [
    ["KeyA", [2, 2, 2.85], [2, 2, 0], 150],
    ["KeyB", [6, 2, 2.85], [6, 2, 0], 150],
    ["KeyBalcony", [2 + X, 0.95, 2.8], [2 + X, 0.95, 0], 120]]) {
  bpy.ops.object.light_add({ type: "AREA", location: loc });
  const l = C.active_object; l.name = nm; l.data.energy = e;
  l.data.size = 0.8; aim(l, tgt);
}

// ---- cameras: the camera is a person (Listener = the microphone)
bpy.ops.object.camera_add({ location: [1.5, 2.0, 1.5] });
const cam = C.active_object; cam.name = "Listener";
aim(cam, [3.5, 1.5, 1.2]);
C.scene.camera = cam;
bpy.ops.object.camera_add({ location: [15.5 + X, 5.5, 2.4] });
const cam2 = C.active_object; cam2.name = "BalconyCam";
aim(cam2, [14 + X, 0.6, 0.7]);

// ---- speaker facing the listener (reflex law, done right this time)
bpy.ops.object.speaker_add({ location: [6, 2, 1.5] });
const spk = C.active_object; spk.name = "Voice1";
aim(spk, [1.5, 2.0, 1.5]);

return {
  objects: Array.from(D.objects).map(o => o.name).sort(),
  meshes: Array.from(D.objects).filter(o => o.type === "MESH").length,
};
