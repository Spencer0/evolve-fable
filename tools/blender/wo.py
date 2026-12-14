"""Wild Origins — shared Blender modelling helpers.

Every asset script imports this module so that all packs share one palette,
one shading model and one export path. Run scripts with the `bpy` Python
module (pip install bpy) or with `blender -b -P script.py`.

Conventions
-----------
* 1 Blender unit = 1 game unit. Z is up. Models face -Y (which becomes +Z in
  glTF / three.js). Feet / base sit on z = 0, centred on the origin.
* Every model is a hierarchy under one top-level empty created by `model()`.
  The empty's name is the model id used by the game.
* Primitive helpers bake their transform into the mesh, so objects stay at the
  world origin until `pivot()` moves an object's origin to a joint position.
* Colour comes from flat materials made by `mat()`; the game bakes them into
  vertex colours at load time. Emissive materials are kept as glow.
"""
import os
import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler, noise

# ---------------------------------------------------------------- palette --
PAL = {
    # nature
    "leaf": "#4fb83a", "leaf_dark": "#2f8f3a", "leaf_light": "#8fd94a",
    "leaf_teal": "#2fa37a", "leaf_autumn": "#f0a030", "leaf_pink": "#f48fb1",
    "bark": "#8a5a3a", "bark_dark": "#5f3d28", "bark_light": "#b98a5a",
    "sand": "#f2dc9a", "dirt": "#a9743f", "mud": "#6e4a2c",
    "stone": "#9aa3ad", "stone_dark": "#6c7682", "stone_light": "#c9d1d8",
    "snow": "#f6fbff", "ice": "#bfe8ff",
    "water": "#2fb7e8", "berry": "#e83a5a", "berry_blue": "#5a6af0",
    "fruit": "#ffb020", "mushroom": "#e8503a", "flower": "#ffd84a",
    "honey": "#f0b428", "clay": "#c9683f", "coal": "#2c2c34",
    "ore_copper": "#e0864a", "ore_iron": "#8f7a70", "gold": "#f6c83a",
    "crystal": "#7ae0ff", "crystal_pink": "#ff7ad9", "aether": "#b08cff",
    "oil": "#1c1820",
    # creatures
    "fur_brown": "#9a6a40", "fur_tan": "#d2a56a", "fur_grey": "#8a8f98",
    "fur_dark": "#3c3430", "fur_orange": "#f08a2a", "fur_white": "#f4efe6",
    "fur_red": "#c2502e", "skin_a": "#f2c9a0", "skin_b": "#c98f62",
    "skin_c": "#8a5a3c", "skin_pink": "#f2a8a0", "scale_green": "#5aa648",
    "scale_dark": "#2f6e3a", "chitin": "#3a3050", "chitin_shine": "#6a58a0",
    "bone": "#f2ead6", "eye_white": "#ffffff", "eye_dark": "#1a1a22",
    "tongue": "#e8607a", "feather": "#c8a06a",
    # crafted
    "wood": "#b07a48", "wood_dark": "#7a5030", "wood_light": "#d8a870",
    "thatch": "#e0c060", "hide": "#c89a6a", "cloth": "#e8e0d0",
    "cloth_red": "#d8483a", "cloth_blue": "#3a78d8", "cloth_green": "#4a9a4a",
    "cloth_yellow": "#f0c030", "cloth_purple": "#8a5ac8", "rope": "#c8a878",
    "brick": "#c0583a", "plaster": "#f2e6d0", "roof_red": "#d8503a",
    "roof_blue": "#3a6ad0", "slate": "#5a6470", "iron": "#70777f",
    "steel": "#a8b2bc", "brass": "#d8a848", "copper": "#d87a48",
    "concrete": "#b8bcc0", "asphalt": "#484c54", "glass": "#a8e0f0",
    "white": "#f8f8f8", "black": "#18181c", "paint_red": "#e03a3a",
    "paint_yellow": "#f8c820", "paint_blue": "#2a6ae0", "paint_green": "#3aa84a",
    # future
    "hull": "#e8eef4", "hull_dark": "#8a98a8", "neon_cyan": "#3af0ff",
    "neon_pink": "#ff4ad0", "neon_green": "#6aff7a", "neon_orange": "#ffa03a",
    "synth": "#2a2e3c", "synth_light": "#4a5068", "lyra_gold": "#f8d878",
    "lyra_white": "#fff8ec", "lyra_violet": "#9a7af8", "fire": "#ff8a1a",
    "fire_core": "#ffe04a",
}


def _hex(c):
    if isinstance(c, str):
        c = PAL.get(c, c)
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return tuple(c[:3])


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


_mats = {}


def mat(color, rough=0.85, emit=0.0, metal=0.0):
    """Flat colour material. `color` is a PAL key, '#rrggbb' or an sRGB tuple.
    `emit` > 0 makes the part glow in game (lights, fire, neon, crystals)."""
    rgb = _hex(color)
    key = (round(rgb[0], 3), round(rgb[1], 3), round(rgb[2], 3), rough, emit, metal)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new("m_%02x%02x%02x_%d_%d" % (
        int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), int(rough * 10), int(emit * 10)))
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    lin = (_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2]), 1.0)
    b.inputs["Base Color"].default_value = lin
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0:
        b.inputs["Emission Color"].default_value = lin
        b.inputs["Emission Strength"].default_value = emit
    _mats[key] = m
    return m


def shade(color, f):
    """Return an sRGB tuple of `color` scaled by f (f<1 darker, f>1 lighter)."""
    r, g, b = _hex(color)
    if f <= 1:
        return (r * f, g * f, b * f)
    k = f - 1
    return (r + (1 - r) * k, g + (1 - g) * k, b + (1 - b) * k)


# ------------------------------------------------------------------ scene --
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _xf(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    e = Euler([math.radians(a) for a in rot], "XYZ")
    return Matrix.Translation(Vector(loc)) @ e.to_matrix().to_4x4() @ Matrix.Diagonal(Vector((*scale, 1)))


def _finish(name, bm, m, smooth=True, angle=42):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = _link(bpy.data.objects.new(name, me))
    if m is not None:
        me.materials.append(m if not isinstance(m, (str, tuple)) else mat(m))
    set_smooth(ob, smooth, angle)
    return ob


def set_smooth(ob, smooth=True, angle=42):
    me = ob.data
    for p in me.polygons:
        p.use_smooth = smooth
    if smooth:
        me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def _apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    me.name = ob.name
    bpy.data.meshes.remove(old)
    return ob


def bevel(ob, width=0.03, segments=2):
    """Round the hard edges of an object (applied immediately)."""
    md = ob.modifiers.new("bev", "BEVEL")
    md.width = width
    md.segments = segments
    md.limit_method = "ANGLE"
    md.angle_limit = math.radians(35)
    _apply_mods(ob)
    return set_smooth(ob)


def subsurf(ob, levels=1):
    md = ob.modifiers.new("sub", "SUBSURF")
    md.levels = levels
    md.render_levels = levels
    _apply_mods(ob)
    return set_smooth(ob)


def decimate(ob, ratio=0.5):
    md = ob.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    _apply_mods(ob)
    return ob


def tris(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)


# ------------------------------------------------------------- primitives --
def sphere(name, r=0.5, loc=(0, 0, 0), scale=(1, 1, 1), m="white", rot=(0, 0, 0), segs=16, rings=10):
    """UV sphere; use `scale` for ellipsoids."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, scale), verts=bm.verts)
    return _finish(name, bm, m, True, 80)


def ico(name, r=0.5, loc=(0, 0, 0), scale=(1, 1, 1), m="white", rot=(0, 0, 0), sub=2, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, scale), verts=bm.verts)
    return _finish(name, bm, m, smooth, 80)


def blob(name, r=0.5, loc=(0, 0, 0), scale=(1, 1, 1), m="leaf", seed=0, amount=0.22, freq=1.3,
         sub=2, smooth=True, rot=(0, 0, 0)):
    """Lumpy icosphere: canopies, bushes, clouds (smooth=True) or faceted rocks
    (smooth=False, sub=1..2)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = Vector((seed * 7.31, seed * 3.17, seed * 5.71))
    for v in bm.verts:
        n = noise.noise(v.co * freq + off)
        v.co *= 1.0 + n * amount * 2.0
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, Vector(scale if not isinstance(scale, (int, float)) else (scale,) * 3) * r), verts=bm.verts)
    return _finish(name, bm, m, smooth, 80)


def box(name, size=(1, 1, 1), loc=(0, 0, 0), m="white", rot=(0, 0, 0), bev=0.0, bev_segs=2):
    """Box centred on `loc`. `bev` rounds its edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, size), verts=bm.verts)
    ob = _finish(name, bm, m, False)
    if bev > 0:
        bevel(ob, bev, bev_segs)
    return ob


def cyl(name, r=0.5, h=1.0, loc=(0, 0, 0), m="white", rot=(0, 0, 0), segs=14, r2=None, bev=0.0, caps=True):
    """Cylinder / cone frustum standing on `loc` (its base centre) along +Z
    before `rot` is applied. r = bottom radius, r2 = top radius (0 for a cone)."""
    if r2 is None:
        r2 = r
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=segs, radius1=r, radius2=max(r2, 0.0001), depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=bm.verts)
    if r2 <= 0.0001:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    ob = _finish(name, bm, m, True, 50)
    if bev > 0:
        bevel(ob, bev, 2)
    return ob


def cone(name, r=0.5, h=1.0, loc=(0, 0, 0), m="white", rot=(0, 0, 0), segs=14):
    return cyl(name, r, h, loc, m, rot, segs, r2=0.0)


def lathe(name, profile, loc=(0, 0, 0), m="white", rot=(0, 0, 0), segs=14, scale=(1, 1, 1)):
    """Spin a profile [(radius, z), ...] around Z. Radius 0 at the ends closes
    the shape. Good for pots, domes, bottles, mushroom caps, rockets."""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        if r <= 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z))
                          for i in range(segs)])
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for i in range(segs):
            j = (i + 1) % segs
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, scale), verts=bm.verts)
    return _finish(name, bm, m, True, 50)


def limb(name, p0, p1, r0=0.1, r1=None, m="white", segs=10):
    """Rounded tapered capsule from point p0 to p1 (arms, legs, necks, beams)."""
    if r1 is None:
        r1 = r0
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    prof = []
    n = 4
    for i in range(n + 1):
        a = math.pi / 2 * (1 - i / n)
        prof.append((r0 * math.cos(a) if i > 0 else 0.0, -r0 * math.sin(a)))
    for i in range(n + 1):
        a = math.pi / 2 * (i / n)
        prof.append((r1 * math.cos(a) if i < n else 0.0, L + r1 * math.sin(a)))
    ob = lathe(name, prof, m=m, segs=segs)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized()) if L > 1e-6 else None
    M = Matrix.Translation(p0) @ (q.to_matrix().to_4x4() if q else Matrix.Identity(4))
    ob.data.transform(M)
    ob.data.update()
    return ob


def tube(name, points, radii=0.05, m="white", segs=8, closed_ends=True):
    """Sweep a circle along a polyline. `radii` is a number or one per point
    (tails, horns, branches, pipes, cables, tentacles)."""
    pts = [Vector(p) for p in points]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(pts)
    bm = bmesh.new()
    rings = []
    up = Vector((0, 0, 1))
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        t.normalize()
        ref = prev_n if prev_n is not None else (up if abs(t.dot(up)) < 0.95 else Vector((1, 0, 0)))
        n = (ref - t * ref.dot(t)).normalized()
        b = t.cross(n)
        prev_n = n
        rings.append([bm.verts.new(p + (n * math.cos(2 * math.pi * k / segs) + b * math.sin(2 * math.pi * k / segs)) * radii[i])
                      for k in range(segs)])
    for a, c in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new((a[k], a[j], c[j], c[k]))
    if closed_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _finish(name, bm, m, True, 60)


def torus(name, R=0.5, r=0.1, loc=(0, 0, 0), m="white", rot=(0, 0, 0), segs=20, rsegs=8, scale=(1, 1, 1)):
    bm = bmesh.new()
    vs = [[bm.verts.new(((R + r * math.cos(2 * math.pi * j / rsegs)) * math.cos(2 * math.pi * i / segs),
                         (R + r * math.cos(2 * math.pi * j / rsegs)) * math.sin(2 * math.pi * i / segs),
                         r * math.sin(2 * math.pi * j / rsegs))) for j in range(rsegs)] for i in range(segs)]
    for i in range(segs):
        for j in range(rsegs):
            bm.faces.new((vs[i][j], vs[(i + 1) % segs][j], vs[(i + 1) % segs][(j + 1) % rsegs], vs[i][(j + 1) % rsegs]))
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, scale), verts=bm.verts)
    return _finish(name, bm, m, True, 80)


def prism(name, w=1.0, d=1.0, h=0.6, loc=(0, 0, 0), m="roof_red", rot=(0, 0, 0), overhang=0.0, bev=0.0):
    """Gable roof: ridge runs along Y, base rectangle w (x) by d (y) sits on `loc`."""
    w2, d2 = w / 2 + overhang, d / 2 + overhang
    bm = bmesh.new()
    v = [bm.verts.new(c) for c in [(-w2, -d2, 0), (w2, -d2, 0), (w2, d2, 0), (-w2, d2, 0), (0, -d2, h), (0, d2, h)]]
    for f in [(0, 1, 4), (2, 3, 5), (1, 2, 5, 4), (3, 0, 4, 5), (3, 2, 1, 0)]:
        bm.faces.new([v[i] for i in f])
    bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=bm.verts)
    ob = _finish(name, bm, m, False)
    if bev > 0:
        bevel(ob, bev, 2)
    return ob


def pyramid(name, w=1.0, d=1.0, h=0.6, loc=(0, 0, 0), m="roof_red", rot=(0, 0, 0), top=0.0):
    """Hip roof / pyramid. `top` (0..1) flattens the tip into a frustum."""
    w2, d2 = w / 2, d / 2
    bm = bmesh.new()
    base = [bm.verts.new(c) for c in [(-w2, -d2, 0), (w2, -d2, 0), (w2, d2, 0), (-w2, d2, 0)]]
    if top <= 0:
        tip = bm.verts.new((0, 0, h))
        for i in range(4):
            bm.faces.new((base[i], base[(i + 1) % 4], tip))
    else:
        tp = [bm.verts.new(c) for c in [(-w2 * top, -d2 * top, h), (w2 * top, -d2 * top, h), (w2 * top, d2 * top, h), (-w2 * top, d2 * top, h)]]
        for i in range(4):
            bm.faces.new((base[i], base[(i + 1) % 4], tp[(i + 1) % 4], tp[i]))
        bm.faces.new(tp)
    bm.faces.new(list(reversed(base)))
    bmesh.ops.transform(bm, matrix=_xf(loc, rot), verts=bm.verts)
    return _finish(name, bm, m, False)


def disc(name, r=0.5, loc=(0, 0, 0), m="white", rot=(0, 0, 0), segs=16, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=segs, radius=r)
    bmesh.ops.transform(bm, matrix=_xf(loc, rot, scale), verts=bm.verts)
    return _finish(name, bm, m, False)


def poly(name, verts, faces, m="white", smooth=False):
    """Raw mesh from vertex list and face index lists."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return _finish(name, bm, m, smooth)


def eye(name, loc, r=0.06, look=(0, -1, 0), pupil=0.55):
    """White eyeball with a dark pupil facing `look`. Returns one joined object."""
    look = Vector(look).normalized()
    w = sphere(name, r, loc, m=mat("eye_white", 0.3), segs=10, rings=7)
    p = sphere(name + "_p", r * pupil, Vector(loc) + look * r * 0.62, m=mat("eye_dark", 0.2), segs=8, rings=6)
    return join([w, p], name)


# -------------------------------------------------------------- structure --
def empty(name, loc=(0, 0, 0)):
    ob = _link(bpy.data.objects.new(name, None))
    ob.empty_display_size = 0.1
    ob.location = Vector(loc)
    return ob


def xform(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Bake an extra transform into a mesh object (before pivot())."""
    ob.data.transform(_xf(loc, rot, scale))
    ob.data.update()
    return ob


def join(objs, name=None):
    """Merge mesh objects into the first one (materials are preserved)."""
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        if name:
            objs[0].name = name
            objs[0].data.name = name
        return objs[0]
    bm = bmesh.new()
    mats = []
    for o in objs:
        remap = []
        for mm in o.data.materials:
            if mm not in mats:
                mats.append(mm)
            remap.append(mats.index(mm))
        tmp = bmesh.new()
        tmp.from_mesh(o.data)
        w = _world(o)
        vmap = {}
        for v in tmp.verts:
            vmap[v.index] = bm.verts.new(v.co + w)
        for f in tmp.faces:
            try:
                nf = bm.faces.new([vmap[v.index] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = remap[f.material_index] if remap else 0
        tmp.free()
    target = objs[0]
    me = bpy.data.meshes.new(name or target.name)
    bm.to_mesh(me)
    bm.free()
    for mm in mats:
        me.materials.append(mm)
    old = target.data
    target.data = me
    target.location = (0, 0, 0)
    bpy.data.meshes.remove(old)
    for o in objs[1:]:
        od = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(od)
    if name:
        target.name = name
    # re-derive sharp edges from angle (join discards custom sharpness)
    me.set_sharp_from_angle(angle=math.radians(50))
    return target


def _world(ob):
    v = Vector(ob.location)
    p = ob.parent
    while p is not None:
        v += Vector(p.location)
        p = p.parent
    return v


def pivot(ob, point):
    """Move an object's origin to world `point` (a joint) without moving its
    geometry. Call before parent()."""
    point = Vector(point)
    w = _world(ob)
    delta = point - w
    if ob.type == "MESH":
        ob.data.transform(Matrix.Translation(-delta))
        ob.data.update()
    ob.location = Vector(ob.location) + delta
    return ob


def pivot_base(ob):
    """Origin to the bottom centre of the object's bounds (building parts)."""
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    w = _world(ob)
    return pivot(ob, (w.x + (min(xs) + max(xs)) / 2, w.y + (min(ys) + max(ys)) / 2, w.z + min(zs)))


def pivot_center(ob):
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    w = _world(ob)
    return pivot(ob, (w.x + (min(xs) + max(xs)) / 2, w.y + (min(ys) + max(ys)) / 2, w.z + (min(zs) + max(zs)) / 2))


def parent(child, par):
    """Parent while keeping the child's world position (translations only)."""
    w = _world(child)
    child.parent = par
    child.location = w - _world(par)
    return child


_models = []


def model(name, parts=()):
    """Create the top-level empty for a model and parent `parts` to it."""
    root = empty(name)
    for p in parts:
        if p.parent is None:
            parent(p, root)
    _models.append(root)
    return root


def models():
    return list(_models)


def model_tris(root):
    n = 0
    stack = [root]
    while stack:
        o = stack.pop()
        if o.type == "MESH":
            n += tris(o)
        stack.extend(o.children)
    return n


def bounds(root):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    stack = [root]
    while stack:
        o = stack.pop()
        if o.type == "MESH":
            w = _world(o)
            for v in o.data.vertices:
                p = v.co + w
                lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
                hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
        stack.extend(o.children)
    return lo, hi


# ----------------------------------------------------------------- output --
def export_pack(path):
    """Export every model in the scene into one .glb pack."""
    for r in _models:
        r.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_apply=True,
        export_normals=True, export_texcoords=False, export_materials="EXPORT",
        export_animations=False, export_skins=False, export_morph=False,
        export_cameras=False, export_lights=False, use_selection=False,
        export_extras=False)
    total = sum(model_tris(r) for r in _models)
    print("[wo] exported %d models, %d tris -> %s" % (len(_models), total, path))
    for r in _models:
        lo, hi = bounds(r)
        print("[wo]   %-28s tris=%5d size=(%.2f, %.2f, %.2f)" % (r.name, model_tris(r), hi.x - lo.x, hi.y - lo.y, hi.z - lo.z))


def preview(path, names=None, cols=None, res=(1800, 1000), samples=24, angle=32, spin=-35, fit=True):
    """Render a contact sheet of models (Cycles CPU) to check your work.
    Models are laid out in a grid (each scaled to fill its cell when fit=True)
    and moved back afterwards. `names` selects a subset — render several sheets
    of 6-12 models rather than one sheet of tiny ones."""
    if os.environ.get("WO_SKIP_PREVIEW"):
        return
    roots = [r for r in _models if names is None or r.name in names]
    if not roots:
        return
    sc = bpy.context.scene
    n = len(roots)
    cols = cols or max(1, math.ceil(math.sqrt(n * 1.7)))
    rows = math.ceil(n / cols)
    sizes = []
    for r in roots:
        lo, hi = bounds(r)
        sizes.append(max(hi.x - lo.x, hi.y - lo.y, (hi.z - lo.z) * 0.8, 0.05))
    cell = 1.5 if fit else max(sizes) * 1.25
    for i, r in enumerate(roots):
        cx = (i % cols - (cols - 1) / 2) * cell
        cy = -(i // cols - (rows - 1) / 2) * cell * 1.15
        r.location = (cx, cy, 0)
        r.rotation_euler = (0, 0, math.radians(spin))
        if fit:
            k = 1.0 / sizes[i]
            r.scale = (k, k, k)
    hidden = [r for r in _models if r not in roots]

    def hide(o, h):
        o.hide_render = h
        for c in o.children:
            hide(c, h)
    for r in hidden:
        hide(r, True)
    tmp = []
    g = box("_ground", (cell * cols * 3 + 40, cell * rows * 3 + 40, 0.02), (0, 0, -0.01), mat("#8fcf6a", 1.0))
    tmp.append(g)
    sun_d = bpy.data.lights.new("_sun", "SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(6)
    sun = _link(bpy.data.objects.new("_sun", sun_d))
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    tmp.append(sun)
    world = bpy.data.worlds.new("_w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.75, 1.0, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sc.world = world
    cam_d = bpy.data.cameras.new("_cam")
    cam_d.type = "ORTHO"
    W = cell * cols
    H = cell * 1.15 * rows
    a = math.radians(angle)
    view_h = H * math.sin(a) + cell * 1.2 * math.cos(a)
    cam_d.ortho_scale = max(W * 1.04, view_h * res[0] / res[1] * 1.04)
    cam = _link(bpy.data.objects.new("_cam", cam_d))
    dist = 200
    cam.location = (0, -dist * math.cos(a), dist * math.sin(a) + cell * 0.35)
    cam.rotation_euler = (math.radians(90) - a, 0, 0)
    cam_d.clip_end = 1000
    tmp.append(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 2
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    bpy.ops.render.render(write_still=True)
    for o in tmp:
        bpy.data.objects.remove(o)
    for r in hidden:
        hide(r, False)
    for r in roots:
        r.location = (0, 0, 0)
        r.rotation_euler = (0, 0, 0)
        r.scale = (1, 1, 1)
    print("[wo] preview -> %s" % path)
