"""Wild Origins — pack `bld_a`: the 36 buildings of ages 1-5.

Run:  python3 tools/blender/build_bld_a.py <preview_dir>
Env:  WO_ONLY=bld_hut,bld_camp   build/preview only these (skips the export)
      WO_NOPREV=1                skip the preview renders
"""
import sys, os, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wo import *

reset()
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = sys.argv[-1] if len(sys.argv) > 1 else os.path.join(HERE, "_prev")
ONLY = [s for s in os.environ.get("WO_ONLY", "").split(",") if s]

cos = lambda d: math.cos(math.radians(d))
sin = lambda d: math.sin(math.radians(d))

# extra colours ---------------------------------------------------------------
PAL.update({
    "earth": "#b98450", "earth_light": "#d0a468", "earth_dark": "#8a5c34",
    "hole": "#2a1c16", "grass": "#6cc840", "grass_dark": "#48a83a",
    "straw": "#e8cc6a", "straw_dark": "#c8a244", "straw_light": "#f4e08c",
    "hide_dark": "#a87648", "hide_light": "#e0b888", "ochre": "#e08a2a",
    "paint_white": "#fff6e0", "flint": "#4a5260", "flint_light": "#7a8494",
    "moss": "#6aa83a", "moss_light": "#9ccc4a",
    "timber": "#c89058", "timber_dark": "#8a5a34", "timber_light": "#e4b880",
    "barn_red": "#c83c2c", "barn_red_dark": "#a02c22", "trim": "#fbf3e2",
    "roof_slate": "#56709c", "glow_warm": "#ffd070", "ember": "#ff6a1a",
    "sandy": "#ecd590", "soil": "#7a5232", "soil_dark": "#5e3e26",
    "wheat": "#f2c53a", "wheat_dark": "#d8a02a", "bread": "#e0a050",
    "brick_dark": "#9a4530", "brick_light": "#d87858", "mortar": "#d8d2c4",
    "herb": "#7affb0",
})


# local helpers ---------------------------------------------------------------
def clip0(ob):
    """Cut away anything below the ground plane."""
    if min(v.co.z for v in ob.data.vertices) >= -1e-4:
        return ob
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    ob.data.set_sharp_from_angle(angle=math.radians(50))
    return ob


def part(name, objs, clip=True, axle=None):
    """Join objs into one named building part with its origin at its base
    (or on `axle` for roll parts)."""
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    o = join(list(objs), name)
    if clip:
        clip0(o)
    if axle is not None:
        pivot(o, axle)
    else:
        pivot_base(o)
    return o


def done(mid, parts, door, extra=(), **emp):
    objs = list(parts) + [empty("door", door)]
    for k, v in emp.items():
        objs.append(empty(k, v))
    for k, v in extra:
        objs.append(empty(k, v))
    return model(mid, objs)


def bx(name, size, loc, m, rot=(0, 0, 0), bev=0.03):
    return box(name, size, loc, m, rot, bev=bev, bev_segs=1)


def rod(name, p0, p1, r, m, segs=8, r2=None, cap=None):
    """Straight cylinder from p0 to p1; `cap` colours the end faces (cut logs)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    ob = cyl(name, r, d.length, (0, 0, 0), m, segs=segs, r2=r2)
    if cap is not None:
        ob.data.materials.append(mat(cap) if isinstance(cap, (str, tuple)) else cap)
        for p in ob.data.polygons:
            if len(p.vertices) > 4 or (segs == 4 and abs(p.normal.z) > 0.9):
                p.material_index = 1
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    ob.data.transform(Matrix.Translation(p0) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def stake(name, p0, p1, r, m, segs=7, tip=0.3, cap=None):
    """Pole with a sharpened point at p1."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0)
    L = d.length
    mid = p0 + d * ((L - tip) / L)
    return [rod(name, p0, mid, r, m, segs), rod(name, mid, p1, r, cap or m, segs, r2=0.0)]


def plank(name, p0, p1, w, t, m, up=(0, 0, 1), bev=0.02):
    """Board whose length runs p0->p1, width w sideways (perpendicular to `up`), thickness t."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    x = d.normalized()
    y = Vector(up).cross(x)
    if y.length < 1e-4:
        y = Vector((1, 0, 0)).cross(x)
    y.normalize()
    z = x.cross(y)
    ob = box(name, (d.length, w, t), (0, 0, 0), m, bev=bev, bev_segs=1)
    Rm = Matrix((x, y, z)).transposed().to_4x4()
    ob.data.transform(Matrix.Translation((p0 + p1) / 2) @ Rm)
    ob.data.update()
    return ob


def dome(name, r, h, loc=(0, 0, 0), m="earth", segs=12, rings=4, scale=(1, 1, 1), a0=0.0, rot=(0, 0, 0)):
    """Half-ellipsoid standing on loc. a0 (deg) starts the profile above the base (an open cap)."""
    prof = []
    for i in range(rings + 1):
        a = math.radians(a0) + (math.pi / 2 - math.radians(a0)) * i / rings
        prof.append((r * math.cos(a) if i < rings else 0.0, h * math.sin(a)))
    if a0 == 0.0:
        prof = [(0.0, 0.0)] + prof
    return lathe(name, prof, loc, m, rot, segs=segs, scale=scale)


def fringe(ob, amt=0.08, out=0.0):
    """Zig-zag the lowest ring of a lathed/cylinder mesh centred on the Z axis (shaggy edges)."""
    vs = ob.data.vertices
    zmin = min(v.co.z for v in vs)
    ring = [v for v in vs if v.co.z < zmin + 1e-3 and (abs(v.co.x) + abs(v.co.y)) > 1e-4]
    ring.sort(key=lambda v: math.atan2(v.co.y, v.co.x))
    for i, v in enumerate(ring):
        if i % 2:
            v.co.z -= amt
            v.co.x *= 1 + out
            v.co.y *= 1 + out
    ob.data.update()
    return ob


def leaf(name, L, W, m, loc=(0, 0, 0), rot=(0, 0, 0), droop=0.25, n=5, thick=0.03, fold=0.25):
    """Chunky closed leaf growing from the origin along +X (rot=(0,pitch,yaw); +pitch tips down)."""
    verts = [(0, 0, 0)]
    faces = []
    for i in range(1, n):
        t = i / n
        w = W / 2 * math.sin(math.pi * t ** 0.8) ** 0.85
        x = L * t
        z = -droop * L * t * t
        verts += [(x, w, z + fold * w), (x, 0, z), (x, -w, z + fold * w), (x, 0, z - thick - fold * w * 0.3)]
    verts.append((L, 0, -droop * L))
    tip = len(verts) - 1
    for k in range(4):
        faces.append((0, 1 + k, 1 + (k + 1) % 4))
    for i in range(n - 2):
        o = 1 + i * 4
        for k in range(4):
            a, b = o + k, o + (k + 1) % 4
            faces.append((a, a + 4, b + 4, b))
    o = 1 + (n - 2) * 4
    for k in range(4):
        faces.append((o + k, tip, o + (k + 1) % 4))
    ob = poly(name, verts, faces, m, smooth=True)
    set_smooth(ob, True, 70)
    xform(ob, loc, rot)
    return ob


def pebble(loc, r, m="stone", sc=(1, 1, 0.65), rot=(0, 0, 0)):
    return sphere("pb", r, loc, sc, m, rot, segs=7, rings=5)


def rock(loc, r, m="stone", sc=(1, 1, 1), seed=0, sub=2, smooth=True, amount=0.14, rot=(0, 0, 0)):
    return blob("rk", r, loc, sc, m, seed, amount, 1.1, sub, smooth, rot)


def thatch_cone(name, r, h, z, tiers=3, segs=14, m="straw", m2="straw_dark", r_top=0.1, flare=0.14, frill=0.2, loc=(0, 0)):
    """Shaggy layered conical roof standing at height z."""
    objs = []
    for i in range(tiers):
        t0, t1 = i / tiers, (i + 1) / tiers
        rb = r * (1 - t0) + r_top * t0 + (flare if i > 0 else 0)
        rt = r * (1 - t1) + r_top * t1 - 0.03
        zb = h * t0 - (0.1 * h if i > 0 else 0)
        zt = h * t1
        c = cyl(name, rb, zt - zb, (0, 0, zb), m if i % 2 == 0 else m2, segs=segs, r2=max(rt, 0.02))
        fringe(c, frill, 0.07)
        xform(c, (loc[0], loc[1], z))
        objs.append(c)
    return objs


def gable_roof(name, w, d, h, z, m="roof_red", m2=None, over=0.3, over_end=0.25, rows=3, thick=0.14,
               ridge="x", loc=(0, 0), step=0.07, cap="auto"):
    """Chunky stepped shingle gable roof. w = span across the ridge, d = ridge length,
    h = ridge height above the eave line z. Returns a list of objects."""
    m2 = m2 if m2 is not None else shade(m, 0.8)
    objs = []
    half = w / 2
    nlen = math.hypot(h, half)
    ex, ez = half + over, -over * h / half
    for side in (1, -1):
        nrm = Vector((side * h / nlen, 0, half / nlen))
        for i in range(rows):
            t0, t1 = i / rows, min(1.0, (i + 1.12) / rows)
            p0 = Vector((side * (ex * (1 - t0)), 0, ez + (h - ez) * t0)) + nrm * (thick / 2 + step)
            p1 = Vector((side * (ex * (1 - t1)), 0, ez + (h - ez) * t1)) + nrm * (thick / 2)
            objs.append(plank(name, p0, p1, d + 2 * over_end - 0.04 * i, thick, m if i % 2 == 0 else m2, bev=0.03))
    if cap:
        objs.append(bx(name, (0.26, d + 2 * over_end + 0.06, 0.2), (0, 0, h + thick * 0.75),
                       m2 if cap == "auto" else cap, bev=0.05))
    for o in objs:
        xform(o, (loc[0], loc[1], z), (0, 0, 90 if ridge == "x" else 0))
    return objs


def gable_fill(name, w, d, h, z, m, ridge="x", loc=(0, 0)):
    """Solid triangular gable (wall material) under a gable_roof of the same w/d/h."""
    return prism(name, w, d, h, (loc[0], loc[1], z), m, rot=(0, 0, 90 if ridge == "x" else 0))


def xsec(name, pts, y0, y1, m, smooth=False):
    """Extrude a convex polygon given in (x, z) along Y from y0 to y1."""
    n = len(pts)
    verts = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return poly(name, verts, faces, m, smooth)


def flag(name, base, h, m, fw=0.6, fh=0.4, r=0.035, pole="timber_dark", tri=False, ang=0.0, knob=None):
    """Pole from `base` up by h with a wavy cloth flying toward +X (rotated by ang deg about Z)."""
    base = Vector(base)
    objs = [rod(name, base, base + Vector((0, 0, h)), r, pole, segs=6)]
    n = 4
    verts, faces = [], []
    for i in range(n + 1):
        t = i / n
        x = r + fw * t
        y = 0.07 * fw * math.sin(t * 5.0)
        zt = h - 0.03 - (fh * 0.5 * t if tri else 0.02 * math.sin(t * 3))
        zb = h - 0.03 - fh + (fh * 0.5 * t if tri else -0.03 * math.sin(t * 3))
        if tri and i == n:
            zb = zt - 0.02
        verts += [(x, y - 0.018, zt), (x, y - 0.018, zb), (x, y + 0.018, zt), (x, y + 0.018, zb)]
    for i in range(n):
        o = i * 4
        faces += [(o, o + 4, o + 5, o + 1), (o + 2, o + 3, o + 7, o + 6), (o, o + 2, o + 6, o + 4), (o + 1, o + 5, o + 7, o + 3)]
    faces += [(0, 1, 3, 2), (n * 4, n * 4 + 2, n * 4 + 3, n * 4 + 1)]
    c = poly(name, verts, faces, m)
    xform(c, base, (0, 0, ang))
    objs.append(c)
    if knob:
        objs.append(sphere(name, r * 2.2, base + Vector((0, 0, h + r)), m=knob, segs=7, rings=5))
    return objs


def ring_pts(r, n, a0=0.0, z=0.0):
    return [(r * cos(a0 + 360.0 * i / n), r * sin(a0 + 360.0 * i / n), z) for i in range(n)]


def polar(r, a, z=0.0, c=(0, 0)):
    return (c[0] + r * cos(a), c[1] + r * sin(a), z)


def win(name, x, y, z, w, h, ang=0, glow=False, frame="trim", cross=True, d=0.08):
    """Window on a wall facing -Y (before rotating by ang about Z); centre at x,y,z."""
    g = mat("glow_warm", 0.4, emit=1.6) if glow else mat("#8fd0e8", 0.3)
    objs = [box(name, (w + 0.14, d, h + 0.14), (0, 0, 0), frame),
            box(name, (w, d, h), (0, -0.025, 0), g)]
    if cross:
        objs.append(box(name, (0.06, d, h), (0, -0.045, 0), frame))
        objs.append(box(name, (w, d, 0.06), (0, -0.045, 0), frame))
    for o in objs:
        xform(o, (x, y, z), (0, 0, ang))
    return objs


def fish(name, loc, L=0.4, m="#8fb8c8", rot=(0, 0, 0)):
    """Dried fish hanging tail-up from loc."""
    b = sphere(name, L * 0.5, (0, 0, -L * 0.55), (0.42, 0.2, 1.0), m, segs=7, rings=5)
    t = cone(name, L * 0.2, L * 0.25, (0, 0, -L * 0.22), shade(m, 0.8), segs=4)
    xform(t, scale=(1, 0.3, 1))
    xform(b, loc, rot)
    xform(t, loc, rot)
    return [b, t]


def pot(name, loc, r=0.25, h=0.4, m="clay", band=None, segs=10):
    prof = [(0, 0), (r * 0.6, 0), (r, h * 0.4), (r * 0.9, h * 0.75), (r * 0.6, h * 0.9), (r * 0.72, h), (r * 0.5, h * 0.97), (0, h * 0.9)]
    objs = [lathe(name, prof, loc, m, segs=segs)]
    if band:
        objs.append(cyl(name, r * 1.02, h * 0.12, (loc[0], loc[1], loc[2] + h * 0.36), band, segs=segs, caps=False))
    return objs


def basket(name, loc, r=0.3, h=0.32, m="straw_dark", fill=None, segs=10):
    objs = [cyl(name, r * 0.8, h, loc, m, segs=segs, r2=r),
            torus(name, r, 0.045, (loc[0], loc[1], loc[2] + h), shade(m, 1.2), segs=segs, rsegs=5)]
    if fill:
        objs.append(dome(name, r * 0.9, r * 0.45, (loc[0], loc[1], loc[2] + h - 0.03), fill, segs=segs, rings=2))
    return objs


def barrel(name, loc, r=0.3, h=0.7, m="timber", hoop="iron", segs=10):
    prof = [(0, 0), (r * 0.82, 0), (r, h * 0.3), (r, h * 0.7), (r * 0.82, h), (0, h)]
    return [lathe(name, prof, loc, m, segs=segs),
            cyl(name, r * 0.97, h * 0.08, (loc[0], loc[1], loc[2] + h * 0.18), hoop, segs=segs, caps=False),
            cyl(name, r * 0.97, h * 0.08, (loc[0], loc[1], loc[2] + h * 0.74), hoop, segs=segs, caps=False)]


def crate(name, loc, s=0.6, m="timber_light", rot=0):
    c = (loc[0], loc[1], loc[2] + s / 2)
    return [bx(name, (s, s, s), c, m, (0, 0, rot), bev=0.02),
            box(name, (s * 1.04, s * 0.14, s * 1.04), c, shade(m, 0.78), (0, 0, rot)),
            box(name, (s * 0.14, s * 1.04, s * 1.04), c, shade(m, 0.78), (0, 0, rot))]


def lantern(name, loc, s=0.2, post=None):
    """Glowing lantern whose base sits at loc."""
    x, y, z = loc
    return [box(name, (s * 0.9, s * 0.9, s * 0.2), (x, y, z + s * 0.1), "iron"),
            box(name, (s * 0.7, s * 0.7, s * 0.9), (x, y, z + s * 0.6), mat("glow_warm", 0.3, emit=2.5)),
            pyramid(name, s * 1.1, s * 1.1, s * 0.5, (x, y, z + s * 1.05), "iron")]


def torch(name, base, h=2.0, m="timber_dark"):
    """Standing torch; returns (objs, flame_point)."""
    x, y, z = base
    objs = [rod(name, base, (x, y, z + h), 0.07, m, segs=6),
            cyl(name, 0.1, 0.22, (x, y, z + h - 0.06), "rope", segs=7, r2=0.16),
            dome(name, 0.14, 0.12, (x, y, z + h + 0.14), mat("ember", 0.5, emit=2.5), segs=7, rings=2)]
    return objs, (x, y, z + h + 0.22)


BUILDERS = []


def building(fn):
    BUILDERS.append(fn)
    return fn


# ============================================================== AGE 1 ======
@building
def bld_burrow():
    R = random.Random(3)
    base = [cyl("b", 1.18, 0.05, (0, 0, 0), "earth_light", segs=16, r2=1.1)]
    for a, rr, s in [(232, 1.0, 0.11), (214, 0.98, 0.08), (308, 1.0, 0.12), (328, 0.99, 0.08), (30, 1.02, 0.1), (160, 1.0, 0.11), (95, 1.04, 0.08)]:
        base.append(pebble(polar(rr, a, 0.07), s, R.choice(["stone", "stone_light", "stone_dark"]), rot=(0, 0, R.uniform(0, 90))))
    c = (0, 0.1)
    mound = [dome("m", 0.95, 0.76, (c[0], c[1], 0.02), "earth", segs=16, rings=5),
             sphere("hole", 0.3, (0, -0.8, 0.2), (1.0, 0.45, 1.05), "hole", segs=10, rings=6),
             torus("arch", 0.31, 0.1, (0, -0.86, 0.19), "earth_light", rot=(78, 0, 0), segs=12, rsegs=6)]
    g = dome("g", 0.99, 0.8, (0, 0, 0), "grass", segs=16, rings=4, a0=27)
    fringe(g, 0.1, 0.02)
    xform(g, (c[0], c[1] + 0.02, 0.03))
    grass = [g, dome("g2", 0.5, 0.2, (0.12, 0.25, 0.66), "grass_dark", segs=10, rings=2)]
    for a, rr in [(40, 0.55), (130, 0.5), (200, 0.6), (300, 0.42), (80, 0.2)]:
        p = polar(rr, a, 0.0, c)
        zz = 0.8 * math.sqrt(max(0.05, 1 - (rr / 0.99) ** 2))
        for k in range(3):
            grass.append(cone("t", 0.045, 0.2, (p[0] + 0.05 * (k - 1), p[1] + 0.03 * (k % 2), zz - 0.02), "leaf_light", rot=((k - 1) * 14, (k - 1) * 18, 0), segs=4))
    grass.append(sphere("fl", 0.055, polar(0.62, 330, 0.62, c), m="flower", segs=6, rings=4))
    grass.append(sphere("fl", 0.05, polar(0.7, 215, 0.55, c), m="paint_white", segs=6, rings=4))
    tw = []
    for p0, p1 in [((-0.52, -0.92, 0.02), (-0.2, -0.78, 0.62)), ((0.52, -0.92, 0.02), (0.2, -0.78, 0.62)),
                   ((-0.3, -0.84, 0.55), (0.34, -0.8, 0.6))]:
        tw.append(rod("tw", p0, p1, 0.04, "bark", segs=6, cap="bark_light"))
    for p0, p1 in [((0.75, -0.7, 0.06), (1.08, -0.35, 0.08)), ((-0.95, -0.4, 0.06), (-0.7, -0.75, 0.07)), ((0.85, 0.55, 0.06), (0.6, 0.9, 0.07))]:
        tw.append(rod("tw", p0, p1, 0.035, "bark_dark", segs=5, cap="bark_light"))
    fl = [rod("pole", (0.1, 0.2, 0.7), (0.16, 0.2, 1.1), 0.028, "bark_dark", segs=5),
          leaf("lf", 0.42, 0.24, "leaf_light", (0.16, 0.2, 1.06), (0, 12, 0), droop=0.2),
          leaf("lf", 0.2, 0.12, "leaf", (0.15, 0.2, 0.92), (0, 25, 180), droop=0.2)]
    parts = [part("p00_base", base), part("p01_mound", mound), part("p02_grass", grass),
             part("p03_twigs", tw), part("p04_flag", fl)]
    return done("bld_burrow", parts, (0, -1.35, 0))


@building
def bld_nest():
    R = random.Random(5)
    bowl = [torus("b", 0.44, 0.16, (0, 0, 0.15), "straw", segs=14, rsegs=6),
            torus("b", 0.5, 0.11, (0, 0, 0.29), "straw_dark", segs=14, rsegs=6),
            cyl("f", 0.42, 0.14, (0, 0, 0), "straw_dark", segs=12)]
    weave = []
    for i in range(9):
        a = i * 40 + R.uniform(-8, 8)
        p0 = polar(0.5, a, R.uniform(0.1, 0.3))
        p1 = polar(0.62, a + R.choice([-38, 38]), R.uniform(0.18, 0.36))
        weave.append(rod("tw", p0, p1, 0.028, R.choice(["bark", "bark_dark", "bark_light"]), segs=5))
    for a in (20, 150, 200, 310):
        weave.append(leaf("lf", 0.3, 0.17, R.choice(["leaf", "leaf_light"]), polar(0.46, a, 0.36), (0, 20, a), droop=0.4))
    bed = [sphere("bed", 0.34, (0, 0, 0.2), (1, 1, 0.3), "fur_white", segs=10, rings=5),
           sphere("egg", 0.1, (0.1, 0.05, 0.3), (1, 1, 1.25), "#bfe6f0", segs=8, rings=6),
           sphere("egg", 0.09, (-0.1, -0.02, 0.29), (1, 1, 1.25), "bone", segs=8, rings=6)]
    roof = [tube("st", [(-0.2, 0.52, 0.25), (-0.2, 0.5, 0.42), (-0.14, 0.3, 0.5)], 0.03, "bark", segs=5),
            tube("st", [(0.2, 0.52, 0.25), (0.2, 0.5, 0.42), (0.14, 0.3, 0.5)], 0.03, "bark", segs=5),
            leaf("lf", 1.12, 0.92, "leaf", (0, 0.62, 0.34), (0, -26, -90), droop=0.3, n=6, fold=0.18),
            leaf("lf", 0.6, 0.4, "leaf_light", (0.12, 0.58, 0.4), (0, -30, -60), droop=0.5, n=5)]
    parts = [part("p00_bowl", bowl), part("p01_weave", weave), part("p02_bedding", bed), part("p03_roof", roof)]
    return done("bld_nest", parts, (0, -0.8, 0))


@building
def bld_stash():
    R = random.Random(8)
    base = [cyl("b", 0.62, 0.04, (0, 0, 0), "earth_light", segs=12, r2=0.56)]
    for i in range(8):
        a = i * 45 + 12
        if 240 < a < 300:
            continue
        base.append(pebble(polar(0.56, a, 0.05), R.uniform(0.07, 0.1), R.choice(["stone", "stone_light", "stone_dark"])))
    heap = [dome("h", 0.42, 0.3, (0, 0.03, 0.03), "#e6c88a", segs=10, rings=3)]
    for a, rr, zz in [(0, 0.3, 0.14), (70, 0.26, 0.2), (140, 0.3, 0.15), (200, 0.25, 0.2), (100, 0.05, 0.33), (300, 0.1, 0.3)]:
        heap.append(sphere("seed", 0.07, polar(rr, a, zz, (0, 0.03)), (0.7, 1.3, 0.6), R.choice(["fur_tan", "straw_light", "#d8b070"]), rot=(0, 0, a), segs=6, rings=4))
    for (x, y, z) in [(-0.2, -0.22, 0.16), (0.14, -0.14, 0.27), (0.3, 0.1, 0.2), (-0.1, 0.1, 0.36)]:
        heap.append(sphere("nut", 0.105, (x, y, z), (1, 1, 1.15), "fur_brown", segs=8, rings=6))
        heap.append(dome("cap", 0.115, 0.08, (x, y, z + 0.04), "bark_dark", segs=8, rings=2))
    ber = []
    for (x, y, z, col) in [(0.1, -0.42, 0.09, "berry"), (0.26, -0.34, 0.1, "berry"), (0.2, -0.24, 0.22, "berry"), (-0.38, -0.2, 0.09, "berry_blue"),
                           (-0.3, -0.36, 0.09, "berry_blue"), (-0.32, -0.02, 0.2, "berry_blue"), (0.0, -0.3, 0.2, "berry"), (0.38, -0.12, 0.1, "berry")]:
        ber.append(sphere("b", 0.085, (x, y, z), m=mat(col, 0.35), segs=7, rings=5))
    lf = [rod("st", (0.05, 0.5, 0.0), (0.0, 0.42, 0.6), 0.035, "bark", segs=5),
          rod("st", (0.0, 0.42, 0.52), (0.1, 0.36, 0.68), 0.025, "bark", segs=5),
          rod("st", (0.0, 0.42, 0.52), (-0.1, 0.36, 0.68), 0.025, "bark", segs=5),
          leaf("lf", 1.2, 0.95, "leaf", (0.0, 0.62, 0.52), (0, -14, -90), droop=0.34, n=6, fold=0.16),
          leaf("lf", 0.42, 0.26, "leaf_light", (0.3, 0.5, 0.05), (0, -25, 40), droop=0.5)]
    parts = [part("p00_base", base), part("p01_heap", heap), part("p02_berries", ber), part("p03_leaf", lf)]
    return done("bld_stash", parts, (0, -0.8, 0))


@building
def bld_cairn():
    base = [rock((0, 0, 0.2), 0.5, "stone", (1.0, 0.92, 0.46), seed=2),
            pebble((0.42, -0.3, 0.06), 0.1, "stone_dark"), pebble((-0.44, -0.2, 0.06), 0.09, "stone_light"),
            pebble((-0.3, 0.38, 0.06), 0.1, "stone_dark"), pebble((0.36, 0.34, 0.05), 0.08, "stone")]
    s2 = rock((0.04, 0.0, 0.54), 0.37, "stone_light", (1.0, 0.9, 0.44), seed=5, rot=(0, 0, 40))
    s3 = rock((-0.04, 0.02, 0.8), 0.28, "stone_dark", (1.0, 0.9, 0.5), seed=9)
    s4 = [rock((0.03, 0.0, 1.0), 0.2, "stone", (1.0, 0.95, 0.55), seed=13),
          sphere("top", 0.11, (0.0, 0.0, 1.15), (1, 1, 0.8), "stone_light", segs=8, rings=5)]
    pen = [rod("tw", (0.16, 0.1, 0.84), (0.26, 0.12, 1.5), 0.026, "bark_dark", segs=5),
           leaf("lf", 0.4, 0.22, "leaf_light", (0.26, 0.12, 1.45), (0, 14, 8), droop=0.25),
           leaf("fe", 0.44, 0.13, "paint_white", (-0.12, 0.06, 0.98), (0, -62, 160), droop=-0.12, fold=0.1),
           leaf("fe", 0.16, 0.1, "berry", (-0.212, 0.094, 1.32), (0, -70, 160), droop=-0.12, fold=0.1)]
    parts = [part("p00_base", base), part("p01_stone", s2), part("p02_stone", s3), part("p03_stone", s4), part("p04_pennant", pen)]
    return done("bld_cairn", parts, (0, -0.75, 0))


# ============================================================== AGE 2 ======
@building
def bld_roost():
    R = random.Random(21)
    stump = [lathe("s", [(0, 0), (1.42, 0), (1.22, 0.16), (1.06, 0.45), (1.0, 0.85), (1.03, 1.0), (0, 1.0)], (0, 0, 0), "bark", segs=14)]
    for a in (25, 95, 160, 215, 325):
        p0, p1, p2 = polar(0.95, a, 0.55), polar(1.4, a, 0.16), polar(1.8, a + 8, 0.0)
        stump.append(tube("root", [p0, p1, p2], [0.26, 0.2, 0.1], "bark", segs=6))
    stump += [sphere("hole", 0.4, (0, -1.03, 0.42), (0.95, 0.4, 1.15), "hole", segs=10, rings=6),
              torus("arch", 0.4, 0.09, (0, -1.1, 0.42), "bark_light", rot=(84, 0, 0), segs=12, rsegs=6, scale=(0.95, 1, 1.15))]
    for (a, z, s) in [(300, 0.5, 0.16), (312, 0.3, 0.12), (150, 0.4, 0.15)]:
        p = polar(1.1, a, z)
        stump.append(rod("mst", p, (p[0], p[1], p[2] + s), s * 0.3, "paint_white", segs=5))
        stump.append(dome("mcap", s, s * 0.7, (p[0], p[1], p[2] + s * 0.9), "mushroom", segs=8, rings=2))
    deck = [cyl("d", 1.66, 0.14, (0, 0, 1.0), "wood_light", segs=16),
            torus("rim", 1.66, 0.11, (0, 0, 1.08), "bark", segs=16, rsegs=6),
            torus("rim", 1.5, 0.07, (0, 0, 1.17), "bark_light", segs=16, rsegs=5),
            torus("nest", 0.5, 0.13, (-0.5, 0.45, 1.2), "straw", segs=10, rsegs=5),
            cyl("nestf", 0.45, 0.1, (-0.5, 0.45, 1.13), "straw_dark", segs=10)]
    for i in range(8):
        a = i * 45 + 10
        deck.append(rod("br", polar(0.3, a, 0.98), polar(1.86, a, 1.02), 0.07, "bark_dark", segs=5, cap="bark_light"))
    lad = [rod("v", (0.55, -1.72, 0.0), (0.55, -1.55, 1.2), 0.04, "leaf_dark", segs=5),
           rod("v", (1.0, -1.5, 0.0), (0.98, -1.33, 1.2), 0.04, "leaf_dark", segs=5)]
    for k in range(4):
        t = 0.18 + k * 0.22
        lad.append(rod("rung", (0.48, -1.72 + 0.17 * t - 0.0, 1.2 * t), (1.06, -1.5 + 0.17 * t, 1.2 * t), 0.04, "bark_light", segs=5))
    posts = []
    for a in (54, 126, 198, 270 + 72, 270 - 72 + 144):
        pass
    for a in (18, 90, 162, 234, 306):
        posts.append(tube("post", [polar(1.45, a, 1.1), polar(1.3, a, 2.0), polar(0.75, a, 2.75), polar(0.1, a, 3.1)], [0.09, 0.08, 0.07, 0.06], "bark", segs=6))
    posts.append(torus("tie", 0.2, 0.06, (0, 0, 3.05), "rope", segs=8, rsegs=5))
    can = []
    for i in range(9):
        a = i * 40 + 10
        can.append(leaf("lf", 2.0, 1.2, "leaf" if i % 2 else "leaf_dark", (0, 0, 3.12), (0, 16, a), droop=0.2, n=6, thick=0.05, fold=0.18))
    for i in range(5):
        a = i * 72 + 30
        can.append(leaf("lf", 1.15, 0.75, "leaf_light", (0, 0, 3.26), (0, 8, a), droop=0.22, n=5, thick=0.04))
    can += [sphere("bud", 0.2, (0, 0, 3.36), (1, 1, 1.1), "fruit", segs=8, rings=6),
            cone("budt", 0.07, 0.16, (0, 0, 3.48), "leaf_dark", segs=5)]
    fr = []
    for i, a in enumerate((10, 82, 154, 226, 298)):
        p = polar(1.55, a + 20, 2.72)
        L = 0.3 + 0.12 * (i % 2)
        fr.append(rod("vine", (p[0], p[1], p[2] - L), p, 0.025, "leaf_dark", segs=4))
        fr.append(sphere("fruit", 0.17, (p[0], p[1], p[2] - L - 0.12), (1, 1, 1.1), mat("fruit" if i % 2 else "berry", 0.4), segs=8, rings=6))
    for (x, y, z) in [(0.6, -0.5, 1.28), (0.85, -0.3, 1.28), (0.7, -0.25, 1.5), (0.5, -0.2, 1.28)]:
        fr.append(sphere("fruit", 0.16, (x, y, z), m=mat("fruit", 0.4), segs=8, rings=6))
    parts = [part("p00_stump", stump), part("p01_platform", deck), part("p02_ladder", lad), part("p03_posts", posts),
             part("p04_canopy", can), part("p05_fruit", fr)]
    return done("bld_roost", parts, (0, -2.1, 0))


@building
def bld_leafhut():
    R = random.Random(4)
    floor = [cyl("f", 1.06, 0.05, (0, 0, 0), "earth_light", segs=14, r2=1.0),
             pebble((0.5, -0.92, 0.06), 0.09, "stone"), pebble((-0.55, -0.9, 0.06), 0.1, "stone_light")]
    frame = [dome("in", 0.84, 1.22, (0, 0, 0.03), "hole", segs=12, rings=4)]
    for a in (0, 45, 90, 135):
        pts = [(0.9 * cos(t) * cos(a), 0.9 * cos(t) * sin(a), 0.03 + 1.3 * sin(t)) for t in range(0, 181, 30)]
        frame.append(tube("arch", pts, 0.045, "bark", segs=5))
    pts = [(0.42 * cos(t), -0.9 + 0.1 * sin(t), 0.03 + 0.95 * sin(t)) for t in range(0, 181, 30)]
    frame.append(tube("door", pts, 0.06, "bark_light", segs=6))
    low = []
    for i in range(10):
        a = -90 + 36 + i * 32
        if a > 235:
            break
        col = ["leaf", "leaf_dark", "leaf"][i % 3]
        low.append(leaf("lf", 1.25, 0.82, col, polar(0.5, a, 1.12), (0, 50, a), droop=0.32, n=5, thick=0.05, fold=0.12))
    top = []
    for i in range(6):
        a = i * 60 - 90
        top.append(leaf("lf", 1.05, 0.7, "leaf_light" if i % 2 else "leaf", (0, 0, 1.4), (0, 14, a), droop=0.55, n=5, thick=0.05, fold=0.15))
    knot = [torus("tie", 0.1, 0.045, (0, 0, 1.42), "rope", segs=8, rsegs=4),
            rod("tw", (0, 0, 1.38), (0.08, 0.02, 1.6), 0.03, "bark_dark", segs=5),
            rod("tw", (0, 0, 1.38), (-0.09, -0.03, 1.56), 0.03, "bark", segs=5),
            sphere("fr", 0.07, (0.0, -0.05, 1.47), m="berry", segs=6, rings=4)]
    parts = [part("p00_floor", floor), part("p01_frame", frame), part("p02_leaves", low), part("p03_leaves_top", top), part("p04_knot", knot)]
    return done("bld_leafhut", parts, (0, -1.3, 0))


@building
def bld_lookout():
    base = [cyl("b", 0.88, 0.05, (0, 0, 0), "earth_light", segs=12, r2=0.82)]
    for a, s in [(30, 0.14), (150, 0.13), (270, 0.0), (210, 0.12), (330, 0.13), (90, 0.12)]:
        if s:
            base.append(pebble(polar(0.74, a + 22, 0.07), s, ["stone", "stone_light", "stone_dark"][int(a) % 3]))
    poles = []
    feet = [(90, 0.72), (215, 0.74), (325, 0.74)]
    for a, r in feet:
        poles.append(rod("pole", polar(r, a, 0), polar(0.42, a, 3.38), 0.085, "bark", segs=7, r2=0.07, cap="bark_light"))
    poles.append(rod("mast", (0, 0.5, 0), (0, 0.3, 4.36), 0.075, "bark_dark", segs=7, r2=0.055))
    for z, rr in [(1.1, 0.66), (2.3, 0.56)]:
        poles.append(torus("lash", rr - 0.04, 0.05, (0, 0, z), "rope", segs=10, rsegs=4))
    poles.append(rod("brace", polar(0.66, 215, 0.8), polar(0.52, 325, 2.6), 0.045, "bark_light", segs=5))
    poles.append(rod("brace", polar(0.66, 325, 0.8), polar(0.52, 90, 2.6), 0.045, "bark_light", segs=5))
    lad = [rod("v", (-0.2, -0.86, 0.0), (-0.2, -0.62, 3.3), 0.035, "leaf_dark", segs=5),
           rod("v", (0.2, -0.86, 0.0), (0.2, -0.62, 3.3), 0.035, "leaf_dark", segs=5)]
    for k in range(7):
        t = 0.1 + k * 0.13
        lad.append(rod("rung", (-0.27, -0.86 + 0.24 * t, 3.3 * t), (0.27, -0.86 + 0.24 * t, 3.3 * t), 0.035, "bark_light", segs=5))
    perch = [cyl("deck", 0.78, 0.12, (0, 0, 3.3), "wood_light", segs=12),
             torus("rim", 0.78, 0.08, (0, 0, 3.38), "bark", segs=12, rsegs=5)]
    for a in (20, 90, 160, 215, 325):
        perch.append(rod("rp", polar(0.7, a, 3.4), polar(0.74, a, 3.86), 0.04, "bark_light", segs=5))
    perch.append(torus("rail", 0.74, 0.04, (0, 0, 3.84), "rope", segs=12, rsegs=4))
    shade_ = []
    top = (0, 0.3, 4.34)
    for i in range(6):
        a = i * 60 - 90
        shade_.append(leaf("lf", 0.92, 0.62, "leaf" if i % 2 else "leaf_dark", (top[0], top[1] - 0.28, top[2]), (0, 18, a), droop=0.3, n=5, thick=0.04, fold=0.16))
    shade_ += [sphere("knob", 0.1, (0, 0.04, 4.44), (1, 1, 1.2), "fruit", segs=7, rings=5),
               rod("m2", (0, 0.3, 4.3), (0, 0.04, 4.38), 0.05, "bark_dark", segs=5)]
    parts = [part("p00_base", base), part("p01_poles", poles), part("p02_ladder", lad), part("p03_perch", perch), part("p04_shade", shade_)]
    return done("bld_lookout", parts, (0, -1.15, 0), muzzle=(0, -0.45, 3.9))


# ============================================================== AGE 3 ======
def skull(name, loc, s=0.3, horns=True, ang=0, tilt=0, m="bone"):
    """Chunky animal skull facing -Y (rotated by ang about Z), centred on loc."""
    objs = [sphere(name, s, (0, 0, 0), (1.0, 1.05, 0.92), m, segs=10, rings=7),
            bx(name, (s * 1.0, s * 0.9, s * 0.62), (0, -s * 0.6, -s * 0.5), m, bev=s * 0.12),
            sphere(name, s * 0.27, (s * 0.4, -s * 0.84, s * 0.02), (1, 0.6, 1.1), "hole", segs=7, rings=5),
            sphere(name, s * 0.27, (-s * 0.4, -s * 0.84, s * 0.02), (1, 0.6, 1.1), "hole", segs=7, rings=5),
            box(name, (s * 0.1, s * 0.1, s * 0.3), (s * 0.3, -s * 1.02, -s * 0.84), "paint_white"),
            box(name, (s * 0.1, s * 0.1, s * 0.3), (-s * 0.3, -s * 1.02, -s * 0.84), "paint_white")]
    if horns:
        for sx in (1, -1):
            objs.append(tube(name, [(sx * s * 0.7, 0, s * 0.35), (sx * s * 1.5, -s * 0.1, s * 0.6), (sx * s * 1.9, -s * 0.2, s * 1.3), (sx * s * 1.6, -s * 0.3, s * 1.9)],
                             [s * 0.26, s * 0.22, s * 0.14, s * 0.03], "#e8dcc0", segs=6))
    for o in objs:
        xform(o, loc, (tilt, 0, ang))
    return objs


def bone(name, p0, p1, r=0.05, m="bone"):
    p0, p1 = Vector(p0), Vector(p1)
    objs = [rod(name, p0, p1, r, m, segs=6)]
    for p in (p0, p1):
        objs.append(sphere(name, r * 1.9, p, (1, 1, 1), m, segs=6, rings=4))
    return objs


def fern(name, loc, n=4, L=0.5, m="leaf", a0=0.0, spread=360.0, pitch=-35):
    return [leaf(name, L, L * 0.42, m if i % 2 else shade(m, 0.85), loc, (0, pitch, a0 + spread * i / n), droop=0.7, n=4) for i in range(n)]


def handaxe(name, loc, s=0.3, m="flint", rot=(0, 0, 0)):
    """Teardrop hand axe lying flat, point toward +X."""
    ob = lathe(name, [(0, -0.5), (0.42, -0.25), (0.34, 0.15), (0, 0.6)], (0, 0, 0), m, rot=(0, 90, 0), segs=6, scale=(s, s, s))
    xform(ob, scale=(1, 1, 0.38))
    set_smooth(ob, False)
    xform(ob, loc, rot)
    return ob


@building
def bld_den():
    R = random.Random(31)
    ground = [cyl("g", 2.9, 0.06, (0, 0, 0), "earth_light", segs=18, r2=2.8),
              cyl("g2", 1.2, 0.07, (0, -1.9, 0), "earth", segs=10, r2=1.1)]
    for a, rr, s in [(200, 2.5, 0.16), (245, 2.55, 0.13), (300, 2.5, 0.15), (335, 2.6, 0.12), (20, 2.6, 0.15), (165, 2.6, 0.14)]:
        ground.append(pebble(polar(rr, a, 0.08), s, R.choice(["stone", "stone_light", "stone_dark"])))
    ground += bone("bn", (1.15, -2.25, 0.1), (1.6, -2.0, 0.1), 0.045) + bone("bn", (1.2, -1.95, 0.12), (1.6, -2.3, 0.14), 0.045)
    boul = [rock((0, 1.6, 0.95), 1.5, "stone", (1.25, 0.8, 0.98), seed=3),
            rock((-2.05, 0.4, 0.6), 1.05, "stone_dark", (0.8, 1.25, 0.95), seed=7),
            rock((2.05, 0.45, 0.6), 1.05, "stone", (0.8, 1.25, 1.0), seed=11),
            rock((-1.8, -1.5, 0.42), 0.68, "stone", (1, 1, 0.95), seed=15),
            rock((1.85, -1.4, 0.4), 0.64, "stone_dark", (1, 1, 0.9), seed=19),
            xsec("in", [(-2.1, 0), (2.1, 0), (0, 2.38)], -1.1, 1.5, "hole")]
    logs = []
    for i, y in enumerate((-1.3, -0.68, -0.06, 0.56)):
        top = 3.42 - 0.1 * i
        logs.append(rod("log", (-2.62, y, 0), (0.5 + 0.02 * i, y, top), 0.27, "bark" if i % 2 == 0 else "bark_dark", segs=8, cap="wood_light"))
        logs.append(rod("log", (2.62, y + 0.31, 0), (-0.5, y + 0.31, top - 0.06), 0.27, "bark_dark" if i % 2 == 0 else "bark", segs=8, cap="wood_light"))
    logs.append(rod("ridge", (0, -1.75, 3.12), (0, 1.35, 2.98), 0.2, "bark_light", segs=8, cap="wood_light"))
    logs.append(rod("log", (-1.3, 2.3, 0), (-0.3, 0.9, 2.9), 0.2, "bark", segs=7, cap="wood_light"))
    logs.append(rod("log", (1.4, 2.3, 0), (0.35, 0.95, 2.85), 0.2, "bark_dark", segs=7, cap="wood_light"))
    moss = [dome("ms", 0.95, 0.3, (0.1, 1.75, 1.82), "moss", segs=10, rings=2, scale=(1.2, 0.7, 1)),
            dome("ms", 0.6, 0.22, (-2.05, 0.5, 1.2), "moss_light", segs=8, rings=2, scale=(0.8, 1.2, 1)),
            dome("ms", 0.6, 0.22, (2.08, 0.55, 1.26), "moss", segs=8, rings=2, scale=(0.8, 1.2, 1)),
            dome("ms", 0.42, 0.18, (-1.8, -1.5, 0.93), "moss", segs=8, rings=2),
            dome("ms", 0.38, 0.16, (1.85, -1.4, 0.86), "moss_light", segs=8, rings=2)]
    for (x, y, z, sx) in [(-1.25, -0.99, 1.75, 1), (1.3, 0.6, 1.7, -1), (-1.6, 0.25, 1.38, 1), (0.95, -0.37, 2.12, -1)]:
        moss.append(sphere("ms", 0.3, (x, y, z), (1.2, 0.8, 0.45), "moss" if sx > 0 else "moss_light", rot=(0, sx * 48, 0), segs=8, rings=5))
    moss += fern("f", (-2.35, -1.2, 0.05), 4, 0.55, "leaf", 100, 220) + fern("f", (2.4, -1.05, 0.05), 4, 0.5, "leaf_light", -140, 220)
    moss += fern("f", (-1.05, -1.7, 0.05), 3, 0.4, "leaf_light", 160, 180)
    tro = skull("sk", (0, -1.72, 2.72), 0.36, True, 0, -8)
    tro += bone("bn", (-0.62, -1.62, 2.3), (0.62, -1.62, 3.0), 0.06) + bone("bn", (0.62, -1.62, 2.3), (-0.62, -1.62, 3.0), 0.06)
    tro.append(rod("lint", (-1.05, -1.52, 2.05), (1.05, -1.52, 2.05), 0.12, "bark_light", segs=6, cap="wood_light"))
    parts = [part("p00_ground", ground), part("p01_boulders", boul), part("p02_logs", logs), part("p03_moss", moss), part("p04_trophy", tro)]
    return done("bld_den", parts, (0, -2.6, 0))


@building
def bld_leanto():
    R = random.Random(12)
    floor = [cyl("g", 1.0, 0.05, (0, 0, 0), "earth_light", segs=14, r2=0.95)]
    xform(floor[0], (0, 0.1, 0), scale=(1.68, 1.12, 1))
    floor += [pebble((-1.45, -0.85, 0.06), 0.11, "stone"), pebble((1.5, -0.8, 0.06), 0.12, "stone_light"), pebble((1.3, -1.0, 0.05), 0.08, "stone_dark")]
    fy, fz = -0.72, 1.92
    frame = []
    for sx in (-1, 1):
        x = sx * 1.32
        frame.append(rod("post", (x, fy, 0), (x, fy, fz - 0.08), 0.1, "bark", segs=7))
        frame.append(rod("fork", (x, fy, fz - 0.2), (x + 0.0, fy - 0.16, fz + 0.3), 0.065, "bark", segs=6, cap="bark_light"))
        frame.append(rod("fork", (x, fy, fz - 0.2), (x + 0.0, fy + 0.16, fz + 0.26), 0.065, "bark", segs=6, cap="bark_light"))
        frame.append(torus("lash", 0.11, 0.035, (x, fy, fz - 0.2), "rope", segs=8, rsegs=4))
    frame.append(rod("ridge", (-1.62, fy, fz), (1.62, fy, fz), 0.1, "bark_dark", segs=7, cap="bark_light"))
    raft = []
    by = 1.3
    for i in range(6):
        x = -1.3 + i * 0.52
        d = Vector((0, by - fy, -fz)).normalized()
        raft.append(rod("raft", Vector((x, fy, fz + 0.1)) - d * 0.3, (x, by, 0.02), 0.06, "bark_light" if i % 2 else "bark", segs=6, cap="bark_light"))
    pitch = math.degrees(math.atan2(fz, by - fy))
    roof = []
    for row, (t0, L, n) in enumerate([(0.42, 1.5, 5), (-0.06, 1.45, 4)]):
        for i in range(n):
            x = (i - (n - 1) / 2) * (2.75 / n) + (0.0 if row else 0.05)
            y = fy + (by - fy) * t0
            z = fz * (1 - t0) + 0.16 + row * 0.04
            col = [["leaf", "leaf_dark"], ["leaf_light", "leaf"]][row][i % 2]
            roof.append(leaf("lf", L, 0.95, col, (x, y, z), (0, pitch - 3, 90), droop=0.06, n=5, thick=0.05, fold=0.1))
    for i in range(6):
        x = -1.38 + i * 0.55
        roof.append(leaf("lf", 0.62, 0.5, "leaf_light" if i % 2 else "leaf", (x, fy + 0.1, fz + 0.2), (0, 38, -90 + (i - 2.5) * 6), droop=0.35, n=4, thick=0.04))
    for sx in (-1, 1):
        for t in (0.15, 0.5):
            roof.append(leaf("lf", 0.6, 0.45, "leaf_dark", (sx * 1.2, fy + (by - fy) * t, fz * (1 - t) + 0.2), (0, 30, 0 if sx > 0 else 180), droop=0.4, n=4, thick=0.04))
    for t in (0.3, 0.72):
        y = fy + (by - fy) * t
        z = fz * (1 - t) + 0.3
        roof.append(rod("br", (-1.55, y, z), (1.55, y + 0.05, z), 0.045, "bark_dark", segs=5, cap="bark_light"))
    bed = [dome("bed", 0.62, 0.2, (-0.35, 0.25, 0.04), "straw", segs=10, rings=2, scale=(1.3, 0.8, 1)),
           leaf("lf", 0.7, 0.45, "leaf_light", (-0.95, 0.2, 0.22), (0, 4, 8), droop=0.1),
           rod("seat", (0.55, -0.15, 0.17), (1.15, 0.1, 0.17), 0.17, "bark", segs=8, cap="wood_light"),
           sphere("fr", 0.11, (0.9, -0.42, 0.15), m=mat("fruit", 0.4), segs=7, rings=5),
           sphere("fr", 0.1, (1.08, -0.38, 0.14), m=mat("berry", 0.4), segs=7, rings=5)]
    parts = [part("p00_floor", floor), part("p01_frame", frame), part("p02_rafters", raft), part("p03_roof", roof), part("p04_bedding", bed)]
    return done("bld_leanto", parts, (0, -1.5, 0))


@building
def bld_thornwall():
    R = random.Random(17)
    berm = [dome("b", 1.8, 0.24, (0, 0, 0), "earth", segs=14, rings=2, scale=(1, 0.3, 1))]
    for x, y in [(-1.3, -0.42), (0.3, -0.48), (1.4, -0.4), (-0.5, 0.45), (1.0, 0.46)]:
        berm.append(pebble((x, y, 0.05), 0.09, R.choice(["stone", "stone_dark"])))
    stk = []
    for i in range(7):
        x = -1.5 + i * 0.5
        s = 1 if i % 2 == 0 else -1
        ln = R.uniform(1.25, 1.42)
        stk += stake("stk", (x, s * 0.32, 0.0), (x + R.uniform(-0.08, 0.08), -s * 0.42, ln * 0.93), 0.085, "bark", tip=0.34, cap="wood_light")
    t1, t2 = [], []
    for k in range(5):
        ph = k * 1.3
        z0 = 0.28 + 0.15 * k
        pts, rad = [], []
        for j in range(13):
            x = -1.78 + j * (3.56 / 12)
            pts.append((x, 0.3 * math.sin(j * 1.25 + ph) * (0.6 + 0.1 * k), z0 + 0.2 * math.sin(j * 0.9 + ph * 2.1) + 0.06 * math.sin(j * 2.3)))
            rad.append(0.062 if 0 < j < 12 else 0.045)
        tgt = t1 if k % 2 == 0 else t2
        col = ["bark_dark", "#6a4a3a", "bark_dark", "#7a5a44", "#4f3324"][k]
        tgt.append(tube("br", pts, rad, col, segs=5))
        for j in range(1, 12):
            p = Vector(pts[j])
            ang = R.uniform(0, 360)
            d = Vector((R.uniform(-0.4, 0.4), cos(ang), abs(sin(ang)) * 0.9 + 0.2)).normalized()
            tgt.append(rod("th", p, p + d * 0.2, 0.03, "#e8d8b0", segs=4, r2=0.0))
    for (x, y, z, a) in [(-1.1, -0.2, 0.75, 200), (0.4, 0.25, 0.95, 40), (1.2, -0.22, 0.6, 300), (-0.3, 0.2, 0.5, 120)]:
        t2.append(leaf("lf", 0.3, 0.16, "leaf_dark", (x, y, z), (0, -10, a), droop=0.3, n=4))
    for (x, y, z) in [(-0.7, -0.28, 0.62), (0.9, -0.26, 0.86), (0.0, -0.3, 0.42)]:
        t2.append(sphere("b", 0.06, (x, y, z), m=mat("berry", 0.4), segs=6, rings=4))
    parts = [part("p00_berm", berm), part("p01_stakes", stk), part("p02_tangle", t1), part("p03_thorns", t2)]
    return done("bld_thornwall", parts, (0, -0.9, 0))


@building
def bld_knapping():
    R = random.Random(23)
    ground = [cyl("g", 1.46, 0.05, (0, 0, 0), "earth_light", segs=16, r2=1.4)]
    for i in range(12):
        a = R.uniform(0, 360)
        rr = R.uniform(0.75, 1.3)
        fl = cone("flk", 0.09, 0.05, polar(rr, a, 0.05), R.choice(["flint", "flint_light"]), rot=(0, 0, R.uniform(0, 120)), segs=3)
        ground.append(fl)
    b = rock((0.1, 0.2, 0.36), 0.82, "stone", (1.05, 0.85, 0.6), seed=6, amount=0.1)
    for v in b.data.vertices:
        if v.co.z > 0.7:
            v.co.z = 0.7 + (v.co.z - 0.7) * 0.08
    b.data.update()
    boul = [b, rock((-0.55, 0.75, 0.2), 0.32, "stone_dark", (1, 1, 0.8), seed=2, sub=1)]
    seat = [rod("seat", (-1.12, -0.2, 0.22), (-0.55, -0.92, 0.22), 0.22, "bark", segs=8, cap="wood_light"),
            sphere("hide", 0.2, (-0.84, -0.56, 0.42), (1.2, 1.2, 0.3), "fur_tan", segs=8, rings=4)]
    zt = 0.74
    tools = [sphere("hs", 0.14, (0.5, 0.4, zt + 0.08), (1, 0.9, 0.75), "stone_light", segs=8, rings=5),
             sphere("hs", 0.11, (-0.3, 0.45, zt + 0.07), (1, 1, 0.8), "#b8a48a", segs=8, rings=5),
             handaxe("ax", (0.1, 0.02, zt + 0.07), 0.44, "flint", (0, -6, 200)),
             handaxe("ax", (0.55, -0.12, zt + 0.06), 0.34, "flint_light", (0, 0, 250)),
             handaxe("ax", (-0.38, -0.05, zt + 0.06), 0.3, "#3a4250", (0, 0, 130))]
    for (x, y) in [(0.2, 0.42), (0.0, 0.5), (0.32, 0.2), (-0.1, 0.25)]:
        tools.append(cone("flk", 0.07, 0.04, (x, y, zt + 0.01), "flint_light", rot=(0, 0, R.uniform(0, 120)), segs=3))
    sign = [rod("post", (1.02, 0.62, 0), (1.0, 0.6, 1.02), 0.065, "bark_dark", segs=6),
            torus("lash", 0.09, 0.04, (1.0, 0.6, 0.92), "rope", segs=8, rsegs=4, rot=(0, 0, 0)),
            handaxe("big", (1.0, 0.58, 1.02), 0.52, "flint", (90, -90, 0)),
            rock((1.12, 0.1, 0.14), 0.2, "flint", (1, 1, 0.8), seed=4, sub=1, smooth=False),
            rock((0.86, -0.12, 0.12), 0.17, "flint_light", (1, 1, 0.8), seed=8, sub=1, smooth=False),
            rock((1.2, -0.25, 0.1), 0.14, "#3a4250", (1, 1, 0.8), seed=5, sub=1, smooth=False)]
    sign += bone("antler", (0.72, 0.95, 0.05), (0.6, 0.78, 0.62), 0.035)
    parts = [part("p00_ground", ground), part("p01_boulder", boul), part("p02_seat", seat), part("p03_tools", tools), part("p04_sign", sign)]
    return done("bld_knapping", parts, (0, -1.7, 0))


@building
def bld_elderstone():
    R = random.Random(29)
    ground = [cyl("g", 1.66, 0.05, (0, 0, 0), "earth_light", segs=18, r2=1.6),
              cyl("g2", 0.95, 0.06, (0, 0.1, 0), "earth", segs=14, r2=0.9)]
    ring = []
    for i, a in enumerate((155, 200, 240, 300, 340, 25)):
        s = 0.3 + 0.04 * (i % 3)
        ring.append(rock(polar(1.3, a, s * 0.5), s, ["stone", "stone_light", "stone_dark"][i % 3], (1.0, 0.95, 0.72), seed=i * 3 + 1, amount=0.1))
    cy = 0.55
    st = pyramid("st", 1.2, 0.62, 2.4, (0, 0, 0), "stone", top=0.62)
    for v in st.data.vertices:
        if v.co.z > 1.0:
            v.co.z += 0.22 * (v.co.x / 0.4) * 0.5 - 0.1
    bevel(st, 0.14, 2)
    xform(st, (0, cy, 0))
    stone = [st, rock((-0.62, cy + 0.1, 0.16), 0.28, "stone_dark", (1, 1, 0.75), seed=3, sub=1),
             rock((0.64, cy + 0.05, 0.14), 0.24, "stone_light", (1, 1, 0.75), seed=5, sub=1),
             dome("ms", 0.3, 0.12, (-0.25, cy, 2.24), "moss", segs=8, rings=2, scale=(1.2, 0.7, 1))]
    # symbols drawn in the XZ plane, then laid on the leaning front face
    oc, wh, rd = "ochre", "paint_white", "paint_red"
    sym = []
    sp = [(0.03 * t * cos(t * 75), 0, 0.03 * t * sin(t * 75)) for t in range(0, 12)]
    sp = [(x, 0, z + 1.72) for (x, _, z) in sp]
    sym.append(tube("spiral", sp, 0.032, oc, segs=4))
    sym.append(cyl("palm", 0.12, 0.04, (0.05, 0.02, 1.02), wh, rot=(90, 0, 0), segs=8))
    for k in range(5):
        a = 30 + k * 30
        sym.append(box("fng", (0.045, 0.04, 0.15), (0.05 + 0.17 * cos(a), 0, 1.02 + 0.17 * sin(a)), wh, rot=(0, 90 - a, 0)))
    zz = [(-0.36 + 0.12 * k, 0, 0.5 + (0.1 if k % 2 else 0.0)) for k in range(7)]
    sym.append(tube("zig", zz, 0.03, rd, segs=4))
    sym.append(torus("sun", 0.1, 0.03, (-0.2, 0, 1.38), rd, rot=(90, 0, 0), segs=8, rsegs=4))
    sym.append(cyl("dot", 0.045, 0.04, (0.24, 0.02, 1.42), oc, rot=(90, 0, 0), segs=6))
    sym.append(cyl("dot", 0.045, 0.04, (0.3, 0.02, 0.78), oc, rot=(90, 0, 0), segs=6))
    sym.append(cyl("dot", 0.045, 0.04, (-0.3, 0.02, 0.8), wh, rot=(90, 0, 0), segs=6))
    lean = math.degrees(math.atan2(0.31 - 0.19, 2.4))
    for o in sym:
        xform(o, (0, cy - 0.31 - 0.012, 0), (-lean, 0, 0))
    off = [sphere("slab", 0.34, (0, -0.2, 0.08), (1.1, 0.8, 0.28), "stone_light", segs=9, rings=4),
           sphere("fr", 0.1, (-0.1, -0.2, 0.24), m=mat("fruit", 0.4), segs=7, rings=5),
           sphere("fr", 0.09, (0.08, -0.12, 0.23), m=mat("berry", 0.4), segs=7, rings=5),
           sphere("fr", 0.08, (0.02, -0.32, 0.22), m=mat("berry_blue", 0.4), segs=7, rings=5),
           leaf("lf", 0.3, 0.16, "leaf", (0.12, -0.25, 0.18), (0, 5, -20), droop=0.3, n=4)]
    off += bone("bn", (-0.34, -0.36, 0.1), (-0.14, -0.46, 0.12), 0.035)
    off += [sphere("fl", 0.06, (0.34, -0.36, 0.14), m="flower", segs=6, rings=4), sphere("fl", 0.06, (0.26, -0.44, 0.1), m="leaf_pink", segs=6, rings=4)]
    parts = [part("p00_ground", ground), part("p01_ring", ring), part("p02_stone", stone), part("p03_symbols", sym), part("p04_offering", off)]
    return done("bld_elderstone", parts, (0, -1.85, 0))


# ============================================================== AGE 4 ======
def colour_faces(ob, mats, key):
    """Re-colour faces: key(face_centre) -> index into mats (mats[0] is the mesh's own material)."""
    for mm in mats[1:]:
        ob.data.materials.append(mat(mm))
    for p in ob.data.polygons:
        p.material_index = key(p.center) % len(mats)
    return ob


def sector(segs, a0=0.0):
    return lambda c: int(((math.degrees(math.atan2(c.y, c.x)) - a0) % 360) / (360.0 / segs))


def on_cone(objs, a, z, r, lean, c=(0, 0), off=0.03):
    """Lay decals (modelled in the XZ plane, facing -Y) onto a cone/tent surface."""
    for o in objs:
        xform(o, (0, -(r + off), z), (-lean, 0, 0))
        xform(o, (c[0], c[1], 0), (0, 0, a + 90))
    return objs


def star(name, r, m, t=0.05, n=5, inner=0.45):
    pts = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * inner
        a = 90 + i * 180.0 / n
        pts.append((rr * cos(a), rr * sin(a)))
    return xsec(name, pts, -t / 2, t / 2, m)


def tri_decal(name, w, h, m, t=0.05):
    return xsec(name, [(-w / 2, 0), (w / 2, 0), (0, h)], -t / 2, t / 2, m)


def disc_decal(name, r, m, z=0.0, x=0.0, t=0.05, segs=10):
    return cyl(name, r, t, (x, t / 2, z), m, rot=(90, 0, 0), segs=segs)


def animal_decal(name, m, s=1.0):
    """Cave-painting beast (faces +X) in the XZ plane."""
    t = 0.05
    objs = [box(name, (0.46 * s, t, 0.22 * s), (0, 0, 0.3 * s), m),
            box(name, (0.16 * s, t, 0.18 * s), (0.28 * s, 0, 0.42 * s), m),
            box(name, (0.05 * s, t, 0.16 * s), (0.34 * s, 0, 0.58 * s), m, rot=(0, 25, 0)),
            box(name, (0.05 * s, t, 0.16 * s), (0.24 * s, 0, 0.58 * s), m, rot=(0, -20, 0)),
            box(name, (0.05 * s, t, 0.14 * s), (-0.26 * s, 0, 0.42 * s), m, rot=(0, -40, 0))]
    for x in (-0.18, -0.08, 0.1, 0.19):
        objs.append(box(name, (0.055 * s, t, 0.24 * s), (x * s, 0, 0.1 * s), m))
    return objs


def cloth(name, c00, c10, c11, c01, m, nx=4, ny=3, sag=0.15, thick=0.05):
    """Sagging sheet between four corners (u: c00->c10, v: c00->c01)."""
    c00, c10, c11, c01 = Vector(c00), Vector(c10), Vector(c11), Vector(c01)
    verts, faces = [], []
    for layer in (0, 1):
        for j in range(ny + 1):
            v = j / ny
            for i in range(nx + 1):
                u = i / nx
                p = (c00 * (1 - u) + c10 * u) * (1 - v) + (c01 * (1 - u) + c11 * u) * v
                p.z -= sag * math.sin(math.pi * u) * (0.35 + 0.65 * math.sin(math.pi * v)) + layer * thick
                verts.append(tuple(p))
    N = (nx + 1) * (ny + 1)
    idx = lambda i, j, l: l * N + j * (nx + 1) + i
    for j in range(ny):
        for i in range(nx):
            faces.append((idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j + 1, 0), idx(i, j + 1, 0)))
            faces.append((idx(i, j, 1), idx(i, j + 1, 1), idx(i + 1, j + 1, 1), idx(i + 1, j, 1)))
    for i in range(nx):
        faces.append((idx(i, 0, 0), idx(i, 0, 1), idx(i + 1, 0, 1), idx(i + 1, 0, 0)))
        faces.append((idx(i, ny, 0), idx(i + 1, ny, 0), idx(i + 1, ny, 1), idx(i, ny, 1)))
    for j in range(ny):
        faces.append((idx(0, j, 0), idx(0, j + 1, 0), idx(0, j + 1, 1), idx(0, j, 1)))
        faces.append((idx(nx, j, 0), idx(nx, j, 1), idx(nx, j + 1, 1), idx(nx, j + 1, 0)))
    return poly(name, verts, faces, m, smooth=True)


def feather(name, loc, L, m, rot):
    return leaf(name, L, L * 0.3, m, loc, rot, droop=0.12, n=4, thick=0.025, fold=0.08)


def totem_head(c, z, r, h, col, kind, segs=10):
    x0, y0 = c
    dk = shade(col, 0.68)
    objs = [cyl("th", r, h, (x0, y0, z), col, segs=segs),
            cyl("brow", r * 1.07, h * 0.13, (x0, y0, z + h * 0.8), dk, segs=segs),
            cyl("chin", r * 1.07, h * 0.08, (x0, y0, z), dk, segs=segs)]
    for sx in (1, -1):
        objs.append(sphere("eye", r * 0.3, (x0 + sx * r * 0.44, y0 - r * 0.84, z + h * 0.58), (1, 0.55, 1.1), "paint_white", segs=8, rings=5))
        objs.append(sphere("pup", r * 0.14, (x0 + sx * r * 0.44, y0 - r * 1.0, z + h * 0.58), (1, 0.6, 1), "black", segs=6, rings=4))
    if kind == "bear":
        objs += [bx("snout", (r * 0.85, r * 0.5, h * 0.26), (x0, y0 - r * 0.92, z + h * 0.3), "ochre", bev=0.04),
                 sphere("nose", r * 0.16, (x0, y0 - r * 1.2, z + h * 0.4), (1.2, 0.7, 0.8), "black", segs=6, rings=4)]
        for k in (-1, 1):
            objs.append(box("tooth", (r * 0.16, r * 0.1, h * 0.1), (x0 + k * r * 0.24, y0 - r * 1.14, z + h * 0.14), "paint_white"))
            objs.append(sphere("ear", r * 0.3, (x0 + k * r * 0.86, y0, z + h * 0.92), (0.7, 0.7, 1), col, segs=7, rings=5))
    elif kind == "frog":
        objs += [bx("mouth", (r * 1.55, r * 0.45, h * 0.13), (x0, y0 - r * 0.82, z + h * 0.27), "paint_red", bev=0.03),
                 box("lip", (r * 1.2, r * 0.3, h * 0.05), (x0, y0 - r * 0.98, z + h * 0.27), "paint_white")]
        for k in (-1, 1):
            objs.append(sphere("cheek", r * 0.2, (x0 + k * r * 0.9, y0 - r * 0.42, z + h * 0.42), (0.5, 1, 1), "paint_yellow", segs=6, rings=4))
    elif kind == "bird":
        objs += [cone("beak", r * 0.36, r * 1.05, (x0, y0 - r * 0.8, z + h * 0.46), "paint_yellow", rot=(105, 0, 0), segs=6),
                 box("stripe", (r * 0.3, r * 0.2, h * 0.3), (x0, y0 - r * 0.95, z + h * 0.72), "paint_yellow")]
    return objs


@building
def bld_camp():
    R = random.Random(41)
    C = (0, 0.75)
    SEG = 12
    ground = [cyl("g", 3.72, 0.06, (0, 0, 0), "earth_light", segs=22, r2=3.62),
              cyl("g2", 2.95, 0.075, (C[0], C[1], 0), "earth", segs=16, r2=2.9)]
    for a, rr, s in [(170, 3.3, 0.16), (10, 3.35, 0.15), (60, 3.4, 0.13), (120, 3.4, 0.14), (255, 3.3, 0.12), (285, 3.3, 0.13)]:
        ground.append(pebble(polar(rr, a, 0.08), s, R.choice(["stone", "stone_light", "stone_dark"])))
    prof = [(2.7, 0.0), (2.5, 0.9), (1.85, 2.3), (1.0, 3.5), (0.36, 4.3)]

    def r_at(z):
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            if z0 <= z <= z1:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0), math.degrees(math.atan2(r0 - r1, z1 - z0))
        return prof[-1][0], 0.0
    kf = math.cos(math.pi / SEG)
    # frame: poles, tusk ribs, tusk gate
    frame = []
    for i in range(8):
        a = i * 45 + 10
        frame.append(rod("pole", polar(0.5, a + 180, 3.3, C), polar(0.78 + 0.1 * (i % 2), a, 5.02 + 0.16 * (i % 3), C), 0.055, "timber_dark", segs=5))
    frame.append(torus("tie", 0.36, 0.07, (C[0], C[1], 4.3), "rope", segs=10, rsegs=5))
    for a in (30, 150, 210, 330):
        pts = []
        for z in (0.0, 1.0, 2.1, 3.0):
            rr, _ = r_at(z)
            pts.append(polar(rr + 0.14, a, z, C))
        pts.append(polar(r_at(3.0)[0] + 0.62, a, 3.62, C))
        frame.append(tube("rib", pts, [0.2, 0.19, 0.15, 0.1, 0.03], "bone", segs=7))
    for sx in (1, -1):
        frame.append(tube("tusk", [(sx * 1.2, -2.48, 0), (sx * 1.32, -2.55, 1.0), (sx * 1.02, -2.58, 1.95), (sx * 0.34, -2.55, 2.62)],
                          [0.22, 0.2, 0.13, 0.03], "bone", segs=8))
    # hide cover
    tent = lathe("tent", prof, (0, 0, 0), "hide", segs=SEG)
    set_smooth(tent, False)
    colour_faces(tent, ["hide", "hide_light"], sector(SEG))
    xform(tent, (C[0], C[1], 0.03), (0, 0, 15))
    hide = [tent, cyl("hole", 0.37, 0.05, (C[0], C[1], 4.29), "hole", segs=SEG),
            sphere("vest", 1.0, (0, C[1] - 2.4, 0.6), (1.0, 0.72, 1.5), "hide_dark", segs=10, rings=6),
            sphere("door", 1.0, (0, C[1] - 2.56, 0.5), (0.7, 0.62, 1.32), "hole", segs=10, rings=6)]
    # paint
    paint = []
    for (z0, z1, col) in [(0.98, 1.22, "paint_red"), (1.24, 1.34, "paint_white")]:
        ring = cyl("band", r_at(z0)[0] + 0.025, z1 - z0, (0, 0, z0 + 0.03), col, segs=SEG, r2=r_at(z1)[0] + 0.025, caps=False)
        set_smooth(ring, False)
        xform(ring, (C[0], C[1], 0), (0, 0, 15))
        paint.append(ring)
    for k in range(SEG):
        a = k * 30
        if a != 270:
            rr, ln = r_at(1.52)
            paint += on_cone([tri_decal("tri", 0.62, 0.5, "ochre" if k % 2 else "paint_white")], a, 1.5, rr * kf, ln, C)
        if k % 2 == 0:
            rr, ln = r_at(2.75)
            d = [disc_decal("sun", 0.24, "paint_red"), disc_decal("sun", 0.11, "paint_white", t=0.08)]
            paint += on_cone(d, a, 2.78, rr * kf, ln, C)
    rr, ln = r_at(2.15)
    for a, col, sc in [(240, "paint_red", 1), (300, "paint_red", -1)]:
        d = animal_decal("beast", col, 1.25)
        for o in d:
            xform(o, scale=(sc, 1, 1))
        paint += on_cone(d, a, 1.95, r_at(1.95)[0] * kf, ln, C, off=0.05)
    # fire pit
    F = (-2.05, -2.3)
    pit = [cyl("ash", 0.6, 0.08, (F[0], F[1], 0), "#5a4c44", segs=10)]
    for i in range(8):
        p = polar(0.56, i * 45 + 10, 0.1, F)
        pit.append(pebble(p, 0.17, ["stone", "stone_dark", "stone_light"][i % 3], (1, 1, 0.8)))
    for a in (0, 60, 120):
        pit.append(rod("log", polar(0.42, a, 0.14, F), polar(0.42, a + 180, 0.24, F), 0.08, "bark_dark", segs=6, cap="wood_light"))
    pit.append(dome("ember", 0.26, 0.22, (F[0], F[1], 0.14), mat("ember", 0.5, emit=3.0), segs=8, rings=2))
    pit.append(cone("flame", 0.16, 0.42, (F[0], F[1], 0.26), mat("fire_core", 0.5, emit=3.0), segs=6))
    # totem by the door
    T = (2.05, -2.3)
    tot = [cyl("base", 0.42, 0.12, (T[0], T[1], 0), "stone", segs=10)]
    tot += totem_head(T, 0.12, 0.3, 1.05, "paint_red", "bear")
    tot += totem_head(T, 1.17, 0.28, 0.95, "#3a9ad8", "bird")
    for sx in (1, -1):
        tot.append(feather("wing", (T[0] + sx * 0.22, T[1], 1.75), 0.75, "paint_yellow", (0, -18, 0 if sx > 0 else 180)))
        tot.append(feather("wing", (T[0] + sx * 0.22, T[1], 1.6), 0.6, "paint_white", (0, 8, 0 if sx > 0 else 180)))
    tot.append(feather("crest", (T[0], T[1], 2.1), 0.55, "paint_red", (0, -90, 0)))
    tot.append(feather("crest", (T[0] - 0.08, T[1], 2.1), 0.45, "paint_yellow", (0, -72, 180)))
    tot.append(feather("crest", (T[0] + 0.08, T[1], 2.1), 0.45, "paint_yellow", (0, -72, 0)))
    # banner poles
    ban = []
    for sx, col in ((-1, "cloth_red"), (1, "#3a9ad8")):
        b = (sx * 3.05, 0.25, 0)
        ban += flag("ban", b, 3.3, col, fw=0.75, fh=0.5, r=0.055, pole="timber_dark", tri=True, ang=-25 if sx > 0 else -155)
        ban += skull("sk", (b[0], b[1] - 0.04, 3.42), 0.17, True, 0)
        ban.append(feather("f", (b[0], b[1], 2.7), 0.45, "paint_yellow", (0, 60, 200)))
        ban.append(feather("f", (b[0], b[1], 2.7), 0.4, "paint_white", (0, 70, -30)))
        ban.append(pebble((b[0], b[1], 0.08), 0.2, "stone", (1, 1, 0.7)))
    parts = [part("p00_ground", ground), part("p01_frame", frame), part("p02_hide", hide), part("p03_paint", paint),
             part("p04_firepit", pit), part("p05_totem", tot), part("p06_banners", ban)]
    return done("bld_camp", parts, (0, -3.35, 0), fire=(F[0], F[1], 0.35))


@building
def bld_hut():
    R = random.Random(42)
    floor = [cyl("f", 1.76, 0.07, (0, 0, 0), "earth_light", segs=18, r2=1.7)]
    for i in range(12):
        a = i * 30 + 15
        if 240 < a < 300:
            continue
        floor.append(pebble(polar(1.56, a, 0.09), R.uniform(0.11, 0.15), ["stone", "stone_light", "stone_dark"][i % 3]))
    wall = [cyl("w", 1.22, 1.25, (0, 0, 0.05), "#e6c890", segs=16)]
    for i in range(12):
        a = i * 30 + 15
        if 250 < a < 290:
            continue
        wall.append(rod("post", polar(1.23, a, 0.05), polar(1.23, a, 1.3), 0.06, "timber_dark", segs=5))
    for z in (0.42, 0.86):
        wall.append(torus("band", 1.23, 0.05, (0, 0, z), "straw_dark", segs=16, rsegs=4))
    wall += [box("dr", (0.66, 0.2, 1.0), (0, -1.16, 0.55), "hole"),
             rod("fr", (-0.4, -1.27, 0.05), (-0.4, -1.27, 1.16), 0.075, "wood", segs=6),
             rod("fr", (0.4, -1.27, 0.05), (0.4, -1.27, 1.16), 0.075, "wood", segs=6),
             rod("fr", (-0.52, -1.27, 1.14), (0.52, -1.27, 1.14), 0.075, "wood", segs=6, cap="wood_light"),
             rod("flap", (-0.34, -1.3, 1.0), (0.34, -1.3, 1.0), 0.1, "hide", segs=6, cap="hide_dark")]
    roof = thatch_cone("roof", 1.8, 1.62, 1.22, tiers=3, segs=16)
    knot = [cyl("tie", 0.17, 0.16, (0, 0, 2.74), "rope", segs=8),
            rod("st", (-0.12, 0, 2.7), (0.16, 0.05, 3.02), 0.035, "timber_dark", segs=5),
            rod("st", (0.12, 0, 2.7), (-0.16, -0.05, 3.0), 0.035, "timber_dark", segs=5),
            rod("st", (0, 0.1, 2.7), (0.02, -0.14, 2.98), 0.035, "timber", segs=5)]
    dec = [pebble((0.8, -1.52, 0.12), 0.15, "paint_red", (1, 1, 0.8)), pebble((1.08, -1.3, 0.1), 0.12, "paint_white", (1, 1, 0.8)),
           pebble((-1.1, -1.28, 0.1), 0.12, "#3a9ad8", (1, 1, 0.8)),
           rod("stick", (-0.82, -1.5, 0), (-0.82, -1.5, 1.35), 0.04, "timber_dark", segs=5)]
    dec += skull("sk", (-0.82, -1.53, 1.42), 0.15, True, 0)
    dec += [feather("f", (-0.82, -1.5, 1.2), 0.36, "paint_red", (0, 65, 200)), feather("f", (-0.82, -1.5, 1.2), 0.32, "paint_yellow", (0, 70, -20))]
    dec += pot("pot", (1.32, -0.95, 0.06), 0.2, 0.36, "clay", "paint_white")
    parts = [part("p00_floor", floor), part("p01_wall", wall), part("p02_roof", roof), part("p03_topknot", knot), part("p04_decor", dec)]
    return done("bld_hut", parts, (0, -1.95, 0))


@building
def bld_storehouse():
    zt = 0.78
    stilts = []
    for x in (-1.45, 0, 1.45):
        for y in (-0.95, 0.95):
            stilts.append(rod("st", (x, y, 0), (x, y, zt - 0.2), 0.14, "bark", segs=7))
            stilts.append(cyl("guard", 0.28, 0.08, (x, y, zt - 0.32), "stone", segs=8))
    for sx in (-1, 1):
        stilts.append(rod("rail", (sx * 0.3, -1.9, 0), (sx * 0.3, -1.22, zt + 0.14), 0.05, "timber_dark", segs=5))
    for t in (0.25, 0.55, 0.85):
        stilts.append(rod("rung", (-0.38, -1.9 + 0.6 * t, zt * t), (0.38, -1.9 + 0.6 * t, zt * t), 0.045, "timber_light", segs=5))
    plat = [rod("beam", (-1.72, -0.95, zt - 0.18), (1.72, -0.95, zt - 0.18), 0.1, "bark_dark", segs=6, cap="wood_light"),
            rod("beam", (-1.72, 0.95, zt - 0.18), (1.72, 0.95, zt - 0.18), 0.1, "bark_dark", segs=6, cap="wood_light")]
    for i in range(9):
        x = -1.52 + 0.38 * i
        plat.append(rod("log", (x, -1.22, zt - 0.1), (x, 1.22, zt - 0.1), 0.13, "wood" if i % 2 else "wood_light", segs=6, cap="timber_light"))
    z = zt + 0.02
    goods = basket("bk", (-1.0, -0.6, z), 0.3, 0.3, "straw_dark", "berry") + basket("bk", (-0.3, -0.72, z), 0.27, 0.26, "straw", "#8fb8c8")
    goods += basket("bk", (0.72, 0.3, z), 0.34, 0.34, "straw_dark", "fruit")
    goods += pot("pot", (0.45, -0.62, z), 0.24, 0.42, "clay", "paint_white") + pot("pot", (-0.75, 0.35, z), 0.3, 0.52, "#b8583a", "ochre")
    goods.append(sphere("sack", 0.3, (1.08, -0.52, z + 0.22), (0.9, 0.85, 0.95), "cloth", segs=8, rings=6))
    goods.append(cone("sackt", 0.09, 0.14, (1.08, -0.52, z + 0.46), "rope", segs=5))
    zr = 2.0
    frame = []
    for x in (-1.45, 1.45):
        for y in (-0.95, 0.95):
            frame.append(rod("post", (x, y, zt), (x, y, zr + 0.04), 0.085, "timber_dark", segs=6))
        frame.append(rod("arm", (x, -0.95, zr - 0.22), (x, -1.36, zr - 0.22), 0.05, "timber_dark", segs=5))
    for y in (-0.95, 0.95):
        frame.append(rod("beam", (-1.65, y, zr), (1.65, y, zr), 0.08, "timber", segs=6, cap="timber_light"))
    frame.append(rod("fishpole", (-1.62, -1.3, zr - 0.2), (1.62, -1.3, zr - 0.2), 0.045, "timber_light", segs=5))
    fs = []
    for i, x in enumerate((-1.12, -0.58, 0.0, 0.58, 1.12)):
        fs += fish("fish", (x, -1.3, zr - 0.22), 0.44 if i % 2 else 0.5, "#8fb8c8" if i % 2 else "#d8a070")
        fs.append(torus("loop", 0.05, 0.018, (x, -1.3, zr - 0.2), "rope", rot=(0, 90, 0), segs=6, rsegs=3))
    roof = gable_roof("roof", 2.3, 3.3, 0.74, zr, "straw", "straw_dark", over=0.3, over_end=0.3, rows=3, thick=0.2, ridge="x", step=0.1, cap="timber_dark")
    for sx in (-1, 1):
        roof.append(rod("x", (sx * 1.93, -0.42, zr + 0.5), (sx * 1.93, 0.26, zr + 1.14), 0.04, "timber_dark", segs=5))
        roof.append(rod("x", (sx * 1.93, 0.42, zr + 0.5), (sx * 1.93, -0.26, zr + 1.14), 0.04, "timber_dark", segs=5))
    parts = [part("p00_stilts", stilts), part("p01_platform", plat), part("p02_goods", goods), part("p03_frame", frame),
             part("p04_fish", fs), part("p05_roof", roof)]
    return done("bld_storehouse", parts, (0, -2.3, 0))


@building
def bld_campfire():
    R = random.Random(44)
    ground = [cyl("g", 1.44, 0.05, (0, 0, 0), "earth_light", segs=16, r2=1.38),
              cyl("ash", 0.8, 0.07, (0, 0, 0), "#5a4c44", segs=12)]
    stones = []
    for i in range(9):
        a = i * 40 + 5
        stones.append(rock(polar(0.74, a, 0.13), 0.2, ["stone", "stone_light", "stone_dark"][i % 3], (1, 0.9, 0.75), seed=i, sub=1, amount=0.08, rot=(0, 0, a)))
    logs = []
    for a in (20, 80, 140):
        logs.append(rod("log", polar(0.52, a, 0.1), polar(0.5, a + 180, 0.3), 0.1, "bark_dark", segs=6, cap="wood_light"))
    logs += [dome("ember", 0.36, 0.26, (0, 0, 0.1), mat("ember", 0.5, emit=3.0), segs=8, rings=2),
             cone("flame", 0.2, 0.5, (0.0, 0.0, 0.3), mat("fire_core", 0.5, emit=3.0), segs=6),
             cone("flame", 0.12, 0.34, (0.18, 0.12, 0.28), mat("fire", 0.5, emit=3.0), segs=5),
             cone("flame", 0.12, 0.3, (-0.16, -0.12, 0.28), mat("fire", 0.5, emit=3.0), segs=5)]
    zs = 1.28
    posts = []
    for sy in (-1, 1):
        y = sy * 1.02
        posts.append(rod("post", (0, y, 0), (0, y, zs - 0.1), 0.075, "timber_dark", segs=6))
        posts.append(rod("fork", (0, y, zs - 0.16), (0.16, y, zs + 0.38), 0.05, "timber_dark", segs=5, cap="timber_light"))
        posts.append(rod("fork", (0, y, zs - 0.16), (-0.16, y, zs + 0.38), 0.05, "timber_dark", segs=5, cap="timber_light"))
        posts.append(pebble((0.14, y + 0.05 * sy, 0.07), 0.12, "stone_dark"))
    roast = [rod("spit", (0, -1.3, zs), (0, 1.22, zs), 0.04, "timber_light", segs=6),
             rod("crank", (0, -1.3, zs), (0, -1.3, zs + 0.24), 0.035, "timber_light", segs=5),
             rod("crank", (0, -1.42, zs + 0.24), (0, -1.26, zs + 0.24), 0.035, "timber_light", segs=5),
             sphere("meat", 0.3, (0, 0.0, zs), (0.92, 1.5, 0.92), "#b8642e", segs=10, rings=7),
             sphere("meat", 0.2, (0, -0.38, zs), (1, 1.1, 1), "#c8763a", segs=8, rings=6),
             cyl("tie", 0.285, 0.06, (0, 0.14, zs), "rope", rot=(90, 0, 0), segs=10, caps=False),
             cyl("tie", 0.285, 0.06, (0, -0.1, zs), "rope", rot=(90, 0, 0), segs=10, caps=False)]
    for sx in (-1, 1):
        roast += bone("leg", (sx * 0.14, 0.32, zs + 0.05), (sx * 0.24, 0.66, zs + 0.16), 0.04)
    pots = pot("pot", (1.0, -0.42, 0.05), 0.27, 0.46, "clay", "paint_white") + pot("pot", (0.98, 0.3, 0.05), 0.19, 0.3, "#b8583a", "ochre")
    pots += [sphere("slab", 0.34, (-1.0, 0.32, 0.08), (1.1, 0.85, 0.25), "stone_light", segs=9, rings=4)]
    pots += fish("fish", (-0.82, 0.3, 0.18), 0.4, "#8fb8c8", (90, 0, 70)) + fish("fish", (-0.86, 0.46, 0.18), 0.36, "#8fb8c8", (90, 0, 80))
    for k in range(3):
        pots.append(lathe("bowl", [(0, 0), (0.1, 0), (0.2, 0.09), (0.17, 0.09), (0, 0.04)], (-0.98, -0.45, 0.05 + 0.05 * k), "clay" if k % 2 else "#b8583a", segs=8))
    pots.append(dome("stew", 0.22, 0.06, (1.0, -0.42, 0.46), "#e8b050", segs=8, rings=1))
    parts = [part("p00_ground", ground), part("p01_stones", stones), part("p02_logs", logs), part("p03_posts", posts),
             part("p04_roast_roll", roast, axle=(0, 0, zs)), part("p05_pots", pots)]
    return done("bld_campfire", parts, (0, -1.75, 0), fire=(0, 0, 0.35), smoke=(0, 0, 1.2))


@building
def bld_workbench():
    R = random.Random(45)
    ground = [cyl("g", 2.08, 0.05, (0, 0, 0), "earth_light", segs=18, r2=2.02)]
    for i in range(10):
        a, rr = R.uniform(180, 360), R.uniform(0.9, 1.8)
        ground.append(box("chip", (0.16, 0.07, 0.03), polar(rr, a, 0.06), R.choice(["wood_light", "timber_light"]), rot=(0, 0, R.uniform(0, 180))))
    bcx, bcy = -0.5, 0.3
    bench = [bx("top", (2.3, 0.78, 0.22), (bcx, bcy, 0.78), "wood_light", bev=0.06),
             cyl("leg", 0.3, 0.68, (bcx - 0.8, bcy, 0), "bark", segs=8), cyl("leg", 0.3, 0.68, (bcx + 0.8, bcy, 0), "bark", segs=8),
             cyl("legtop", 0.27, 0.02, (bcx - 0.8, bcy, 0.67), "wood_light", segs=8)]
    zt = 0.89
    bench += [rod("hh", (bcx - 0.95, bcy - 0.2, zt + 0.05), (bcx - 0.4, bcy + 0.1, zt + 0.05), 0.04, "timber_dark", segs=5),
              rock((bcx - 0.4, bcy + 0.1, zt + 0.1), 0.15, "stone", (1.3, 0.9, 0.9), seed=3, sub=1, rot=(0, 0, 30)),
              handaxe("ax", (bcx + 0.15, bcy - 0.1, zt + 0.06), 0.36, "flint", (0, 0, 70)),
              rod("shaft", (bcx + 0.3, bcy + 0.22, zt + 0.04), (bcx + 1.25, bcy - 0.2, zt + 0.04), 0.035, "timber_light", segs=5),
              handaxe("tip", (bcx + 1.25, bcy - 0.2, zt + 0.04), 0.2, "flint_light", (0, 0, -24))]
    bench += pot("pot", (bcx + 0.75, bcy + 0.15, zt), 0.14, 0.24, "clay")
    x0, x1, yf, yb, zf, zb = -1.95, 0.95, -0.95, 1.15, 2.68, 1.95
    poles = []
    for x in (x0, x1):
        poles.append(rod("pole", (x, yf, 0), (x, yf, zf + 0.12), 0.085, "timber_dark", segs=6, cap="timber_light"))
        poles.append(rod("pole", (x, yb, 0), (x, yb, zb + 0.12), 0.085, "timber_dark", segs=6, cap="timber_light"))
        poles.append(rod("side", (x, yf - 0.18, zf + 0.06), (x, yb + 0.18, zb - 0.06), 0.06, "timber", segs=5, cap="timber_light"))
    poles.append(rod("beam", (x0 - 0.15, yf, zf), (x1 + 0.15, yf, zf), 0.075, "timber", segs=6, cap="timber_light"))
    poles.append(rod("beam", (x0 - 0.15, yb, zb), (x1 + 0.15, yb, zb), 0.075, "timber", segs=6, cap="timber_light"))
    for x in (x0, x1):
        poles.append(torus("lash", 0.1, 0.035, (x, yf, zf - 0.02), "rope", segs=8, rsegs=4))
    aw = [cloth("hide", (x0 - 0.1, yf - 0.16, zf + 0.13), (x1 + 0.1, yf - 0.16, zf + 0.13), (x1 + 0.1, yb + 0.16, zb + 0.07), (x0 - 0.1, yb + 0.16, zb + 0.07),
                "hide", nx=4, ny=3, sag=0.12, thick=0.06)]
    sl = math.degrees(math.atan2(zf - zb, yb - yf))
    cx, cy, cz = (x0 + x1) / 2, (yf + yb) / 2, (zf + zb) / 2 + 0.1 - 0.1
    aw.append(cyl("sun", 0.5, 0.04, (0, 0, 0), "paint_red", segs=10))
    aw.append(cyl("sun", 0.24, 0.06, (0, 0, 0), "paint_white", segs=8))
    for o in aw[1:]:
        xform(o, (cx, cy, cz), (-sl, 0, 0))
    for i in range(8):
        x = x0 + 0.08 + i * ((x1 - x0 - 0.16) / 7)
        t = xsec("fr", [(-0.2, 0), (0.2, 0), (0, -0.34)], -0.025, 0.025, ["paint_red", "paint_white", "ochre"][i % 3])
        xform(t, (x, yf - 0.17, zf + 0.1))
        aw.append(t)
    rk = []
    rx0, rx1, ry = 1.36, 2.0, 0.35
    for x in (rx0, rx1):
        rk.append(rod("post", (x, ry, 0), (x, ry, 1.55), 0.07, "timber_dark", segs=6, cap="timber_light"))
    for z in (0.55, 1.42):
        rk.append(rod("bar", (rx0 - 0.1, ry, z), (rx1 + 0.1, ry, z), 0.05, "timber", segs=5, cap="timber_light"))
    for i, x in enumerate((1.46, 1.68, 1.9)):
        top = Vector((x, ry + 0.02, 2.2 + 0.08 * (i % 2)))
        rk.append(rod("spear", (x, ry - 0.14, 0.0), top, 0.035, "timber_light", segs=5))
        rk.append(rod("tip", top, top + Vector((0, 0.02, 0.36)), 0.085, "flint" if i % 2 else "flint_light", segs=4, r2=0.0))
        rk.append(torus("lash", 0.04, 0.025, top, "rope", segs=6, rsegs=3))
    pr = [cyl("stump", 0.3, 0.42, (1.45, -1.05, 0), "bark", segs=8), cyl("st", 0.27, 0.02, (1.45, -1.05, 0.41), "wood_light", segs=8),
          rod("axh", (1.3, -1.1, 0.42), (1.02, -1.28, 1.02), 0.04, "timber_dark", segs=5),
          handaxe("axe", (1.36, -1.06, 0.58), 0.34, "flint", (90, 60, -35))]
    for k, (dx, dz) in enumerate([(0, 0.12), (0.26, 0.12), (0.13, 0.34)]):
        pr.append(rod("log", (-1.55, -1.55 + dx, dz), (-0.75, -1.45 + dx, dz), 0.12, "bark" if k % 2 else "bark_dark", segs=6, cap="wood_light"))
    parts = [part("p00_ground", ground), part("p01_bench", bench), part("p02_poles", poles), part("p03_awning", aw),
             part("p04_spear_rack", rk), part("p05_props", pr)]
    return done("bld_workbench", parts, (0, -2.25, 0))


@building
def bld_shaman():
    R = random.Random(46)
    C = (0, 0.35)
    SEG = 10
    kf = math.cos(math.pi / SEG)
    ground = [cyl("g", 2.18, 0.05, (0, 0, 0), "earth_light", segs=18, r2=2.1)]
    cols = ["paint_red", "paint_white", "#3a9ad8", "ochre"]
    for i, a in enumerate((-18, 12, 42, 72, 108, 138, 168, 198)):
        ground.append(pebble(polar(1.92, a, 0.1), 0.15, cols[i % 4], (1, 1, 0.8)))
    apex = Vector((C[0], C[1], 3.22))
    poles = []
    for i in range(6):
        a = i * 60 + 30
        b = Vector(polar(1.44, a, 0.0, C))
        poles.append(rod("pole", b, apex + (apex - b) * (0.17 + 0.03 * (i % 3)), 0.045, "timber_dark", segs=5))
    prof = [(1.5, 0.0), (1.3, 0.47), (0.36, 2.68), (0.15, 3.18)]
    lean = math.degrees(math.atan2(1.5 - 0.15, 3.18))
    r_at = lambda z: 1.5 - (1.5 - 0.15) * z / 3.18
    tent = lathe("tipi", prof, (0, 0, 0), "hide_light", segs=SEG)
    set_smooth(tent, False)
    colour_faces(tent, ["hide_light", "hide", "hide_dark"], lambda c: 1 if c.z < 0.4 else (2 if c.z > 2.7 else 0))
    xform(tent, (C[0], C[1], 0.02))
    hide = [tent]
    hide += on_cone([tri_decal("door", 0.74, 1.4, "hole", t=0.06)], 270, 0.04, r_at(0.0) * kf, lean, C)
    hide += on_cone([rod("flap", (0.4, 0, 0.0), (0.03, 0, 1.42), 0.07, "hide_dark", segs=5)], 270, 0.04, r_at(0.0) * kf, lean, C, off=0.06)
    paint = []
    for (z0, z1, col) in [(2.12, 2.3, "paint_red"), (2.32, 2.4, "#3a9ad8")]:
        ring = cyl("band", r_at(z0) + 0.02, z1 - z0, (C[0], C[1], z0 + 0.02), col, segs=SEG, r2=r_at(z1) + 0.02, caps=False)
        set_smooth(ring, False)
        paint.append(ring)
    paint += on_cone([star("star", 0.2, "paint_yellow")], 270, 1.78, r_at(1.78) * kf, lean, C)
    for a, sc, col in [(234, 1, "paint_red"), (306, -1, "paint_red")]:
        d = animal_decal("beast", col, 0.95)
        for o in d:
            xform(o, scale=(sc, 1, 1))
        paint += on_cone(d, a, 0.72, r_at(0.72) * kf, lean, C, off=0.05)
        paint += on_cone([star("star", 0.17, "paint_yellow")], a, 1.72, r_at(1.72) * kf, lean, C)
    for a in (198, 342):
        paint += on_cone([star("star", 0.22, "paint_white")], a, 1.3, r_at(1.3) * kf, lean, C)
        paint += on_cone([disc_decal("moon", 0.16, "#3a9ad8")], a, 0.72, r_at(0.72) * kf, lean, C)
        paint += on_cone([star("star", 0.13, "paint_yellow")], a, 1.85, r_at(1.85) * kf, lean, C)
    S = (-1.6, -1.12)
    staff = [rod("staff", (S[0], S[1], 0), (S[0] + 0.05, S[1], 2.25), 0.055, "timber_dark", segs=6),
             torus("lash", 0.08, 0.035, (S[0] + 0.04, S[1], 2.02), "rope", segs=7, rsegs=4),
             pebble((S[0], S[1], 0.08), 0.18, "stone", (1, 1, 0.7))]
    staff += skull("sk", (S[0] + 0.05, S[1] - 0.04, 2.38), 0.21, True, 0)
    staff += [feather("f", (S[0] + 0.04, S[1], 2.0), 0.5, "paint_red", (0, 62, 205)), feather("f", (S[0] + 0.04, S[1], 2.0), 0.46, "#3a9ad8", (0, 68, -25)),
              feather("f", (S[0] + 0.04, S[1], 2.0), 0.4, "paint_yellow", (0, 75, 90))]
    B = (1.55, -1.15)
    glow = mat("herb", 0.4, emit=1.2)
    bowl = [rock((B[0], B[1], 0.26), 0.4, "stone", (1, 1, 0.8), seed=4, amount=0.1),
            lathe("bowl", [(0, 0.5), (0.2, 0.5), (0.4, 0.72), (0.35, 0.74), (0.0, 0.62)], (B[0], B[1], 0), "stone_dark", segs=10),
            dome("glow", 0.33, 0.14, (B[0], B[1], 0.67), glow, segs=10, rings=2),
            sphere("wisp", 0.07, (B[0] + 0.05, B[1], 0.95), m=glow, segs=6, rings=4),
            sphere("wisp", 0.045, (B[0] - 0.04, B[1] + 0.03, 1.12), m=glow, segs=6, rings=4)]
    for a in (20, 140, 250):
        bowl.append(leaf("herb", 0.3, 0.14, "leaf_light", polar(0.2, a, 0.72, B), (0, -40, a), droop=0.5, n=4))
    parts = [part("p00_ground", ground), part("p01_poles", poles), part("p02_hide", hide), part("p03_paint", paint),
             part("p04_staff", staff), part("p05_bowl", bowl)]
    return done("bld_shaman", parts, (0, -2.3, 0))


@building
def bld_totem():
    base = [cyl("b", 0.96, 0.28, (0, 0, 0), "stone", segs=12, r2=0.86),
            pebble((-0.7, -0.62, 0.1), 0.13, "paint_red", (1, 1, 0.8)), pebble((-0.86, 0.3, 0.1), 0.12, "paint_white", (1, 1, 0.8)),
            pebble((0.8, 0.45, 0.1), 0.12, "#3a9ad8", (1, 1, 0.8))]
    c = (0, 0)
    h1 = totem_head(c, 0.28, 0.48, 1.34, "#a8643a", "bear")
    h2 = totem_head(c, 1.62, 0.46, 1.22, "paint_green", "frog")
    h3 = totem_head(c, 2.84, 0.44, 1.16, "paint_red", "bird")
    wings = [cyl("cap", 0.5, 0.16, (0, 0, 4.0), "paint_yellow", segs=10)]
    for sx in (1, -1):
        yaw = 0 if sx > 0 else 180
        wings.append(bx("sh", (0.3, 0.2, 0.4), (sx * 0.5, 0.05, 3.55), "#3a9ad8", bev=0.04))
        wings.append(leaf("w", 0.62, 0.34, "#3a9ad8", (sx * 0.4, 0.05, 3.72), (90, -28, yaw), droop=0.1, n=4, thick=0.05, fold=0.05))
        wings.append(leaf("w", 0.6, 0.3, "paint_white", (sx * 0.4, 0.06, 3.55), (90, 0, yaw), droop=0.0, n=4, thick=0.05, fold=0.05))
        wings.append(leaf("w", 0.54, 0.28, "paint_yellow", (sx * 0.4, 0.07, 3.4), (90, 26, yaw), droop=-0.1, n=4, thick=0.05, fold=0.05))
    for a, L, col in [(0, 1.06, "paint_red"), (-24, 0.86, "paint_yellow"), (24, 0.86, "paint_yellow"), (-46, 0.62, "#3a9ad8"), (46, 0.62, "#3a9ad8")]:
        wings.append(leaf("crest", L, 0.28, col, (0.0, 0.0, 4.14), (90, -90 + a, 0), droop=0.0, n=4, thick=0.05, fold=0.05))
    D = (0.62, -0.66)
    drum = [cyl("d", 0.3, 0.42, (D[0], D[1], 0), "wood", segs=10, r2=0.33),
            cyl("skin", 0.345, 0.06, (D[0], D[1], 0.4), "hide_light", segs=10),
            cyl("band", 0.325, 0.1, (D[0], D[1], 0.16), "paint_red", segs=10, caps=False)]
    drum += bone("stick", (D[0] - 0.2, D[1] - 0.1, 0.5), (D[0] + 0.16, D[1] + 0.05, 0.56), 0.03, "timber_light")
    parts = [part("p00_base", base), part("p01_bear", h1), part("p02_frog", h2), part("p03_bird", h3), part("p04_wings", wings), part("p05_drum", drum)]
    return done("bld_totem", parts, (0, -1.3, 0))


@building
def bld_watchtower():
    base = [cyl("g", 1.38, 0.05, (0, 0, 0), "earth_light", segs=14, r2=1.32)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            base.append(rock((sx * 1.0, sy * 1.0, 0.1), 0.26, "stone" if sx * sy > 0 else "stone_dark", (1, 1, 0.6), seed=sx + 2 * sy + 4, sub=1, amount=0.08))
    zp = 4.1
    legs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            legs.append(rod("leg", (sx * 1.0, sy * 1.0, 0), (sx * 0.8, sy * 0.8, zp), 0.14, "bark", segs=7, r2=0.12))
    for z in (1.5, 3.0):
        r = 1.0 - 0.2 * z / zp
        for (a, b) in [((-r, -r), (r, -r)), ((r, -r), (r, r)), ((r, r), (-r, r)), ((-r, r), (-r, -r))]:
            legs.append(rod("tie", (a[0] * 1.08, a[1] * 1.08, z), (b[0] * 1.08, b[1] * 1.08, z), 0.07, "bark_dark", segs=5, cap="wood_light"))
    for sx in (-1, 1):
        legs.append(rod("br", (sx * 0.97, -0.93, 0.2), (sx * 0.94, 0.86, 1.45), 0.05, "timber", segs=5))
        legs.append(rod("br", (sx * 0.9, 0.86, 1.6), (sx * 0.87, -0.84, 2.95), 0.05, "timber", segs=5))
    legs.append(rod("br", (-0.93, 0.97, 0.2), (0.86, 0.94, 1.45), 0.05, "timber", segs=5))
    legs.append(rod("br", (0.86, 0.9, 1.6), (-0.84, 0.87, 2.95), 0.05, "timber", segs=5))
    lad = []
    for sx in (-1, 1):
        lad.append(rod("rail", (sx * 0.27, -1.3, 0), (sx * 0.27, -1.12, zp + 0.1), 0.05, "timber_dark", segs=5))
    for k in range(9):
        t = 0.08 + k * 0.1
        lad.append(rod("rung", (-0.34, -1.3 + 0.18 * t, zp * t), (0.34, -1.3 + 0.18 * t, zp * t), 0.04, "timber_light", segs=5))
    plat = []
    for i in range(8):
        x = -1.05 + i * 0.3
        plat.append(rod("log", (x, -1.2, zp + 0.13), (x, 1.2, zp + 0.13), 0.14, "wood" if i % 2 else "wood_light", segs=6, cap="timber_light"))
    zr = zp + 0.85
    for (a, b) in [((-1.1, 1.05), (1.1, 1.05)), ((-1.05, -1.1), (-1.05, 1.1)), ((1.05, -1.1), (1.05, 1.1)), ((-1.1, -1.05), (-0.45, -1.05)), ((0.45, -1.05), (1.1, -1.05))]:
        plat.append(rod("rail", (a[0], a[1], zr), (b[0], b[1], zr), 0.07, "bark", segs=6, cap="wood_light"))
    for sx, col in ((-1, "paint_red"), (1, "#3a9ad8")):
        plat.append(bx("hide", (0.08, 1.5, 0.6), (sx * 1.08, 0, zp + 0.52), "hide_light", bev=0.02))
        plat.append(cyl("sun", 0.2, 0.05, (sx * 1.13 - (0.0 if sx > 0 else 0.0), 0, zp + 0.52), col, rot=(0, sx * 90, 0), segs=8))
    posts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            posts.append(rod("post", (sx * 0.95, sy * 0.95, zp + 0.2), (sx * 0.95, sy * 0.95, 5.62), 0.085, "timber_dark", segs=6))
    roof = thatch_cone("roof", 1.42, 0.92, 5.5, tiers=2, segs=12, flare=0.1, frill=0.1)
    roof += [cyl("tie", 0.12, 0.14, (0, 0, 6.36), "rope", segs=7)]
    roof += [feather("f", (0, 0, 6.42), 0.34, "paint_red", (0, -78, 30)), feather("f", (0, 0, 6.42), 0.3, "paint_yellow", (0, -62, 200))]
    horn = [tube("horn", [(-0.62, -1.12, 5.0), (-0.2, -1.2, 4.86), (0.3, -1.24, 4.9), (0.66, -1.24, 5.1), (0.84, -1.22, 5.38)], [0.04, 0.07, 0.11, 0.16, 0.22], "bone", segs=8),
            torus("rim", 0.21, 0.04, (0.84, -1.22, 5.38), "#e8dcc0", rot=(0, 28, 0), segs=8, rsegs=4),
            cyl("in", 0.18, 0.02, (0.845, -1.22, 5.39), "hole", rot=(0, 28, 0), segs=8),
            cyl("bandh", 0.115, 0.1, (0.02, -1.22, 4.87), "paint_red", rot=(0, 86, 0), segs=7, caps=False),
            rod("st", (-0.2, -1.05, zr), (-0.2, -1.2, 4.8), 0.04, "timber_dark", segs=5),
            rod("st", (0.42, -1.05, zr), (0.42, -1.22, 4.88), 0.04, "timber_dark", segs=5),
            rod("strap", (-0.6, -1.1, 4.98), (-0.6, -1.0, 5.56), 0.02, "rope", segs=4)]
    parts = [part("p00_base", base), part("p01_legs", legs), part("p02_ladder", lad), part("p03_platform", plat), part("p04_posts", posts),
             part("p05_roof", roof), part("p06_horn", horn)]
    return done("bld_watchtower", parts, (0, -1.7, 0), muzzle=(0, -1.2, 5.1))


@building
def bld_palisade():
    R = random.Random(48)
    base = [dome("b", 2.0, 0.22, (0, 0, 0), "earth", segs=14, rings=2, scale=(1, 0.26, 1))]
    for x, y in [(-1.5, -0.38), (-0.2, -0.42), (1.3, -0.4), (0.6, 0.42), (-1.0, 0.4)]:
        base.append(pebble((x, y, 0.06), 0.11, R.choice(["stone", "stone_dark", "stone_light"])))
    la, lb = [], []
    for i in range(10):
        x = -1.8 + 0.4 * i
        h = 2.5 if i % 3 == 1 else R.uniform(2.18, 2.38)
        col = ["bark", "wood", "bark_dark", "#9a6a44"][i % 4]
        (la if i % 2 == 0 else lb).extend(stake("log", (x, R.uniform(-0.03, 0.03), 0), (x, 0, h), 0.2, col, segs=8, tip=0.46, cap="wood_light"))
    bind = [bx("rail", (3.98, 0.12, 0.14), (0, -0.21, 0.75), "timber_dark", bev=0.03),
            bx("rail", (3.98, 0.12, 0.14), (0, -0.21, 1.62), "timber_dark", bev=0.03)]
    for i in range(10):
        x = -1.8 + 0.4 * i
        for z in (0.75, 1.62):
            if i % 2 == 0:
                bind.append(box("lash", (0.1, 0.16, 0.2), (x, -0.21, z), "rope"))
    bind += [cyl("shield", 0.42, 0.08, (0, -0.28, 1.2), "hide_light", rot=(90, 0, 0), segs=12),
             cyl("boss", 0.24, 0.1, (0, -0.3, 1.2), "paint_red", rot=(90, 0, 0), segs=10),
             cyl("boss", 0.1, 0.12, (0, -0.32, 1.2), "paint_white", rot=(90, 0, 0), segs=8)]
    parts = [part("p00_base", base), part("p01_logs_a", la), part("p02_logs_b", lb), part("p03_binding", bind)]
    return done("bld_palisade", parts, (0, -0.9, 0))


@building
def bld_ring():
    R = random.Random(49)
    sand = [cyl("s", 2.78, 0.07, (0, 0, 0), "sandy", segs=24, r2=2.72),
            torus("line", 1.5, 0.05, (0, 0, 0.05), "#d8b868", segs=20, rsegs=4, scale=(1, 1, 0.5))]
    stones = []
    for i in range(20):
        a = i * 18 + 9
        if 255 < a < 285:
            continue
        col = ["stone", "stone_dark", "stone_light", "stone"][i % 4]
        if i % 5 == 2:
            col = "paint_red" if i % 2 else "paint_white"
        stones.append(rock(polar(2.68, a, 0.14), R.uniform(0.2, 0.26), col, (1, 1, 0.8), seed=i, sub=1, amount=0.08, rot=(0, 0, a)))
    D = (0.0, 0.55)
    dummy = [rod("post", (D[0], D[1], 0), (D[0], D[1], 1.5), 0.08, "timber_dark", segs=6),
             cyl("body", 0.3, 0.75, (D[0], D[1], 0.75), "straw", segs=10, r2=0.36),
             cyl("belt", 0.34, 0.1, (D[0], D[1], 1.0), "rope", segs=10, caps=False),
             rod("arms", (D[0] - 0.75, D[1], 1.36), (D[0] + 0.75, D[1], 1.36), 0.1, "straw_dark", segs=7, cap="straw_light"),
             sphere("head", 0.27, (D[0], D[1], 1.76), (1, 1, 1.05), "straw_light", segs=10, rings=7),
             cyl("tgt", 0.2, 0.06, (D[0], D[1] - 0.33, 1.14), "paint_white", rot=(90, 0, 0), segs=10),
             cyl("tgt", 0.11, 0.08, (D[0], D[1] - 0.34, 1.14), "paint_red", rot=(90, 0, 0), segs=8),
             sphere("eye", 0.045, (D[0] - 0.1, D[1] - 0.24, 1.8), m="black", segs=6, rings=4),
             sphere("eye", 0.045, (D[0] + 0.1, D[1] - 0.24, 1.8), m="black", segs=6, rings=4)]
    dummy += fringe_skirt((D[0], D[1], 0.75), 0.34, 0.18)
    for sx in (-1, 1):
        dummy.append(tube("hornd", [(D[0] + sx * 0.2, D[1], 1.92), (D[0] + sx * 0.42, D[1], 2.0), (D[0] + sx * 0.5, D[1], 2.22)], [0.07, 0.055, 0.015], "bone", segs=6))
    rk = []
    K = (1.55, 1.5)
    ang = -40
    def kp(u, z, v=0.0):
        return (K[0] + u * cos(ang) - v * sin(ang), K[1] + u * sin(ang) + v * cos(ang), z)
    for u in (-0.6, 0.6):
        rk.append(rod("post", kp(u, 0), kp(u, 1.3), 0.07, "timber_dark", segs=6, cap="timber_light"))
    for z in (0.5, 1.2):
        rk.append(rod("bar", kp(-0.72, z), kp(0.72, z), 0.05, "timber", segs=5, cap="timber_light"))
    for i, u in enumerate((-0.38, -0.1)):
        top = Vector(kp(u, 1.95, 0.02))
        rk.append(rod("spear", kp(u, 0, -0.2), top, 0.035, "timber_light", segs=5))
        rk.append(rod("tip", top, top + Vector((0, 0, 0.34)), 0.08, "flint", segs=4, r2=0.0))
    rk.append(rod("club", kp(0.22, 0, -0.2), kp(0.22, 1.25, 0.0), 0.045, "timber_dark", segs=5))
    rk.append(sphere("clubh", 0.15, kp(0.22, 1.38, 0.02), (1, 1, 1.3), "bark", segs=7, rings=5))
    sh = [cyl("shield", 0.4, 0.07, (0, 0, 0), "hide_light", rot=(72, 0, 0), segs=12), cyl("boss", 0.18, 0.1, (0, 0.0, 0), "paint_red", rot=(72, 0, 0), segs=8)]
    for o in sh:
        xform(o, kp(0.3, 0.42, -0.34), (0, 0, ang))
    rk += sh
    tor = []
    fires = []
    for sx in (-1, 1):
        t, fp = torch("torch", (sx * 1.05, -2.5, 0), 2.14)
        tor += t
        tor.append(pebble((sx * 1.05, -2.5, 0.1), 0.2, "stone_dark", (1, 1, 0.8)))
        fires.append(("fire", fp))
    parts = [part("p00_sand", sand), part("p01_stones", stones), part("p02_dummy", dummy), part("p03_rack", rk), part("p04_torches", tor)]
    return done("bld_ring", parts, (0, -3.1, 0), extra=fires)


def fringe_skirt(loc, r, h, m="straw_dark", segs=10):
    c = cyl("skirt", r * 1.25, h, (0, 0, 0), m, segs=segs, r2=r)
    fringe(c, h * 0.6, 0.05)
    xform(c, (loc[0], loc[1], loc[2] - h * 0.5))
    return [c]


@building
def bld_dock():
    zd = 0.6
    posts = []
    for y in (-3.02, -1.75, -0.48):
        for sx in (-1, 1):
            posts.append(rod("pile", (sx * 0.98, y, -0.6), (sx * 0.98, y, zd + 0.16), 0.13, "bark", segs=7, cap="wood_light"))
        posts.append(rod("joist", (-1.0, y, zd - 0.2), (1.0, y, zd - 0.2), 0.07, "bark_dark", segs=5))
    for x in (-1.9, 0.0, 1.9):
        for y in (0.95, 2.5):
            posts.append(rod("pile", (x, y, 0.0), (x, y, zd - 0.06), 0.13, "bark", segs=7))
    for sx in (-1, 1):
        posts.append(rod("beam", (sx * 0.8, -3.2, zd - 0.14), (sx * 0.8, 0.9, zd - 0.14), 0.07, "bark_dark", segs=5))
    deck = []
    cols = ["wood_light", "wood", "timber_light", "timber"]
    n = 13
    for i in range(n):
        y = -3.22 + (i + 0.5) * (4.08 / n)
        deck.append(box("pl", (2.0 + (0.06 if i % 3 == 0 else 0.0), 4.08 / n - 0.03, 0.1), (0.0, y, zd - 0.05), cols[(i * 3) % 4]))
    for i in range(6):
        y = 0.86 + (i + 0.5) * (1.78 / 6)
        deck.append(box("pl", (4.0 + (0.08 if i % 2 else 0.0), 1.78 / 6 - 0.03, 0.1), (0.0, y, zd - 0.05), cols[(i * 3 + 1) % 4]))
    deck.append(plank("ramp", (1.1, 2.62, zd - 0.05), (1.1, 3.25, 0.03), 1.1, 0.09, "wood", up=(0, 0, 1), bev=0.0))
    deck.append(plank("ramp", (1.1, 2.75, zd - 0.1), (1.1, 3.1, 0.2), 0.08, 0.12, "timber_dark", up=(1, 0, 0), bev=0.0))
    sx0, sx1, sy0, sy1 = -1.9, 0.1, 1.2, 2.55
    zw = zd + 1.2
    shed = [bx("back", (sx1 - sx0, 0.12, 1.2), ((sx0 + sx1) / 2, sy1, zd + 0.6), "#e6c890", bev=0.02),
            bx("side", (0.12, sy1 - sy0, 1.2), (sx0, (sy0 + sy1) / 2, zd + 0.6), "#e6c890", bev=0.02),
            bx("side", (0.12, sy1 - sy0, 1.2), (sx1, (sy0 + sy1) / 2, zd + 0.6), "#e6c890", bev=0.02),
            box("dark", (sx1 - sx0 - 0.1, sy1 - sy0 - 0.3, 1.1), ((sx0 + sx1) / 2, (sy0 + sy1) / 2 + 0.12, zd + 0.56), "hole")]
    for x in (sx0, sx1):
        for y in (sy0, sy1):
            shed.append(rod("post", (x, y, zd), (x, y, zw + 0.06), 0.08, "timber_dark", segs=6))
    shed += basket("bk", (-1.35, 1.05, zd), 0.26, 0.26, "straw_dark", "#8fb8c8") + pot("pot", (-0.45, 1.1, zd), 0.2, 0.36, "clay", "paint_white")
    roof = gable_roof("roof", sy1 - sy0, sx1 - sx0, 0.9, zw, "straw", "straw_dark", over=0.36, over_end=0.26, rows=3, thick=0.18, ridge="x",
                      loc=((sx0 + sx1) / 2, (sy0 + sy1) / 2), step=0.09, cap="timber_dark")
    roof.append(gable_fill("gf", sy1 - sy0, sx1 - sx0 - 0.1, 0.88, zw, "#e6c890", ridge="x", loc=((sx0 + sx1) / 2, (sy0 + sy1) / 2)))
    moor = []
    for sx in (-1, 1):
        moor.append(rod("moor", (sx * 0.98, -3.02, zd), (sx * 0.98, -3.02, zd + 0.62), 0.15, "bark_dark", segs=7, cap="wood_light"))
        moor.append(torus("rope", 0.17, 0.05, (sx * 0.98, -3.02, zd + 0.36), "rope", segs=8, rsegs=4))
        moor.append(torus("rope", 0.17, 0.05, (sx * 0.98, -3.02, zd + 0.46), "rope", segs=8, rsegs=4))
    moor += [torus("coil", 0.24, 0.07, (0.5, -2.2, zd + 0.06), "rope", segs=10, rsegs=4), torus("coil", 0.2, 0.07, (0.5, -2.2, zd + 0.16), "rope", segs=10, rsegs=4)]
    moor += [rod("oar", (-0.7, -2.6, zd + 0.05), (-0.45, -1.2, zd + 0.05), 0.035, "timber_light", segs=5),
             bx("blade", (0.2, 0.5, 0.04), (-0.74, -2.8, zd + 0.05), "timber_light", rot=(0, 0, 10), bev=0.01)]
    rackp = []
    rx0, rx1, ry = 0.75, 1.85, 1.35
    for x in (rx0, rx1):
        rackp.append(rod("post", (x, ry, zd), (x, ry, zd + 1.5), 0.065, "timber_dark", segs=6, cap="timber_light"))
        rackp.append(rod("leg", (x, ry - 0.3, zd), (x, ry, zd + 0.9), 0.04, "timber_dark", segs=5))
    rackp.append(rod("bar", (rx0 - 0.14, ry, zd + 1.42), (rx1 + 0.14, ry, zd + 1.42), 0.045, "timber_light", segs=5))
    for i, x in enumerate((0.92, 1.18, 1.44, 1.7)):
        rackp += fish("fish", (x, ry, zd + 1.4), 0.46 if i % 2 else 0.52, "#8fb8c8" if i % 2 == 0 else "#d8a070")
    rackp += basket("bk", (0.55, 0.2, zd), 0.28, 0.26, "straw_dark", "#8fb8c8")
    parts = [part("p00_piles", posts, clip=False), part("p01_deck", deck), part("p02_shed", shed), part("p03_roof", roof),
             part("p04_mooring", moor), part("p05_fishrack", rackp)]
    return done("bld_dock", parts, (0, -3.55, 0))


# ============================================================ main =========
SPEC = {  # id: (footprint, height, tri budget, required empties)
    "bld_burrow": (2.4, 1.1, 6000, []), "bld_nest": (1.3, 0.55, 3500, []), "bld_stash": (1.3, 0.7, 3500, []),
    "bld_cairn": (1.1, 1.5, 3500, []),
    "bld_roost": (3.8, 3.6, 6000, []), "bld_leafhut": (2.2, 1.6, 3500, []), "bld_lookout": (1.8, 4.6, 3500, ["muzzle"]),
    "bld_den": (5.8, 3.6, 6000, []), "bld_leanto": (3.4, 2.3, 3500, []), "bld_thornwall": (3.6, 1.3, 3500, []),
    "bld_knapping": (3.0, 1.3, 3500, []), "bld_elderstone": (3.4, 2.4, 3500, []),
    "bld_camp": (7.5, 5.2, 6000, ["fire"]), "bld_hut": (3.6, 3.0, 3500, []), "bld_storehouse": (4.2, 3.0, 3500, []),
    "bld_campfire": (3.0, 1.7, 3500, ["fire", "smoke"]), "bld_workbench": (4.2, 2.9, 3500, []),
    "bld_shaman": (4.4, 3.9, 3500, []), "bld_totem": (2.0, 5.2, 3500, []), "bld_watchtower": (2.8, 6.6, 3500, ["muzzle"]),
    "bld_palisade": (4.0, 2.5, 3500, []), "bld_ring": (5.8, 2.5, 3500, ["fire"]), "bld_dock": (6.5, 3.0, 3500, []),
    "bld_townhall": (9.0, 8.5, 6000, []), "bld_cabin": (4.4, 3.7, 3500, ["smoke"]), "bld_barn": (5.8, 5.2, 3500, []),
    "bld_bakery": (4.8, 4.6, 3500, ["smoke"]), "bld_smithy": (5.2, 4.3, 3500, ["fire", "smoke"]),
    "bld_school": (5.4, 5.6, 3500, []), "bld_bandstand": (4.4, 4.2, 3500, []), "bld_stonetower": (3.4, 8.6, 3500, ["muzzle"]),
    "bld_stonewall": (4.0, 2.9, 3500, []), "bld_barracks": (6.4, 4.6, 3500, []), "bld_harbor": (9.0, 6.2, 3500, []),
    "bld_farm": (7.2, 2.6, 3500, []), "bld_wagondepot": (6.8, 4.3, 3500, []),
}
SHEETS = [
    ("bld_a_age1_2", ["bld_burrow", "bld_nest", "bld_stash", "bld_cairn", "bld_roost", "bld_leafhut", "bld_lookout"], 4),
    ("bld_a_age3", ["bld_den", "bld_leanto", "bld_thornwall", "bld_knapping", "bld_elderstone"], 3),
    ("bld_a_age4a", ["bld_camp", "bld_hut", "bld_storehouse", "bld_campfire", "bld_workbench", "bld_shaman"], 3),
    ("bld_a_age4b", ["bld_totem", "bld_watchtower", "bld_palisade", "bld_ring", "bld_dock"], 3),
    ("bld_a_age5a", ["bld_townhall", "bld_cabin", "bld_barn", "bld_bakery", "bld_smithy", "bld_school", "bld_bandstand"], 4),
    ("bld_a_age5b", ["bld_stonetower", "bld_stonewall", "bld_barracks", "bld_harbor", "bld_farm", "bld_wagondepot"], 3),
]


def sheet(path, names, cols, width=1800, samples=24, angle=32, spin=-35, rowgap=1.55):
    """Contact sheet like wo.preview, but with enough row spacing for tall models."""
    roots = [r for r in models() if r.name in names]
    roots.sort(key=lambda r: names.index(r.name))
    if not roots:
        return
    sc = bpy.context.scene
    n = len(roots)
    rows = math.ceil(n / cols)
    sizes = []
    for r in roots:
        lo, hi = bounds(r)
        sizes.append(max(hi.x - lo.x, hi.y - lo.y, (hi.z - lo.z) * 0.8, 0.05))
    cell = 1.5
    for i, r in enumerate(roots):
        r.location = ((i % cols - (cols - 1) / 2) * cell, -(i // cols - (rows - 1) / 2) * cell * rowgap, 0)
        r.rotation_euler = (0, 0, math.radians(spin))
        k = 1.0 / sizes[i]
        r.scale = (k, k, k)
    hidden = [r for r in models() if r not in roots]

    def hide(o, h):
        o.hide_render = h
        for c in o.children:
            hide(c, h)
    for r in hidden:
        hide(r, True)
    tmp = [box("_ground", (cell * cols * 3 + 40, cell * rows * 3 + 40, 0.02), (0, 0, -0.01), mat("#8fcf6a", 1.0))]
    sun_d = bpy.data.lights.new("_sun", "SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(6)
    sun = bpy.data.objects.new("_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    tmp.append(sun)
    world = bpy.data.worlds.new("_w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.75, 1.0, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sc.world = world
    cam_d = bpy.data.cameras.new("_cam")
    cam_d.type = "ORTHO"
    a = math.radians(angle)
    W = cell * cols
    H = cell * rowgap * (rows - 1)
    top = H / 2 * math.sin(a) + 1.25 * math.cos(a) + 0.12
    bot = H / 2 * math.sin(a) + 0.72 * math.sin(a) + 0.08
    view_h = top + bot
    res = (width, int(width * view_h / W))
    cam_d.ortho_scale = W
    cam = bpy.data.objects.new("_cam", cam_d)
    sc.collection.objects.link(cam)
    dist = 200
    cam.location = (0, -dist * math.cos(a), dist * math.sin(a) + (top - bot) / 2 / math.cos(a))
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
    print("[bld_a] preview -> %s" % path)


def check():
    import re
    ok = True
    print("[bld_a] %-16s %5s %-13s %-13s %s" % ("id", "tris", "foot (spec)", "height (spec)", "parts / notes"))
    for r in models():
        fp, hh, budget, req = SPEC[r.name]
        lo, hi = bounds(r)
        foot = max(hi.x - lo.x, hi.y - lo.y)
        if r.name.endswith("wall") or r.name == "bld_palisade":
            foot = hi.x - lo.x
        notes = []
        kids = list(r.children)
        meshes = sorted([c.name for c in kids if c.type == "MESH"])
        emps = [c.name.split(".")[0] for c in kids if c.type == "EMPTY"]
        for i, n in enumerate(meshes):
            if not re.match(r"p%02d_" % i, n):
                notes.append("BAD PART NAME " + n)
        if not 4 <= len(meshes) <= 10:
            notes.append("PART COUNT %d" % len(meshes))
        for e in ["door"] + req:
            if e not in emps:
                notes.append("MISSING " + e)
        for c in kids:
            if c.type == "MESH" and "roll" not in c.name:
                zs = [v.co.z for v in c.data.vertices]
                if abs(min(zs)) > 1e-4:
                    notes.append("PIVOT? " + c.name)
        t = model_tris(r)
        if t > budget:
            notes.append("TRIS>%d" % budget)
        if abs(foot - fp) > fp * 0.1:
            notes.append("FOOT")
        if abs(hi.z - hh) > hh * 0.1:
            notes.append("HEIGHT")
        if lo.z < -0.02 and r.name not in ("bld_dock", "bld_harbor"):
            notes.append("BELOW0 %.2f" % lo.z)
        if abs((lo.x + hi.x) / 2) > fp * 0.08:
            notes.append("OFFCENTRE x%.2f" % ((lo.x + hi.x) / 2))
        if notes:
            ok = False
        extra = sorted(set(emps) - {"door"})
        print("[bld_a] %-16s %5d %5.2f (%4.1f)  %5.2f (%4.1f)   %d parts %s %s" % (
            r.name, t, foot, fp, hi.z, hh, len(meshes), ",".join(extra), ("  <-- " + "; ".join(notes)) if notes else ""))
    return ok


def main():
    for fn in BUILDERS:
        if ONLY and fn.__name__ not in ONLY:
            continue
        fn()
    check()
    if not os.environ.get("WO_NOPREV"):
        os.makedirs(OUT, exist_ok=True)
        built = {r.name for r in models()}
        spin = float(os.environ.get("WO_SPIN", "-35"))
        ang = float(os.environ.get("WO_ANGLE", "32"))
        suffix = os.environ.get("WO_SUFFIX", "")
        for name, ids, cols in SHEETS:
            ids = [i for i in ids if i in built]
            if ids:
                cols = min(cols, len(ids))
                sheet(os.path.join(OUT, name + suffix + ".png"), ids, cols, spin=spin, angle=ang)
    if not ONLY:
        os.makedirs(os.path.join(REPO, "assets", "models"), exist_ok=True)
        export_pack(os.path.join(REPO, "assets", "models", "bld_a.glb"))
        check()


main()
