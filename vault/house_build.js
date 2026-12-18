// house_build.js — builds the house from house_plan.json as SOLIDS.
// One script.run; failed runs roll back. Plan-agnostic: rooms are
// rectangles with wall openings (door/window), furniture is boxes
// with materials, lights follow the walkthrough (daylight through
// the living window + warm practicals), cameras come from poses.json
// (COLMAP) when present.
const plan = JSON.parse(fs.read('house_plan.json'));

const T = 0.12;           // wall thickness
const CEIL = plan.ceiling ?? 2.8;
const mats = {};
function mat(name, rgb, rough = 0.6, metal = 0, extra = {}) {
  if (mats[name]) return mats[name];
  const m = D.materials.new(name); m.use_nodes = true;
  const b = m.node_tree.nodes.get("Principled BSDF");
  b.inputs["Base Color"].default_value = [rgb[0], rgb[1], rgb[2], 1];
  b.inputs["Roughness"].default_value = rough;
  b.inputs["Metallic"].default_value = metal;
  if (extra.alpha !== undefined) {
    b.inputs["Alpha"].default_value = extra.alpha;
    m.blend_method = "BLEND";
  }
  if (extra.transmission !== undefined)
    b.inputs["Transmission Weight"].default_value = extra.transmission;
  if (extra.emission !== undefined) {
    b.inputs["Emission Color"].default_value = [...extra.emission, 1];
    b.inputs["Emission Strength"].default_value = extra.emission_strength ?? 5;
  }
  mats[name] = m;
  return m;
}
for (const [n, m] of Object.entries(plan.materials)) mat(n, m.rgb, m.rough, m.metal, m);

function box(name, size, at, material, rot) {
  bpy.ops.mesh.primitive_cube_add({ size: 1, location: at });
  const ob = C.active_object; ob.name = name; ob.data.name = name;
  ob.scale = size;
  if (rot) ob.rotation_euler = rot;
  if (material) ob.data.materials.append(mats[material]);
  return ob;
}
function bool(target, cutter, op) {
  const m = target.modifiers.new("bool", "BOOLEAN");
  m.operation = op; m.solver = "EXACT"; m.object = cutter;
  bpy.ops.object.modifier_apply({ modifier: m.name }, { active_object: target });
  D.objects.remove(cutter, { do_unlink: true });
}
// a wall along x (horiz) or y (vert) from a→b at offset o, with openings
function wall(name, horiz, a, b, o, openings, material) {
  const L = b - a;
  const size = horiz ? [L, T, CEIL] : [T, L, CEIL];
  const at = horiz ? [(a + b) / 2, o, CEIL / 2] : [o, (a + b) / 2, CEIL / 2];
  const w = box(name, size, at, material);
  for (const op of openings || []) {
    const os = horiz ? [op.width, T + 0.3, op.head - op.sill]
                     : [T + 0.3, op.width, op.head - op.sill];
    const oat = horiz ? [op.center, o, (op.sill + op.head) / 2]
                      : [o, op.center, (op.sill + op.head) / 2];
    bool(w, box("cut", os, oat), "DIFFERENCE");
    if (op.kind === "window") {
      const gs = horiz ? [op.width, 0.008, op.head - op.sill]
                       : [0.008, op.width, op.head - op.sill];
      box(name + "_glass", gs, oat, "glass_pane");
      // steel grille: vertical bars every 0.12
      const n = Math.max(1, Math.round(op.width / 0.12));
      for (let i = 1; i < n; i++) {
        const c = op.center - op.width / 2 + (i * op.width) / n;
        const bat = horiz ? [c, o, (op.sill + op.head) / 2]
                          : [o, c, (op.sill + op.head) / 2];
        const bs = horiz ? [0.02, 0.02, op.head - op.sill]
                         : [0.02, 0.02, op.head - op.sill];
        box(name + "_grille", bs, bat, "grille_steel");
      }
    }
  }
  return w;
}

// ---- rooms: floor + ceiling per room; walls from the plan
const objs = [];
for (const r of plan.rooms) {
  const w = r.x1 - r.x0, d = r.y1 - r.y0;
  objs.push(box("floor_" + r.name, [w, d, 0.05],
                [(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, -0.025], r.floor));
  objs.push(box("ceil_" + r.name, [w, d, 0.05],
                [(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, CEIL + 0.025], r.ceiling_mat || "ceiling_white"));
}
for (const wl of plan.walls)
  objs.push(wall(wl.name, wl.horiz, wl.a, wl.b, wl.at, wl.openings, wl.material || "wall_white"));

// ---- furniture: boxes (optionally a seat/back pair for sofas/beds)
for (const f of plan.furniture) {
  const parts = f.parts || [{ size: f.size, at: f.at, rot: f.rot }];
  for (const [i, p] of parts.entries()) {
    objs.push(box(`${f.name}${parts.length > 1 ? "_" + i : ""}`,
                  p.size, p.at, f.material, p.rot));
  }
}

// ---- lights
const w = D.worlds.new("World"); C.scene.world = w; w.use_nodes = true;
const bg = w.node_tree.nodes.get("Background");
bg.inputs[0].default_value = [0.55, 0.65, 0.8, 1];
bg.inputs[1].default_value = plan.world_strength ?? 1.2;
function aim(ob, target) {
  const d = Vector(target).sub(Vector(ob.location.toArray()));
  ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler();
}
for (const li of plan.lights) {
  bpy.ops.object.light_add({ type: li.type, location: li.at });
  const l = C.active_object; l.name = li.name;
  l.data.energy = li.energy;
  if (li.type === "AREA") { l.data.size = li.size ?? 1; aim(l, li.target); }
  if (li.type === "SUN") { l.data.angle = li.angle ?? 0.02; aim(l, li.target); }
  if (li.type === "POINT") { l.data.color = li.color ?? [1, 0.85, 0.65]; l.data.shadow_soft_size = li.radius ?? 0.1; }
  if (li.color && li.type !== "POINT") l.data.color = li.color;
}

// ---- cameras from COLMAP poses (world, gravity-aligned, meters)
let ncam = 0;
try {
  const poses = JSON.parse(fs.read('poses_world.json'));
  const step = Math.max(1, Math.floor(poses.length / 12));
  for (let i = 0; i < poses.length; i += step) {
    const p = poses[i];
    bpy.ops.object.camera_add({ location: p.t });
    const cam = C.active_object; cam.name = "Walk_" + String(i).padStart(3, "0");
    // R_cw: world->camera (OpenCV: +z forward, +y down). Camera
    // forward in world = R_cw^T (0,0,1); aim -Z along it with +Y up.
    const R = p.R_cw;
    const fwd = [
      R[0][2], R[1][2], R[2][2]];
    aim(cam, [p.t[0] + fwd[0], p.t[1] + fwd[1], p.t[2] + fwd[2]]);
    cam.location = p.t;
    cam.data.lens = 24;    // phone main ~26mm equiv on 36mm sensor
    cam.data.sensor_fit = "VERTICAL";
    // vertical fov from VGGT intrinsics: lens = sensor_height * fy / H
    if (p.fy && p.H) cam.data.lens = 36 * p.fy / p.H;
    ncam++;
  }
  C.scene.camera = D.objects.get("Walk_" + String(0).padStart(3, "0"));
} catch (e) { /* no poses yet */ }

C.scene.render.resolution_x = 576; C.scene.render.resolution_y = 1280;
C.scene.view_settings.exposure = plan.exposure ?? 0;
try { C.scene.view_settings.look = "AgX - Medium High Contrast"; } catch (e) {}
C.scene.render.resolution_percentage = 100;
return { objects: D.objects.length, cameras: ncam,
         rooms: plan.rooms.length, walls: plan.walls.length,
         furniture: plan.furniture.length };
