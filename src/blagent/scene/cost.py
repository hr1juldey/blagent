"""Scene cost law (owner, 29 Dec 2026): every build and every render reports evaluated faces and object counts; the whole
scene fails over CEILING faces, warns over WARN, and the budget scales to the card (250 bytes a face with its BVH, geometry
may take half the VRAM: a 4 GB card holds about 8 M faces, a 24 GB card about 48 M). A SUBSURF or DISPLACE after a geometry
nodes network is named with its multiplier, and so is any object whose stack multiplies its vertices more than 256 fold,
network or not (the stones had no network and cost 19.7 M). Why: v43 reached 51,924,159 evaluated faces (one SUBSURF level 3
on a 413k-face wall, 800 stones x 4,096), 11 GB of VRAM in the viewport beside Magnitude, and the GPU fell off the bus.
This is a law about geometry AND materials: it fires before a shader exists."""
CEILING, WARN = 30_000_000, 10_000_000
BYTES_PER_FACE, GEOMETRY_SHARE = 250, 0.5   # a Cycles face with its BVH; geometry may take half a card, the rest is the model and textures
MULTIPLIER_MAX = 256                         # evaluated / base faces: past this the stack, not the shape, is the cost
WARN_TEXT = ("SCENE COST: this file is over budget. At 200-300 bytes an evaluated face in Cycles, a 4 GB card holds about "
             "8 M faces and a 24 GB card about 48 M before the viewport alone fills it; beside a loaded model it takes the "
             "display down (29 Dec: 51.9 M faces, 11 GB, Xid 79). Keep instances as instances, shade relief with Bump, never "
             "put SUBSURF or DISPLACE after a network that is already dense. Pass allow_over=True only when you can say why.")


def vram_gb(gb=None):
    """The card's VRAM in GB: the argument, then BLAGENT_VRAM_GB, then nvidia-smi's total; None when no card answers."""
    import os, subprocess
    if gb: return float(gb)
    env = os.environ.get('BLAGENT_VRAM_GB')
    if env: return float(env)
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0]
        return int(o) / 1024
    except Exception:
        return None


def fits(total_faces, gb):
    return total_faces * BYTES_PER_FACE <= gb * 1e9 * GEOMETRY_SHARE


def stack_violations(name, base, stack, evaluated=None):
    """stack: the modifier types in order. A SUBSURF or DISPLACE that comes after any NODES modifier is a violation, and so
    is a stack that multiplies the base mesh more than MULTIPLIER_MAX fold whatever it holds; the multiplier is reported."""
    out = []; mult = (evaluated / max(base, 1)) if evaluated is not None else None
    seen_net = False
    for i, t in enumerate(stack):
        if t == 'NODES': seen_net = True
        if seen_net and t in ('SUBSURF', 'DISPLACE'):
            ev = dict(position=i, stack=' > '.join(stack))
            if mult is not None: ev['multiplier'] = round(mult)
            out.append(dict(gate='G_SCENE_COST', code=f'{t}_AFTER_NETWORK', item=name, value=evaluated or 0, bar=0, unit='position', ok=False,
                            why=f'{name}: {t} after a geometry nodes network (position {i} of {len(stack)}); it multiplies vertices '
                                f'the network already made' + (f' by {round(mult):,}' if mult is not None else '') + '. Shade that relief with a Bump node.',
                            evidence=ev))
    if mult is not None and mult > MULTIPLIER_MAX and base > 0 and any(t in ('SUBSURF', 'DISPLACE') for t in stack):   # a lone network that generates a panel from a placeholder is a generator; a stack that multiplies it is the crime
        out.append(dict(gate='G_SCENE_COST', code='VERTEX_MULTIPLIER', item=name, value=evaluated, bar=int(base * MULTIPLIER_MAX), unit='faces', ok=False,
                        why=f'{name}: {base:,} base faces become {evaluated:,} ({round(mult):,}x) through {" > ".join(stack) or "no modifiers"}; '
                            f'the detail belongs in a Bump or in instances, not in {round(mult):,} times the vertices',
                        evidence=dict(multiplier=round(mult), base=base, evaluated=evaluated, stack=' > '.join(stack))))
    return out


def cost_rows(cost, vram_gb=None):
    """cost: dict(total_faces, objects=[{name, base, evaluated, stack}]) -> G_SCENE_COST rows, failures first.
    The project ceiling in faces, then the card's: the geometry may take half its VRAM (it scales to 4 GB and 24 GB alike)."""
    rows = [dict(gate='G_SCENE_COST', code='OK' if cost['total_faces'] <= WARN else ('WARN' if cost['total_faces'] <= CEILING else 'OVER_CEILING'),
                 item='scene', value=cost['total_faces'], bar=WARN, unit='faces', ok=cost['total_faces'] <= CEILING,
                 why=f"{cost['total_faces']:,} evaluated faces in {len(cost['objects'])} mesh objects (warn over {WARN:,}, fail over {CEILING:,})",
                 evidence=dict(warn=WARN, ceiling=CEILING))]
    gb = globals()['vram_gb'](vram_gb); est = cost['total_faces'] * BYTES_PER_FACE / 1e9
    if gb:
        rows.append(dict(gate='G_SCENE_COST', code='OK' if fits(cost['total_faces'], gb) else 'OVER_VRAM', item='card',
                         value=round(est, 2), bar=round(gb * GEOMETRY_SHARE, 2), unit='GB', ok=fits(cost['total_faces'], gb),
                         why=f"about {est:.1f} GB of geometry on a {gb:.0f} GB card (geometry may take half: {gb * GEOMETRY_SHARE:.1f} GB); "
                             f"a 4 GB card holds up to {int(4e9 * GEOMETRY_SHARE / BYTES_PER_FACE / 1e6)} M faces, a 24 GB card up to {int(24e9 * GEOMETRY_SHARE / BYTES_PER_FACE / 1e6)} M",
                         evidence=dict(vram_gb=gb, bytes_per_face=BYTES_PER_FACE, share=GEOMETRY_SHARE)))
    for o in cost['objects']:
        rows += stack_violations(o['name'], o['base'], o['stack'], o['evaluated'])
    bad = [r for r in rows if not r['ok']]
    return bad + [r for r in rows if r['ok']]


def measure(scene=None):
    """The loaded file, measured: evaluated faces per mesh object (the viewport state of the modifiers) and their stacks."""
    import bpy
    scn = scene or bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()   # the current scene (Room in the house files, whatever is open elsewhere)
    def nfaces(o):
        oe = o.evaluated_get(dg); m = oe.to_mesh(); n = len(m.polygons); oe.to_mesh_clear(); return n
    objects = []
    for o in scn.objects:
        if o.type != 'MESH': continue
        objects.append(dict(name=o.name, base=len(o.data.polygons), evaluated=nfaces(o), stack=[m.type for m in o.modifiers]))
    objects.sort(key=lambda d: -d['evaluated'])
    return dict(total_faces=sum(o['evaluated'] for o in objects), objects=objects)


def report(cost, stream=None):
    """The table every build prints: total, what it fits, then the heaviest objects with their multiplier and stack."""
    import sys
    stream = stream or sys.stdout
    print(f"SCENE COST: {cost['total_faces']:,} evaluated faces in {len(cost['objects'])} mesh objects (warn over {WARN:,}, fail over {CEILING:,})",
          file=stream, flush=True)
    gb = vram_gb()
    if gb:
        print(f"  geometry about {cost['total_faces'] * BYTES_PER_FACE / 1e9:.1f} GB at {BYTES_PER_FACE} B a face on a {gb:.0f} GB card "
              f"(half the card allowed: {gb * GEOMETRY_SHARE:.1f} GB): {'fits' if fits(cost['total_faces'], gb) else 'DOES NOT FIT'}", file=stream)
    for o in cost['objects'][:12]:
        print(f"  {o['evaluated']:>12,} | base {o['base']:>8,} | x{o['evaluated'] / max(o['base'], 1):>8.0f} | {o['name']}: {' > '.join(o['stack'])}", file=stream)
    if cost['total_faces'] > WARN: print(WARN_TEXT, file=stream, flush=True)
    return cost
