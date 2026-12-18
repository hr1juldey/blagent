// Wall with a door and two windows — via blagent BakuLane.
const X = 12.0;
function box(name, size, at) {
  bpy.ops.mesh.primitive_cube_add({ size: 1, location: at });
  const ob = C.active_object; ob.name = name; ob.data.name = name;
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
function glassMat() {
  const m = D.materials.new("glass_pane"); m.use_nodes = true;
  const b = m.node_tree.nodes.get("Principled BSDF");
  b.inputs["Base Color"].default_value = [0.85, 0.92, 0.95, 1];
  b.inputs["Roughness"].default_value = 0.05;
  b.inputs["Transmission Weight"].default_value = 1.0;
  b.inputs["Alpha"].default_value = 0.35;
  // acoustic spec rides the same material (coupling law)
  m["blagent.material"] = JSON.stringify({
    acoustic: { transmission: [0.95,0.94,0.92,0.88,0.80,0.68,0.52,0.40],
                absorption:  [0.08,0.07,0.06,0.05,0.04,0.04,0.03,0.03],
                scattering: 0.1 } });
  return m;
}
// WallSpec(size=(6,0.2,3), door center=1.5, windows 3.5 & 5.0)
// wall runs along x at y=6 (north of the audio room)
const wall = box("H_Wall", [6, 0.2, 3], [3, 6.1, 1.5]);
// door: 0.9 wide from floor
bool(wall, box("cut", [0.9, 0.4, 2.1], [1.5, 6.1, 1.05]), "DIFFERENCE");
// windows: 1.2 wide, sill 0.9, head 2.1
for (const cx of [3.5, 5.0])
  bool(wall, box("cut", [1.2, 0.4, 1.2], [cx, 6.1, 1.5]), "DIFFERENCE");
// glass panes: 8 mm solids centered in the openings
const gm = glassMat();
for (const cx of [3.5, 5.0]) {
  const g = box("H_Glass", [1.2, 0.008, 1.2], [cx, 6.1, 1.5]);
  g.data.materials.append(gm);
}
return { wall_verts: wall.data.vertices.length,
         glass: Array.from(D.objects)
           .filter(o => o.name.startsWith("H_Glass")).length };
