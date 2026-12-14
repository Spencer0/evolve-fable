"""Wild Origins — pack `nature`: trees, plants, rocks, ores and landmarks.

Run:  python3 tools/blender/build_nature.py <preview_dir>
Writes assets/models/nature.glb (path derived from this file's location) and
contact sheets nature_<group>_<n>.png into <preview_dir>.

Set WO_ONLY=prefix[,prefix...] to build and preview a subset only (no export).
"""
import sys, os, math, random, json, struct, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wo
from wo import *
import bpy, bmesh
from mathutils import Vector, Matrix, Euler, noise

reset()
OUT = sys.argv[-1]
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(REPO, "assets", "models", "nature.glb")
PI = math.pi

# id -> (footprint diameter, height, kind)
SPEC = {}
BUILDERS = []
GROUPS = {"trees": [], "plants": [], "rocks": [], "landmarks": []}
BUDGET = {"trees": 900, "plants": 400, "rocks": 400, "landmarks": 2000}


def reg(mid, d, h, group):
    def deco(fn):
        SPEC[mid] = (d, h, group)
        GROUPS[group].append(mid)
        BUILDERS.append((mid, fn))
        return fn
    return deco


# ================================================================ helpers ==
def _rotm(rot):
    return Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()


def _v3(s):
    return (s, s, s) if isinstance(s, (int, float)) else tuple(s)


def pol(r, a_deg, z=0.0):
    a = math.radians(a_deg)
    return (r * math.cos(a), r * math.sin(a), z)


def tone(ob, base, dark=None, light=None, lo=-0.3, hi=0.5, rough=0.85, emit=0.0, metal=0.0,
         kd=0.78, kl=1.2, wob=0.0, seed=0):
    """Split a single-colour mesh into 3 flat tones by face normal: faces
    looking down get `dark`, faces looking up get `light`."""
    me = ob.data
    me.materials.append(mat(dark if dark is not None else shade(base, kd), rough, emit, metal))
    me.materials.append(mat(light if light is not None else shade(base, kl), rough, emit, metal))
    di, li = len(me.materials) - 2, len(me.materials) - 1
    off = Vector((seed * 1.3, seed * 2.1, 0.7))
    for p in me.polygons:
        if p.material_index != 0:
            continue
        nz = p.normal.z
        if wob:
            nz += wob * noise.noise(Vector(p.center) * 1.7 + off)
        if nz < lo:
            p.material_index = di
        elif nz > hi:
            p.material_index = li
    return ob


def lump(name, r=1.0, loc=(0, 0, 0), scale=(1, 1, 1), m="leaf", seed=0, amount=0.16, freq=1.1,
         segs=10, rings=6, floor=None, tones=True, dark=None, light=None, lo=-0.3, hi=0.5,
         rough=0.85, emit=0.0, wob=0.2, smooth=True, spin=True):
    """Low-poly lumpy ball (noise-displaced UV sphere, randomly turned so the
    poles never line up). The work-horse for canopies, bushes, moss, stones."""
    rs = random.Random(seed * 131 + 7)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    off = Vector((seed * 7.31 + 1.7, seed * 3.17 + 0.3, seed * 5.71))
    for v in bm.verts:
        v.co *= 1.0 + noise.noise(v.co * freq + off) * amount * 2.0
    R = _rotm((rs.uniform(-30, 30), rs.uniform(-30, 30), rs.uniform(0, 360))) if spin else Matrix.Identity(4)
    s = _v3(scale)
    S = Matrix.Diagonal(Vector((s[0] * r, s[1] * r, s[2] * r, 1)))
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(loc)) @ S @ R, verts=bm.verts)
    if floor is not None:
        for v in bm.verts:
            if v.co.z < floor:
                v.co.z = floor
    ob = wo._finish(name, bm, mat(m, rough, emit), smooth, 80)
    if tones:
        tone(ob, m, dark, light, lo, hi, rough, emit, wob=wob, seed=seed)
    return ob


def rock(name, r=1.0, loc=(0, 0, 0), scale=(1, 1, 1), m="stone", seed=0, n=14, jag=0.22, floor=0.0,
         tones=True, dark=None, light=None, rough=0.9, lo=-0.15, hi=0.5, turn=0.0, emit=0.0, metal=0.0):
    """Faceted boulder: convex hull of jittered points on an ellipsoid, flat
    shaded and toned by facet direction. Very cheap (about 2n tris)."""
    rs = random.Random(seed * 977 + 13)
    s = _v3(scale)
    ga = PI * (3 - math.sqrt(5))
    ca, sa = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    bm = bmesh.new()
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        rad = math.sqrt(max(0.0, 1 - z * z))
        a = i * ga + rs.uniform(-0.35, 0.35)
        k = 1 + rs.uniform(-jag, jag)
        x, y, zz = math.cos(a) * rad * k * s[0] * r, math.sin(a) * rad * k * s[1] * r, z * k * s[2] * r
        p = Vector((x * ca - y * sa + loc[0], x * sa + y * ca + loc[1], zz + loc[2]))
        if floor is not None and p.z < floor:
            p.z = floor
        bm.verts.new(p)
    bm.verts.index_update()
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = list({e.index: e for e in list(res["geom_interior"]) + list(res["geom_unused"])
                 if isinstance(e, bmesh.types.BMVert)}.values())
    if junk:
        bmesh.ops.delete(bm, geom=junk, context="VERTS")
    ob = wo._finish(name, bm, mat(m, rough, emit, metal), False)
    if tones:
        tone(ob, m, dark, light, lo, hi, rough, emit, metal)
    return ob


def crystal(name, r=0.2, h=1.0, loc=(0, 0, 0), rot=(0, 0, 0), m="crystal", segs=6, tip=0.3, taper=0.75,
            rough=0.3, emit=0.0, tones=True, dark=None, light=None):
    """Pointed prism (crystals, shards, spikes) standing on `loc`."""
    verts, faces = [], []
    for i in range(segs):
        a = 2 * PI * i / segs
        verts.append((r * taper * math.cos(a), r * taper * math.sin(a), 0))
    for i in range(segs):
        a = 2 * PI * i / segs
        verts.append((r * math.cos(a), r * math.sin(a), h * (1 - tip)))
    verts.append((0, 0, h))
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((i, j, segs + j, segs + i))
        faces.append((segs + i, segs + j, 2 * segs))
    faces.append(tuple(reversed(range(segs))))
    ob = poly(name, verts, faces, mat(m, rough, emit))
    if tones:
        me = ob.data
        me.materials.append(mat(dark if dark is not None else shade(m, 0.8), rough, emit))
        me.materials.append(mat(light if light is not None else shade(m, 1.35), rough, emit))
        for p in me.polygons:
            if len(p.vertices) == 3:
                p.material_index = 2
            elif p.index % 4 == 0:
                p.material_index = 1
    xform(ob, loc, rot)
    return ob


def blade(name, pts, widths, m="leaf", m2=None, ridge=0.3, belly=0.1, side=None, rough=0.85, emit=0.0):
    """Leaf / frond / reed: a closed diamond (or chevron) cross-section swept
    along a polyline. widths = half-width per point, 0 closes to a point.
    m2 colours the underside."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    if isinstance(widths, (int, float)):
        widths = [widths] * n
    d = pts[-1] - pts[0]
    if side is None:
        s = Vector((d.x, d.y, 0)).cross(Vector((0, 0, 1)))
        if s.length < 1e-4:
            s = Vector((1, 0, 0))
    else:
        s = Vector(side)
    s.normalize()
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        nr = s.cross(t)
        if nr.length < 1e-5:
            nr = Vector((0, 0, 1))
        nr.normalize()
        w = widths[i]
        if w <= 1e-5:
            rings.append([bm.verts.new(p)])
        else:
            rings.append([bm.verts.new(p - s * w), bm.verts.new(p + nr * w * ridge),
                          bm.verts.new(p + s * w), bm.verts.new(p - nr * w * belly)])
    top, bot = [], []
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for k in range(4):
            j = (k + 1) % 4
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            (top if k < 2 else bot).append(f)
    for rg in (rings[0], rings[-1]):
        if len(rg) == 4:
            bm.faces.new(rg)
    bot_set = set(f.index for f in bot) if False else None
    for f in bot:
        f.material_index = 1
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = wo._link(bpy.data.objects.new(name, me))
    me.materials.append(mat(m, rough, emit))
    me.materials.append(mat(m2 if m2 is not None else shade(m, 0.75), rough, emit))
    set_smooth(ob, False)
    return ob


def tier(name, r, h, z, m, under, top=None, segs=10, wob=0.16, seed=0, droop=0.1, rough=0.85):
    """One scalloped conifer tier: star-shaped skirt, lighter (or snowy) upper
    cone, dark concave underside."""
    rs = random.Random(seed * 37 + 5)
    bm = bmesh.new()
    a0 = rs.uniform(0, 2 * PI)
    outer, mid = [], []
    for i in range(segs):
        a = a0 + 2 * PI * i / segs
        lg = i % 2 == 0
        ro = r * (1.0 if lg else 1 - wob) * rs.uniform(0.95, 1.04)
        outer.append(bm.verts.new((math.cos(a) * ro, math.sin(a) * ro, z - (droop * h if lg else 0))))
        rm = r * (0.56 if lg else 0.48)
        mid.append(bm.verts.new((math.cos(a) * rm, math.sin(a) * rm, z + h * (0.34 if lg else 0.44))))
    tip = bm.verts.new((0, 0, z + h))
    cen = bm.verts.new((0, 0, z + h * 0.2))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((outer[i], outer[j], mid[j], mid[i])).material_index = 0
        bm.faces.new((mid[i], mid[j], tip)).material_index = 2
        bm.faces.new((outer[j], outer[i], cen)).material_index = 1
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = wo._link(bpy.data.objects.new(name, me))
    me.materials.append(mat(m, rough))
    me.materials.append(mat(under, rough))
    me.materials.append(mat(top if top is not None else shade(m, 1.18), rough))
    set_smooth(ob, True, 38)
    return ob


def raw(name, verts, faces, m, smooth=False, angle=50):
    """Mesh from explicit vertices/faces keeping the given winding (no normal
    recalculation) - for open sheets and one-sided plates."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = wo._link(bpy.data.objects.new(name, me))
    me.materials.append(m if not isinstance(m, (str, tuple)) else mat(m))
    set_smooth(ob, smooth, angle)
    return ob


def face_up(ob):
    """Make a (mostly horizontal) open sheet face upwards."""
    me = ob.data
    if sum(p.normal.z * p.area for p in me.polygons) < 0:
        me.flip_normals()
    return ob


def cut_floor(ob, z=0.0):
    """Remove everything below z (for tilted, half-buried things)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1),
                           clear_inner=True, clear_outer=False)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob


def wobble(ob, amt=0.1, freq=1.5, seed=0):
    """Noise-push vertices in XY so lathed shapes stop being perfectly round."""
    off = Vector((seed * 3.1 + 0.5, seed * 1.7, seed * 0.9))
    for v in ob.data.vertices:
        k = 1 + amt * noise.noise(v.co * freq + off)
        v.co.x *= k
        v.co.y *= k
    ob.data.update()
    return ob


def star(name, loc, r=0.1, m="flower", normal=(0, 0, 1), petals=5, inner=0.45, bulge=0.3, back=0.15,
         m_back=None, turn=0.0, rough=0.8, emit=0.0):
    """Closed star / flower-head / starfish facing `normal`."""
    verts = []
    for i in range(petals * 2):
        a = math.radians(turn) + PI * i / petals
        rr = r if i % 2 == 0 else r * inner
        verts.append((math.cos(a) * rr, math.sin(a) * rr, 0))
    verts.append((0, 0, r * bulge))
    verts.append((0, 0, -r * back))
    n = petals * 2
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n))
        faces.append((j, i, n + 1))
    ob = raw(name, verts, faces, mat(m, rough, emit))
    if m_back is not None:
        ob.data.materials.append(mat(m_back, rough))
        for p in ob.data.polygons:
            if p.index % 2 == 1:
                p.material_index = 1
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    ob.data.transform(Matrix.Translation(Vector(loc)) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def spot(name, loc, normal, r=0.1, m="white", h=0.25, segs=6, rough=0.8, emit=0.0):
    """Small flat dome stuck on a surface (mushroom spots, holes, knots)."""
    verts = [(math.cos(2 * PI * i / segs) * r, math.sin(2 * PI * i / segs) * r, -r * 0.15) for i in range(segs)]
    verts.append((0, 0, r * h))
    faces = [(i, (i + 1) % segs, segs) for i in range(segs)]
    ob = raw(name, verts, faces, mat(m, rough, emit), smooth=True)
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    ob.data.transform(Matrix.Translation(Vector(loc)) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def ball(name, r, loc, m, rough=0.6, emit=0.0, sub=1, scale=(1, 1, 1), metal=0.0):
    """Tiny icosahedron ball (20 tris at sub=1, 80 at sub=2)."""
    return ico(name, r, loc, scale, mat(m, rough, emit, metal), sub=sub)


def ribbed(ob, pts, segs, rib=0.14):
    """Pull every second column of a tube() towards its axis (cactus ribs)."""
    for v in ob.data.vertices:
        i, k = divmod(v.index, segs)
        if k % 2 == 1 and i < len(pts):
            c = Vector(pts[i])
            v.co = c + (v.co - c) * (1 - rib)
    ob.data.update()
    return ob


def two_sided(ob):
    """Add reversed copies of all faces (for thin sheets: sails, water)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in list(bm.faces):
        nf = bm.faces.new([bm.verts.new(v.co) for v in reversed(f.verts)])
        nf.material_index = f.material_index
        nf.smooth = f.smooth
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def fit(parts, d, h, empties=(), tag=""):
    """Scale the model (XY uniformly, Z separately) to the exact spec size and
    drop it onto z = 0. Call before any pivot()."""
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in parts:
        for v in o.data.vertices:
            for k in range(3):
                lo[k] = min(lo[k], v.co[k])
                hi[k] = max(hi[k], v.co[k])
    sx = d / max(hi.x - lo.x, hi.y - lo.y)
    sz = h / (hi.z - lo.z)
    if abs(sx - 1) > 0.15 or abs(sz - 1) > 0.15:
        print("[fit] %-16s xy x%.2f  z x%.2f  (design was %.2f x %.2f)" % (
            tag, sx, sz, max(hi.x - lo.x, hi.y - lo.y), hi.z - lo.z))
    Mx = Matrix.Translation((0, 0, -lo.z * sz)) @ Matrix.Diagonal(Vector((sx, sx, sz, 1)))
    for o in parts:
        o.data.transform(Mx)
        o.data.update()
    for e in empties:
        e.location = Mx @ Vector(e.location)


def finish(mid, parts, empties=()):
    d, h, _ = SPEC[mid]
    parts = [p for p in parts if p is not None]
    fit(parts, d, h, empties, mid)
    for p in parts:
        if p.name.startswith(("canopy", "rock", "bob_")):
            pivot_center(p)
    return model(mid, list(parts) + list(empties))


# ================================================================== trees ==
def _round_tree(mid, cols, lumps, trunk, seed=1, segs=10, rings=6, lo_segs=9, lo_rings=5):
    A, B, C = cols
    tones_for = {A: (B, C), B: (shade(B, 0.8), A), C: (A, shade(C, 1.15))}
    parts = [trunk]
    for i, (r, loc, sc, col) in enumerate(lumps):
        dk, lt = tones_for[col]
        parts.append(lump("canopy%d" % i, r, loc, sc, col, seed=seed + i * 3, dark=dk, light=lt,
                          segs=segs if i == 0 else lo_segs, rings=rings if i == 0 else lo_rings))
    return finish(mid, parts)


def _oak_trunk(bark="bark", dark="bark_dark"):
    t = tube("trunk", [(0, 0, 0), (0, 0, 0.45), (0.06, 0, 1.7), (0, 0.03, 3.0), (0, 0, 4.0)],
             [0.7, 0.46, 0.39, 0.34, 0.2], mat(bark), 8)
    b1 = tube("b1", [(0.05, 0, 2.0), (0.75, -0.15, 2.8), (1.3, -0.3, 3.5)], [0.2, 0.16, 0.1], mat(dark), 5)
    b2 = tube("b2", [(-0.05, 0, 2.3), (-0.7, 0.2, 3.0), (-1.2, 0.35, 3.6)], [0.19, 0.15, 0.1], mat(dark), 5)
    return join([t, b1, b2], "trunk")


@reg("tree_oak", 5, 6.5, "trees")
def tree_oak():
    A, B, C = "leaf", "leaf_dark", "leaf_light"
    lumps = [(1.8, (0, 0, 4.8), (1.05, 1.05, 0.92), A),
             (1.3, (1.4, -0.3, 3.8), (1, 1, 0.85), B),
             (1.25, (-1.35, 0.3, 3.9), (1, 1, 0.85), A),
             (1.2, (0.0, -1.35, 3.7), (1, 1, 0.82), C),
             (1.15, (-0.1, 1.35, 4.0), (1, 1, 0.85), B),
             (0.95, (0.5, 0.3, 5.75), (1, 1, 0.8), C)]
    return _round_tree("tree_oak", (A, B, C), lumps, _oak_trunk(), seed=1)


@reg("tree_autumn", 5, 6, "trees")
def tree_autumn():
    A, B, C = "leaf_autumn", "#e2582a", "#f8cf45"
    lumps = [(1.75, (0, 0, 4.6), (1.08, 1.08, 0.88), A),
             (1.3, (1.4, 0.3, 3.7), (1, 1, 0.82), B),
             (1.3, (-1.35, -0.35, 3.8), (1, 1, 0.82), C),
             (1.2, (0.2, -1.4, 3.6), (1, 1, 0.8), A),
             (1.15, (-0.2, 1.35, 3.9), (1, 1, 0.82), B),
             (0.9, (-0.5, 0.1, 5.45), (1, 1, 0.8), C)]
    return _round_tree("tree_autumn", (A, B, C), lumps, _oak_trunk("#7a4a34", "#573324"), seed=21)


def _pine(mid, snow):
    trunk = tube("trunk", [(0, 0, 0), (0, 0, 0.3), (0, 0, 2.6)], [0.44, 0.3, 0.2], mat("bark_dark"), 7)
    if snow:
        cols = [("#2f7d62", "#1f5a4c"), ("#37906c", "#1f5a4c")]
    else:
        cols = [("#2f8f3a", "#1f6431"), ("#3da544", "#1f6431")]
    parts = [trunk]
    for i, (r, h, z) in enumerate([(1.75, 2.7, 1.5), (1.42, 2.4, 3.2), (1.08, 2.2, 4.8), (0.72, 2.2, 6.3)]):
        c, u = cols[i % 2]
        parts.append(tier("canopy%d" % i, r, h, z, c, u, top=("snow" if snow else None), seed=i + (9 if snow else 0),
                          wob=0.2, droop=0.12))
    return finish(mid, parts)


@reg("tree_pine", 3.5, 8.5, "trees")
def tree_pine():
    return _pine("tree_pine", False)


@reg("tree_snowpine", 3.5, 8, "trees")
def tree_snowpine():
    return _pine("tree_snowpine", True)


@reg("tree_palm", 4, 5.5, "trees")
def tree_palm():
    n = 9
    pts, rad = [], []
    for i in range(n):
        t = i / (n - 1)
        pts.append((-0.38 + 0.68 * t ** 1.7, 0, 4.3 * t))
        rad.append(0.33 - 0.13 * t + (0.035 if i % 2 else 0.0))
    rad[0] = 0.46
    trunk = tube("trunk", pts, rad, mat("#b88a52"), 8)
    tone(trunk, "#b88a52", dark="#8f6638", light="#d2a868", lo=-0.12, hi=0.12)
    cx, cz = 0.3, 4.25
    knob = ball("k", 0.26, (cx, 0, cz), "#8f6638", sub=1)
    trunk = join([trunk, knob], "trunk")
    parts = [trunk]
    us = [0, 0.32, 0.66, 1.0, 1.34, 1.66, 1.95]
    dz = [0, 0.34, 0.52, 0.5, 0.3, -0.06, -0.62]
    ws = [0.12, 0.46, 0.34, 0.5, 0.34, 0.36, 0]
    for i in range(6):
        a = math.radians(i * 60 + 20)
        k = 1.0 if i % 2 == 0 else 0.9
        dr = 1.0 if i % 2 == 0 else 1.5
        p = [(cx + math.cos(a) * u * k, math.sin(a) * u * k, cz + (z * (1 if z > 0 else dr))) for u, z in zip(us, dz)]
        col = "leaf" if i % 2 == 0 else "#3aa63a"
        parts.append(blade("canopy%d" % i, p, ws, col, "leaf_dark", ridge=0.45, belly=0.2))
    nuts = [ball("n%d" % j, 0.21, (cx + math.cos(a) * 0.3, math.sin(a) * 0.3, cz - 0.42), "#7d4c24", 0.5, sub=2)
            for j, a in enumerate([-0.6, -2.3, 1.6])]
    parts.append(join(nuts, "canopy6"))
    return finish("tree_palm", parts)


@reg("tree_birch", 3, 6.5, "trees")
def tree_birch():
    white = "#f6f2e8"
    trunk = tube("trunk", [(0, 0, 0), (0, 0, 0.3), (0.06, 0, 2.2), (0, 0, 4.2), (0, 0, 5.2)],
                 [0.4, 0.27, 0.23, 0.18, 0.1], mat(white), 7)
    marks = []
    rs = random.Random(4)
    for i in range(8):
        z = 0.5 + i * 0.38
        a = -90 + (i % 4 - 1.5) * 55 + rs.uniform(-15, 15)
        rr = 0.245 - z * 0.012
        marks.append(box("mk", (0.26, 0.1, 0.1), pol(rr, a, z), mat("#36363a"), rot=(0, 0, a + 90)))
    trunk = join([trunk] + marks, "trunk")
    A, B, C = "#8fd94a", "leaf", "#c3ea62"
    lumps = [(1.2, (0, 0, 5.0), (1.0, 1.0, 1.2), A),
             (0.92, (0.62, 0.2, 4.05), (1, 1, 1.0), B),
             (0.92, (-0.6, -0.25, 4.25), (1, 1, 1.05), C),
             (0.78, (0.1, -0.4, 5.95), (1, 1, 1.05), C),
             (0.8, (-0.1, 0.6, 4.1), (1, 1, 0.95), B)]
    return _round_tree("tree_birch", (A, B, C), lumps, trunk, seed=40)


@reg("tree_cherry", 4.5, 5.5, "trees")
def tree_cherry():
    bark = mat("#6b4033")
    t = tube("trunk", [(0, 0, 0), (0, 0, 0.35), (0.1, 0, 1.3), (-0.05, 0, 2.2)], [0.55, 0.36, 0.31, 0.27], bark, 8)
    b1 = tube("b1", [(-0.05, 0, 2.0), (0.6, -0.1, 2.9), (1.1, -0.2, 3.5)], [0.24, 0.18, 0.1], bark, 6)
    b2 = tube("b2", [(-0.05, 0, 2.0), (-0.65, 0.15, 2.9), (-1.1, 0.25, 3.5)], [0.24, 0.18, 0.1], bark, 6)
    b3 = tube("b3", [(0, 0, 2.1), (0.0, 0.1, 3.0), (0, 0, 3.8)], [0.22, 0.16, 0.1], bark, 6)
    trunk = join([t, b1, b2, b3], "trunk")
    A, B, C = "leaf_pink", "#e96a9c", "#ffd0e2"
    lumps = [(1.5, (0, 0, 4.2), (1.1, 1.1, 0.85), A),
             (1.2, (1.3, -0.25, 3.6), (1, 1, 0.8), C),
             (1.2, (-1.3, 0.25, 3.65), (1, 1, 0.8), B),
             (1.05, (0.1, -1.2, 3.45), (1, 1, 0.8), A),
             (1.05, (-0.1, 1.2, 3.6), (1, 1, 0.8), B),
             (0.85, (0.4, 0.2, 5.0), (1, 1, 0.8), C)]
    return _round_tree("tree_cherry", (A, B, C), lumps, trunk, seed=60)


@reg("tree_jungle", 7, 11, "trees")
def tree_jungle():
    bark = "#8f6a48"
    t = tube("trunk", [(0, 0, 0), (0, 0, 1.0), (0.1, 0, 3.5), (0, 0.05, 6.5), (0, 0, 8.8)],
             [0.95, 0.72, 0.6, 0.52, 0.36], mat(bark), 8)
    fins = []
    for i in range(5):
        a = math.radians(i * 72 + 18)
        ca, sa = math.cos(a), math.sin(a)

        def P(u, w, z):
            return (ca * u - sa * w, sa * u + ca * w, z)
        f = poly("fin", [P(0.5, 0, 3.1), P(1.05, 0, 1.0), P(2.3, 0, 0), P(0.4, -0.3, 0), P(0.4, 0.3, 0)],
                 [(0, 1, 3), (0, 4, 1), (1, 2, 3), (1, 4, 2), (0, 3, 4), (3, 2, 4)], mat("#7a5638"))
        fins.append(f)
    br = [tube("br", [(0, 0, 6.6), (1.2, 0.5, 7.4), (2.2, 0.9, 7.9)], [0.3, 0.22, 0.12], mat(bark), 5),
          tube("br", [(0, 0, 6.9), (-1.3, -0.4, 7.6), (-2.3, -0.7, 8.0)], [0.3, 0.22, 0.12], mat(bark), 5),
          tube("br", [(0, 0, 5.2), (-0.6, 1.2, 5.9), (-0.9, 2.0, 6.2)], [0.24, 0.18, 0.1], mat(bark), 5)]
    trunk = join([t] + fins + br, "trunk")
    A, B, C = "#3fae3c", "#237a35", "#7fd246"
    defs = [(3.3, (0, 0, 9.9), (1.0, 1.0, 0.36), A),
            (2.3, (2.3, 0.9, 8.5), (1, 1, 0.4), B),
            (2.3, (-2.4, -0.7, 8.6), (1, 1, 0.4), C),
            (2.0, (0.5, -2.4, 8.3), (1, 1, 0.42), A),
            (1.9, (-0.6, 2.5, 8.7), (1, 1, 0.42), B),
            (1.5, (-1.0, 2.2, 6.6), (1, 1, 0.42), C)]
    tones_for = {A: (B, C), B: (shade(B, 0.8), A), C: (A, shade(C, 1.15))}
    parts = [trunk]
    rs = random.Random(7)
    for i, (r, loc, sc, col) in enumerate(defs):
        dk, lt = tones_for[col]
        c = lump("canopy%d" % i, r, loc, sc, col, seed=80 + i * 3, dark=dk, light=lt, segs=(10 if i == 0 else 9), rings=5, amount=0.12)
        extra = []
        if i in (1, 2, 3, 4):
            for j in range(2):
                a = rs.uniform(0, 360)
                x, y, _ = pol(r * rs.uniform(0.55, 0.8), a)
                L = rs.uniform(1.6, 3.0)
                z0 = loc[2] - 0.2
                extra.append(blade("vine", [(loc[0] + x, loc[1] + y, z0), (loc[0] + x * 1.04, loc[1] + y * 1.04, z0 - L * 0.6),
                                            (loc[0] + x * 1.0, loc[1] + y * 1.0, z0 - L)], [0.12, 0.11, 0.0],
                                   "#2d8a3e", "#1f6a30", ridge=1.0, belly=1.0, side=(math.cos(math.radians(a + 90)), math.sin(math.radians(a + 90)), 0)))
                if j == 0:
                    extra.append(ball("vl", 0.22, (loc[0] + x, loc[1] + y, z0 - L), "#7fd246", 0.8, sub=1, scale=(1, 1, 1.4)))
        parts.append(join([c] + extra, "canopy%d" % i))
    return finish("tree_jungle", parts)


@reg("tree_dead", 3, 4.5, "trees")
def tree_dead():
    g, gd, gl = "#8c847c", "#6a625c", "#aaa298"
    t = tube("trunk", [(0, 0, 0), (0, 0, 0.35), (0.08, 0, 1.3), (-0.05, 0.03, 2.2), (0.05, 0, 2.9)],
             [0.5, 0.34, 0.28, 0.24, 0.17], mat(g), 7)
    tone(t, g, gd, gl, lo=-0.05, hi=0.3)
    knot = spot("kn", (0.06, -0.27, 1.2), (0, -1, 0.1), 0.13, "#3d3733", h=-0.3)
    stub = tube("st", [(-0.05, 0, 1.6), (-0.5, -0.2, 1.9)], [0.12, 0.08], mat(gd), 5)
    trunk = join([t, knot, stub], "trunk")
    parts = [trunk]
    brs = [
        ([(0.05, 0, 2.7), (0.6, -0.1, 3.3), (0.9, -0.2, 4.0), (0.8, -0.3, 4.5)], [(1, (1.3, -0.3, 3.7))]),
        ([(0, 0, 2.6), (-0.6, 0.1, 3.2), (-1.1, 0.2, 3.5), (-1.45, 0.2, 4.1)], [(1, (-0.7, 0.4, 3.9))]),
        ([(0.05, 0, 2.8), (0.0, 0.5, 3.4), (-0.15, 0.95, 4.1)], [(1, (0.45, 1.0, 3.8))]),
        ([(0.05, 0, 2.2), (0.7, 0.25, 2.6), (1.3, 0.4, 2.7), (1.5, 0.45, 3.1)], []),
        ([(0, 0, 2.0), (-0.3, -0.7, 2.5), (-0.4, -1.2, 3.2)], [(1, (-0.9, -0.9, 2.7))]),
    ]
    for i, (pts, forks) in enumerate(brs):
        n = len(pts)
        rad = [0.15 - 0.1 * k / (n - 1) for k in range(n)]
        obs = [tube("b", pts, rad, mat(g if i % 2 == 0 else gl), 5)]
        for (k, tip) in forks:
            obs.append(tube("f", [pts[k], tip], [0.08, 0.035], mat(gd), 4))
        parts.append(join(obs, "canopy%d" % i))
    return finish("tree_dead", parts)


@reg("tree_giant", 12, 20, "trees")
def tree_giant():
    bark, bd, bl = "#8a5f3f", "#5e3d29", "#a97a50"
    t = tube("trunk", [(0, 0, 0), (0, 0, 1.4), (0.1, 0, 4.5), (0.2, 0.1, 8.5), (0, 0, 12.0), (0, 0, 14.5)],
             [3.2, 2.6, 2.2, 1.9, 1.55, 0.9], mat(bark), 9)
    tone(t, bark, bd, bl, lo=-0.05, hi=0.2)
    roots = []
    for i, a in enumerate([30, 95, 150, 210, 330]):
        x, y, _ = pol(1, a)
        roots.append(tube("rt", [(x * 1.7, y * 1.7, 3.2), (x * 3.0, y * 3.0, 1.4), (x * 4.9, y * 4.9, 0)],
                          [0.65, 0.85, 0.4], mat(bark if i % 2 else bd), 4))
    for sgn in (-1, 1):  # two roots framing the hollow at the front (-Y)
        roots.append(tube("rt", [(sgn * 0.35, -2.0, 4.6), (sgn * 1.3, -2.6, 2.6), (sgn * 1.7, -3.3, 1.0), (sgn * 2.2, -4.7, 0)],
                          [0.45, 0.62, 0.66, 0.38], mat(bl), 5))
    hollow = sphere("hol", 1.0, (0, -2.5, 1.2), (1.1, 0.55, 1.9), mat("#1b120c", 1.0), segs=8, rings=5)
    br = [tube("br", [(0, 0, 10.0), (2.2, -0.8, 12.0), (4.0, -1.4, 13.2)], [0.7, 0.5, 0.3], mat(bark), 4),
          tube("br", [(0, 0, 10.5), (-2.3, 0.7, 12.3), (-4.1, 1.2, 13.4)], [0.7, 0.5, 0.3], mat(bark), 4),
          tube("br", [(0, 0, 9.4), (-0.8, -2.2, 11.3), (-1.4, -3.9, 12.6)], [0.6, 0.45, 0.28], mat(bd), 4)]
    trunk = join([t, hollow] + roots + br, "trunk")
    A, B, C = "#46b03c", "#2a8438", "#86d648"
    lumps = [(4.3, (0, 0, 16.7), (1.1, 1.1, 0.78), A),
             (3.2, (4.2, -1.5, 14.0), (1, 1, 0.72), B),
             (3.2, (-4.3, 1.3, 14.2), (1, 1, 0.72), C),
             (3.1, (1.2, 4.3, 13.9), (1, 1, 0.72), B),
             (3.1, (-1.5, -4.2, 13.5), (1, 1, 0.72), A),
             (2.9, (-3.3, -2.6, 16.2), (1, 1, 0.72), C),
             (2.8, (3.1, 2.5, 16.5), (1, 1, 0.72), A)]
    return _round_tree("tree_giant", (A, B, C), lumps, trunk, seed=100, segs=10, rings=6, lo_segs=8, lo_rings=5)


@reg("tree_sapling", 1, 1.4, "trees")
def tree_sapling():
    stem = tube("trunk", [(0, 0, 0), (0.02, 0, 0.5), (-0.02, 0, 1.0)], [0.06, 0.045, 0.03], mat("#9a7a4a"), 5)
    st2 = tube("s2", [(0.01, 0, 0.45), (0.2, -0.05, 0.62)], [0.03, 0.02], mat("#9a7a4a"), 4)
    st3 = tube("s3", [(0.0, 0, 0.6), (-0.2, 0.06, 0.78)], [0.03, 0.02], mat("#9a7a4a"), 4)
    trunk = join([stem, st2, st3], "trunk")
    A, C = "#7fd246", "#b4ec5c"
    parts = [trunk,
             lump("canopy0", 0.33, (0, 0, 1.08), (1, 1, 0.95), A, seed=3, dark="leaf", light=C, segs=8, rings=5),
             lump("canopy1", 0.24, (0.28, -0.07, 0.68), (1, 1, 0.85), C, seed=5, dark=A, light=shade(C, 1.15), segs=7, rings=4),
             lump("canopy2", 0.24, (-0.28, 0.08, 0.84), (1, 1, 0.85), A, seed=8, dark="leaf", light=C, segs=7, rings=4)]
    return finish("tree_sapling", parts)


@reg("tree_cactus", 2, 3.2, "trees")
def tree_cactus():
    g, gd, gl = "#57a84a", "#3c8744", "#7cc85a"

    def col(name, pts, r, segs):
        n = len(pts)
        rad = [r] * n
        # round the top with two extra rings
        p_end, p_prev = Vector(pts[-1]), Vector(pts[-2])
        d = (p_end - p_prev).normalized()
        pts = list(pts) + [tuple(p_end + d * r * 0.55), tuple(p_end + d * r * 0.85)]
        rad += [r * 0.78, r * 0.35]
        o = tube(name, pts, rad, mat(g), segs)
        ribbed(o, pts, segs, 0.2)
        me = o.data
        me.materials.append(mat(gd))
        me.materials.append(mat(gl))
        set_smooth(o, False)
        for p in me.polygons:
            if len(p.vertices) == 4:
                p.material_index = 1 if (min(p.vertices) % segs) % 2 == 0 and p.normal.z < 0.5 else 0
        return o
    trunk = col("trunk", [(0, 0, 0), (0, 0, 0.9), (0, 0, 1.8), (0, 0, 2.55)], 0.4, 12)
    a0 = col("canopy0", [(0.25, 0, 1.15), (0.78, 0, 1.2), (0.84, 0, 1.6), (0.84, 0, 2.05)], 0.24, 10)
    a1 = col("canopy1", [(-0.25, 0, 1.65), (-0.7, 0, 1.7), (-0.76, 0, 2.0), (-0.76, 0, 2.35)], 0.21, 10)
    fl = star("fl", (0, 0, 3.0), 0.27, "#ff6fa8", (0, -0.25, 1), petals=6, inner=0.55, bulge=-0.25, back=0.5, m_back="#e2508c")
    fc = ball("fc", 0.1, (0, -0.01, 3.0), "flower", sub=1)
    f2 = star("fl2", (0.84, 0, 2.32), 0.16, "#ff6fa8", (0.2, -0.2, 1), petals=5, inner=0.55, bulge=-0.25, back=0.5, m_back="#e2508c")
    f2c = ball("fc2", 0.06, (0.84, 0, 2.33), "flower", sub=1)
    a0 = join([a0, f2, f2c], "canopy0")
    flower = join([fl, fc], "canopy2")
    return finish("tree_cactus", [trunk, a0, a1, flower])


@reg("tree_mushroom", 4, 4.5, "trees")
def tree_mushroom():
    cream, cd = "#f4e8cc", "#d9c7a0"

    def shroom(i, x, y, s, lean=0.0, red="mushroom", big=True):
        sg = 9 if big else 7
        stem = lathe("st", [(0, 0), (0.78, 0), (0.84, 0.25), (0.58, 1.1), (0.46, 2.3), (0.5, 2.95), (0, 2.95)],
                     m=mat(cream), segs=sg)
        tone(stem, cream, cd, cream, lo=-0.05, hi=2)
        obs = [stem]
        if big:
            obs.append(lathe("sk", [(0.45, 2.55), (0.85, 2.25), (0.9, 2.2), (0.48, 2.45)], m=mat("#fff6e2"), segs=sg))
        cap = lathe("cap", [(0.45, 2.85), (1.85, 2.72), (2.02, 2.95), (1.8, 3.65), (1.15, 4.22), (0, 4.5)],
                    m=mat(red, 0.55), segs=11 if big else 8)
        me = cap.data
        me.materials.append(mat("#f6dfb4"))
        me.materials.append(mat(shade(red, 1.2), 0.55))
        for p in me.polygons:
            if p.normal.z < -0.5:
                p.material_index = 1
            elif p.normal.z > 0.75:
                p.material_index = 2
        spots = []
        rs = random.Random(i * 5 + 2)
        prof = [(1.92, 3.25, 0.15), (1.5, 3.95, 0.55), (0.6, 4.4, 0.9)]
        for (pr, pz, nz), cnt, sr in zip(prof, (5, 4, 2) if big else (4, 3, 0), (0.3, 0.27, 0.22) if big else (0.36, 0.33, 0)):
            a0 = rs.uniform(0, 360)
            for k in range(cnt):
                a = a0 + k * 360 / cnt + rs.uniform(-12, 12)
                x0, y0, _ = pol(pr, a)
                nx, ny, _ = pol(math.sqrt(1 - nz * nz), a)
                spots.append(spot("sp", (x0, y0, pz), (nx, ny, nz), sr * rs.uniform(0.8, 1.15), "#fff8ee", h=0.3))
        cap = join([cap] + spots, "cap")
        st = join(obs, "stm")
        for o in (cap, st):
            xform(o, (x, y, 0), (0, lean, 0), (s, s, s))
        return st, cap
    s0, c0 = shroom(0, 0, 0, 1.0)
    s1, c1 = shroom(1, 1.35, -0.75, 0.36, 12, big=False)
    s2, c2 = shroom(2, -1.25, -0.6, 0.27, -14, "#f07a3a", big=False)
    trunk = join([s0, s1, s2], "trunk")
    c0.name, c1.name, c2.name = "canopy0", "canopy1", "canopy2"
    return finish("tree_mushroom", [trunk, c0, c1, c2])


@reg("tree_willow", 6, 6, "trees")
def tree_willow():
    bark = "#7a6248"
    t = tube("trunk", [(0, 0, 0), (0, 0, 0.4), (0.12, 0, 1.6), (0, 0, 2.9), (0, 0, 4.4)],
             [0.72, 0.48, 0.42, 0.36, 0.2], mat(bark), 8)
    brs = []
    for a in (30, 150, 270):
        x, y, _ = pol(1, a)
        brs.append(tube("br", [(0, 0, 2.6), (x * 0.9, y * 0.9, 3.7), (x * 1.7, y * 1.7, 4.4)], [0.25, 0.18, 0.1], mat("#5f4a36"), 5))
    trunk = join([t] + brs, "trunk")
    A, B, C = "leaf_teal", "#1f8068", "#5ccaa0"
    parts = [trunk, lump("canopy0", 2.0, (0, 0, 5.05), (1.08, 1.08, 0.72), A, seed=150, dark=B, light=C, segs=10, rings=6, amount=0.2)]
    rs = random.Random(11)
    for i in range(6):
        a0 = i * 60 + 10
        obs = []
        for j, da in enumerate((-20, 0, 20)):
            a = a0 + da + rs.uniform(-5, 5)
            zb = rs.choice((0.5, 0.9, 1.5, 2.2, 2.7))
            col = (A, C, B)[(i + j) % 3]
            ro = rs.uniform(2.6, 3.0)
            pts = [pol(0.9, a, 5.3), pol(2.25, a, 4.95), pol(ro, a, 3.7), pol(ro - 0.05, a, zb)]
            obs.append(blade("s", pts, [0.2, 0.4, 0.42, 0.0], col, shade(col, 0.72), ridge=0.5, belly=0.3))
        parts.append(join(obs, "canopy%d" % (i + 1)))
    return finish("tree_willow", parts)


# ================================================================= plants ==
def _surf(c, r, sc, d, k=0.95):
    """Point on an ellipsoid lump (centre c, radius r, scale sc) along direction d."""
    d = Vector(d).normalized()
    return (c[0] + d.x * r * sc[0] * k, c[1] + d.y * r * sc[1] * k, c[2] + d.z * r * sc[2] * k)


def _berry_bush(mid, cols, berry, seed):
    A, B, C = cols
    defs = [(0.45, (0, 0.06, 0.4), (1.1, 1.0, 0.95), A, 8, 5),
            (0.35, (0.34, -0.12, 0.28), (1, 1, 0.9), C, 7, 4),
            (0.34, (-0.34, -0.06, 0.27), (1, 1, 0.9), B, 7, 4)]
    tn = {A: (B, C), B: (shade(B, 0.8), A), C: (A, shade(C, 1.12))}
    ls = [lump("b", r, loc, sc, col, seed=seed + i, dark=tn[col][0], light=tn[col][1], segs=sg, rings=rg,
               floor=0.0, amount=0.09) for i, (r, loc, sc, col, sg, rg) in enumerate(defs)]
    bush = join(ls, "bush")
    spots = [(0, (0.35, -0.75, 0.55)), (0, (-0.45, -0.55, 0.7)), (0, (0.05, 0.15, 1.0)), (0, (0.8, 0.25, 0.55)),
             (0, (-0.75, 0.3, 0.6)), (1, (0.55, -0.6, 0.6)), (2, (-0.5, -0.65, 0.55)), (1, (0.3, 0.3, 1.0))]
    bs = []
    for k, (li, d) in enumerate(spots):
        r, loc, sc = defs[li][0], defs[li][1], defs[li][2]
        bs.append(ball("be", 0.1, _surf(loc, r, sc, d, 0.97), berry, 0.35, sub=1))
    berries = join(bs, "berries")
    return finish(mid, [bush, berries])


@reg("bush_berry", 1.2, 0.9, "plants")
def bush_berry():
    return _berry_bush("bush_berry", ("leaf", "leaf_dark", "leaf_light"), "berry", 200)


@reg("bush_blue", 1.2, 0.9, "plants")
def bush_blue():
    return _berry_bush("bush_blue", ("#3fa868", "#2a7f52", "#7fd27c"), "berry_blue", 230)


@reg("bush_plain", 1.3, 0.8, "plants")
def bush_plain():
    A, B, C = "#56b944", "leaf_dark", "#9be052"
    defs = [(0.46, (0.05, 0.1, 0.36), (1.1, 1.0, 0.85), A, 8, 5),
            (0.36, (0.4, -0.15, 0.25), (1, 1, 0.85), B, 7, 4),
            (0.36, (-0.38, -0.1, 0.26), (1, 1, 0.85), C, 7, 4),
            (0.28, (0.0, -0.42, 0.2), (1, 1, 0.85), A, 7, 4)]
    tn = {A: (B, C), B: (shade(B, 0.8), A), C: (A, shade(C, 1.12))}
    ls = [lump("b", r, loc, sc, col, seed=260 + i, dark=tn[col][0], light=tn[col][1], segs=sg, rings=rg,
               floor=0.0, amount=0.1) for i, (r, loc, sc, col, sg, rg) in enumerate(defs)]
    for a, x, y, z in ((20, 0.15, 0.1, 0.68), (160, -0.1, 0.15, 0.68), (-80, 0.05, 0.0, 0.7)):
        dx, dy, _ = pol(1, a)
        ls.append(blade("sp", [(x, y, z - 0.08), (x + dx * 0.1, y + dy * 0.1, z + 0.06), (x + dx * 0.24, y + dy * 0.24, z + 0.1)],
                        [0.05, 0.075, 0], "#b9ee62", A, ridge=0.4, belly=0.2))
    return finish("bush_plain", [join(ls, "main")])


@reg("bush_fiber", 1.2, 1.5, "plants")
def bush_fiber():
    cols = ["#9acb4a", "#c4d85c", "#6fb944", "#b0d24e"]
    rs = random.Random(31)
    obs = []
    for i in range(10):
        a = i * 36 + rs.uniform(-10, 10)
        lean = rs.uniform(0.22, 0.52) if i % 3 else rs.uniform(0.05, 0.15)
        h = rs.uniform(1.0, 1.45)
        tx, ty, _ = pol(1, a + 90)
        pts = [pol(0.07, a, 0), pol(0.07 + lean * 0.35, a, h * 0.5), pol(0.07 + lean, a, h * (0.95 if i % 3 else 1.0)),
               pol(0.07 + lean * (1.45 if i % 3 else 1.1), a, h * (0.86 if i % 3 else 1.06))]
        c = cols[i % 4]
        obs.append(blade("r", pts, [0.055, 0.075, 0.055, 0], c, shade(c, 0.72), ridge=0.45, belly=0.25, side=(tx, ty, 0)))
    for a, h in ((70, 1.5), (200, 1.38), (320, 1.28)):
        tx, ty, _ = pol(1, a + 90)
        top = pol(0.2, a, h - 0.14)
        obs.append(blade("st", [pol(0.03, a, 0), top], [0.018, 0.012], "#b8b060", ridge=1, belly=1, side=(tx, ty, 0)))
        obs.append(ball("hd", 0.07, (top[0], top[1], h - 0.14), "#e6c468", 0.8, sub=1, scale=(1, 1, 2.0)))
    return finish("bush_fiber", [join(obs, "main")])


def _mini_shroom(x, y, h, r, cap, lean=0, nspots=3, seed=0, z=0.0):
    stem = cyl("st", r * 0.36, h, (0, 0, 0), mat("#f4e8cc"), segs=6, r2=r * 0.28)
    c = lathe("cp", [(r * 0.3, h - r * 0.08), (r, h - r * 0.02), (r * 0.82, h + r * 0.42), (0, h + r * 0.72)], m=mat(cap, 0.55), segs=7)
    c.data.materials.append(mat("#f6dfb4"))
    for p in c.data.polygons:
        if p.normal.z < -0.5:
            p.material_index = 1
    obs = [stem, c]
    rs = random.Random(seed)
    for k in range(nspots):
        a = rs.uniform(0, 360) if k else -70
        nz = 0.62
        px, py, _ = pol(r * 0.6, a)
        nx, ny, _ = pol(math.sqrt(1 - nz * nz), a)
        obs.append(spot("sp", (px, py, h + r * 0.52), (nx, ny, nz), r * 0.2, "#fff8ee", h=0.3, segs=5))
    o = join(obs, "m")
    xform(o, (x, y, z), (lean, lean * 0.6, 0))
    return o


@reg("plant_mushrooms", 0.6, 0.35, "plants")
def plant_mushrooms():
    obs = [_mini_shroom(-0.03, 0.06, 0.2, 0.19, "mushroom", -6, 3, 1),
           _mini_shroom(0.17, -0.1, 0.11, 0.12, "mushroom", 10, 2, 2),
           _mini_shroom(-0.17, -0.12, 0.08, 0.1, "#f08a3a", -14, 2, 3)]
    return finish("plant_mushrooms", [join(obs, "main")])


@reg("plant_flowers", 0.7, 0.4, "plants")
def plant_flowers():
    obs = []
    for (x, y, h, col, cen, ta) in ((-0.2, 0.02, 0.33, "#ff5a6a", "flower", 0), (0.02, 0.1, 0.4, "#fff3f8", "flower", 30),
                                    (0.2, -0.06, 0.27, "#ffd84a", "#f08a2a", 15)):
        top = (x + 0.02, y - 0.03, h - 0.04)
        obs.append(tube("st", [(x, y, 0), top], [0.017, 0.013], mat("#3f9a3a"), 4))
        obs.append(star("fl", top, 0.125, col, (0, -0.5, 1), petals=5, inner=0.5, bulge=0.12, back=0.3, m_back=shade(col, 0.8), turn=ta))
        obs.append(ball("c", 0.045, (top[0], top[1] - 0.012, top[2] + 0.02), cen, sub=1))
        for a in (ta * 3 + 20, ta * 3 + 200):
            dx, dy, _ = pol(1, a)
            obs.append(blade("lf", [(x, y, 0.01), (x + dx * 0.07, y + dy * 0.07, 0.11), (x + dx * 0.17, y + dy * 0.17, 0.12)],
                             [0.025, 0.05, 0], "#5cc044", "leaf_dark", ridge=0.4, belly=0.2))
    return finish("plant_flowers", [join(obs, "main")])


@reg("plant_fern", 0.9, 0.5, "plants")
def plant_fern():
    cols = ["#4fb83a", "#3a9c3c", "#6cc846"]
    us = [0.02, 0.14, 0.26, 0.37, 0.46]
    zs = [0.02, 0.25, 0.37, 0.38, 0.24]
    ws = [0.03, 0.105, 0.07, 0.085, 0]
    obs = []
    rs = random.Random(5)
    for i in range(6):
        a = i * 60 + rs.uniform(-12, 12)
        k = rs.uniform(0.85, 1.0)
        hz = rs.uniform(0.8, 1.1)
        obs.append(blade("f", [pol(u * k, a, z * hz) for u, z in zip(us, zs)], ws, cols[i % 3], "#2a7f38", ridge=0.4, belly=0.15))
    # two young upright fronds in the middle
    for a in (40, 220):
        obs.append(blade("y", [pol(0.01, a, 0.02), pol(0.05, a, 0.3), pol(0.12, a, 0.47)], [0.03, 0.06, 0], "#8fd94a", "#4fb83a",
                         ridge=0.4, belly=0.15))
    return finish("plant_fern", [join(obs, "main")])


@reg("plant_grass", 0.6, 0.45, "plants")
def plant_grass():
    cols = ["#5cc044", "#3fa53c", "#86d648"]
    rs = random.Random(9)
    obs = []
    for i in range(11):
        a = i * 360 / 11 + rs.uniform(-12, 12)
        inner = i % 3 == 0
        out = rs.uniform(0.03, 0.08) if inner else rs.uniform(0.17, 0.25)
        h = rs.uniform(0.36, 0.45) if inner else rs.uniform(0.2, 0.36)
        tx, ty, _ = pol(1, a + 90)
        b = pol(0.035 if inner else 0.06, a, 0)
        obs.append(blade("g", [b, pol(0.05 + out * 0.4, a, h * 0.62), pol(0.05 + out, a, h)], [0.03, 0.026, 0],
                         cols[i % 3], shade(cols[i % 3], 0.75), ridge=0.5, belly=0.3, side=(tx, ty, 0)))
    return finish("plant_grass", [join(obs, "main")])


def _lily_pad(x, y, r, a0, col, rim, z=0.014):
    n = 9
    vs = [(x, y, z)]
    for i in range(n):
        a = math.radians(a0 + 22 + i * (316.0 / (n - 1)))
        vs.append((x + math.cos(a) * r, y + math.sin(a) * r, z))
    for i in range(n):
        a = math.radians(a0 + 22 + i * (316.0 / (n - 1)))
        vs.append((x + math.cos(a) * r * 1.06, y + math.sin(a) * r * 1.06, 0.0))
    fs = [(0, 1 + i, 2 + i) for i in range(n - 1)]
    fs += [(1 + i, 1 + n + i, 2 + n + i, 2 + i) for i in range(n - 1)]
    fs += [(0, 1 + n, 1), (0, n, 2 * n)]  # notch walls
    o = raw("pad", vs, fs, mat(col, 0.5))
    o.data.materials.append(mat(rim, 0.5))
    for p in o.data.polygons:
        if p.index >= n - 1:
            p.material_index = 1
    return o


@reg("plant_lily", 0.9, 0.1, "plants")
def plant_lily():
    obs = [_lily_pad(-0.14, 0.13, 0.27, 205, "#4fb83a", "#2f8f3a", 0.016),
           _lily_pad(0.25, -0.03, 0.17, 20, "#63c846", "#2f8f3a", 0.013),
           _lily_pad(-0.02, -0.28, 0.15, 120, "#3fa53c", "#2a7f38", 0.014),
           _lily_pad(0.2, 0.31, 0.11, 290, "#63c846", "#2f8f3a", 0.012)]
    c = (-0.12, 0.12, 0.02)
    obs.append(star("f1", (c[0], c[1], 0.035), 0.15, "#ff8fc0", (0, 0, 1), petals=6, inner=0.5, bulge=-0.05, back=0.1, m_back="#e2609a"))
    obs.append(star("f2", (c[0], c[1], 0.06), 0.105, "#ffd6ea", (0, 0, 1), petals=6, inner=0.5, bulge=-0.05, back=0.2, turn=30, m_back="#ff8fc0"))
    obs.append(ball("fc", 0.04, (c[0], c[1], 0.075), "flower", sub=1))
    return finish("plant_lily", [join(obs, "main")])


@reg("plant_cattail", 0.6, 1.4, "plants")
def plant_cattail():
    obs = []
    for (a, rr, h, lean) in ((10, 0.05, 1.4, 0.06), (130, 0.07, 1.2, 0.14), (250, 0.06, 1.02, 0.1), (190, 0.02, 0.85, 0.2)):
        b = pol(rr, a, 0)
        t = pol(rr + lean, a, h)
        d = Vector(t) - Vector(b)
        p0 = Vector(b) + d * 0.66
        p1 = Vector(b) + d * 0.92
        obs.append(tube("st", [b, t], [0.018, 0.01], mat("#6aa844"), 4))
        L = (p1 - p0).length
        hd = lathe("hd", [(0, 0), (0.05, 0.03), (0.055, L * 0.5), (0.05, L - 0.03), (0, L)], m=mat("#7a4a2a"), segs=6)
        hd.data.transform(Matrix.Translation(p0) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4())
        obs.append(hd)
    cols = ["#5cb844", "#7fca4c", "#3f9a3c"]
    for i, (a, h, out) in enumerate(((60, 0.95, 0.2), (170, 0.8, 0.26), (300, 1.0, 0.18), (225, 0.6, 0.24), (350, 0.7, 0.26))):
        tx, ty, _ = pol(1, a + 90)
        obs.append(blade("lf", [pol(0.04, a, 0), pol(0.04 + out * 0.4, a, h * 0.6), pol(0.04 + out, a, h)], [0.035, 0.04, 0],
                         cols[i % 3], shade(cols[i % 3], 0.75), ridge=0.4, belly=0.25, side=(tx, ty, 0)))
    return finish("plant_cattail", [join(obs, "main")])


@reg("plant_twigs", 0.6, 0.15, "plants")
def plant_twigs():
    A, B, C = "#8a5a3a", "#6b4630", "#a87a50"
    obs = [tube("t", [(-0.28, -0.1, 0.03), (0.0, -0.02, 0.035), (0.27, 0.1, 0.03)], [0.03, 0.026, 0.018], mat(A), 5),
           tube("t", [(0.0, -0.02, 0.035), (0.1, -0.16, 0.03)], [0.02, 0.012], mat(A), 4),
           tube("t", [(-0.2, 0.2, 0.025), (0.02, 0.02, 0.085), (0.2, -0.2, 0.025)], [0.022, 0.024, 0.016], mat(B), 5),
           tube("t", [(-0.08, -0.25, 0.02), (-0.12, 0.0, 0.11), (-0.1, 0.26, 0.022)], [0.02, 0.02, 0.014], mat(C), 4),
           tube("t", [(0.1, 0.22, 0.02), (0.26, 0.2, 0.02)], [0.018, 0.012], mat(C), 4),
           tube("t", [(0.04, 0.12, 0.02), (0.2, -0.02, 0.13), (0.24, -0.06, 0.15)], [0.016, 0.014, 0.01], mat(B), 4),
           blade("lf", [(-0.24, -0.2, 0.012), (-0.17, -0.22, 0.03), (-0.08, -0.26, 0.012)], [0.0, 0.04, 0], "#c8a040", "#a8802c",
                 ridge=0.3, belly=0.1)]
    return finish("plant_twigs", [join(obs, "main")])


@reg("plant_pebbles", 0.6, 0.15, "plants")
def plant_pebbles():
    cols = ["stone", "stone_light", "#c8b89a", "stone_dark", "#b8aea0", "stone_light", "stone"]
    defs = [(0.11, (0.0, 0.03), (1.2, 1, 0.68)), (0.085, (0.17, -0.08), (1, 1.2, 0.65)), (0.075, (-0.18, -0.07), (1.1, 1, 0.7)),
            (0.06, (-0.1, 0.19), (1, 1, 0.7)), (0.055, (0.15, 0.17), (1.2, 1, 0.7)), (0.045, (0.02, -0.2), (1, 1, 0.7)),
            (0.04, (-0.24, 0.1), (1, 1, 0.7))]
    obs = [lump("p", r, (x, y, r * sc[2] * 0.75), sc, cols[i], seed=300 + i, segs=6, rings=4, floor=0.0, amount=0.08,
                rough=0.7) for i, (r, (x, y), sc) in enumerate(defs)]
    return finish("plant_pebbles", [join(obs, "main")])


@reg("plant_shells", 0.5, 0.15, "plants")
def plant_shells():
    obs = [star("sf", (-0.1, 0.11, 0.022), 0.14, "#ff8a4a", (0, 0, 1), petals=5, inner=0.42, bulge=0.3, back=0.15, turn=12, m_back="#e0682e")]
    # scallop: ribbed fan dome
    n = 9
    vs = [(0, -0.01, 0.012)]
    for k, (R, zz) in enumerate(((0.075, (0.06, 0.045)), (0.135, (0.03, 0.012)))):
        for i in range(n):
            a = math.radians(-105 + i * 210 / (n - 1))
            hi_ = i % 2 == 0
            rr = R * (1.0 if hi_ else 0.9)
            vs.append((math.sin(a) * rr, math.cos(a) * rr + 0.02, zz[0] if hi_ else zz[1]))
    fs = [(0, 1 + i + 1, 1 + i) for i in range(n - 1)]
    fs += [(1 + i, 1 + i + 1, 1 + n + i + 1, 1 + n + i) for i in range(n - 1)]
    fs += [(0, 1 + n + i, 1 + n + i + 1) for i in range(n - 1)] + [(0, 1, 1 + n), (0, 2 * n, n)]
    sc = poly("sc", vs, fs, mat("#ffd3de", 0.5))
    sc.data.materials.append(mat("#ff8fb0", 0.5))
    for p in sc.data.polygons:
        if p.index < 2 * (n - 1) and (p.index % (n - 1)) % 2 == 0:
            p.material_index = 1
    xform(sc, (0.12, -0.08, 0.0), (0, 0, 150))
    obs.append(sc)
    # spiral shell lying on its side
    cn = lathe("cn", [(0, 0), (0.055, 0.02), (0.04, 0.06), (0.046, 0.068), (0.026, 0.1), (0.03, 0.106), (0, 0.15)],
               m=mat("#f6e2c4", 0.5), segs=6)
    cn.data.materials.append(mat("#e8a878", 0.5))
    for p in cn.data.polygons:
        if p.normal.z < -0.1:
            p.material_index = 1
    xform(cn, (-0.14, -0.14, 0.05), (80, 0, 250))
    obs.append(cn)
    obs.append(lump("cl", 0.045, (0.09, 0.17, 0.02), (1.2, 1, 0.6), "#fff6ea", seed=3, segs=6, rings=4, floor=0, amount=0.04, rough=0.5))
    return finish("plant_shells", [join(obs, "main")])


# ========================================================== rocks & ores ==
def bands(ob, normal, offs, pattern, cols, rough=0.85, metal=0.0, emit=0.0):
    """Cut a mesh with parallel planes and recolour the slabs in turn (strata,
    ore seams). pattern[k] is an index into cols, or None to leave the slab."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    nr = Vector(normal).normalized()
    for d in offs:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=nr * d, plane_no=nr,
                               clear_inner=False, clear_outer=False)
    base = len(ob.data.materials)
    for c in cols:
        ob.data.materials.append(mat(c, rough, emit, metal))
    so = sorted(offs)
    for f in bm.faces:
        dd = f.calc_center_median().dot(nr)
        k = sum(1 for o in so if o < dd)
        c = pattern[k % len(pattern)]
        if c is not None:
            f.material_index = base + c
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def shard(name, r, h, loc, rot=(0, 0, 0), m="aether", segs=5, mid=0.4, rough=0.3, emit=0.0, light=None):
    """Double-pointed crystal (floating shards)."""
    vs = [(0, 0, -h * mid)] + [(r * math.cos(2 * PI * i / segs), r * math.sin(2 * PI * i / segs), 0) for i in range(segs)] + [(0, 0, h * (1 - mid))]
    fs = []
    for i in range(segs):
        j = (i + 1) % segs
        fs.append((0, 1 + j, 1 + i))
        fs.append((1 + i, 1 + j, segs + 1))
    o = poly(name, vs, fs, mat(m, rough, emit))
    o.data.materials.append(mat(light if light is not None else shade(m, 1.35), rough, emit))
    for p in o.data.polygons:
        if p.index % 4 == 1:
            p.material_index = 1
    xform(o, loc, rot)
    return o


def _chunks(defs, col, dark=None, light=None, seed=0, rough=0.9, jag=0.15, metal=0.0, alt=None):
    """defs: [(r, (x, y, z), scale, n)] -> list of faceted rocks."""
    out = []
    for i, (r, loc, sc, n) in enumerate(defs):
        c = col if (alt is None or i % 2 == 0) else alt
        out.append(rock("rock%d" % i, r, loc, sc, c, seed=seed + i, n=n, jag=jag, rough=rough, metal=metal,
                        dark=dark if c == col else None, light=light if c == col else None, turn=i * 47))
    return out


SMALL = [(0.36, (0.0, 0.04, 0.2), (1.15, 1.0, 0.9), 16), (0.23, (0.3, -0.14, 0.1), (1, 1, 0.9), 11), (0.19, (-0.3, -0.1, 0.08), (1.1, 1, 0.9), 10)]
MEDIUM = [(0.72, (0.05, 0.12, 0.5), (1.0, 0.95, 1.05), 22), (0.46, (0.56, -0.3, 0.24), (1, 1, 0.95), 14),
          (0.43, (-0.56, -0.2, 0.22), (1.05, 1, 0.95), 14), (0.3, (-0.02, -0.62, 0.14), (1.1, 1, 0.9), 11)]
LARGE = [(1.3, (0.1, 0.3, 1.05), (1.15, 0.95, 1.05), 28), (0.95, (1.15, -0.35, 0.6), (1, 1, 1.0), 18), (0.9, (-1.1, -0.15, 0.55), (1, 1, 1.1), 18),
         (0.6, (0.1, -1.1, 0.3), (1.15, 1, 0.95), 12), (0.55, (-0.5, 1.05, 0.3), (1.1, 1, 0.95), 12)]


def _on(defs, i, d, k=0.9):
    r, loc, sc, _ = defs[i]
    return _surf(loc, r, sc, d, k)


@reg("rock_small", 0.9, 0.6, "rocks")
def rock_small():
    return finish("rock_small", _chunks(SMALL, "stone", "stone_dark", "stone_light", seed=400, alt="#a8a49c"))


@reg("rock_medium", 1.8, 1.3, "rocks")
def rock_medium():
    return finish("rock_medium", _chunks(MEDIUM, "stone", "stone_dark", "stone_light", seed=410, alt="#a8a49c"))


@reg("rock_large", 3.4, 2.6, "rocks")
def rock_large():
    ch = _chunks(LARGE, "stone", "stone_dark", "stone_light", seed=420, alt="#a8a49c")
    # a strata seam through the main mass and a grass tuft make the big one less plain
    bands(ch[0], (0.2, 0.1, 1), [0.95, 1.2, 1.5, 1.62], [None, 0, None, 0, None], ["#b9ad98"])
    return finish("rock_large", ch)


@reg("rock_mossy", 2.2, 1.6, "rocks")
def rock_mossy():
    defs = [(0.85, (0.0, 0.1, 0.6), (1.05, 0.95, 1.0), 16), (0.55, (0.7, -0.3, 0.3), (1, 1, 0.95), 11),
            (0.5, (-0.7, -0.15, 0.27), (1.05, 1, 0.95), 11), (0.36, (0.05, -0.72, 0.17), (1.1, 1, 0.9), 9)]
    ch = _chunks(defs, "#8d9699", "#626d72", "#6fb244", seed=430)
    for o in ch:
        tone_fix = o.data
    moss = [lump("m", 0.5, _on(defs, 0, (0.1, -0.1, 1), 0.93), (1.15, 1.0, 0.36), "#62b23e", seed=1, segs=7, rings=4, dark="#3f8a34", light="#8fd24c"),
            lump("m", 0.3, _on(defs, 0, (-0.8, -0.3, 0.55), 0.9), (1, 1, 0.5), "#62b23e", seed=2, segs=6, rings=4, dark="#3f8a34", light="#8fd24c")]
    ch[0] = join([ch[0]] + moss, "rock0")
    m1 = lump("m", 0.33, _on(defs, 1, (0.1, -0.1, 1), 0.92), (1.1, 1, 0.4), "#62b23e", seed=3, segs=6, rings=4, dark="#3f8a34", light="#8fd24c")
    ch[1] = join([ch[1], m1], "rock1")
    m2 = lump("m", 0.28, _on(defs, 2, (-0.1, 0.1, 1), 0.92), (1.1, 1, 0.4), "#62b23e", seed=4, segs=6, rings=4, dark="#3f8a34", light="#8fd24c")
    ch[2] = join([ch[2], m2], "rock2")
    return finish("rock_mossy", ch)


@reg("rock_flint", 1.2, 0.9, "rocks")
def rock_flint():
    F, FD, FL = "#3d4454", "#272c38", "#6d7890"
    base = rock("b", 0.42, (0, 0, 0.1), (1.25, 1.1, 0.5), "#d6d0c2", seed=440, n=11, dark="#b0aa9c", light="#ece8de")
    kw = dict(m=F, segs=5, tip=0.42, taper=0.9, rough=0.3, dark=FD, light=FL)
    r0 = join([base, crystal("c", 0.2, 0.9, (0.02, 0.05, 0.0), (6, -5, 20), **kw)], "rock0")
    r1 = crystal("rock1", 0.17, 0.72, (0.2, -0.05, 0.0), (10, 32, 60), **kw)
    r2 = crystal("rock2", 0.16, 0.66, (-0.2, 0.0, 0.0), (5, -36, 10), **kw)
    r3 = crystal("rock3", 0.13, 0.5, (0.02, -0.2, 0.02), (40, 6, 40), **kw)
    r4 = crystal("rock4", 0.11, 0.42, (-0.05, 0.22, 0.02), (-42, -8, 80), **kw)
    return finish("rock_flint", [r0, r1, r2, r3, r4])


def _studs(defs, ch, studs, col, r=0.15, seed=0, rough=0.35, metal=0.5, emit=0.0, n=7, dark=None, light=None):
    """Join faceted nuggets onto chunk surfaces. studs: [(chunk, direction, size factor)]."""
    add = {}
    for k, (ci, d, f) in enumerate(studs):
        add.setdefault(ci, []).append(rock("ng", r * f, _on(defs, ci, d, 0.9), (1, 1, 0.9), col, seed=seed + k, n=n, jag=0.2,
                                           floor=None, rough=rough, metal=metal, emit=emit, dark=dark, light=light))
    for ci, lst in add.items():
        ch[ci] = join([ch[ci]] + lst, "rock%d" % ci)
    return ch


@reg("ore_copper", 1.8, 1.3, "rocks")
def ore_copper():
    ch = _chunks(MEDIUM, "#8e8279", "#635a54", "#aea398", seed=450)
    studs = [(0, (0.3, -0.6, 0.7), 1.2), (0, (-0.6, -0.3, 0.6), 1.0), (0, (0.1, 0.3, 1), 1.1), (0, (0.85, 0.1, 0.4), 0.9),
             (0, (-0.2, -0.9, 0.15), 0.9), (1, (0.3, -0.5, 0.8), 1.0), (1, (0.9, 0.2, 0.3), 0.8), (2, (-0.4, -0.5, 0.8), 1.0),
             (3, (0.2, -0.4, 0.9), 0.8)]
    ch = _studs(MEDIUM, ch, studs, "ore_copper", 0.2, 460, dark="#b8602c", light="#ffb070")
    pat = [(0, (-0.9, 0.0, 0.45), 0.7), (2, (0.5, -0.6, 0.5), 0.6), (1, (-0.3, -0.8, 0.4), 0.6)]
    ch = _studs(MEDIUM, ch, pat, "#4fc0a0", 0.12, 470, rough=0.7, metal=0.0, n=6)
    return finish("ore_copper", ch)


@reg("ore_iron", 1.8, 1.4, "rocks")
def ore_iron():
    defs = [(0.74, (0.05, 0.12, 0.55), (1.0, 0.95, 1.1), 16), (0.46, (0.56, -0.3, 0.26), (1, 1, 1.0), 11),
            (0.43, (-0.56, -0.2, 0.24), (1.05, 1, 1.0), 11), (0.3, (-0.02, -0.62, 0.15), (1.1, 1, 0.9), 9)]
    ch = _chunks(defs, "#77747a", "#55535a", "#9a979c", seed=480)
    nrm = (0.3, 0.12, 1)
    for i, o in enumerate(ch):
        offs = [0.2, 0.36, 0.56, 0.7, 0.92, 1.02] if i == 0 else [0.12, 0.24, 0.38, 0.47]
        bands(o, nrm, offs, [None, 0, None, 1, None, 0, None], ["#c2573a", "#93402e"], rough=0.7, metal=0.3)
    return finish("ore_iron", ch)


@reg("ore_coal", 1.8, 1.3, "rocks")
def ore_coal():
    C, CD, CL = "#2e2e38", "#1b1b22", "#565668"
    defs = [(0.68, (0.0, 0.1, 0.5), (1.05, 0.95, 1.05), 14), (0.46, (0.55, -0.28, 0.26), (1, 1, 1.0), 10),
            (0.44, (-0.56, -0.18, 0.25), (1, 1, 1.0), 10), (0.32, (0.0, -0.62, 0.16), (1.1, 1, 0.95), 8),
            (0.3, (0.25, 0.62, 0.16), (1.1, 1, 0.95), 8)]
    ch = _chunks(defs, C, CD, CL, seed=490, rough=0.3, jag=0.3)
    studs = [(0, (0.4, -0.5, 0.8), 1.3), (0, (-0.5, -0.2, 0.8), 1.2), (0, (0.0, 0.4, 1), 1.1), (1, (0.3, -0.3, 0.9), 1.0),
             (2, (-0.3, -0.4, 0.9), 1.0), (3, (0.7, -0.5, 0.3), 0.8), (2, (-0.8, 0.5, 0.2), 0.8)]
    ch = _studs(defs, ch, studs, "#3a3a48", 0.17, 500, rough=0.2, metal=0.0, n=7, dark="#1b1b22", light="#70708a")
    return finish("ore_coal", ch)


@reg("ore_gold", 1.6, 1.2, "rocks")
def ore_gold():
    defs = [(0.64, (0.03, 0.1, 0.45), (1.0, 0.95, 1.05), 16), (0.42, (0.5, -0.28, 0.22), (1, 1, 0.95), 11),
            (0.38, (-0.5, -0.2, 0.2), (1.05, 1, 0.95), 11), (0.27, (0.0, -0.56, 0.13), (1.1, 1, 0.9), 9)]
    ch = _chunks(defs, "#9b8f84", "#6e645c", "#bdb2a4", seed=510)
    bands(ch[0], (0.5, -0.2, 1), [0.5, 0.6], [None, 0, None], ["gold"], rough=0.25, metal=0.7)
    bands(ch[1], (0.5, -0.2, 1), [0.27, 0.34], [None, 0, None], ["gold"], rough=0.25, metal=0.7)
    studs = [(0, (0.2, -0.7, 0.6), 1.2), (0, (-0.55, -0.35, 0.7), 1.0), (0, (0.2, 0.2, 1), 1.1), (0, (0.9, -0.1, 0.3), 0.8),
             (1, (0.4, -0.5, 0.7), 0.9), (2, (-0.3, -0.5, 0.8), 1.0), (3, (0.1, -0.3, 0.9), 0.75), (2, (-0.8, 0.3, 0.4), 0.7)]
    ch = _studs(defs, ch, studs, "gold", 0.14, 520, rough=0.25, metal=0.7, dark="#d89a1e", light="#fff0a0")
    return finish("ore_gold", ch)


@reg("ore_crystal", 2.2, 2.6, "rocks")
def ore_crystal():
    defs = [(0.75, (0.0, 0.1, 0.32), (1.1, 1.0, 0.75), 14), (0.5, (0.7, -0.3, 0.2), (1, 1, 0.75), 10), (0.48, (-0.7, -0.2, 0.2), (1, 1, 0.75), 10)]
    ch = _chunks(defs, "#667084", "#474f60", "#8b95a8", seed=530)
    kw = dict(m="crystal", rough=0.2, emit=0.6, dark="#3fc4f0", light="#c8f6ff")
    c0 = [crystal("c", 0.3, 2.3, (0.0, 0.12, 0.3), (0, 4, 0), **kw), crystal("c", 0.22, 1.6, (0.25, 0.3, 0.35), (-12, 22, 30), **kw),
          crystal("c", 0.2, 1.4, (-0.3, 0.15, 0.35), (-6, -26, 10), **kw), crystal("c", 0.17, 1.0, (0.05, -0.3, 0.35), (32, 4, 50), **kw)]
    c1 = [crystal("c", 0.2, 1.3, (0.72, -0.28, 0.2), (8, 26, 15), **kw), crystal("c", 0.13, 0.75, (0.9, -0.45, 0.2), (30, 40, 40), **kw)]
    c2 = [crystal("c", 0.19, 1.15, (-0.72, -0.2, 0.2), (10, -24, 40), **kw), crystal("c", 0.13, 0.7, (-0.85, -0.42, 0.2), (36, -36, 5), **kw)]
    ch[0] = join([ch[0]] + c0, "rock0")
    ch[1] = join([ch[1]] + c1, "rock1")
    ch[2] = join([ch[2]] + c2, "rock2")
    return finish("ore_crystal", ch)


@reg("ore_aether", 2, 3, "rocks")
def ore_aether():
    defs = [(0.7, (0.0, 0.05, 0.3), (1.1, 1.0, 0.8), 14), (0.45, (0.62, -0.25, 0.2), (1, 1, 0.8), 10), (0.42, (-0.62, -0.2, 0.2), (1, 1, 0.85), 10)]
    ch = _chunks(defs, "#3f3852", "#2a2538", "#5d5478", seed=540)
    kw = dict(m="aether", rough=0.2, emit=0.6, dark="#8a62f0", light="#d8c8ff")
    ch[0] = join([ch[0], crystal("c", 0.16, 0.6, (0.3, -0.25, 0.5), (25, 25, 0), **kw), crystal("c", 0.13, 0.5, (-0.35, 0.0, 0.5), (0, -30, 0), **kw)], "rock0")
    ch[1] = join([ch[1], crystal("c", 0.12, 0.5, (0.7, -0.3, 0.3), (20, 30, 0), **kw)], "rock1")
    ch[2] = join([ch[2], crystal("c", 0.12, 0.5, (-0.7, -0.3, 0.3), (25, -30, 0), **kw)], "rock2")
    sk = dict(m="aether", rough=0.2, emit=0.6, light="#d8c8ff")
    bobs = [shard("bob_0", 0.3, 1.5, (0.0, 0.0, 1.9), (0, 4, 0), **sk),
            shard("bob_1", 0.19, 0.85, (0.55, -0.2, 1.55), (0, 14, 30), **sk),
            shard("bob_2", 0.17, 0.75, (-0.55, 0.1, 1.75), (5, -12, 10), **sk),
            shard("bob_3", 0.13, 0.55, (0.15, 0.5, 1.4), (-10, 5, 50), **sk)]
    return finish("ore_aether", ch + bobs)


@reg("clay_pit", 2.4, 0.4, "rocks")
def clay_pit():
    C, CD, CL, W = "#cf6c40", "#a34f2c", "#e89462", "#8a4026"
    pit = lathe("pit", [(1.0, 0.0), (0.84, 0.2), (0.68, 0.27), (0.54, 0.15), (0.3, 0.07), (0, 0.06)], m=mat(C, 0.4), segs=11)
    for v in pit.data.vertices:
        k = 1 + 0.16 * noise.noise(Vector((v.co.x * 1.6, v.co.y * 1.6, 3.1)))
        v.co.x *= k
        v.co.y *= k
    me = pit.data
    for c, rgh in ((W, 0.15), ("#b25a36", 0.08), (CL, 0.4)):
        me.materials.append(mat(c, rgh))
    for p in me.polygons:
        rr = math.hypot(p.center.x, p.center.y)
        if rr < 0.3:
            p.material_index = 2
        elif rr < 0.62:
            p.material_index = 1
        elif rr < 0.8:
            p.material_index = 3
    xform(pit, (-0.2, 0.12, 0))
    kw = dict(dark=CD, light=CL, rough=0.4, floor=0.0, amount=0.1)
    r1 = lump("rock1", 0.42, (0.82, 0.38, 0.06), (1.15, 0.9, 0.75), "#d87848", seed=551, segs=8, rings=5, **kw)
    r2 = lump("rock2", 0.34, (-0.95, -0.55, 0.04), (1.1, 1.0, 0.75), C, seed=552, segs=7, rings=4, **kw)
    bl = [box("b", (0.36, 0.22, 0.15), (0.5, -0.72, 0.075), mat("#d87848", 0.4), rot=(0, 0, 12)),
          box("b", (0.36, 0.22, 0.15), (0.2, -0.95, 0.075), mat(C, 0.4), rot=(0, 0, -25)),
          box("b", (0.36, 0.22, 0.15), (0.38, -0.82, 0.225), mat(CL, 0.4), rot=(0, 0, 48)),
          ball("b", 0.11, (0.85, -0.5, 0.09), C, 0.4, sub=1), ball("b", 0.08, (-0.1, -0.95, 0.07), "#d87848", 0.4, sub=1)]
    r3 = join(bl, "rock3")
    pit.name = "rock0"
    return finish("clay_pit", [pit, r1, r2, r3])


@reg("oil_seep", 2.6, 0.4, "rocks")
def oil_seep():
    rim = lathe("rim", [(1.3, 0.0), (1.12, 0.14), (0.95, 0.1), (0.9, 0.05)], m=mat("#3b302c"), segs=11)
    pool = face_up(lathe("pool", [(0.97, 0.07), (0, 0.11)], m=mat("oil", 0.08), segs=11))
    sheen = [spot("sh", (0.3, 0.25, 0.105), (0, 0, 1), 0.22, "#4a3e66", h=0.02, segs=7, rough=0.08),
             spot("sh", (-0.4, -0.15, 0.1), (0, 0, 1), 0.16, "#2f4a5c", h=0.02, segs=6, rough=0.08)]
    bub = [ball("bb", r, (x, y, 0.1), "#2e2836", 0.05, sub=2 if r > 0.15 else 1, scale=(1, 1, 0.85))
           for (x, y, r) in ((-0.15, 0.3, 0.18), (0.35, -0.3, 0.13), (-0.5, -0.4, 0.09), (0.55, 0.3, 0.07))]
    r0 = join([rim, pool] + sheen + bub, "rock0")
    parts = [r0]
    rs = random.Random(8)
    k = 0
    for i in range(4):
        obs = []
        for j in range(3):
            a = i * 90 + j * 30 + rs.uniform(-6, 6)
            rr = rs.uniform(0.14, 0.26)
            x, y, _ = pol(1.12 + rs.uniform(-0.04, 0.06), a)
            obs.append(rock("st", rr, (x, y, rr * 0.45), (1.1, 1, 1.0), ("#4a403c", "#5c524c", "#3a3230")[k % 3], seed=560 + k, n=7,
                            dark="#2a2422", turn=a))
            k += 1
        parts.append(join(obs, "rock%d" % (i + 1)))
    return finish("oil_seep", parts)


# @@LANDMARKS@@


# =================================================================== main ==
def _children(root):
    return sorted(c.name for c in root.children)


def _strip(n):
    return re.sub(r"\.\d{3}$", "", n)


def check():
    """Print the contract table and return the list of problems."""
    bad = []
    print("[check] %-16s %5s %-6s %-22s %-13s %s" % ("id", "tris", "budget", "size (x, y, z)", "target d x h", "nodes"))
    for r in models():
        d, h, grp = SPEC[r.name]
        lo, hi = bounds(r)
        sx, sy, sz = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
        n = model_tris(r)
        names = [_strip(c.name) for c in r.children]
        probs = []
        if n > BUDGET[grp]:
            probs.append("TRIS")
        if abs(max(sx, sy) / d - 1) > 0.1 or abs(sz / h - 1) > 0.1:
            probs.append("SIZE")
        if abs(lo.z) > 0.002:
            probs.append("BASE z=%.3f" % lo.z)
        cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
        if max(abs(cx), abs(cy)) > 0.12 * d:
            probs.append("OFFC(%.2f,%.2f)" % (cx, cy))
        for c in r.children:
            if c.children:
                probs.append("NEST")
            if abs(c.rotation_euler.x) + abs(c.rotation_euler.y) + abs(c.rotation_euler.z) > 1e-6 or tuple(c.scale) != (1, 1, 1):
                probs.append("XFORM")
        ms = sorted(x for x in names)
        if grp == "trees":
            can = [x for x in ms if x.startswith("canopy")]
            if "trunk" not in ms or not (3 <= len(can) <= 7) or can != ["canopy%d" % i for i in range(len(can))] \
                    or len(ms) != len(can) + 1:
                probs.append("NODES")
        elif grp == "rocks":
            rk = [x for x in ms if x.startswith("rock")]
            if not (3 <= len(rk) <= 5) or rk != ["rock%d" % i for i in range(len(rk))]:
                probs.append("NODES")
            if [x for x in ms if not x.startswith(("rock", "bob_"))]:
                probs.append("NODES+")
        else:
            if ms not in (["main"], ["bush", "berries"], ["berries", "bush"]) and \
                    [x for x in ms if x not in ("main", "glow", "smoke", "fire", "bush", "berries")]:
                probs.append("NODES")
            if len(set(ms)) != len(ms):
                probs.append("DUP")
        print("[check] %-16s %5d %-6d (%5.2f, %5.2f, %5.2f)  %5.1f x %-5.1f %s %s" % (
            r.name, n, BUDGET[grp], sx, sy, sz, d, h, ",".join(names), ("  <-- " + " ".join(probs)) if probs else ""))
        if probs:
            bad.append((r.name, probs))
    return bad


def clean_glb_names(path):
    """Blender forces unique object names (trunk.001, canopy0.014 ...). The
    node contract wants the plain names, so strip the numeric suffixes in the
    exported glTF JSON chunk."""
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, total = struct.unpack_from("<III", data, 0)
    jlen, jtype = struct.unpack_from("<II", data, 12)
    js = json.loads(data[20:20 + jlen].decode("utf-8"))
    rest = data[20 + jlen:]
    for key in ("nodes", "meshes"):
        for it in js.get(key, []):
            if "name" in it:
                it["name"] = _strip(it["name"])
    out = json.dumps(js, separators=(",", ":")).encode("utf-8")
    out += b" " * ((4 - len(out) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", magic, ver, 12 + 8 + len(out) + len(rest)))
        f.write(struct.pack("<II", len(out), jtype))
        f.write(out)
        f.write(rest)
    return js


def verify_glb(js):
    """Re-read the exported node tree and confirm ids and child names."""
    nodes = js["nodes"]
    roots = [nodes[i] for i in js["scenes"][0]["nodes"]]
    ids = [n["name"] for n in roots]
    missing = [m for m in SPEC if m not in ids]
    extra = [m for m in ids if m not in SPEC]
    print("[glb] %d top-level models, missing=%s extra=%s" % (len(ids), missing, extra))
    for n in roots:
        kids = [nodes[i] for i in n.get("children", [])]
        for k in kids:
            if k.get("children"):
                print("[glb] !! nested child under %s/%s" % (n["name"], k["name"]))
            if "rotation" in k or "scale" in k:
                print("[glb] !! non-translation transform on %s/%s" % (n["name"], k["name"]))
    return not missing and not extra


def main():
    only = [s for s in os.environ.get("WO_ONLY", "").split(",") if s]
    for mid, fn in BUILDERS:
        if only and not any(mid.startswith(p) or SPEC[mid][2] == p for p in only):
            continue
        fn()
    bad = check()
    built = set(r.name for r in models())
    os.makedirs(OUT, exist_ok=True)
    if os.environ.get("WO_NOPREVIEW") != "1":
        for grp, ids in GROUPS.items():
            ids = [i for i in ids if i in built]
            per = 5
            for s in range(0, len(ids), per):
                chunk = ids[s:s + per]
                preview(os.path.join(OUT, "nature_%s_%d.png" % (grp, s // per + 1)), names=chunk,
                        cols=len(chunk), res=(1800, 600), samples=20)
    if not only:
        os.makedirs(os.path.dirname(GLB), exist_ok=True)
        export_pack(GLB)
        js = clean_glb_names(GLB)
        ok = verify_glb(js)
        print("[nature] %d models, glb %.0f kB, contract problems: %s" % (
            len(models()), os.path.getsize(GLB) / 1024.0, bad if bad else "none"))
    else:
        print("[nature] subset build (%d models), no export. problems: %s" % (len(models()), bad if bad else "none"))


main()
