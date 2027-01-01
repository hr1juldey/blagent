"""The element resolver: claims on the ELEMENTS of a control mesh (face, edge, vertex IDs) -> placements in metres, with no
camera and no solver. The control mesh is boxes with named elements; a face can be cut into sub-faces (the traditional
way the video builds: the box, its faces cut, an asset on each ID). Positions inside a scene come from the mesh; the
camera from the reference is needed only to make the control mesh.

Element IDs on a box `name` (lo, hi in metres, x right, y depth, z up):
  faces   f0 -x, f1 +x, f2 -y, f3 +y, f4 -z, f5 +z; u along the face's first tangent, v along its second:
          y faces: u = +x, v = +z; x faces: u = +y, v = +z; z faces: u = +x, v = +y (fractions 0..1 from the min corner)
  edges   e0 x@y-lo, e1 y@x-hi, e2 x@y-hi, e3 y@x-lo (bottom); e4 x@y-lo, e5 y@x-hi, e6 y@x-lo, e7 x@y-hi (top);
          e8..e11 vertical at (x-lo,y-lo), (x-hi,y-lo), (x-hi,y-hi), (x-lo,y-hi); t runs from the min end
  vertices v0..v7 with v = 4 (x hi) + 2 (y hi) + 1 (z hi)
A claim: {"id", "on": "<mass>/<element>[/<i>,<j>]", "at": {u, v} | {t} | {}, "size": {w, h, d | l}, "offset": metres
along the normal, "flip": true}. The placement's point is the ELEMENT (the point on the face plus the offset, the point on
the edge, the vertex): an asset's origin sits there and its depth goes out along the normal. Its size is [across, across,
along]: a face [w, h, d]; an edge [w, h, l] with l along the edge; a vertex [w, w, h] with h up."""
from dataclasses import dataclass, field
import numpy as np


@dataclass
class Face:
    name: str; centre: np.ndarray; normal: np.ndarray; tu: np.ndarray; tv: np.ndarray; width: float; height: float
    lo: np.ndarray = None                                             # the face's min corner in (u, v)


@dataclass
class Edge:
    name: str; start: np.ndarray; direction: np.ndarray; length: float
    @property
    def mid(self): return self.start + self.direction * self.length / 2


@dataclass
class Vertex:
    name: str; position: np.ndarray


@dataclass
class Mass:
    name: str; lo: np.ndarray; hi: np.ndarray
    def __post_init__(s): s.lo, s.hi = np.array(s.lo, float), np.array(s.hi, float)


@dataclass
class Placement:
    id: str; on: str; kind: str; position: np.ndarray; normal: np.ndarray; along: np.ndarray; size: np.ndarray; refused: str = None
    def dict(s):
        d = dict(id=s.id, on=s.on, kind=s.kind, position=[round(float(v), 4) for v in s.position], normal=[round(float(v), 4) for v in s.normal],
                 size=[round(float(v), 4) for v in s.size], refused=s.refused)
        if s.along is not None: d['along'] = [round(float(v), 4) for v in s.along]
        return d


class ControlMesh:
    def __init__(s, masses):
        s.masses = {m.name: m for m in masses}; s.faces = {}; s.edges = {}; s.vertices = {}
        for m in masses: s._name_elements(m)

    @staticmethod
    def from_parts(parts):
        """Claude's parts (asset mode report: at, params, yaw) -> masses; roofs, gables and stairs become their bounding boxes."""
        out = []
        for p in parts:
            a, q, yaw = np.array(p['at'], float), p['params'], p.get('yaw', 0)
            if p['asset'] == 'mass': w, d, h, z0 = q['w'], q['d'], q['h'], a[2]
            elif p['asset'] in ('roof_slab', 'gable'):
                L, S = q['length'], q.get('span', 0.2); w, d = (L, S) if yaw == 0 else (S, L); h, z0 = q['rise'], a[2]
            elif p['asset'] == 'stair':
                w, d = (q['run'], q['width']) if yaw in (0, 180) else (q['width'], q['run']); h, z0 = q['rise'], a[2]
            else: w, d, h, z0 = 1.0, 1.0, 1.0, a[2]
            out.append(Mass(p['id'], lo=np.array([a[0] - w / 2, a[1] - d / 2, z0]), hi=np.array([a[0] + w / 2, a[1] + d / 2, z0 + h])))
        return ControlMesh(out)

    def _name_elements(s, m):
        lo, hi = m.lo, m.hi; n = m.name; dx, dy, dz = hi - lo
        X, Y, Z = np.eye(3)
        for idx, (normal, tu, tv) in enumerate(((-X, Y, Z), (X, Y, Z), (-Y, X, Z), (Y, X, Z), (-Z, X, Y), (Z, X, Y))):
            width, height = (dx, dz) if abs(normal[1]) else ((dy, dz) if abs(normal[0]) else (dx, dy))
            centre = (lo + hi) / 2 + normal * np.array([dx, dy, dz]) / 2
            s.faces[f'{n}/f{idx}'] = Face(f'{n}/f{idx}', centre, normal, tu, tv, float(width), float(height), lo=lo)
        bottom, top = [(X, lo[1], lo[2]), (Y, hi[0], lo[2]), (X, hi[1], lo[2]), (Y, lo[0], lo[2])], [(X, lo[1], hi[2]), (Y, hi[0], hi[2]), (Y, lo[0], hi[2]), (X, hi[1], hi[2])]
        for i, (d, c1, c2) in enumerate(bottom + top):
            start = np.array([lo[0], c1, c2]) if d is X else np.array([c1, lo[1], c2]); s.edges[f'{n}/e{i}'] = Edge(f'{n}/e{i}', start, d, float(dx if d is X else dy))
        for i, (cx, cy) in enumerate(((lo[0], lo[1]), (lo[0], hi[1]), (hi[0], lo[1]), (hi[0], hi[1]))):   # v = 4 x-hi + 2 y-hi + 1 z-hi
            s.vertices[f'{n}/v{i*2}'] = Vertex(f'{n}/v{i*2}', np.array([cx, cy, lo[2]])); s.vertices[f'{n}/v{i*2+1}'] = Vertex(f'{n}/v{i*2+1}', np.array([cx, cy, hi[2]]))
        s.edges[f'{n}/e8'], s.edges[f'{n}/e9'] = Edge(f'{n}/e8', np.array([lo[0], lo[1], lo[2]]), Z, float(dz)), Edge(f'{n}/e9', np.array([hi[0], lo[1], lo[2]]), Z, float(dz))
        s.edges[f'{n}/e10'], s.edges[f'{n}/e11'] = Edge(f'{n}/e10', np.array([hi[0], hi[1], lo[2]]), Z, float(dz)), Edge(f'{n}/e11', np.array([lo[0], hi[1], lo[2]]), Z, float(dz))

    def face(s, name): return s.faces[name]
    def edge(s, name): return s.edges[name]
    def vertex(s, name): return s.vertices[name]

    def cut(s, face_name, nu, nv):
        """a face cut into nu by nv sub-faces, named <face>/<i>,<j> (i along u, j along v); the parent face stays"""
        f = s.faces[face_name]; w, h = f.width / nu, f.height / nv
        for i in range(nu):
            for j in range(nv):
                centre = f.lo + f.tu * (i + 0.5) * w + f.tv * (j + 0.5) * h + f.normal * (np.dot(f.centre - f.lo, f.normal))
                s.faces[f'{face_name}/{i},{j}'] = Face(f'{face_name}/{i},{j}', centre, f.normal, f.tu, f.tv, w, h, lo=f.lo + f.tu * i * w + f.tv * j * h)
        return [f'{face_name}/{i},{j}' for i in range(nu) for j in range(nv)]

    def resolve(s, claim):
        """a claim on an element -> a Placement (position, axes, size in metres) or the refusal in words"""
        name = claim.get('on', ''); at = dict(claim.get('at') or {}); size = dict(claim.get('size') or {}); off = float(claim.get('offset', 0.0))
        def refuse(text): return Placement(claim.get('id', ''), name, '?', np.zeros(3), np.zeros(3), None, np.zeros(3), refused=text)
        def size3(kind):
            if kind == 'face': return np.array([float(size.get('w', 0.5)), float(size.get('h', 0.5)), float(size.get('d', 0.1))])
            if kind == 'edge': return np.array([float(size.get('w', 0.2)), float(size.get('h', 0.2)), float(size.get('l', 1.0))])
            return np.array([float(size.get('w', 0.3)), float(size.get('w', 0.3)), float(size.get('h', 1.0))])
        if name in s.faces:
            f = s.faces[name]; u, v = float(at.get('u', 0.5)), float(at.get('v', 0.5)); sz = size3('face')
            if not 0 <= u <= 1: return refuse(f'u = {u} is outside the face (0..1)')
            if not 0 <= v <= 1: return refuse(f'v = {v} is outside the face (0..1)')
            if sz[0] > f.width + 1e-9: return refuse(f'w = {sz[0]} is wider than the face ({f.width:.2f} m)')
            if sz[1] > f.height + 1e-9: return refuse(f'h = {sz[1]} is taller than the face ({f.height:.2f} m)')
            normal = -f.normal if claim.get('flip') else f.normal
            plane = f.normal * np.dot(f.centre - f.lo, f.normal)                          # lo is the block's min corner: +x/+y/+z faces sit a block away
            pos = f.lo + plane + f.tu * u * f.width + f.tv * v * f.height + normal * off  # the point ON the face (the asset's origin), pushed out by the offset
            return Placement(claim.get('id', ''), name, 'face', pos, normal, f.tu, sz)
        if name in s.edges:
            e = s.edges[name]; t = float(at.get('t', 0.5)); sz = size3('edge')
            if not 0 <= t <= 1: return refuse(f't = {t} is outside the edge (0..1)')
            pos = e.start + e.direction * (t * e.length)
            return Placement(claim.get('id', ''), name, 'edge', pos, np.array([0, 0, 1.0]), e.direction, sz)
        if name in s.vertices:
            v = s.vertices[name]; sz = size3('vertex')
            return Placement(claim.get('id', ''), name, 'vertex', v.position, np.array([0, 0, 1.0]), None, sz)
        return refuse(f'no element named {name!r}')
