"""Wild Origins — pack `props`: hand tools, resource items, UI icon models,
vehicles and misc props.

Run:  python3 tools/blender/build_props.py <preview_dir>
Env:  WO_ONLY=tools,res,icons,veh,misc   build only some batches (no export)
"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wo
from wo import *

reset()

# ------------------------------------------------------------ local helpers --
def M(c, rough=0.85, emit=0.0, metal=0.0):
    return mat(c, rough, emit, metal)


def G(c, e=1.5):
    """Glowing material."""
    return mat(c, 0.4, emit=e)


def _m(m):
    return mat(m) if isinstance(m, (str, tuple)) else m


def S(r, loc, scale=(1, 1, 1), m="white", segs=8, rings=5, rot=(0, 0, 0)):
    return sphere("s", r, loc, scale, _m(m), rot, segs, rings)


def C(r, h, loc, m="white", segs=8, r2=None, rot=(0, 0, 0), caps=True):
    return cyl("c", r, h, loc, _m(m), rot, segs, r2, caps=caps)


def CX(r, h, center, m="white", segs=8, r2=None, caps=True):
    """Cylinder with its axis along X, centred on `center`."""
    c = Vector(center)
    return cyl("c", r, h, (c.x - h / 2, c.y, c.z), _m(m), (0, 90, 0), segs, r2, caps=caps)


def CY(r, h, center, m="white", segs=8, r2=None, caps=True):
    """Cylinder with its axis along Y (r at the -Y end, r2 at +Y)."""
    c = Vector(center)
    return cyl("c", r, h, (c.x, c.y - h / 2, c.z), _m(m), (-90, 0, 0), segs, r2, caps=caps)


def B(size, loc, m="white", rot=(0, 0, 0), bev=0.0):
    return box("b", size, loc, _m(m), rot, bev, 1)


def L(profile, m="white", segs=8, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), flat=False):
    ob = lathe("l", profile, loc, _m(m), rot, segs, scale)
    if flat:
        set_smooth(ob, False)
    return ob


def T(points, radii, m="white", segs=5, closed=True):
    return tube("t", points, radii, _m(m), segs, closed)


def gem(r, up, down, loc, m, segs=4, rot=(0, 0, 0), scale=(1, 1, 1)):
    """Faceted double cone (crystal / octahedron)."""
    return L([(0, -down), (r, 0), (0, up)], m, segs, loc, rot, scale, flat=True)


def rock(r, loc, scale=(1, 1, 1), m="stone", seed=0, sub=2, amount=0.25, rot=(0, 0, 0)):
    return blob("r", r, loc, scale, _m(m), seed, amount, 1.6, sub, False, rot)


def _inset(pts, d):
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        p0 = Vector(pts[i - 1]); p1 = Vector(pts[i]); p2 = Vector(pts[(i + 1) % n])
        e1 = (p1 - p0).normalized(); e2 = (p2 - p1).normalized()
        n1 = Vector((-e1.y, e1.x)) * sgn; n2 = Vector((-e2.y, e2.x)) * sgn
        k = max(1.0 + n1.dot(n2), 0.35)
        out.append(p1 + (n1 + n2) * (d / k))
    return out


def slab(pts, depth, m="white", cham=0.0, plane="xz", loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Extrude a 2D outline into a chunky plate with chamfered rims.
    plane 'xz': outline in XZ, thickness along Y (faces +-Y)
    plane 'yz': outline (y, z), thickness along X
    plane 'xy': outline in XY, thickness along Z."""
    def P(a, b, t):
        if plane == "xz":
            return (a, t, b)
        if plane == "yz":
            return (t, a, b)
        return (a, b, t)
    bm = bmesh.new()
    h = depth / 2
    rings = []
    if cham > 0:
        ins = _inset(pts, cham)
        rings.append([bm.verts.new(P(p[0], p[1], -h)) for p in ins])
        rings.append([bm.verts.new(P(p[0], p[1], -h + cham)) for p in pts])
        rings.append([bm.verts.new(P(p[0], p[1], h - cham)) for p in pts])
        rings.append([bm.verts.new(P(p[0], p[1], h)) for p in ins])
    else:
        rings.append([bm.verts.new(P(p[0], p[1], -h)) for p in pts])
        rings.append([bm.verts.new(P(p[0], p[1], h)) for p in pts])
    n = len(pts)
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.transform(bm, matrix=wo._xf(loc, rot, scale), verts=bm.verts)
    return wo._finish("slab", bm, _m(m), False)


def loft(secs, m="white", band_mats=None, closed=False, caps=(True, True), smooth=True, angle=50):
    """Skin a list of cross-sections (each a list of 3D points, same count).
    band_mats: optional material per profile band (index j = between point j
    and j+1)."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in s] for s in secs]
    k = len(secs[0])
    mats = []

    def mi(mm):
        mm = _m(mm)
        if mm not in mats:
            mats.append(mm)
        return mats.index(mm)
    base = mi(m)
    nb = k if closed else k - 1
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nb):
            j2 = (j + 1) % k
            f = bm.faces.new((a[j], a[j2], b[j2], b[j]))
            f.material_index = mi(band_mats[j]) if (band_mats and band_mats[j] is not None) else base
    if caps[0]:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = base
    if caps[1]:
        f = bm.faces.new(rings[-1])
        f.material_index = base
    ob = wo._finish("loft", bm, None, smooth, angle)
    for mm in mats:
        ob.data.materials.append(mm)
    return ob


def sheet(w, h, m="cloth", bulge=0.0, thick=0.03, nx=3, nz=3, loc=(0, 0, 0), rot=(0, 0, 0), taper=1.0):
    """Billowing cloth panel in the XZ plane (centre at loc), bulging to -Y.
    Solid (has thickness). taper = top width / bottom width."""
    bm = bmesh.new()
    front, back = [], []
    for iz in range(nz + 1):
        v = iz / nz
        fr, bk = [], []
        for ix in range(nx + 1):
            u = ix / nx
            ww = w * (1 + (taper - 1) * v)
            x = (u - 0.5) * ww
            z = (v - 0.5) * h
            y = -bulge * math.sin(math.pi * u) * math.sin(math.pi * (0.15 + 0.7 * v))
            fr.append(bm.verts.new((x, y - thick / 2, z)))
            bk.append(bm.verts.new((x, y + thick / 2, z)))
        front.append(fr); back.append(bk)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((front[iz][ix], front[iz][ix + 1], front[iz + 1][ix + 1], front[iz + 1][ix]))
            bm.faces.new((back[iz][ix], back[iz + 1][ix], back[iz + 1][ix + 1], back[iz][ix + 1]))
    for ix in range(nx):
        bm.faces.new((front[0][ix], back[0][ix], back[0][ix + 1], front[0][ix + 1]))
        bm.faces.new((front[nz][ix], front[nz][ix + 1], back[nz][ix + 1], back[nz][ix]))
    for iz in range(nz):
        bm.faces.new((front[iz][0], front[iz + 1][0], back[iz + 1][0], back[iz][0]))
        bm.faces.new((front[iz][nx], back[iz][nx], back[iz + 1][nx], front[iz + 1][nx]))
    bmesh.ops.transform(bm, matrix=wo._xf(loc, rot), verts=bm.verts)
    return wo._finish("sheet", bm, _m(m), True, 40)


def paint(ob, m2, fn):
    """Give faces whose centre satisfies fn(Vector) a second material."""
    me = ob.data
    m2 = _m(m2)
    if m2.name not in [x.name for x in me.materials]:
        me.materials.append(m2)
    idx = [x.name for x in me.materials].index(m2.name)
    for p in me.polygons:
        if fn(p.center):
            p.material_index = idx
    return ob


def star_pts(r_out, r_in, n=5, cx=0.0, cz=0.0, a0=90.0):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(a0 + i * 180.0 / n)
        pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def arc_pts(cx, cz, r, a0, a1, n):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


def ground(ob):
    """Shift a mesh so its lowest point sits on z = 0."""
    z = min(v.co.z for v in ob.data.vertices)
    xform(ob, loc=(0, 0, -z))
    return ob


def center_xy(ob):
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]
    xform(ob, loc=(-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
    return ob


def center_all(ob):
    center_xy(ob)
    zs = [v.co.z for v in ob.data.vertices]
    xform(ob, loc=(0, 0, -(min(zs) + max(zs)) / 2))
    return ob


def fit(ob, width=None, height=None):
    """Uniformly scale a mesh so its max horizontal extent = width (or its
    z extent = height)."""
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    if width is not None:
        k = width / max(max(xs) - min(xs), max(ys) - min(ys))
    else:
        k = height / (max(zs) - min(zs))
    xform(ob, scale=(k, k, k))
    return ob


BATCH = {}          # batch name -> list of model ids
_cur = [None]


def done(mid, parts, extra=()):
    """Join `parts` into `main` and register the model."""
    main = join(parts, "main")
    main.data.name = mid + "_main"
    r = model(mid, [main] + list(extra))
    BATCH.setdefault(_cur[0], []).append(mid)
    return r


def item(mid, parts, size=0.45, lean=0.0, hk=0.75, spin=0.0):
    """Resource / icon: join, optional lean back (deg) / spin about Z, scale so
    max(width, hk * height) = size, sit centred on z=0."""
    main = join(parts, "main")
    if lean or spin:
        xform(main, rot=(-lean, 0, spin))
    xs = [v.co.x for v in main.data.vertices]; ys = [v.co.y for v in main.data.vertices]
    zs = [v.co.z for v in main.data.vertices]
    k = size / max(max(xs) - min(xs), max(ys) - min(ys), hk * (max(zs) - min(zs)))
    xform(main, scale=(k, k, k))
    center_xy(main)
    ground(main)
    main.data.name = mid + "_main"
    r = model(mid, [main])
    BATCH.setdefault(_cur[0], []).append(mid)
    return r


def grp(parts, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Join parts and bake a transform into the result."""
    ob = join(parts)
    xform(ob, loc, rot, scale)
    return ob


def reg(mid):
    BATCH.setdefault(_cur[0], []).append(mid)


# ==================================================================== TOOLS ==
def build_tools():
    _cur[0] = "tools"
    wood, wood_d, wood_l = "wood", "wood_dark", "wood_light"
    iron = M("iron", 0.5); steel = M("steel", 0.35)

    # stick ------------------------------------------------------------------
    a = T([(0, 0, -0.08), (0.012, 0, 0.05), (-0.014, 0.004, 0.16), (0.01, 0, 0.262)], [0.027, 0.025, 0.021, 0.016], "bark", 6)
    b = T([(-0.008, 0, 0.12), (-0.055, -0.01, 0.185), (-0.07, -0.01, 0.225)], [0.014, 0.012, 0.008], "bark", 5)
    lf = slab([(0, 0), (0.035, 0.03), (0.03, 0.075), (0, 0.1), (-0.03, 0.075), (-0.035, 0.03)], 0.012, "leaf_light",
              loc=(-0.07, -0.01, 0.2), rot=(0, 35, 0))
    done("tool_stick", [a, b, lf])

    # stone axe --------------------------------------------------------------
    h = T([(0, 0.012, -0.1), (0, 0, 0.2), (0, -0.004, 0.485)], [0.03, 0.027, 0.025], wood, 6)
    st = slab([(0.075, 0.345), (0.08, 0.43), (0.035, 0.485), (-0.07, 0.5), (-0.17, 0.475), (-0.215, 0.4), (-0.18, 0.325),
               (-0.07, 0.3), (0.02, 0.31)], 0.085, "stone", 0.032, "yz")
    r1 = C(0.058, 0.034, (0, 0, 0.35), "rope", 7)
    r2 = C(0.058, 0.034, (0, 0, 0.425), "rope", 7)
    done("tool_stoneaxe", [h, st, r1, r2])

    # spear ------------------------------------------------------------------
    sh = C(0.026, 1.4, (0, 0, -0.5), wood, 6)
    tip = slab([(0, 1.1), (0.085, 0.95), (0.06, 0.86), (0, 0.82), (-0.06, 0.86), (-0.085, 0.95)], 0.055, "stone_light", 0.025)
    la = C(0.04, 0.07, (0, 0, 0.79), "rope", 6)
    rb = C(0.036, 0.04, (0, 0, 0.745), "cloth_red", 6)
    f1 = slab([(0, 0), (0.035, -0.05), (0.02, -0.16), (-0.01, -0.12)], 0.012, "cloth_red", loc=(0.025, 0, 0.76), rot=(0, -20, 0), scale=(1.3, 1.6, 1.2))
    done("tool_spear", [sh, tip, la, rb, f1])

    # club -------------------------------------------------------------------
    cl = L([(0, -0.1), (0.032, -0.095), (0.03, 0.0), (0.038, 0.15), (0.075, 0.36), (0.098, 0.48), (0.085, 0.57), (0, 0.6)], wood, 8)
    gr = C(0.037, 0.1, (0, 0, -0.06), "hide", 7)
    parts = [cl, gr]
    for i, (a_, z) in enumerate([(200, 0.42), (320, 0.44), (80, 0.43), (260, 0.52), (20, 0.53), (140, 0.52)]):
        ar = math.radians(a_)
        rr = 0.078 if z < 0.5 else 0.085
        parts.append(cyl("sp", 0.03, 0.06, (rr * math.cos(ar), rr * math.sin(ar), z), _m("bone"), (0, 90, a_), 4, r2=0.0))
    done("tool_club", parts)

    # hammer -----------------------------------------------------------------
    h = C(0.03, 0.57, (0, 0, -0.1), wood, 6)
    hd = B((0.11, 0.25, 0.115), (0, 0, 0.44), iron, bev=0.02)
    f1 = B((0.125, 0.03, 0.13), (0, -0.12, 0.44), steel, bev=0.012)
    f2 = B((0.125, 0.03, 0.13), (0, 0.12, 0.44), steel, bev=0.012)
    wd = B((0.05, 0.05, 0.02), (0, 0, 0.495), wood_l)
    done("tool_hammer", [h, hd, f1, f2, wd])

    # pick -------------------------------------------------------------------
    h = C(0.027, 0.76, (0, 0, -0.1), wood, 6)
    pk = T([(0, -0.31, 0.53), (0, -0.2, 0.61), (0, -0.08, 0.655), (0, 0, 0.665), (0, 0.08, 0.655), (0, 0.2, 0.61), (0, 0.31, 0.53)],
           [0.006, 0.027, 0.034, 0.036, 0.034, 0.027, 0.006], iron, 6)
    co = B((0.08, 0.09, 0.085), (0, 0, 0.655), steel, bev=0.015)
    done("tool_pick", [h, pk, co])

    # iron axe ---------------------------------------------------------------
    h = T([(0, 0.02, -0.1), (0, 0.0, 0.1), (0, -0.012, 0.4), (0, 0, 0.7)], [0.03, 0.028, 0.026, 0.028], wood, 6)
    bl = slab([(0.055, 0.53), (0.055, 0.66), (-0.06, 0.645), (-0.2, 0.7), (-0.245, 0.575), (-0.2, 0.45), (-0.06, 0.545)],
              0.06, iron, 0.024, "yz")
    ed = slab([(-0.175, 0.7), (-0.21, 0.705), (-0.265, 0.575), (-0.21, 0.44), (-0.175, 0.45), (-0.225, 0.575)], 0.024, steel, 0.008, "yz")
    done("tool_axe", [h, bl, ed])

    # sword ------------------------------------------------------------------
    pm = S(0.038, (0, 0, -0.082), m=M("gold", 0.4), segs=6, rings=4)
    gp = C(0.022, 0.15, (0, 0, -0.06), "bark_dark", 6)
    gd = B((0.05, 0.24, 0.04), (0, 0, 0.1), M("gold", 0.4), bev=0.012)
    bl = slab([(-0.042, 0.11), (-0.042, 0.76), (0, 0.88), (0.042, 0.76), (0.042, 0.11)], 0.034, steel, 0.015, "yz")
    done("tool_sword", [pm, gp, gd, bl])

    # bow --------------------------------------------------------------------
    pts, rad = [], []
    for i in range(9):
        z = -0.535 + 1.07 * i / 8
        t = z / 0.535
        y = 0.24 * t * t - (0.05 * (abs(t) - 0.8) / 0.2 if abs(t) > 0.8 else 0)
        pts.append((0, y, z)); rad.append(0.024 - 0.012 * abs(t))
    st = T(pts, rad, wood, 5)
    gp = C(0.03, 0.13, (0, 0, -0.065), "cloth_red", 6)
    sg = T([(0, pts[0][1], -0.53), (0, pts[0][1], 0.53)], 0.007, "cloth", 3)
    done("tool_bow", [st, gp, sg])

    # musket -----------------------------------------------------------------
    stock = slab([(-0.115, -0.32), (0.0, -0.32), (0.03, -0.05), (0.035, 0.1), (0.035, 0.62), (-0.008, 0.62), (-0.012, 0.12),
                  (-0.04, 0.02), (-0.055, -0.1)], 0.06, wood, 0.018, "yz")
    barrel = C(0.019, 0.93, (0, 0.048, 0.05), iron, 6)
    b1 = B((0.068, 0.085, 0.03), (0, 0.022, 0.36), M("brass", 0.4))
    b2 = B((0.068, 0.085, 0.03), (0, 0.022, 0.6), M("brass", 0.4))
    lock = B((0.02, 0.05, 0.08), (0.035, 0.03, 0.1), M("brass", 0.4))
    hammer = B((0.02, 0.03, 0.05), (0.035, 0.07, 0.07), iron, rot=(25, 0, 0))
    tg = B((0.014, 0.035, 0.08), (0, -0.03, 0.07), M("brass", 0.4))
    butt = B((0.066, 0.125, 0.02), (0, -0.057, -0.315), M("brass", 0.4))
    done("tool_musket", [stock, barrel, b1, b2, lock, hammer, tg, butt])

    # wrench -----------------------------------------------------------------
    w = slab([(-0.036, -0.07), (-0.02, -0.1), (0.02, -0.1), (0.036, -0.07), (0.036, 0.29), (0.1, 0.35), (0.115, 0.45), (0.08, 0.5),
              (0.042, 0.5), (0.042, 0.4), (-0.042, 0.4), (-0.042, 0.5), (-0.08, 0.5), (-0.115, 0.45), (-0.1, 0.35), (-0.036, 0.29)],
             0.05, steel, 0.014)
    g = B((0.086, 0.062, 0.2), (0, 0, 0.01), "paint_red", bev=0.014)
    done("tool_wrench", [w, g])

    # rifle ------------------------------------------------------------------
    dark = M("asphalt", 0.6); olive = M("#6f8048")
    body = slab([(0.0, -0.3), (0.1, -0.3), (0.1, 0.4), (0.04, 0.4), (0.04, 0.06), (0.01, 0.04), (-0.05, -0.07), (-0.025, -0.095),
                 (0.035, -0.035), (0.04, -0.06)], 0.05, dark, 0.012, "yz")
    stock = slab([(-0.005, -0.305), (0.105, -0.305), (0.105, -0.1), (0.035, -0.1)], 0.062, olive, 0.012, "yz")
    hg = B((0.06, 0.06, 0.2), (0, 0.07, 0.48), olive, bev=0.012)
    barrel = C(0.015, 0.32, (0, 0.075, 0.38), M("black", 0.5), 6)
    mag = B((0.035, 0.055, 0.14), (0, 0.005, 0.2), M("black", 0.5), rot=(-12, 0, 0), bev=0.008)
    scope = C(0.023, 0.24, (0, 0.135, 0.08), M("black", 0.4), 6)
    lens = C(0.018, 0.012, (0, 0.135, 0.315), G("neon_cyan", 1.0), 6)
    mount = B((0.02, 0.03, 0.12), (0, 0.105, 0.2), dark)
    rf = join([body, stock, hg, barrel, mag, scope, lens, mount])
    xform(rf, loc=(0, 0, 0.03))
    done("tool_rifle", [rf])

    # blaster ----------------------------------------------------------------
    body = L([(0, 0.02), (0.05, 0.035), (0.064, 0.14), (0.055, 0.31), (0.036, 0.35), (0.036, 0.5), (0.05, 0.515), (0.05, 0.555),
              (0, 0.555)], "hull", 8, loc=(0, 0.065, 0), scale=(0.8, 1, 1))
    r1 = C(0.046, 0.032, (0, 0.065, 0.375), G("neon_cyan"), 8)
    r2 = C(0.046, 0.032, (0, 0.065, 0.44), G("neon_cyan"), 8)
    mz = S(0.034, (0, 0.065, 0.555), m=G("neon_cyan", 2.0), segs=6, rings=4)
    grip = slab([(-0.02, 0.05), (0.045, 0.07), (0.025, -0.13), (-0.045, -0.13)], 0.05, "hull_dark", 0.012, "yz")
    fin = slab([(0.1, 0.1), (0.155, 0.12), (0.15, 0.27), (0.1, 0.32)], 0.024, "neon_orange", 0.006, "yz")
    cell = B((0.09, 0.03, 0.1), (0, 0.02, 0.2), G("neon_cyan", 1.5))
    done("tool_blaster", [body, r1, r2, mz, grip, fin, cell])

    # saber ------------------------------------------------------------------
    hilt = L([(0, -0.12), (0.036, -0.112), (0.036, -0.075), (0.026, -0.065), (0.026, 0.055), (0.042, 0.075), (0.042, 0.105), (0.03, 0.12),
              (0, 0.12)], M("gold", 0.4), 8)
    wrap = C(0.03, 0.09, (0, 0, -0.05), "synth", 8)
    btn = B((0.02, 0.02, 0.03), (0, -0.03, 0.09), "paint_red")
    blade = L([(0.027, 0.12), (0.027, 1.035), (0.018, 1.066), (0, 1.08)], G("neon_pink", 1.8), 8)
    done("tool_saber", [hilt, wrap, btn, blade])

    # staff ------------------------------------------------------------------
    gold = M("lyra_gold", 0.4)
    sh = C(0.028, 1.48, (0, 0, -0.6), gold, 6)
    ft = S(0.035, (0, 0, -0.585), m=gold, segs=6, rings=4)
    w1 = C(0.031, 0.14, (0, 0, -0.07), "lyra_white", 6)
    w2 = C(0.031, 0.05, (0, 0, 0.62), "lyra_white", 6)
    kn = S(0.05, (0, 0, 0.88), m=gold, segs=6, rings=4)
    ap = arc_pts(0, 1.1, 0.2, 120, 420, 9)
    cr = T([(x, 0, z) for x, z in ap], [0.01, 0.026, 0.036, 0.042, 0.046, 0.042, 0.036, 0.026, 0.01], gold, 5)
    cy_ = gem(0.095, 0.19, 0.16, (0, 0, 1.11), G("lyra_violet", 1.6), 4, rot=(0, 0, 45))
    done("tool_staff", [sh, ft, w1, w2, kn, cr, cy_])

    # shield -----------------------------------------------------------------
    face = L([(0, 0.075), (0.2, 0.06), (0.35, 0.03)], "wood_light", 16, rot=(90, 0, 0))
    paint(face, "cloth_red", lambda c: (c.x * c.z) > 0)
    rim = L([(0.34, 0.036), (0.4, 0.03), (0.4, 0.0), (0, 0.0)], iron, 16, rot=(90, 0, 0))
    boss = S(0.09, (0, -0.07, 0), (1, 0.6, 1), M("brass", 0.4), 8, 4)
    grip = B((0.16, 0.025, 0.045), (0, 0.012, 0), "hide")
    parts = [face, rim, boss, grip]
    done("tool_shield", parts)

    # basket -----------------------------------------------------------------
    body = L([(0, -0.45), (0.12, -0.45), (0.17, -0.36), (0.195, -0.22), (0.205, -0.2), (0.175, -0.2), (0.165, -0.235)], "thatch", 10)
    ins = L([(0.165, -0.235), (0, -0.235)], "bark_dark", 10)
    w1 = C(0.168, 0.03, (0, 0, -0.4), "wood", 10, r2=0.181, caps=False)
    w2 = C(0.187, 0.03, (0, 0, -0.31), "wood", 10, r2=0.196, caps=False)
    ap = arc_pts(0, -0.21, 0.19, 0, 180, 7)
    hd = T([(x, 0, -0.21 + (z + 0.21) * 1.03) for x, z in ap], 0.016, "wood", 4)
    done("tool_basket", [body, ins, w1, w2, hd])

    # torch ------------------------------------------------------------------
    st = C(0.022, 0.42, (0, 0, -0.12), wood, 6, r2=0.03)
    wr = C(0.045, 0.09, (0, 0, 0.27), "bark_dark", 7, r2=0.05)
    fl = L([(0, 0.33), (0.058, 0.36), (0.066, 0.4), (0.04, 0.445), (0, 0.48)], G("fire", 1.4), 7)
    core = L([(0, 0.35), (0.036, 0.37), (0.04, 0.395), (0.02, 0.43), (0, 0.45)], G("fire_core", 1.6), 6, loc=(0, -0.034, 0))
    done("tool_torch", [st, wr, fl, core])

    # brush ------------------------------------------------------------------
    hd = L([(0, -0.08), (0.02, -0.074), (0.027, 0.05), (0.032, 0.14), (0.027, 0.17)], "wood_light", 7)
    fe = C(0.034, 0.065, (0, 0, 0.165), steel, 7)
    b1 = L([(0.034, 0.23), (0.045, 0.265)], "fur_tan", 7)
    b2 = L([(0.045, 0.265), (0.03, 0.305), (0, 0.32)], "paint_red", 7)
    done("tool_brush", [hd, fe, b1, b2])

    # ladle ------------------------------------------------------------------
    hd = T([(0, 0.03, -0.08), (0, 0.03, 0.1), (0, 0.02, 0.27), (0, -0.01, 0.34)], [0.018, 0.016, 0.015, 0.015], wood, 5)
    bowl = L([(0, -0.085), (0.055, -0.066), (0.08, -0.025), (0.084, 0.0), (0.066, 0.0)], steel, 8)
    inner = L([(0.066, 0.0), (0.045, -0.035), (0.0, -0.05)], "stone_dark", 8)
    bw = grp([bowl, inner], (0, -0.05, 0.355), (40, 0, 0))
    done("tool_ladle", [hd, bw])

    # book -------------------------------------------------------------------
    cov = slab([(-0.125, -0.05), (0.125, -0.05), (0.125, -0.034), (-0.105, -0.034), (-0.105, 0.034), (0.125, 0.034),
                (0.125, 0.05), (-0.125, 0.05)], 0.35, "cloth_red", plane="xy", loc=(0, 0, 0.125))
    pg = B((0.215, 0.07, 0.32), (0.005, 0, 0.125), "lyra_white")
    em = B((0.08, 0.012, 0.08), (0.01, -0.052, 0.15), M("gold", 0.4), rot=(0, 45, 0))
    bd = B((0.03, 0.104, 0.354), (-0.085, 0, 0.125), M("gold", 0.4))
    done("tool_book", [cov, pg, em, bd])

    # tablet -----------------------------------------------------------------
    body = B((0.21, 0.03, 0.3), (0, 0, 0.1), "synth", bev=0.012)
    scr = B((0.175, 0.008, 0.25), (0, -0.014, 0.105), G("neon_cyan", 1.6))
    bars = [B((0.03, 0.006, hgt), (x, -0.018, 0.03 + hgt / 2), G("white", 2.0)) for x, hgt in [(-0.045, 0.06), (0, 0.11), (0.045, 0.16)]]
    done("tool_tablet", [body, scr] + bars)


# ================================================================ RESOURCES ==
def build_res():
    _cur[0] = "res"
    steel = M("steel", 0.35); gold = M("gold", 0.4)

    # food: leaf with red berries and a nut ----------------------------------
    leaf = slab([(-0.3, 0), (-0.17, 0.15), (0.03, 0.2), (0.2, 0.13), (0.31, 0), (0.2, -0.13), (0.03, -0.2), (-0.17, -0.15)],
                0.035, "leaf", 0.012, "xy", loc=(0, 0, 0.02))
    rib = B((0.5, 0.025, 0.02), (0, 0, 0.04), "leaf_dark")
    stem = B((0.1, 0.03, 0.03), (-0.33, 0, 0.025), "leaf_dark")
    lf = grp([leaf, rib, stem], rot=(0, 0, 25))
    b1 = S(0.085, (-0.1, -0.06, 0.12), m=M("berry", 0.4), segs=7, rings=5)
    b2 = S(0.08, (0.04, -0.12, 0.115), m=M("berry", 0.4), segs=7, rings=5)
    b3 = S(0.075, (-0.02, -0.04, 0.22), m=M("berry", 0.4), segs=7, rings=5)
    nut = L([(0, 0.03), (0.06, 0.06), (0.08, 0.13), (0.07, 0.19)], "fur_tan", 7, loc=(0.13, 0.07, 0))
    cap = L([(0.085, 0.18), (0.08, 0.23), (0.04, 0.27), (0, 0.275)], "bark_dark", 7, loc=(0.13, 0.07, 0))
    item("res_food", [lf, b1, b2, b3, nut, cap])

    # meat: drumstick ---------------------------------------------------------
    meat = L([(0, 0), (0.11, 0.025), (0.17, 0.13), (0.16, 0.25), (0.09, 0.35), (0.045, 0.39), (0, 0.395)], "#c0562c", 8)
    paint(meat, "#e08850", lambda c: c.z > 0.3)
    bone = C(0.035, 0.2, (0, 0, 0.37), "bone", 6)
    k1 = S(0.055, (0.035, 0, 0.58), m="bone", segs=6, rings=4)
    k2 = S(0.055, (-0.035, 0, 0.58), m="bone", segs=6, rings=4)
    d = grp([meat, bone, k1, k2], rot=(0, 55, 0))
    item("res_meat", [d], spin=20)

    # wood: three stacked logs -----------------------------------------------
    parts = []
    for (x, z, ln, dy) in [(-0.118, 0.115, 0.46, 0.0), (0.118, 0.115, 0.44, 0.02), (0, 0.315, 0.42, -0.01)]:
        parts.append(CY(0.115, ln, (x, dy, z), "bark", 8))
        parts.append(CY(0.088, ln + 0.012, (x, dy, z), "wood_light", 8))
        parts.append(CY(0.04, ln + 0.02, (x, dy, z), "wood", 6))
    item("res_wood", parts, spin=25)

    # stone: two grey blocks ---------------------------------------------------
    a = B((0.34, 0.28, 0.22), (-0.03, 0.0, 0.11), "stone", rot=(0, 0, 8), bev=0.035)
    b = B((0.24, 0.2, 0.17), (0.07, -0.02, 0.3), "stone_light", rot=(0, 6, -22), bev=0.03)
    item("res_stone", [a, b])

    # fiber: tied green-gold bundle -------------------------------------------
    parts = []
    cols = ["leaf", "leaf_light", "thatch", "leaf", "#c9c24a", "leaf_light", "leaf_dark"]
    offs = [(0, 0)] + [(0.062 * math.cos(math.radians(a)), 0.062 * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    for i, (oy, oz) in enumerate(offs):
        ln = 0.5 + 0.06 * ((i * 37) % 5 - 2) / 2
        dx = 0.02 * ((i * 53) % 5 - 2)
        parts.append(CX(0.036, ln, (dx, oy, oz + 0.1), cols[i], 6))
        parts.append(CX(0.03, 0.07, (dx + ln / 2 + 0.02, oy * 1.25, oz * 1.25 + 0.1), "thatch", 5, r2=0.045))
    parts.append(CX(0.105, 0.05, (-0.09, 0, 0.1), "rope", 8, caps=False))
    parts.append(CX(0.105, 0.05, (0.08, 0, 0.1), "rope", 8, caps=False))
    item("res_fiber", parts, spin=25)

    # hide: rolled brown pelt ---------------------------------------------------
    roll = CX(0.14, 0.4, (0, 0, 0.14), "fur_brown", 10)
    e1 = CX(0.11, 0.412, (0, 0, 0.14), "hide", 10)
    e2 = CX(0.055, 0.424, (0, 0, 0.14), "fur_brown", 8)
    st = CX(0.148, 0.05, (0, 0, 0.14), "bark_dark", 10, caps=False)
    flap = B((0.4, 0.2, 0.035), (0, -0.16, 0.018), "fur_brown", bev=0.012)
    fl2 = B((0.34, 0.14, 0.01), (0, -0.14, 0.04), "hide")
    item("res_hide", [roll, e1, e2, st, flap, fl2], spin=20)

    # bone: crossed bones -----------------------------------------------------
    parts = []
    for sgn in (1, -1):
        sh = C(0.036, 0.44, (0, 0, -0.22), "bone", 6, caps=False)
        ks = [S(0.058, (dx, 0, dz), m="bone", segs=6, rings=4) for dx in (-0.038, 0.038) for dz in (-0.235, 0.235)]
        parts.append(grp([sh] + ks, loc=(0, 0.035 * sgn, 0.26), rot=(0, 42 * sgn, 0)))
    item("res_bone", parts, lean=18)

    # clay: two orange bricks ---------------------------------------------------
    a = B((0.36, 0.18, 0.12), (0, 0, 0.06), "clay", bev=0.018)
    b = B((0.36, 0.18, 0.12), (0.02, -0.01, 0.18), "#dd7f4c", rot=(0, 0, 28), bev=0.018)
    item("res_clay", [a, b], spin=10)

    # ore: rock with copper nuggets --------------------------------------------
    rk = rock(0.2, (0, 0, 0.14), (1.15, 1.0, 0.8), "stone_dark", seed=3)
    cu = M("ore_copper", 0.35)
    ns = [rock(0.075, (-0.1, -0.13, 0.2), m=cu, seed=1, sub=1), rock(0.085, (0.1, -0.08, 0.27), m=cu, seed=2, sub=1),
          rock(0.06, (0.0, 0.03, 0.31), m=cu, seed=5, sub=1), rock(0.06, (0.17, 0.08, 0.12), m=cu, seed=4, sub=1),
          rock(0.055, (0.03, -0.19, 0.08), m=cu, seed=6, sub=1)]
    item("res_ore", [rk] + ns)

    # metal: stacked silver ingots ---------------------------------------------
    sil = M("#aab4c0", 0.3)
    a = pyramid("i", 0.19, 0.4, 0.1, (-0.105, 0, 0), sil, top=0.7)
    b = pyramid("i", 0.19, 0.4, 0.1, (0.105, 0, 0), sil, top=0.7)
    c = pyramid("i", 0.19, 0.4, 0.1, (0, 0, 0.1), M("#c2ccd6", 0.3), top=0.7, rot=(0, 0, 6))
    item("res_metal", [a, b, c], spin=25)

    # coal: black lumps -----------------------------------------------------------
    co = M("coal", 0.3)
    parts = [rock(0.15, (-0.09, 0.02, 0.11), (1, 1, 0.85), co, 2), rock(0.13, (0.12, 0.0, 0.1), (1, 1, 0.9), co, 5),
             rock(0.11, (0.02, -0.01, 0.25), m=co, seed=8), rock(0.07, (0.02, -0.16, 0.06), m=M("#44444e", 0.3), seed=1, sub=1)]
    item("res_coal", parts)

    # oil: dark barrel with a drip ------------------------------------------------
    brl = L([(0, 0), (0.15, 0), (0.16, 0.02), (0.16, 0.4), (0.15, 0.42), (0.132, 0.42), (0.132, 0.405)], "#4a6a94", 10)
    top = L([(0.132, 0.408), (0, 0.408)], M("oil", 0.15), 10)
    r1 = C(0.17, 0.035, (0, 0, 0.12), "#86a4c8", 10, caps=False)
    r2 = C(0.17, 0.035, (0, 0, 0.27), "#86a4c8", 10, caps=False)
    dr = T([(0, -0.12, 0.425), (0, -0.168, 0.415), (0, -0.172, 0.3), (0, -0.172, 0.21)], [0.06, 0.06, 0.05, 0.04], M("oil", 0.15), 5)
    dp = S(0.06, (0, -0.176, 0.185), (1, 0.8, 1.25), M("oil", 0.15), 6, 4)
    pd = S(0.12, (0.02, -0.22, 0.0), (1, 0.75, 0.12), M("oil", 0.15), 8, 3)
    item("res_oil", [brl, top, r1, r2, dr, dp, pd])

    # crystal: cyan glowing shard --------------------------------------------------
    cm = G("#5fd4ff", 0.6)

    def shard(h, r, loc, rot):
        return L([(0, 0), (r * 0.85, h * 0.08), (r, h * 0.68), (0, h)], cm, 6, loc, rot, flat=True)
    parts = [shard(0.56, 0.11, (0, 0, 0), (0, 8, 0)), shard(0.36, 0.085, (0.1, -0.03, 0), (10, 38, 0)),
             shard(0.3, 0.075, (-0.09, -0.04, 0), (14, -36, 0)), shard(0.22, 0.06, (0.0, -0.1, 0), (40, 5, 0))]
    item("res_crystal", parts)

    # energy: yellow glowing power cell -------------------------------------------
    body = C(0.135, 0.3, (0, 0, 0.08), G("paint_yellow", 1.2), 10)
    c1 = C(0.15, 0.09, (0, 0, 0), "synth_light", 10)
    c2 = C(0.15, 0.08, (0, 0, 0.37), "synth_light", 10)
    tm = C(0.065, 0.05, (0, 0, 0.45), steel, 8)
    bolt = slab([(0.025, 0.36), (-0.065, 0.215), (-0.008, 0.215), (-0.03, 0.1), (0.065, 0.25), (0.008, 0.25)], 0.024, "synth",
                loc=(0, -0.133, 0))
    item("res_energy", [body, c1, c2, tm, bolt])

    # data: dark chip with neon green traces ----------------------------------------
    chip = B((0.36, 0.36, 0.07), (0, 0, 0), "synth", bev=0.02)
    parts = [chip]
    for i in (-1, 0, 1):
        parts.append(B((0.06, 0.05, 0.03), (i * 0.11, 0.2, -0.01), steel))
        parts.append(B((0.06, 0.05, 0.03), (i * 0.11, -0.2, -0.01), steel))
        parts.append(B((0.05, 0.06, 0.03), (0.2, i * 0.11, -0.01), steel))
        parts.append(B((0.05, 0.06, 0.03), (-0.2, i * 0.11, -0.01), steel))
    ng = G("neon_green", 1.3)
    parts.append(B((0.15, 0.15, 0.03), (0, 0, 0.035), ng))
    for (sx, sy, px, py) in [(0.025, 0.09, 0, 0.115), (0.025, 0.09, 0, -0.115), (0.09, 0.025, 0.115, 0), (0.09, 0.025, -0.115, 0)]:
        parts.append(B((sx, sy, 0.016), (px, py, 0.036), ng))
    g = grp(parts, rot=(62, 0, 0))
    item("res_data", [g])

    # aether: violet glowing orb in a gold cradle -------------------------------------
    orb = S(0.15, (0, 0, 0.32), m=G("#a070ff", 0.7), segs=10, rings=6)
    base = L([(0, 0), (0.13, 0), (0.14, 0.03), (0.06, 0.07), (0.045, 0.13), (0, 0.13)], gold, 8)
    parts = [orb, base]
    for i in range(3):
        a = math.radians(90 + i * 120)
        c_, s_ = math.cos(a), math.sin(a)
        parts.append(T([(0.03 * c_, 0.03 * s_, 0.1), (0.17 * c_, 0.17 * s_, 0.2), (0.19 * c_, 0.19 * s_, 0.34), (0.13 * c_, 0.13 * s_, 0.45)],
                       [0.032, 0.03, 0.026, 0.012], gold, 4))
    item("res_aether", parts)

    # knowledge: rolled scroll with a red ribbon ---------------------------------------
    roll = CX(0.085, 0.4, (0, 0, 0.1), "#f4e4b4", 9)
    e1 = CX(0.06, 0.41, (0, 0, 0.1), "#d9c088", 8)
    rod = CX(0.03, 0.5, (0, 0, 0.1), "wood_dark", 6)
    k1 = S(0.045, (0.26, 0, 0.1), m="wood_dark", segs=6, rings=4)
    k2 = S(0.045, (-0.26, 0, 0.1), m="wood_dark", segs=6, rings=4)
    rb = CX(0.093, 0.07, (0, 0, 0.1), "paint_red", 9, caps=False)
    seal = CY(0.05, 0.03, (0, -0.092, 0.1), "paint_red", 7)
    t1 = slab([(-0.03, 0), (0.03, 0), (0.05, -0.16), (0.02, -0.13), (-0.01, -0.16)], 0.016, "paint_red", plane="xy", loc=(0.03, -0.08, 0.008), rot=(0, 0, 18))
    t2 = slab([(-0.03, 0), (0.03, 0), (0.01, -0.15), (-0.02, -0.12), (-0.05, -0.15)], 0.016, "paint_red", plane="xy", loc=(-0.03, -0.08, 0.008), rot=(0, 0, -18))
    g = grp([roll, e1, rod, k1, k2, rb, seal, t1, t2], rot=(0, -14, 0))
    item("res_knowledge", [g], spin=22)

    # culture: painted mask -----------------------------------------------------------------
    face = S(0.2, (0, 0, 0.26), (0.9, 0.32, 1.2), "paint_red", 8, 6)
    ey = []
    for sx in (1, -1):
        ey.append(S(0.066, (0.075 * sx, -0.045, 0.3), (1.15, 0.5, 0.9), "white", 6, 4))
        ey.append(S(0.036, (0.075 * sx, -0.068, 0.3), (1.15, 0.5, 0.9), "black", 6, 4))
        ey.append(B((0.13, 0.035, 0.035), (0.075 * sx, -0.05, 0.39), "paint_yellow", rot=(0, 16 * sx, 0)))
    nose = B((0.045, 0.05, 0.1), (0, -0.06, 0.22), "paint_yellow")
    mouth = B((0.17, 0.04, 0.055), (0, -0.045, 0.12), "white")
    fs = []
    for (ang, col) in [(-30, "paint_green"), (0, "paint_yellow"), (30, "paint_blue")]:
        fs.append(slab([(0, 0), (0.05, 0.06), (0.045, 0.17), (0, 0.23), (-0.045, 0.17), (-0.05, 0.06)], 0.025, col,
                       loc=(math.sin(math.radians(ang)) * 0.17, 0.02, 0.26 + math.cos(math.radians(ang)) * 0.2), rot=(0, ang, 0)))
    item("res_culture", [face, nose, mouth] + ey + fs, lean=10)

    # meal: steaming bowl ----------------------------------------------------------------------
    bowl = L([(0, 0), (0.1, 0), (0.12, 0.03), (0.2, 0.15), (0.215, 0.18), (0.185, 0.18), (0.175, 0.16)], "cloth_blue", 10)
    paint(bowl, "white", lambda c: c.z > 0.16)
    soup = L([(0.175, 0.16), (0.09, 0.19), (0, 0.2)], "#f0a43c", 10)
    l1 = S(0.045, (-0.06, -0.03, 0.2), m="berry", segs=6, rings=4)
    l2 = S(0.04, (0.07, 0.02, 0.195), m="leaf", segs=6, rings=4)
    l3 = S(0.04, (0.0, 0.08, 0.2), m="fur_white", segs=6, rings=4)
    st = []
    for x, y, h0 in [(-0.07, 0.03, 0.27), (0.06, 0.0, 0.3)]:
        st.append(T([(x, y, h0), (x + 0.035, y, h0 + 0.07), (x - 0.035, y, h0 + 0.14), (x + 0.02, y, h0 + 0.22)],
                    [0.014, 0.026, 0.026, 0.008], "white", 4))
    item("res_meal", [bowl, soup, l1, l2, l3] + st)

    # gear: small round shield over a short sword --------------------------------------------------
    bl = slab([(-0.04, 0.02), (-0.04, 0.47), (0, 0.56), (0.04, 0.47), (0.04, 0.02)], 0.03, steel, 0.012)
    gd = B((0.2, 0.04, 0.04), (0, 0, 0.0), gold, bev=0.01)
    gp = C(0.022, 0.12, (0, 0, -0.13), "bark_dark", 6)
    pm = S(0.035, (0, 0, -0.15), m=gold, segs=6, rings=4)
    sw = grp([bl, gd, gp, pm], loc=(-0.142, 0.05, 0.039), rot=(0, 38, 0))
    face = L([(0, 0.05), (0.1, 0.04), (0.17, 0.02)], "wood_light", 12, loc=(0, 0, 0.22), rot=(90, 0, 0))
    paint(face, "paint_blue", lambda c: (c.x * (c.z - 0.22)) > 0)
    rim = L([(0.165, 0.025), (0.2, 0.02), (0.2, 0.0), (0, 0.0)], M("iron", 0.5), 12, loc=(0, 0, 0.22), rot=(90, 0, 0))
    boss = S(0.055, (0, -0.045, 0.22), (1, 0.6, 1), M("brass", 0.4), 6, 4)
    item("res_gear", [sw, face, rim, boss], lean=12)


# ==================================================================== ICONS ==
def build_icons():
    _cur[0] = "icons"
    SZ = 0.5
    steel = M("steel", 0.35); gold = M("gold", 0.4); iron = M("iron", 0.5)

    def icon(mid, parts, lean=0.0, spin=0.0):
        return item(mid, parts, SZ, lean, 0.85, spin)

    # gather: open hand-basket with berries ----------------------------------
    bk = L([(0, 0), (0.14, 0), (0.21, 0.15), (0.235, 0.21), (0.2, 0.21), (0.19, 0.18)], "thatch", 10)
    wv = C(0.178, 0.04, (0, 0, 0.07), "wood", 10, r2=0.197, caps=False)
    fill = L([(0.19, 0.18), (0, 0.2)], "berry", 10)
    bs = [S(0.07, (x, y, z), m=M(c, 0.4), segs=6, rings=4) for (x, y, z, c) in
          [(-0.09, -0.05, 0.22, "berry"), (0.08, -0.07, 0.22, "berry"), (0.02, 0.08, 0.23, "berry"), (0.0, -0.02, 0.29, "berry")]]
    lf = slab([(0, 0), (0.05, 0.04), (0.04, 0.12), (0, 0.15), (-0.04, 0.12), (-0.05, 0.04)], 0.02, "leaf", loc=(-0.1, 0.06, 0.2), rot=(-30, -40, 0))
    ap = arc_pts(0, 0.2, 0.21, 0, 180, 7)
    hd = T([(x, 0, 0.2 + (z - 0.2) * 1.15) for x, z in ap], 0.022, "wood", 4)
    icon("icon_gather", [bk, wv, fill, lf, hd] + bs)

    # build: hammer crossed over a plank --------------------------------------
    pl = B((0.13, 0.04, 0.62), (0, 0, 0), "wood_light", bev=0.01)
    n1 = B((0.03, 0.05, 0.03), (0, 0, 0.24), "wood_dark")
    n2 = B((0.03, 0.05, 0.03), (0, 0, -0.24), "wood_dark")
    plank = grp([pl, n1, n2], loc=(0, 0.035, 0.28), rot=(0, 42, 0))
    hh = B((0.05, 0.045, 0.56), (0, 0, 0), "wood", bev=0.012)
    hd = B((0.24, 0.1, 0.13), (0, 0, 0.24), iron, bev=0.025)
    ham = grp([hh, hd], loc=(0, -0.035, 0.28), rot=(0, -42, 0))
    icon("icon_build", [plank, ham], lean=10)

    # guard: kite shield with a star ------------------------------------------
    kp = [(-0.21, 0.5), (0, 0.55), (0.21, 0.5), (0.21, 0.28), (0.13, 0.1), (0, 0), (-0.13, 0.1), (-0.21, 0.28)]
    rim = slab(kp, 0.07, steel, 0.02)
    fc = slab([tuple(v) for v in _inset(kp, 0.04)], 0.1, "paint_blue", 0.025)
    st = slab(star_pts(0.125, 0.052, cz=0.31), 0.04, gold, 0.012, loc=(0, -0.05, 0))
    icon("icon_guard", [rim, fc, st], lean=10)

    # hunt: crossed spear and bone club ----------------------------------------
    sh = C(0.022, 0.56, (0, 0, -0.3), "wood", 6)
    tp = slab([(0, 0.36), (0.065, 0.24), (0.045, 0.17), (0, 0.14), (-0.045, 0.17), (-0.065, 0.24)], 0.04, "stone_light", 0.016)
    la = C(0.032, 0.05, (0, 0, 0.12), "cloth_red", 6)
    spear = grp([sh, tp, la], loc=(0, 0.035, 0.3), rot=(0, 40, 0))
    bn = C(0.03, 0.5, (0, 0, -0.26), "bone", 6, r2=0.05)
    k1 = S(0.07, (0.045, 0, 0.26), m="bone", segs=6, rings=4)
    k2 = S(0.07, (-0.045, 0, 0.26), m="bone", segs=6, rings=4)
    k3 = S(0.045, (0, 0, -0.27), m="bone", segs=6, rings=4)
    wr = C(0.038, 0.09, (0, 0, -0.2), "hide", 6, caps=False)
    club = grp([bn, k1, k2, k3, wr], loc=(0, -0.035, 0.3), rot=(0, -40, 0))
    icon("icon_hunt", [spear, club], lean=10)

    # study: light bulb ---------------------------------------------------------
    gl = L([(0, 0.6), (0.1, 0.575), (0.17, 0.49), (0.185, 0.4), (0.15, 0.29), (0.095, 0.21), (0.09, 0.16)], G("#ffe24a", 1.1), 10)
    bs = C(0.092, 0.12, (0, 0, 0.045), steel, 8)
    r1 = C(0.102, 0.025, (0, 0, 0.065), "hull_dark", 8)
    r2 = C(0.102, 0.025, (0, 0, 0.12), "hull_dark", 8)
    tp = C(0.05, 0.05, (0, 0, 0), "synth", 6, r2=0.07)
    icon("icon_study", [gl, bs, r1, r2, tp])

    # cook: cooking pot over flames ---------------------------------------------
    dk = M("#3d434f", 0.5)
    pot = L([(0, 0.15), (0.14, 0.16), (0.215, 0.25), (0.22, 0.36), (0.195, 0.42), (0.22, 0.445), (0.18, 0.445), (0.17, 0.42)], dk, 10)
    stew = L([(0.17, 0.425), (0, 0.44)], "#8fd94a", 10)
    hl = CX(0.03, 0.5, (0, 0, 0.36), dk, 5)
    fl = []
    for (x, y, k) in [(-0.15, -0.02, 1.0), (0.15, -0.02, 0.95), (0, -0.13, 1.1), (0.02, 0.14, 0.9)]:
        fl.append(L([(0, 0), (0.06, 0.03), (0.065, 0.09), (0.03, 0.17), (0, 0.23)], G("fire", 1.3), 6, loc=(x, y, 0), scale=(k, k, k)))
    fl.append(L([(0, 0), (0.04, 0.02), (0.045, 0.06), (0.02, 0.11), (0, 0.15)], G("fire_core", 1.5), 5, loc=(0, -0.17, 0)))
    lg = CX(0.035, 0.44, (0, 0.03, 0.035), "bark_dark", 5)
    icon("icon_cook", [pot, stew, hl, lg] + fl)

    # art: painter's palette with brush --------------------------------------------
    pp = []
    for i in range(14):
        a = 2 * math.pi * i / 14
        r = 1.0
        if i in (10, 11):
            r = 0.72 if i == 11 else 0.86
        pp.append((0.28 * r * math.cos(a), 0.3 + 0.22 * r * math.sin(a)))
    pal = slab(pp, 0.05, "wood_light", 0.015)
    hole = CY(0.04, 0.054, (0.08, 0, 0.2), "bark_dark", 7)
    dabs = [S(0.05, (x, -0.025, z), (1, 0.5, 1), M(c, 0.4), 5, 3) for (x, z, c) in
            [(-0.19, 0.3, "paint_red"), (-0.14, 0.41, "paint_yellow"), (-0.02, 0.45, "paint_green"), (0.11, 0.42, "paint_blue"),
             (0.19, 0.33, "white")]]
    bh = C(0.02, 0.4, (0, 0, -0.2), "wood_dark", 6)
    bf = C(0.026, 0.07, (0, 0, 0.2), steel, 6)
    bt = L([(0.026, 0.27), (0.036, 0.31), (0, 0.38)], "paint_red", 6)
    br = grp([bh, bf, bt], loc=(0.1, -0.05, 0.27), rot=(0, 40, 0))
    icon("icon_art", [pal, hole, br] + dabs, lean=30)

    # craft: anvil with hammer -------------------------------------------------------
    an = slab([(-0.17, 0), (0.17, 0), (0.17, 0.07), (0.08, 0.11), (0.07, 0.2), (0.17, 0.25), (0.17, 0.35), (-0.15, 0.35), (-0.33, 0.31),
               (-0.15, 0.24), (-0.07, 0.2), (-0.08, 0.11), (-0.17, 0.07)], 0.22, M("#4a5364", 0.5), 0.035)
    hh = C(0.024, 0.36, (0, 0, -0.36), "wood", 6)
    hd = B((0.2, 0.11, 0.11), (0, 0, 0.02), steel, bev=0.02)
    ham = grp([hh, hd], loc=(0.0, 0, 0.47), rot=(0, -118, 0))
    icon("icon_craft", [an, ham])

    # evolve: double helix ----------------------------------------------------------
    n = 10
    A, Bp = [], []
    for i in range(n + 1):
        a = i / n * 1.5 * 2 * math.pi
        z = 0.04 + 0.56 * i / n
        A.append((0.15 * math.cos(a), 0.15 * math.sin(a), z))
        Bp.append((-0.15 * math.cos(a), -0.15 * math.sin(a), z))
    parts = [T(A, 0.045, "paint_blue", 5), T(Bp, 0.045, "berry", 5)]
    for i in range(1, n):
        parts.append(T([A[i], Bp[i]], 0.018, "white", 4, False))
    icon("icon_evolve", parts)

    # hero: gold crown ------------------------------------------------------------------
    npt = 6
    bm = bmesh.new()
    ro, ri = 0.2, 0.165
    ob_, ot_, it_, ib_ = [], [], [], []
    for i in range(npt * 2):
        a = 2 * math.pi * i / (npt * 2) - math.pi / 2
        c_, s_ = math.cos(a), math.sin(a)
        h = 0.34 if i % 2 == 0 else 0.18
        fl_ = 1.18 if i % 2 == 0 else 1.06
        ob_.append(bm.verts.new((ro * c_, ro * s_, 0)))
        ot_.append(bm.verts.new((ro * fl_ * c_, ro * fl_ * s_, h)))
        it_.append(bm.verts.new((ri * fl_ * c_, ri * fl_ * s_, h)))
        ib_.append(bm.verts.new((ri * c_, ri * s_, 0)))
    for i in range(npt * 2):
        j = (i + 1) % (npt * 2)
        bm.faces.new((ob_[i], ob_[j], ot_[j], ot_[i]))
        bm.faces.new((ot_[i], ot_[j], it_[j], it_[i]))
        bm.faces.new((it_[i], it_[j], ib_[j], ib_[i]))
        bm.faces.new((ib_[i], ib_[j], ob_[j], ob_[i]))
    cr = wo._finish("crown", bm, gold, False)
    band = C(0.21, 0.07, (0, 0, 0), M("#e0a020", 0.4), 12, r2=0.215, caps=False)
    parts = [cr, band]
    for i in range(npt):
        a = 2 * math.pi * i / npt - math.pi / 2
        parts.append(ico("b", 0.04, (0.215 * math.cos(a), 0.215 * math.sin(a), 0.36), m=gold, sub=1))
    for i, col in zip((-1, 0, 1), ("paint_blue", "paint_red", "paint_blue")):
        a = -math.pi / 2 + i * math.pi / 3
        parts.append(gem(0.04, 0.045, 0.045, (0.215 * math.cos(a), 0.215 * math.sin(a), 0.045), M(col, 0.3), 4))
    cush = L([(0.17, 0.1), (0.13, 0.2), (0, 0.25)], "cloth_red", 12)
    parts.append(cush)
    icon("icon_hero", parts)

    # explore: compass --------------------------------------------------------------------
    brass = M("brass", 0.4)
    case = CY(0.24, 0.09, (0, 0, 0.26), brass, 14)
    face = CY(0.195, 0.1, (0, 0, 0.26), "lyra_white", 14)
    nd1 = slab([(-0.045, 0), (0.045, 0), (0, 0.17)], 0.03, "paint_red")
    nd2 = slab([(-0.045, 0), (0.045, 0), (0, -0.17)], 0.03, "synth")
    nd = grp([nd1, nd2], loc=(0, -0.055, 0.26), rot=(0, 35, 0))
    pin = S(0.03, (0, -0.07, 0.26), m=brass, segs=6, rings=4)
    tk = [B((0.03, 0.02, 0.03), (0.16 * math.cos(a), -0.052, 0.26 + 0.16 * math.sin(a)), "synth") for a in
          [0, math.pi / 2, math.pi, 3 * math.pi / 2]]
    lp = torus("lp", 0.05, 0.02, (0, 0, 0.545), brass, (90, 0, 0), 8, 4)
    icon("icon_explore", [case, face, nd, pin, lp] + tk, lean=22)

    # board: anchor ---------------------------------------------------------------------------
    an = M("#44566e", 0.5)
    shk = C(0.032, 0.44, (0, 0, 0.08), an, 6)
    stk = CX(0.028, 0.28, (0, 0, 0.46), an, 6)
    rg = torus("rg", 0.055, 0.022, (0, 0, 0.58), an, (90, 0, 0), 8, 4)
    ap = arc_pts(0, 0.27, 0.23, 195, 345, 7)
    arm = T([(x, 0, z) for x, z in ap], [0.02, 0.034, 0.038, 0.042, 0.038, 0.034, 0.02], an, 5)
    f1 = slab([(0, 0.13), (0.07, 0), (0, 0.035), (-0.07, 0)], 0.045, an, 0.012, loc=(ap[0][0], 0, ap[0][1] - 0.02), rot=(0, 15, 0))
    f2 = slab([(0, 0.13), (0.07, 0), (0, 0.035), (-0.07, 0)], 0.045, an, 0.012, loc=(ap[-1][0], 0, ap[-1][1] - 0.02), rot=(0, -15, 0))
    icon("icon_board", [shk, stk, rg, arm, f1, f2])

    # launch: small rocket ------------------------------------------------------------------------
    bd = L([(0, 0.66), (0.055, 0.58), (0.11, 0.44), (0.115, 0.22), (0.085, 0.13), (0, 0.13)], "white", 8)
    paint(bd, "paint_red", lambda c: c.z > 0.46)
    fins = [slab([(0.095, 0.34), (0.22, 0.13), (0.22, 0.04), (0.09, 0.15)], 0.035, "paint_red", 0.008, rot=(0, 0, a)) for a in (0, 120, 240)]
    for f in fins:
        xform(f, rot=(0, 0, -90))
    wn = S(0.045, (0, -0.105, 0.38), (1, 0.45, 1), M("water", 0.3), 6, 4)
    wr = CY(0.058, 0.03, (0, -0.098, 0.38), steel, 7)
    fl = L([(0.07, 0.13), (0.05, 0.05), (0, 0)], G("fire", 1.3), 6)
    icon("icon_launch", [bd, wn, wr, fl] + fins)

    # rally: red pennant flag on a pole ---------------------------------------------------------------
    pole = C(0.024, 0.62, (-0.15, 0, 0), "wood", 6)
    ball = S(0.042, (-0.15, 0, 0.63), m=gold, segs=6, rings=4)
    pen = slab([(-0.13, 0.6), (0.05, 0.56), (0.27, 0.47), (0.05, 0.4), (-0.13, 0.34)], 0.035, "paint_red", 0.01)
    base = L([(0.11, 0), (0.09, 0.04), (0, 0.06)], "stone", 7, loc=(-0.15, 0, 0))
    icon("icon_rally", [pole, ball, pen, base])

    # pop: simple bust --------------------------------------------------------------------------------
    hd = S(0.135, (0, 0, 0.43), m="skin_a", segs=10, rings=6)
    sh = L([(0, 0), (0.23, 0), (0.23, 0.13), (0.18, 0.23), (0.08, 0.285), (0, 0.29)], "cloth_blue", 10, scale=(1, 0.62, 1))
    icon("icon_pop", [hd, sh])

    # skull ---------------------------------------------------------------------------------------------
    cr = S(0.21, (0, 0, 0.33), (1, 0.95, 0.92), "bone", 10, 6)
    jw = B((0.23, 0.2, 0.16), (0, -0.03, 0.11), "bone", bev=0.035)
    e1 = S(0.065, (0.085, -0.165, 0.31), (1, 0.55, 1.1), "eye_dark", 6, 4)
    e2 = S(0.065, (-0.085, -0.165, 0.31), (1, 0.55, 1.1), "eye_dark", 6, 4)
    ns = slab([(0, 0.255), (0.03, 0.2), (-0.03, 0.2)], 0.04, "eye_dark", loc=(0, -0.172, 0))
    th = [B((0.014, 0.02, 0.07), (x, -0.125, 0.09), "eye_dark") for x in (-0.055, 0, 0.055)]
    icon("icon_skull", [cr, jw, e1, e2, ns] + th)

    # star ------------------------------------------------------------------------------------------------
    icon("icon_star", [slab(star_pts(0.28, 0.125, cz=0.28), 0.14, M("paint_yellow", 0.5), 0.045)], lean=8)

    # heart -----------------------------------------------------------------------------------------------
    hp = []
    for i in range(18):
        t = 2 * math.pi * i / 18
        hp.append((16 * math.sin(t) ** 3 / 60.0, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 60.0 + 0.3))
    icon("icon_heart", [slab(hp, 0.16, M("paint_red", 0.5), 0.03)], lean=8)

    # home: tiny house -----------------------------------------------------------------------------------
    wl = B((0.38, 0.32, 0.24), (0, 0, 0.12), "plaster", bev=0.012)
    rf = prism("rf", 0.38, 0.32, 0.22, (0, 0, 0.235), _m("roof_red"), overhang=0.045)
    dr = B((0.1, 0.03, 0.15), (-0.07, -0.16, 0.075), "wood_dark")
    wn = B((0.09, 0.03, 0.09), (0.09, -0.16, 0.14), G("fire_core", 1.0))
    ch = B((0.07, 0.07, 0.16), (0.1, 0.06, 0.4), "brick")
    icon("icon_home", [wl, rf, dr, wn, ch], spin=-12)

    # upgrade: chunky green up-arrow ----------------------------------------------------------------------
    icon("icon_upgrade", [slab([(0, 0.58), (0.27, 0.3), (0.12, 0.3), (0.12, 0), (-0.12, 0), (-0.12, 0.3), (-0.27, 0.3)], 0.16,
                               M("paint_green", 0.5), 0.045)], lean=8)

    # demolish: pickaxe over rubble --------------------------------------------------------------------------
    rb = [rock(0.15, (-0.12, 0.03, 0.1), (1, 1, 0.8), "stone", 2), rock(0.12, (0.13, 0.04, 0.08), (1, 1, 0.8), "stone_dark", 4),
          rock(0.085, (0.02, -0.1, 0.06), m="stone_light", seed=7, sub=1), B((0.12, 0.07, 0.06), (-0.13, -0.13, 0.03), "brick", rot=(0, 0, 30))]
    ph = C(0.024, 0.52, (0, 0, -0.26), "wood", 6)
    pk = T([(-0.25, 0, 0.14), (-0.13, 0, 0.23), (0, 0, 0.26), (0.13, 0, 0.23), (0.25, 0, 0.14)], [0.008, 0.032, 0.04, 0.032, 0.008], iron, 5)
    pick = grp([ph, pk], loc=(0.02, -0.02, 0.36), rot=(0, 35, 0))
    icon("icon_demolish", rb + [pick])

    # swim: wave ------------------------------------------------------------------------------------------------
    wv = slab([(-0.3, 0), (0.3, 0), (0.3, 0.08), (0.24, 0.16), (0.17, 0.28), (0.13, 0.4), (0.03, 0.5), (-0.1, 0.54), (-0.22, 0.5),
               (-0.3, 0.4), (-0.3, 0.3), (-0.24, 0.36), (-0.15, 0.38), (-0.08, 0.32), (-0.07, 0.22), (-0.13, 0.13), (-0.22, 0.09),
               (-0.3, 0.08)], 0.14, "#2a9fe6", 0.03, loc=(0, 0.04, 0))
    cr = slab([(0.03, 0.5), (-0.1, 0.54), (-0.22, 0.5), (-0.3, 0.4), (-0.3, 0.3), (-0.24, 0.36), (-0.2, 0.43), (-0.1, 0.47), (0.0, 0.45)],
              0.17, "white", 0.03, loc=(0, 0.04, 0))
    fr = slab([(-0.3, 0), (0.3, 0), (0.3, 0.07), (0.2, 0.14), (0.1, 0.08), (0.0, 0.14), (-0.1, 0.08), (-0.2, 0.14), (-0.3, 0.07)],
              0.1, "#8fdcf6", 0.025, loc=(0, -0.08, 0))
    icon("icon_swim", [wv, cr, fr])

    # climb: ladder -----------------------------------------------------------------------------------------------
    parts = [B((0.06, 0.06, 0.62), (sx * 0.15, 0, 0.31), "wood", bev=0.012) for sx in (-1, 1)]
    parts += [B((0.3, 0.045, 0.05), (0, 0, z), "wood_light") for z in (0.1, 0.24, 0.38, 0.52)]
    icon("icon_climb", parts, lean=14, spin=-10)

    # fish: fish on a hook -------------------------------------------------------------------------------------------
    fb = S(0.13, (0, 0, 0), (1.75, 0.6, 1.0), "#3f9be0", 8, 6)
    paint(fb, "#cfeeff", lambda c: c.z < -0.045)
    tl = slab([(-0.18, 0), (-0.38, 0.15), (-0.32, 0), (-0.38, -0.15)], 0.035, "#2a6fc0", 0.008)
    df = slab([(-0.1, 0.1), (0.06, 0.115), (-0.16, 0.24)], 0.03, "#2a6fc0")
    ey = [S(0.038, (0.12, sy * 0.058, 0.03), m="white", segs=6, rings=4) for sy in (-1, 1)]
    pu = [S(0.02, (0.128, sy * 0.088, 0.03), m="black", segs=5, rings=3) for sy in (-1, 1)]
    ang = 38
    fish = grp([fb, tl, df] + ey + pu, loc=(0, 0, 0.27), rot=(0, -ang, 0))
    hx, hz = 0.21 * math.cos(math.radians(ang)), 0.27 + 0.21 * math.sin(math.radians(ang))
    hk = T([(hx, 0, 0.72), (hx, 0, hz + 0.06), (hx + 0.005, 0, hz - 0.01), (hx + 0.045, 0, hz - 0.05), (hx + 0.085, 0, hz - 0.02), (hx + 0.08, 0, hz + 0.03)],
           [0.012, 0.014, 0.02, 0.02, 0.016, 0.006], steel, 4)
    icon("icon_fish", [fish, hk])

    # farm: wheat sheaf ---------------------------------------------------------------------------------------------------
    stk = L([(0, 0), (0.14, 0), (0.075, 0.2), (0.065, 0.26), (0.13, 0.4), (0, 0.4)], "thatch", 8)
    bnd = C(0.08, 0.06, (0, 0, 0.2), "cloth_red", 8, caps=False)
    ears = [S(0.045, (0, 0, 0.5), (1, 1, 2.3), "honey", 5, 4)]
    for i in range(6):
        a = math.radians(i * 60)
        ears.append(S(0.042, (0.12 * math.cos(a), 0.12 * math.sin(a), 0.46), (1, 1, 2.3), "honey" if i % 2 else "flower", 5, 4,
                      rot=(-25 * math.sin(a), 25 * math.cos(a), 0)))
    icon("icon_farm", [stk, bnd] + ears)

    # trade: two opposing arrows ------------------------------------------------------------------------------------------
    ar = [(-0.27, 0.45), (0.05, 0.45), (0.05, 0.53), (0.28, 0.4), (0.05, 0.27), (0.05, 0.35), (-0.27, 0.35)]
    a1 = slab(ar, 0.13, M("paint_yellow", 0.5), 0.035)
    a2 = slab([(-x, z - 0.27) for x, z in ar], 0.13, M("paint_blue", 0.5), 0.035)
    icon("icon_trade", [a1, a2], lean=8)

    # port: lighthouse -----------------------------------------------------------------------------------------------------
    rk = rock(0.17, (0, 0, 0.03), (1.2, 1.2, 0.4), "stone_dark", 3)
    tw = L([(0.13, 0.04), (0.12, 0.135), (0.11, 0.23), (0.1, 0.325), (0.09, 0.42)], "white", 8)
    paint(tw, "paint_red", lambda c: 0.135 < c.z < 0.23 or c.z > 0.325)
    gl = C(0.125, 0.03, (0, 0, 0.42), "synth_light", 8)
    lm = C(0.075, 0.1, (0, 0, 0.45), G("fire_core", 1.4), 8)
    rf = C(0.105, 0.1, (0, 0, 0.55), "paint_red", 8, r2=0.0)
    icon("icon_port", [rk, tw, gl, lm, rf])

    # time: hourglass -------------------------------------------------------------------------------------------------------
    p1 = C(0.18, 0.05, (0, 0, 0), "wood", 10)
    p2 = C(0.18, 0.05, (0, 0, 0.56), "wood", 10)
    lo = L([(0.145, 0.05), (0.145, 0.14), (0.115, 0.22), (0.028, 0.305)], "glass", 10)
    paint(lo, "#f0c050", lambda c: c.z < 0.19)
    up = L([(0.028, 0.305), (0.115, 0.39), (0.145, 0.47), (0.145, 0.56)], "glass", 10)
    paint(up, "#f0c050", lambda c: c.z < 0.36)
    posts = [C(0.018, 0.52, (0.16 * math.cos(a), 0.16 * math.sin(a), 0.045), "wood_dark", 5) for a in
             [math.radians(d) for d in (30, 150, 270)]]
    icon("icon_time", [p1, p2, lo, up] + posts)

    # lock: padlock ------------------------------------------------------------------------------------------------------------
    bd = B((0.4, 0.18, 0.3), (0, 0, 0.15), gold, bev=0.045)
    sk = T([(-0.11, 0, 0.28), (-0.11, 0, 0.4), (-0.078, 0, 0.48), (0, 0, 0.52), (0.078, 0, 0.48), (0.11, 0, 0.4), (0.11, 0, 0.28)], 0.04, steel, 6)
    kh = CY(0.04, 0.02, (0, -0.092, 0.18), "synth", 8)
    ks = B((0.035, 0.02, 0.1), (0, -0.092, 0.11), "synth")
    icon("icon_lock", [bd, sk, kh, ks])

    # question -----------------------------------------------------------------------------------------------------------------
    ap = arc_pts(0, 0.44, 0.135, 170, -45, 8)
    qp = [(x, 0, z) for x, z in ap] + [(0.02, 0, 0.27), (0.0, 0, 0.19)]
    q = T(qp, 0.062, M("paint_yellow", 0.5), 6)
    dot = S(0.072, (0, 0, 0.072), m=M("paint_yellow", 0.5), segs=8, rings=5)
    icon("icon_question", [q, dot], lean=6)


# ============================================================== bookkeeping ==
ALL = [("tools", build_tools), ("res", build_res), ("icons", build_icons)]


SHEET = {"tools": (6, 6, (1800, 560)), "res": (7, 7, (1800, 420)), "icons": (6, 6, (1800, 520)),
         "veh": (6, 3, (1800, 1100)), "misc": (8, 4, (1800, 1000))}


def sheets(out, batch):
    per, cols, res = SHEET[batch]
    ids = BATCH.get(batch, [])
    roots = {r.name: r for r in models()}
    for k in range(0, len(ids), per):
        chunk = ids[k:k + per]
        bumped = []
        if batch != "veh":
            for i in chunk:
                lo, hi = bounds(roots[i])
                if lo.z < -0.002:
                    for c in roots[i].children:
                        c.location.z -= lo.z
                        bumped.append((c, lo.z))
        preview("%s/props_%s_%d.png" % (out, batch, k // per + 1), names=chunk, cols=cols, res=res)
        for c, dz in bumped:
            c.location.z += dz


def check():
    bad = 0
    for r in models():
        n = model_tris(r)
        lim = 2500 if r.name.startswith("veh_") else (1500 if r.name == "site_beacon" else 350)
        if n > lim:
            print("[props] OVER BUDGET %s: %d > %d" % (r.name, n, lim)); bad += 1
        for c in r.children:
            if tuple(c.rotation_euler) != (0, 0, 0) or tuple(c.scale) != (1, 1, 1):
                print("[props] non-identity transform on", r.name, c.name); bad += 1
    print("[props] check done, %d problems" % bad)


if __name__ == "__main__":
    out = sys.argv[-1]
    only = os.environ.get("WO_ONLY")
    only = only.split(",") if only else None
    for name, fn in ALL:
        if only is None or name in only:
            fn()
    check()
    if os.path.isdir(out) and not os.environ.get("WO_NOPREVIEW"):
        for name, fn in ALL:
            if only is None or name in only:
                sheets(out, name)
    if only is None:
        export_pack(os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models", "props.glb")))
    else:
        for r in models():
            lo, hi = bounds(r)
            print("[wo]   %-22s tris=%5d size=(%.2f, %.2f, %.2f) z0=%.2f" % (r.name, model_tris(r), hi.x - lo.x, hi.y - lo.y, hi.z - lo.z, lo.z))
