"""Parts -> a Blender scene through library assets, a render through the solved camera, and a silhouette score."""
import math

import bpy
import cv2
import numpy as np
from mathutils import Matrix

from blagent.smith.nodes import LIBRARY


def build(parts, detail=None):
    """a fresh scene; detail = {blockout asset: detail asset} swaps assets and keeps every parameter"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups = {}
    for p in parts:
        name = (detail or {}).get(p['asset'], p['asset'])
        if name not in groups:
            groups[name] = LIBRARY[name]()
        ob = bpy.data.objects.new(p['id'], bpy.data.meshes.new(p['id']))
        bpy.context.scene.collection.objects.link(ob)
        mod = ob.modifiers.new('asset', 'NODES')
        mod.node_group = groups[name]
        ids = {i.name: i.identifier for i in groups[name].interface.items_tree
               if i.item_type == 'SOCKET' and i.in_out == 'INPUT'}
        for k, v in p['params'].items():
            getattr(mod.properties.inputs, ids[k]).value = v
        ob.location, ob.rotation_euler.z = p['at'], math.radians(p['yaw'])
    bpy.context.view_layer.update()
    return bpy.context.scene


def render(cam, size, path, samples=16):
    """Cycles on the CPU through the solved camera, transparent behind, so alpha is the silhouette"""
    sc, (w, h) = bpy.context.scene, size
    data = bpy.data.cameras.new('solved')
    data.sensor_width, data.sensor_fit, data.lens = 36, 'HORIZONTAL', cam.f * 36 / w
    data.shift_x, data.shift_y = (w / 2 - cam.pp[0]) / w, (cam.pp[1] - h / 2) / w
    ob = bpy.data.objects.new('solved', data)
    sc.collection.objects.link(ob)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = cam.R @ [1, 0, 0], cam.R @ [0, -1, 0], cam.R @ [0, 0, -1], cam.C
    ob.matrix_world, sc.camera = Matrix(m.tolist()), ob
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy, sun.rotation_euler = 3.0, (math.radians(50), 0, math.radians(-25))
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new('world')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.35, 0.37, 0.4, 1)
    sc.render.engine, sc.cycles.device, sc.cycles.samples = 'CYCLES', 'CPU', samples
    sc.render.resolution_x, sc.render.resolution_y, sc.render.film_transparent = w, h, True
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def silhouette(render_path, mask_path):
    a = cv2.imread(str(render_path), cv2.IMREAD_UNCHANGED)[:, :, 3] > 127
    b = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE) > 127
    return dict(iou=round(float((a & b).sum() / max((a | b).sum(), 1)), 3),
                render_only_px=int((a & ~b).sum()), photo_only_px=int((b & ~a).sum()))
