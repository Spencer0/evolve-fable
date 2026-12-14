"""Wild Origins — pack `bld_c`: buildings of ages 8-10.

Age 8  Starborn  : white ceramic hulls, domes, cyan glow strips, orange accents
Age 9  Synthetic : dark slabs, floating geometry, neon green / cyan / pink
Age 10 Lyra Kin  : white-gold crescent spires, violet light, rings and crystals

Run:  python3 tools/blender/build_bld_c.py <preview_dir>
Env:  WO_ONLY="8" / "9" / "10" / "bld_nexus,bld_core"  builds a subset (no export)
      WO_NOPREVIEW=1 skips the preview renders
"""
import sys, os, math, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wo import *
import wo
reset()

cos, sin, pi = math.cos, math.sin, math.pi
rad = math.radians


# ------------------------------------------------------------ local helpers --
def pol(r, deg, z=0.0):
    return (r * cos(rad(deg)), r * sin(rad(deg)), z)


def flat(ob):
    return set_smooth(ob, False)


def bx(size, loc, m, rot=(0, 0, 0), bev=0.0, bs=1):
    return box("_", size, loc, m, rot, bev, bs)


def cy(r, h, loc, m, segs=14, r2=None, rot=(0, 0, 0), bev=0.0):
    if tuple(rot) == (0, 0, 0):
        rot = (0, 0, -90)       # first vertex on +X (hex prisms get flat faces on +-Y)
    ob = cyl("_", r, h, loc, m, rot, segs, r2, bev)
    if segs <= 8 and bev == 0:
        flat(ob)
    return ob


def sp(r, loc, m, scale=(1, 1, 1), segs=14, rings=8, rot=(0, 0, 0)):
    return sphere("_", r, loc, scale, m, rot, segs, rings)


def tr(R, r, loc, m, segs=20, rsegs=6, rot=(0, 0, 0), scale=(1, 1, 1)):
    return torus("_", R, r, loc, m, rot, segs, rsegs, scale)


def lt(profile, m, loc=(0, 0, 0), segs=14, rot=(0, 0, 0), scale=(1, 1, 1)):
    ob = lathe("_", profile, loc, m, rot, segs, scale)
    if segs <= 8:
        flat(ob)
    return ob


def tb(points, radii, m, segs=6):
    return tube("_", points, radii, m, segs)


def ringbox(r_in, r_out, z0, z1, m, segs=16):
    """Flat ring with a rectangular section (lathe of a closed rectangle)."""
    ob = lt([(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1), (r_in, z0)], m, segs=segs)
    return ob


def dome(r, h, loc, m, segs=16, rings=5, a0=0.0, a1=90.0):
    prof = []
    for i in range(rings + 1):
        a = rad(a0 + (a1 - a0) * i / rings)
        prof.append((r * cos(a) if abs(a - pi / 2) > 1e-4 else 0.0, h * sin(a)))
    return lt(prof, m, loc, segs)


def octa(r, up, dn, loc, m, segs=4, rot=(0, 0, 0)):
    """Double cone / crystal, flat shaded. loc = girdle centre."""
    ob = lathe("_", [(0, -dn), (r, 0), (0, up)], loc, m, rot, segs)
    return flat(ob)


def beams(pairs, w, m, h=None):
    """Box struts between point pairs. w = horizontal thickness, h = the other."""
    h = h or w
    bm = bmesh.new()
    up = Vector((0, 0, 1))
    for p0, p1 in pairs:
        p0 = Vector(p0)
        p1 = Vector(p1)
        d = p1 - p0
        L = d.length
        if L < 1e-6:
            continue
        x = d / L
        y = up.cross(x)
        if y.length < 1e-4:
            y = Vector((0, 1, 0))
        y.normalize()
        z = x.cross(y)
        c = (p0 + p1) / 2
        Mx = Matrix(((x.x * L, y.x * w, z.x * h, c.x),
                     (x.y * L, y.y * w, z.y * h, c.y),
                     (x.z * L, y.z * w, z.z * h, c.z),
                     (0, 0, 0, 1)))
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.transform(bm, matrix=Mx, verts=r["verts"])
    return wo._finish("_", bm, m, False)


def beam(p0, p1, w, m, h=None):
    return beams([(p0, p1)], w, m, h)


def path(points, w, m, h=None):
    return beams(list(zip(points[:-1], points[1:])), w, m, h)


def orient(ob, direction, loc=(0, 0, 0)):
    """Rotate a mesh built along +Z so that +Z points along `direction`."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized())
    ob.data.transform(Matrix.Translation(Vector(loc)) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def cut(ob, co, no, cap=True, cap_m=None):
    """Remove everything on the +`no` side of the plane through `co`."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                 plane_co=Vector(co), plane_no=Vector(no).normalized(),
                                 clear_outer=True)
    if cap:
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            idx = 0
            if cap_m is not None:
                ob.data.materials.append(cap_m)
                idx = len(ob.data.materials) - 1
            fr = bmesh.ops.holes_fill(bm, edges=edges, sides=0)
            for f in fr["faces"]:
                f.material_index = idx
                f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    ob.data.set_sharp_from_angle(angle=rad(50))
    return ob


def shell(ob, thick, inner=None):
    """Give an open surface thickness (inner side may use another material)."""
    if inner is not None:
        ob.data.materials.append(inner)
    md = ob.modifiers.new("sol", "SOLIDIFY")
    md.thickness = thick
    md.offset = -1
    if inner is not None:
        md.material_offset = 1
    wo._apply_mods(ob)
    return set_smooth(ob, True, 60)


def extrude(pts, z0, z1, m):
    """Prism from a 2D outline (counter-clockwise)."""
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return poly("_", verts, faces, m)


def sector(r_in, r_out, a0, a1, z0, z1, m, n=12):
    """Annular sector slab (angles in degrees)."""
    verts = []
    faces = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        ci, si = cos(rad(a)), sin(rad(a))
        verts += [(r_in * ci, r_in * si, z0), (r_out * ci, r_out * si, z0),
                  (r_out * ci, r_out * si, z1), (r_in * ci, r_in * si, z1)]
    for i in range(n):
        a = i * 4
        b = a + 4
        faces += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2),
                  (a + 2, b + 2, b + 3, a + 3), (a + 3, b + 3, b, a)]
    faces += [(0, 1, 2, 3), (n * 4 + 3, n * 4 + 2, n * 4 + 1, n * 4)]
    return poly("_", verts, faces, m)


def bez(p0, p1, p2, n=10):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    out = []
    for i in range(n + 1):
        t = i / n
        out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t * t * p2)
    return out


def arc(c, R, a0, a1, n=12, plane="xz"):
    """Points on a circle arc around centre c (angles in degrees)."""
    out = []
    for i in range(n + 1):
        a = rad(a0 + (a1 - a0) * i / n)
        if plane == "xz":
            out.append(Vector((c[0] + R * cos(a), c[1], c[2] + R * sin(a))))
        elif plane == "yz":
            out.append(Vector((c[0], c[1] + R * cos(a), c[2] + R * sin(a))))
        else:
            out.append(Vector((c[0] + R * cos(a), c[1] + R * sin(a), c[2])))
    return out


def taper(n, r0, r1, ease=1.0):
    return [r0 + (r1 - r0) * (i / (n - 1)) ** ease for i in range(n)]


def lune(n, rmax, rmin=0.03):
    return [rmin + (rmax - rmin) * sin(pi * i / (n - 1)) ** 0.8 for i in range(n)]


def flatten(objs):
    out = []
    for o in objs:
        if isinstance(o, (list, tuple)):
            out += flatten(o)
        elif o is not None:
            out.append(o)
    return out


def part(name, *objs):
    ob = join(flatten(objs), name)
    ob.name = name
    pivot_base(ob)
    return ob


def spin_part(name, axis, *objs):
    """Part the game rotates: origin on its vertical axis at its base."""
    ob = join(flatten(objs), name)
    ob.name = name
    zs = [v.co.z for v in ob.data.vertices]
    pivot(ob, (axis[0], axis[1], min(zs)))
    return ob


def bob_part(name, *objs):
    ob = join(flatten(objs), name)
    ob.name = name
    pivot_center(ob)
    return ob


BUILT = []


def build(mid, parts, door, **emp):
    es = [empty("door", door)] + [empty(k, v) for k, v in emp.items()]
    root = model(mid, list(parts) + es)
    BUILT.append(mid)
    return root


# ------------------------------------------------------------------ palette --
# Age 8 — Starborn
W = mat("hull", 0.45)
W2 = mat("#c3cfda", 0.5)
DK = mat("#5b6b80", 0.6)
DK2 = mat("#2b3546", 0.5)
CY = mat("neon_cyan", 0.3, emit=3.0)
CYS = mat("#8ff2ff", 0.3, emit=1.2)
OR = mat("#ff8a2a", 0.5)
ORG = mat("neon_orange", 0.3, emit=3.0)
GL = mat("#9fe4f5", 0.15, emit=0.35)
CONC = mat("concrete", 0.9)
CONC_D = mat("#8c9198", 0.9)
YEL = mat("#fff1b0", 0.3, emit=3.0)
# Age 9 — Synthetic
SY = mat("synth", 0.35)
SYL = mat("synth_light", 0.4)
SYD = mat("#191b26", 0.3)
NG = mat("neon_green", 0.3, emit=3.5)
NC = mat("neon_cyan", 0.3, emit=3.5)
NP = mat("neon_pink", 0.3, emit=3.5)
# Age 10 — Lyra Kin
LW = mat("lyra_white", 0.5)
LW2 = mat("#efe2c8", 0.5)
LG = mat("lyra_gold", 0.4)
LGD = mat("#e2a93c", 0.4)
LV = mat("lyra_violet", 0.3, emit=3.0)
LVS = mat("#cdbcff", 0.3, emit=2.0)
LVD = mat("#7452e6", 0.3, emit=1.5)
MOLT = mat("#ffb347", 0.3, emit=3.5)


def porthole(loc, d, r, glow=None, rim=None):
    g = cy(r, 0.12, (0, 0, -0.03), glow or CY, segs=10)
    rm = cy(r * 1.32, 0.07, (0, 0, -0.03), rim or DK, segs=10)
    return orient(join([rm, g]), d, loc)


# =================================================================== AGE 8 ==
def bld_nexus():
    # apron with landing markings
    marks = beams([(pol(5.3, a, 0.34), pol(5.72, a, 0.34)) for a in range(22, 360, 45)], 0.55, OR, 0.1)
    lights = [bx((0.22, 0.22, 0.1), pol(6.0, a, 0.43), CY) for a in range(0, 360, 30)]
    ramp = beam((0, -6.2, 0.06), (0, -5.0, 0.44), 2.2, W2, 0.12)
    rampe = beams([((sx * 1.1, -6.2, 0.1), (sx * 1.1, -5.0, 0.48)) for sx in (-1, 1)], 0.14, OR, 0.14)
    p0 = part("p00_apron", cy(6.25, 0.3, (0, 0, 0), DK, segs=32), ringbox(5.78, 6.25, 0.0, 0.4, W, 32),
              cy(5.2, 0.45, (0, 0, 0), W2, segs=32), marks, lights, ramp, rampe)
    # drum
    wins = [bx((0.7, 0.12, 0.3), pol(4.56, a, 1.5), CY, rot=(0, 0, a + 90)) for a in range(15, 360, 30) if abs(a - 270) > 20]
    p1 = part("p01_drum", cy(4.5, 1.8, (0, 0, 0.45), W, segs=32), ringbox(4.4, 4.54, 1.22, 1.78, DK2, 32), wins,
              bx((2.3, 0.5, 1.95), (0, -4.42, 1.4), OR, bev=0.1), bx((1.5, 0.6, 1.5), (0, -4.46, 1.2), DK2),
              bx((1.5, 0.62, 0.12), (0, -4.46, 2.07), CY))
    # dome
    sky = []
    for a in (45, 135, 225, 315):
        el = rad(42)
        d = Vector((cos(rad(a)) * cos(el) / 4.4, sin(rad(a)) * cos(el) / 4.4, sin(el) / 4.5)).normalized()
        sky.append(porthole((4.4 * cos(el) * cos(rad(a)), 4.4 * cos(el) * sin(rad(a)), 2.25 + 4.5 * sin(el)), d, 0.5))
    p2 = part("p02_dome", dome(4.4, 4.5, (0, 0, 2.25), W, segs=32, rings=8), ringbox(4.36, 4.48, 2.25, 2.55, OR, 32), sky)
    # ring of light
    p3 = part("p03_lightring", ringbox(4.4, 5.05, 1.95, 2.25, W2, 32), tr(4.82, 0.18, (0, 0, 2.4), CY, segs=32, rsegs=6))
    # cupola
    p4 = part("p04_cupola", cy(1.5, 1.0, (0, 0, 6.2), W, segs=20), ringbox(1.44, 1.56, 6.6, 6.98, CY, 20),
              dome(1.5, 0.8, (0, 0, 7.2), W, segs=20, rings=4), ringbox(1.46, 1.55, 7.12, 7.24, OR, 20))
    # comms spire
    p5 = part("p05_spire", cy(0.3, 4.4, (0, 0, 7.9), W, segs=8, r2=0.12), cy(0.045, 1.45, (0, 0, 12.3), DK, segs=6),
              sp(0.2, (0, 0, 13.8), ORG, segs=8, rings=6), cy(0.31, 0.3, (0, 0, 8.4), OR, segs=8),
              tr(0.8, 0.06, (0, 0, 9.4), W, segs=14, rsegs=4), tr(0.52, 0.05, (0, 0, 10.7), W, segs=12, rsegs=4),
              beams([((0, 0, 9.4), pol(0.8, a, 9.4)) for a in (0, 120, 240)], 0.05, W),
              beams([((0, 0, 10.7), pol(0.52, a, 10.7)) for a in (60, 180, 300)], 0.05, W),
              sp(0.12, (0, 0, 11.6), CY, segs=8, rings=5))
    # landing-light pylons
    py = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 4.15, sy * 4.15
            py += [cy(0.45, 0.35, (x, y, 0), DK, segs=8), cy(0.3, 3.2, (x, y, 0.35), W, segs=8, r2=0.2),
                   cy(0.31, 0.3, (x, y, 1.2), OR, segs=8), cy(0.26, 0.12, (x, y, 3.5), DK, segs=8),
                   sp(0.34, (x, y, 3.8), ORG, segs=10, rings=6), cy(0.3, 0.1, (x, y, 2.6), CY, segs=8)]
    p6 = part("p06_pylons", py)
    return build("bld_nexus", [p0, p1, p2, p3, p4, p5, p6], (0, -6.6, 0), beam=(0, 0, 14.0))


def _pod(c, r, sz, band, holes):
    c = Vector(c)
    o = [sp(r, c, W, (1, 1, sz), segs=16, rings=10),
         tr(r * 0.995, r * 0.07, c, band, segs=16, rsegs=4, scale=(1, 1, 1.6)),
         cy(r * 0.55, r * 0.25, (c.x, c.y, c.z - r * sz * 0.98), DK, segs=10)]
    for (a, el, pr) in holes:
        d = Vector((cos(rad(a)) * cos(rad(el)), sin(rad(a)) * cos(rad(el)), sin(rad(el))))
        o.append(porthole(c + Vector((d.x * r, d.y * r, d.z * r * sz)), d, pr))
    return o


def bld_habpod():
    A = (0.15, 0.75, 2.45)
    Bc = (-1.6, -0.95, 1.75)
    C = (1.7, -0.85, 1.65)
    D = (0.2, 0.75, 4.15)
    legs = []
    for (c, r, zb, n, a0) in ((A, 1.25, 1.2, 3, 90), (Bc, 0.95, 0.8, 3, 210), (C, 0.9, 0.75, 3, 330)):
        for k in range(n):
            a = a0 + k * 360 / n
            foot = (c[0] + r * cos(rad(a)), c[1] + r * sin(rad(a)), 0)
            top = (c[0] + r * 0.45 * cos(rad(a)), c[1] + r * 0.45 * sin(rad(a)), zb)
            legs += [beam((foot[0], foot[1], 0.1), top, 0.14, DK), cy(0.24, 0.12, foot, W2, segs=8)]
    ramp = [beam((0.1, -2.5, 0.1), (0.1, -0.85, 1.5), 0.8, W2, 0.1),
            beams([((0.1 + s * 0.42, -2.5, 0.16), (0.1 + s * 0.42, -0.85, 1.56)) for s in (-1, 1)], 0.08, OR),
            bx((0.9, 0.3, 0.1), (0.1, -2.6, 0.05), DK)]
    p0 = part("p00_legs", legs, ramp)
    p1 = part("p01_pod_main", _pod(A, 1.7, 0.9, OR, [(250, 18, 0.3), (290, 18, 0.3), (180, 10, 0.34), (0, 10, 0.34), (90, 10, 0.34)]),
              bx((0.85, 0.3, 1.15), (0.1, -0.9, 2.05), OR, bev=0.08), bx((0.6, 0.34, 0.9), (0.1, -0.92, 2.0), DK2))
    p2 = part("p02_pod_west", _pod(Bc, 1.25, 0.9, W2, [(270, 8, 0.36), (205, 8, 0.28), (150, 8, 0.26)]))
    p3 = part("p03_pod_east", _pod(C, 1.15, 0.9, W2, [(270, 8, 0.34), (335, 8, 0.26), (30, 8, 0.24)]))
    tubes = [tb([Vector(A) + Vector((0, 0, -0.3)), Vector(Bc) + Vector((0, 0, 0.1))], 0.36, W2, 8),
             tb([Vector(A) + Vector((0, 0, -0.3)), Vector(C) + Vector((0, 0, 0.1))], 0.36, W2, 8)]
    p4 = part("p04_links", tubes)
    p5 = part("p05_pod_top", cy(0.5, 0.5, (0.2, 0.75, 3.5), W2, segs=10),
              _pod(D, 1.0, 0.85, OR, [(270, 12, 0.3), (200, 12, 0.22), (340, 12, 0.22)]),
              cy(0.035, 0.75, (0.55, 1.0, 4.45), DK, segs=5), sp(0.09, (0.55, 1.0, 5.2 - 0.09), ORG, segs=6, rings=4),
              cy(0.3, 0.1, (0.2, 0.75, 4.95), CY, segs=10))
    return build("bld_habpod", [p0, p1, p2, p3, p4, p5], (0.1, -3.0, 0))


def bld_vault():
    p0 = part("p00_base", cy(3.4, 0.35, (0, 0, 0), DK, segs=6), cy(3.1, 0.5, (0, 0, 0), W2, segs=6),
              bx((2.2, 0.9, 0.12), (0, -2.75, 0.5), OR))
    fy = -2.85 * cos(rad(30))
    door = [bx((2.0, 0.3, 2.3), (0, fy + 0.02, 1.75), DK2), bx((0.14, 0.36, 2.3), (0, fy + 0.02, 1.75), CY),
            bx((0.26, 0.44, 2.6), (-1.13, fy + 0.02, 1.85), OR), bx((0.26, 0.44, 2.6), (1.13, fy + 0.02, 1.85), OR),
            bx((2.52, 0.44, 0.26), (0, fy + 0.02, 3.05), OR),
            orient(cy(0.36, 0.1, (0, 0, 0), DK, segs=10), (0, -1, 0), (0, fy - 0.13, 1.75)),
            orient(cy(0.2, 0.1, (0, 0, 0), CY, segs=10), (0, -1, 0), (0, fy - 0.17, 1.75)),
            bx((0.6, 0.34, 0.08), (-0.55, fy + 0.02, 2.5), CY), bx((0.6, 0.34, 0.08), (0.55, fy + 0.02, 2.5), CY)]
    p1 = part("p01_silo", cy(2.85, 3.0, (0, 0, 0.5), W, segs=6, r2=2.75), door)
    ribs = [bx((0.55, 0.55, 3.3), pol(2.78, a, 2.1), DK, rot=(0, 0, a)) for a in range(0, 360, 60)]
    lamps = [bx((0.3, 0.6, 0.3), pol(2.82, a, 3.2), CY, rot=(0, 0, a)) for a in range(0, 360, 60)]
    p2 = part("p02_armour", ribs, lamps, ringbox(2.72, 2.98, 0.5, 0.85, DK, 6), ringbox(2.66, 2.9, 3.25, 3.55, W2, 6))
    p3 = part("p03_roof", cy(2.95, 0.95, (0, 0, 3.5), W, segs=6, r2=1.5),
              [beam(pol(2.75, a, 3.62), pol(1.55, a, 4.42), 0.3, OR, 0.1) for a in (30, 150, 270)])
    p4 = part("p04_cap", cy(1.35, 0.25, (0, 0, 4.43), DK, segs=6), cy(1.05, 0.16, (0, 0, 4.68), CY, segs=6),
              dome(0.85, 0.36, (0, 0, 4.84), W, segs=12, rings=3))
    return build("bld_vault", [p0, p1, p2, p3, p4], (0, -3.4, 0))


def bld_spire():
    fins = [beam(pol(2.95, a, 0.3), pol(0.9, a, 3.3), 0.3, W, 0.55) for a in (90, 210, 330)]
    p0 = part("p00_base", cy(3.1, 0.35, (0, 0, 0), DK, segs=20), cy(2.7, 0.5, (0, 0, 0), W2, segs=20),
              [bx((0.2, 0.2, 0.1), pol(2.9, a, 0.4), CY) for a in range(0, 360, 40)])
    p1 = part("p01_lab", cy(1.9, 1.8, (0, 0, 0.5), W, segs=18), ringbox(1.85, 1.95, 1.45, 1.9, CY, 18),
              dome(1.9, 0.9, (0, 0, 2.3), W, segs=18, rings=4), fins,
              bx((1.15, 0.4, 1.3), (0, -1.85, 1.1), OR, bev=0.06), bx((0.75, 0.46, 1.0), (0, -1.87, 1.0), DK2))
    strips = beams([(pol(0.62, a, 4.2), pol(0.36, a, 12.4)) for a in (30, 150, 270)], 0.1, CY)
    p2 = part("p02_shaft", lt([(1.05, 2.9), (0.62, 4.0), (0.48, 8.0), (0.33, 12.7)], W, segs=12), strips,
              cy(0.6, 0.3, (0, 0, 4.4), OR, segs=12), cy(0.46, 0.25, (0, 0, 9.6), OR, segs=12))

    def ring(name, R, z, n):
        o = [tr(R, 0.2, (0, 0, z), W, segs=24, rsegs=6), tr(R + 0.14, 0.09, (0, 0, z), CY, segs=24, rsegs=4),
             cy(0.75, 0.3, (0, 0, z - 0.15), W2, segs=12),
             beams([(pol(0.5, a, z), pol(R, a, z)) for a in range(n, 360, 120)], 0.14, W2)]
        o += [bx((0.4, 0.4, 0.5), pol(R, a, z), OR, rot=(0, 0, a)) for a in range(n + 60, 360, 120)]
        return spin_part(name, (0, 0), o)
    p3 = ring("p03_spin_ring1", 2.7, 5.7, 0)
    p4 = ring("p04_spin_ring2", 2.1, 8.4, 40)
    p5 = ring("p05_spin_ring3", 1.5, 10.9, 80)
    p6 = part("p06_tip", cy(0.5, 0.3, (0, 0, 12.6), W2, segs=12), sp(0.8, (0, 0, 13.5), CYS, segs=14, rings=8),
              tr(0.8, 0.07, (0, 0, 13.5), W, segs=14, rsegs=4), cy(0.3, 0.25, (0, 0, 14.2), W, segs=10),
              cy(0.045, 1.4, (0, 0, 14.4), DK, segs=5), sp(0.12, (0, 0, 15.88), ORG, segs=6, rings=4))
    return build("bld_spire", [p0, p1, p2, p3, p4, p5, p6], (0, -3.4, 0))


def _robot_arm(base, reach, lift, m_tip):
    b = Vector(base)
    el = b + Vector((reach[0] * 0.25, reach[1] * 0.25, lift))
    tip = b + Vector((reach[0], reach[1], lift * 0.72))
    return [cy(0.5, 0.3, b, DK, segs=10), cy(0.34, 0.35, b + Vector((0, 0, 0.3)), OR, segs=10),
            limb("_", b + Vector((0, 0, 0.6)), el, 0.2, 0.17, OR, 8), sp(0.24, el, DK, segs=8, rings=6),
            limb("_", el, tip, 0.15, 0.11, OR, 8), sp(0.17, tip, m_tip, segs=8, rings=6)]


def bld_nanoforge():
    p0 = part("p00_base", bx((8.4, 7.0, 0.3), (0, 0, 0.15), DK, bev=0.08), bx((8.0, 6.6, 0.12), (0, 0, 0.36), W2),
              bx((3.4, 2.6, 0.06), (0, -2.1, 0.45), DK2))
    hall = cy(2.6, 4.0, (0, 3.45, 0.4), W, segs=20, rot=(90, 0, 0))
    xform(hall, scale=(1, 1, 1.35))
    cut(hall, (0, 0, 0.4), (0, 0, -1))
    bay = cy(2.15, 0.12, (0, -0.5, 0.4), DK2, segs=20, rot=(90, 0, 0))
    xform(bay, scale=(1, 1, 1.35))
    cut(bay, (0, 0, 0.4), (0, 0, -1))
    rim = tb([(2.38 * cos(rad(a)), -0.6, 0.54 + 2.38 * 1.35 * sin(rad(a))) for a in range(0, 181, 15)], 0.1, CY, 5)
    bands = []
    for yy in (0.6, 1.9, 3.1):
        bands.append(tb([(2.62 * cos(rad(a)), yy, 0.54 + 2.62 * 1.35 * sin(rad(a))) for a in range(0, 181, 15)], 0.07, W2, 4))
    inner = [bx((3.0, 0.1, 0.16), (0, -0.62, 2.9), CY), bx((0.16, 0.1, 1.9), (-1.2, -0.62, 1.5), ORG),
             bx((0.16, 0.1, 1.9), (1.2, -0.62, 1.5), ORG)]
    p1 = part("p01_hall", hall, bay, rim, bands, inner)
    wings = []
    for s in (-1, 1):
        wings += [bx((1.5, 3.4, 1.7), (s * 3.3, 1.7, 1.27), W, bev=0.12, bs=2), bx((1.54, 3.0, 0.22), (s * 3.3, 1.7, 1.7), OR),
                  bx((0.1, 0.9, 0.5), (s * 4.06, 1.0, 1.1), CY), bx((0.1, 0.9, 0.5), (s * 4.06, 2.4, 1.1), CY),
                  bx((0.9, 0.12, 0.7), (s * 3.3, -0.04, 1.2), DK2)]
    p2 = part("p02_wings", wings)
    tw = [cy(0.72, 5.9, (3.0, 2.75, 0.4), W, segs=12), cy(0.76, 0.3, (3.0, 2.75, 2.6), OR, segs=12)]
    for z in (3.4, 4.2, 5.0):
        tw.append(cy(0.76, 0.42, (3.0, 2.75, z), CY, segs=12))
    tw += [dome(0.72, 0.5, (3.0, 2.75, 6.3), W2, segs=12, rings=3), cy(0.2, 0.4, (3.0, 2.75, 6.75), DK, segs=8),
           cy(0.42, 4.2, (-3.1, 2.9, 0.4), W2, segs=10), sp(0.42, (-3.1, 2.9, 4.6), W2, segs=10, rings=6),
           cy(0.45, 0.2, (-3.1, 2.9, 3.4), OR, segs=10)]
    p3 = part("p03_tanks", tw)
    c = (0, -2.1)
    claws = []
    for a in (45, 135, 225, 315):
        x, y = c[0] + 1.25 * cos(rad(a)), c[1] + 1.25 * sin(rad(a))
        xi, yi = c[0] + 0.85 * cos(rad(a)), c[1] + 0.85 * sin(rad(a))
        claws.append(tb([(x, y, 0.45), (x * 1.0 + (x - c[0]) * 0.2, y + (y - c[1]) * 0.2, 1.3), (xi, yi, 2.1)], [0.2, 0.17, 0.09], W, 6))
    pod = [cy(1.35, 0.14, (c[0], c[1], 0.42), W2, segs=16), ringbox(0.95, 1.2, 0.5, 0.6, CY, 16),
           sp(0.72, (c[0], c[1], 1.45), ORG, (1, 1, 1.05), segs=12, rings=8),
           lt([(0, 0.72), (0.5, 0.8), (0.76, 1.15), (0.78, 1.45)], W, loc=(c[0], c[1], 0), segs=12),
           tr(0.79, 0.06, (c[0], c[1], 1.45), CY, segs=12, rsegs=4)]
    p4 = part("p04_cradle", claws, pod)
    p5 = spin_part("p05_spin_arm", (-2.75, -2.3), _robot_arm((-2.75, -2.3, 0.42), (1.75, 0.2), 2.3, CY))
    p6 = spin_part("p06_spin_arm2", (2.75, -2.0), _robot_arm((2.75, -2.0, 0.42), (-1.7, -0.1), 1.9, CY))
    return build("bld_nanoforge", [p0, p1, p2, p3, p4, p5, p6], (0, -3.9, 0))


def _geodome(R, c, zcut, sub=2):
    """Returns (edges, faces) of an icosphere cut at zcut."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=R)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(rad(31.7), 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zcut),
                           plane_no=(0, 0, -1), clear_outer=True)
    edges = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges]
    faces = [[v.co.copy() for v in f.verts] for f in bm.faces]
    bm.free()
    return edges, faces


def bld_biodome():
    p0 = part("p00_base", cy(4.2, 0.35, (0, 0, 0), DK, segs=24), ringbox(3.5, 4.1, 0, 0.6, W, 24),
              ringbox(4.05, 4.14, 0.36, 0.52, OR, 24), cy(3.55, 0.5, (0, 0, 0), mat("mud"), segs=20),
              [bx((0.24, 0.24, 0.1), pol(3.85, a, 0.63), CY) for a in range(15, 360, 30)])
    L1, L2, L3 = mat("leaf"), mat("leaf_dark"), mat("leaf_light")
    pl = [blob("_", 1.25, (-1.2, 0.6, 1.5), (1, 1, 0.9), L1, seed=1), blob("_", 1.0, (1.3, 1.0, 1.3), (1, 1, 0.9), L2, seed=2),
          blob("_", 0.9, (0.9, -1.4, 1.1), (1.1, 1, 0.8), L3, seed=3), blob("_", 0.85, (-1.6, -1.3, 1.0), (1, 1, 0.8), L2, seed=4),
          blob("_", 0.8, (-0.1, 2.2, 1.0), (1.2, 1, 0.8), L3, seed=5),
          cy(0.2, 2.6, (0.1, 0.1, 0.5), mat("bark"), segs=7), blob("_", 1.35, (0.1, 0.1, 3.6), (1.15, 1.15, 0.8), L1, seed=6),
          blob("_", 0.8, (0.7, 0.5, 4.2), (1, 1, 0.8), L3, seed=7, sub=1)]
    for i, (x, y, z) in enumerate([(-1.5, 0.0, 2.4), (-0.6, 1.2, 2.3), (1.6, 0.3, 2.0), (0.6, -1.9, 1.7), (-1.9, -1.4, 1.6),
                                   (0.9, 0.9, 3.9), (-0.6, -0.5, 4.0), (1.9, 1.5, 1.9)]):
        pl.append(sp(0.2, (x, y, z), mat("berry") if i % 2 else mat("fruit"), segs=8, rings=5))
    p1 = part("p01_plants", pl)
    c = Vector((0, 0, 2.25))
    edges, faces = _geodome(3.95, c, 0.58)
    p2 = part("p02_frame", beams(edges, 0.11, W))
    gl = []
    for i, f in enumerate(faces):
        n = (f[1] - f[0]).cross(f[2] - f[0])
        ctr = sum(f, Vector()) / len(f)
        # leave an opening band at the front-right so the plants read
        if (i * 3) % 5 in (0, 1):
            continue
        gl.append([(v - c) * 0.985 + c for v in f])
    verts, fcs = [], []
    for f in gl:
        k = len(verts)
        verts += [tuple(v) for v in f]
        fcs.append(list(range(k, k + len(f))))
    glass = poly("_", verts, fcs, GL)
    bm = bmesh.new()
    bm.from_mesh(glass.data)
    for f in bm.faces:
        if f.normal.dot(f.calc_center_median() - c) < 0:
            f.normal_flip()
    bm.to_mesh(glass.data)
    bm.free()
    p3 = part("p03_glass", glass)
    lock = cy(1.0, 1.3, (0, -3.1, 0.2), W, segs=14, rot=(90, 0, 0))
    cut(lock, (0, 0, 0), (0, 0, -1))
    dr = orient(cy(0.7, 0.1, (0, 0, 0), DK2, segs=12), (0, -1, 0), (0, -4.36, 0.25))
    cut(dr, (0, 0, 0), (0, 0, -1))
    p4 = part("p04_airlock", lock, dr,
              tb([(0.82 * cos(rad(a)), -4.42, 0.2 + 0.82 * sin(rad(a))) for a in range(0, 181, 20)], 0.09, OR, 5),
              bx((0.9, 0.1, 0.12), (0, -4.42, 0.85), CY))
    p5 = part("p05_cap", cy(0.95, 0.25, (0, 0, 5.85), W, segs=10), cy(0.6, 0.12, (0, 0, 6.08), CY, segs=10))
    return build("bld_biodome", [p0, p1, p2, p3, p4, p5], (0, -4.9, 0))


def bld_holo():
    HO = mat("#62e6ff", 0.3, emit=1.3)
    HOB = mat("#d5fbff", 0.3, emit=3.0)
    p0 = part("p00_stage", cy(3.4, 0.4, (0, 0, 0), DK, segs=22), cy(3.2, 0.6, (0, 0, 0), W, segs=22),
              ringbox(3.18, 3.3, 0.36, 0.5, OR, 22), cy(1.5, 0.08, (0, -0.7, 0.6), DK2, segs=16),
              tr(1.4, 0.1, (0, -0.7, 0.68), CY, segs=18, rsegs=4), cy(0.6, 0.1, (0, -0.7, 0.62), CYS, segs=12))
    sh = sp(3.25, (0, 0.2, 0.6), W, (1, 0.95, 1.38), segs=20, rings=12)
    cut(sh, (0, 0, 0.6), (0, 0, -1), cap=False)
    cut(sh, (0, 0.55, 0.6), (0, -1, 0.42), cap=False)
    shell(sh, 0.16, mat("#3b4f8a", 0.5))
    edge = []
    p1 = part("p01_shell", sh, [cy(0.3, 0.5, (s * 3.0, 0.4, 0.5), OR, segs=8) for s in (-1, 1)])
    py = []
    for s in (-1, 1):
        x, y = s * 2.55, -1.75
        py += [cy(0.34, 1.9, (x, y, 0.6), W, segs=8, r2=0.24), cy(0.32, 0.25, (x, y, 1.2), OR, segs=8),
               sp(0.3, (x, y, 2.6), CY, segs=8, rings=6), cy(0.3, 0.14, (x, y, 2.4), DK, segs=8)]
    p2 = part("p02_emitters", py)
    c = (0, -0.7)
    X, Y = c
    fig = [lt([(0.0, 1.3), (1.25, 1.4), (1.05, 1.9), (0.5, 3.6), (0.42, 4.0)], HO, loc=(X, Y, 0), segs=12),      # gown
           lt([(0.42, 3.95), (0.62, 4.5), (0.66, 5.0), (0.3, 5.3), (0.2, 5.5)], HO, loc=(X, Y, 0), segs=12),    # torso
           sp(0.62, (X, Y, 6.0), HO, segs=12, rings=8),
           limb("_", (X - 0.6, Y, 4.95), (X - 1.25, Y, 5.9), 0.2, 0.17, HO, 8),
           limb("_", (X - 1.25, Y, 5.9), (X - 1.0, Y, 6.85), 0.17, 0.14, HO, 8),
           limb("_", (X + 0.6, Y, 4.95), (X + 1.45, Y, 4.6), 0.2, 0.17, HO, 8),
           limb("_", (X + 1.45, Y, 4.6), (X + 2.1, Y, 5.2), 0.17, 0.14, HO, 8),
           octa(0.3, 0.42, 0.42, (X - 1.0, Y, 7.3 - 0.5), HOB, segs=4), octa(0.24, 0.34, 0.34, (X + 2.3, Y, 5.6), HOB, segs=4),
           tr(1.45, 0.06, (X, Y, 1.55), HOB, segs=16, rsegs=4), tr(0.95, 0.05, (X, Y, 2.5), HOB, segs=14, rsegs=4),
           tr(0.66, 0.05, (X, Y, 3.3), HOB, segs=12, rsegs=4),
           sp(0.1, (X - 0.22, Y - 0.55, 6.08), HOB, segs=6, rings=4), sp(0.1, (X + 0.22, Y - 0.55, 6.08), HOB, segs=6, rings=4)]
    p3 = bob_part("p03_bob_holo", fig)
    return build("bld_holo", [p0, p1, p2, p3], (0, -3.8, 0))


def bld_laser():
    RED = mat("#ff5a3a", 0.3, emit=3.5)
    p0 = part("p00_base", cy(1.9, 0.35, (0, 0, 0), DK, segs=6), cy(1.55, 0.7, (0, 0, 0), W2, segs=6),
              [bx((0.5, 0.5, 0.5), pol(1.5, a, 0.45), DK, rot=(0, 0, a)) for a in range(0, 360, 60)],
              bx((0.7, 0.12, 0.2), (0, -1.36, 0.45), CY))
    p1 = part("p01_pylon", cy(0.95, 3.4, (0, 0, 0.7), W, segs=12, r2=0.62),
              beams([(pol(0.93, a, 0.9), pol(0.66, a, 3.9)) for a in (30, 150, 270)], 0.14, CY),
              cy(0.86, 0.35, (0, 0, 1.6), OR, segs=12))
    p2 = part("p02_collar", cy(0.85, 0.3, (0, 0, 4.1), DK, segs=12), cy(0.6, 0.25, (0, 0, 4.4), W2, segs=12))
    hz = 5.3
    head = [sp(0.95, (0, 0.15, hz), W, (1, 1.15, 0.85), segs=14, rings=9), cy(0.5, 0.4, (0, 0, 4.6), DK, segs=10),
            orient(cy(0.3, 1.5, (0, 0, 0), DK, segs=10, r2=0.24), (0, -1, 0), (0, -0.35, hz)),
            orient(cy(0.34, 0.14, (0, 0, 0), RED, segs=10), (0, -1, 0), (0, -1.05, hz)),
            orient(cy(0.34, 0.14, (0, 0, 0), RED, segs=10), (0, -1, 0), (0, -1.4, hz)),
            orient(cy(0.2, 0.12, (0, 0, 0), RED, segs=8), (0, -1, 0), (0, -1.82, hz)),
            bx((0.2, 1.2, 0.8), (-0.95, 0.25, hz), OR, bev=0.05), bx((0.2, 1.2, 0.8), (0.95, 0.25, hz), OR, bev=0.05),
            bx((0.5, 0.5, 0.12), (0, -0.2, hz + 0.76), CY), cy(0.03, 0.55, (0.3, 0.7, 6.0), DK, segs=5),
            sp(0.08, (0.3, 0.7, 6.6 - 0.08), RED, segs=6, rings=4)]
    p3 = spin_part("p03_spin_head", (0, 0), head)
    return build("bld_laser", [p0, p1, p2, p3], (0, -2.2, 0), muzzle=(0, -1.95, hz))


def bld_fence():
    X = 1.68
    p0 = part("p00_feet", [cy(0.32, 0.25, (s * X, 0, 0), DK, segs=8) for s in (-1, 1)])
    p1 = part("p01_pylons", [[cy(0.24, 2.05, (s * X, 0, 0.25), W, segs=8, r2=0.18), cy(0.25, 0.22, (s * X, 0, 0.65), OR, segs=8),
                              cy(0.22, 0.14, (s * X, 0, 2.3), DK, segs=8)] for s in (-1, 1)])
    p2 = part("p02_bars", [bx((2 * X - 0.3, 0.1, 0.12), (0, 0, z), CY) for z in (0.75, 1.25, 1.75)],
              bx((2 * X - 0.3, 0.04, 1.1), (0, 0, 1.25), CYS))
    p3 = part("p03_lamps", [sp(0.2, (s * X, 0, 2.4), ORG, segs=8, rings=5) for s in (-1, 1)])
    return build("bld_fence", [p0, p1, p2, p3], (0, -0.8, 0))


def bld_simchamber():
    GD = mat("#1d2a4a", 0.4)
    p0 = part("p00_base", cy(3.7, 0.3, (0, 0, 0), DK, segs=6), cy(3.45, 0.5, (0, 0, 0), W2, segs=6))
    fy = -3.2 * cos(rad(30))
    panels = [bx((1.9, 0.12, 1.1), pol(3.2 * cos(rad(30)) + 0.01, a, 1.5), DK2, rot=(0, 0, a + 90)) for a in (30, 90, 150, 210, 330)]
    glows = [bx((1.5, 0.14, 0.12), pol(3.2 * cos(rad(30)) + 0.01, a, 1.5), CY, rot=(0, 0, a + 90)) for a in (30, 90, 150, 210, 330)]
    p1 = part("p01_walls", cy(3.2, 2.1, (0, 0, 0.5), W, segs=6), panels, glows,
              bx((1.7, 0.4, 1.75), (0, fy, 1.375), OR, bev=0.06), bx((1.15, 0.46, 1.4), (0, fy - 0.02, 1.2), DK2),
              bx((1.15, 0.48, 0.1), (0, fy - 0.02, 1.98), CY))
    posts = []
    for a in range(0, 360, 60):
        x, y, _ = pol(3.2, a)
        posts += [bx((0.6, 0.6, 2.9), (x, y, 1.95), W2, rot=(0, 0, a)), bx((0.4, 0.4, 0.3), (x, y, 3.5), ORG, rot=(0, 0, a))]
    p2 = part("p02_posts", posts, ringbox(2.7, 3.25, 2.55, 2.8, W, 6))
    R, H, z0 = 2.75, 3.05, 2.8
    grid = []
    for el in (22, 45, 68):
        grid.append(tr(R * cos(rad(el)) + 0.03, 0.055, (0, 0, z0 + H * sin(rad(el))), CY, segs=18, rsegs=4))
    for a in range(0, 360, 30):
        grid.append(tb([(R * cos(rad(e)) * cos(rad(a)) * 1.012, R * cos(rad(e)) * sin(rad(a)) * 1.012, z0 + H * sin(rad(e)) * 1.012)
                        for e in range(0, 91, 15)], 0.05, CY, 4))
    p3 = part("p03_dome", dome(R, H, (0, 0, z0), GD, segs=18, rings=6), grid)
    p4 = part("p04_node", cy(0.5, 0.2, (0, 0, 5.8), W, segs=10), sp(0.26, (0, 0, 6.2 - 0.26), ORG, segs=8, rings=6))
    return build("bld_simchamber", [p0, p1, p2, p3, p4], (0, -3.6, 0))


def bld_launchpad():
    R = 5.25
    a_n = math.degrees(math.asin(0.85 / R))
    n = 30
    out = [pol(R, a_n + (360 - 2 * a_n) * i / n)[:2] for i in range(n + 1)]
    out += [(-1.0, -0.85), (-1.0, 0.85)]
    pad = extrude(out, 0, 0.6, CONC)
    marks = [sector(4.0, 4.3, 12, 348, 0.6, 0.64, OR, 28), sector(2.2, 2.4, 25, 335, 0.6, 0.64, W, 20)]
    marks += [beam(pol(4.45, a, 0.62), pol(5.1, a, 0.62), 0.45, mat("paint_yellow"), 0.05) for a in range(30, 331, 30) if a != 90]
    lights = [bx((0.22, 0.22, 0.1), pol(4.75, a, 0.65), CY) for a in range(15, 360, 30) if 15 < a < 345]
    p0 = part("p00_pad", pad, marks, lights)
    tr_ = [bx((6.2, 1.7, 0.1), (2.15, 0, 0.1), DK2), bx((6.0, 0.5, 0.06), (2.2, 0, 0.18), ORG),
           beam((-1.0, 0, 0.6), (0.2, 0, 0.12), 1.7, CONC_D, 0.12),
           bx((6.2, 0.12, 0.7), (2.15, -0.9, 0.36), DK), bx((6.2, 0.12, 0.7), (2.15, 0.9, 0.36), DK),
           ringbox(1.15, 1.6, 0.6, 0.72, DK, 16),
           beams([((-0.2, -1.2, 0.66), (-0.2, 1.2, 0.66)), ((0.9, -1.2, 0.66), (0.9, 1.2, 0.66))], 0.3, DK, 0.12)]
    p1 = part("p01_trench", tr_)
    gx, gy, s = 0.0, 4.25, 0.62
    posts = [((gx + sx * s, gy + sy * s, 0.6), (gx + sx * s, gy + sy * s, 5.9)) for sx in (-1, 1) for sy in (-1, 1)]
    rings, diag = [], []
    lv = [0.6, 1.9, 3.2, 4.5, 5.8]
    for i, z in enumerate(lv):
        c4 = [(gx - s, gy - s, z), (gx + s, gy - s, z), (gx + s, gy + s, z), (gx - s, gy + s, z)]
        rings += [(c4[k], c4[(k + 1) % 4]) for k in range(4)]
        if i < len(lv) - 1:
            z2 = lv[i + 1]
            f = i % 2
            diag += [((gx - s if f else gx + s, gy - s, z), (gx + s if f else gx - s, gy - s, z2)),
                     ((gx + s, gy - s if f else gy + s, z), (gx + s, gy + s if f else gy - s, z2)),
                     ((gx - s, gy + s if f else gy - s, z), (gx - s, gy - s if f else gy + s, z2))]
    p2 = part("p02_gantry", beams(posts, 0.16, W), beams(rings, 0.12, W), beams(diag, 0.1, OR),
              bx((1.7, 1.7, 0.16), (gx, gy, 5.95), W2), bx((0.5, 0.5, 0.25), (gx, gy, 6.15), DK),
              sp(0.16, (gx, gy, 6.4 - 0.16), ORG, segs=8, rings=5),
              beam((gx, gy - s, 4.5), (gx, 1.75, 4.5), 0.3, W2, 0.3), bx((0.9, 0.3, 0.6), (gx, 1.7, 4.5), OR),
              beam((gx, gy - s, 2.3), (gx, 2.0, 2.3), 0.22, W2, 0.22), bx((0.6, 0.22, 0.4), (gx, 1.95, 2.3), OR))
    fl = []
    for a in (215, 325, 145):
        x, y, _ = pol(4.85, a)
        d = Vector((-x, -y, 0)).normalized()
        fl += [cy(0.2, 0.2, (x, y, 0.6), DK, segs=6), beam((x, y, 0.6), (x, y, 4.3), 0.14, W2),
               bx((0.9, 0.3, 0.6), (x + d.x * 0.1, y + d.y * 0.1, 4.45), DK, rot=(0, 0, a + 90)),
               bx((0.74, 0.1, 0.44), (x + d.x * 0.28, y + d.y * 0.28, 4.45), YEL, rot=(0, 0, a + 90))]
    p3 = part("p03_floodlights", fl)
    tk = []
    for (x, y, r) in ((-3.3, 3.0, 0.8), (-4.2, 1.6, 0.6)):
        tk += [sp(r, (x, y, 0.6 + r + 0.2), W, segs=12, rings=8), cy(r * 0.6, 0.3, (x, y, 0.6), DK, segs=8),
               tr(r, 0.06, (x, y, 0.6 + r + 0.2), OR, segs=12, rsegs=4)]
    tk.append(tb([(-3.3, 3.0, 1.0), (-1.8, 3.9, 0.9), (-0.6, 4.2, 0.9)], 0.09, OR, 5))
    p4 = part("p04_tanks", tk)
    return build("bld_launchpad", [p0, p1, p2, p3, p4], (0, -5.6, 0), pad=(0, 0, 0.72))


def bld_reactor():
    PL = mat("#ff9a3a", 0.3, emit=3.2)
    c = Vector((0, -0.75, 2.35))
    R, r = 2.05, 0.85
    p0 = part("p00_base", cy(3.9, 0.3, (0, 0, 0), DK, segs=8), cy(3.6, 0.5, (0, 0, 0), W2, segs=8),
              tr(R, 0.12, (c.x, c.y, 0.5), CY, segs=20, rsegs=4))
    sup = []
    for a in (45, 135, 225, 315):
        x, y = c.x + R * cos(rad(a)), c.y + R * sin(rad(a))
        sup += [cy(0.42, 1.25, (x, y, 0.5), W, segs=8, r2=0.3), cy(0.44, 0.2, (x, y, 0.8), OR, segs=8)]
    p1 = part("p01_cradle", sup)
    segs_ = []
    for k in range(6):
        a0 = k * 60 + 8
        pts = [(c.x + R * cos(rad(a0 + i * 11)), c.y + R * sin(rad(a0 + i * 11)), c.z) for i in range(5)]
        segs_.append(tb(pts, r, W, 10))
        am = a0 + 22
        segs_.append(tr(r + 0.04, 0.07, (c.x + R * cos(rad(am)), c.y + R * sin(rad(am)), c.z), CY, segs=10, rsegs=4, rot=(90, 0, am)))
    p2 = part("p02_torus", tr(R, r * 0.8, c, PL, segs=24, rsegs=8), segs_)
    p3 = part("p03_core", cy(0.7, 3.9, (c.x, c.y, 0.5), W, segs=12, r2=0.55), cy(0.74, 0.5, (c.x, c.y, 1.3), CY, segs=12),
              cy(0.66, 0.5, (c.x, c.y, 3.0), CY, segs=12), cy(0.7, 0.3, (c.x, c.y, 3.7), OR, segs=12),
              sp(0.5, (c.x, c.y, 4.5), CY, segs=10, rings=6))
    tw = []
    for s in (-1, 1):
        x, y = s * 2.2, 2.65
        tw += [lt([(1.05, 0.5), (0.78, 2.6), (0.7, 4.8), (0.86, 7.6), (0.95, 8.2), (0.8, 8.2), (0.7, 7.7)], W, loc=(x, y, 0), segs=14),
               cy(0.72, 0.1, (x, y, 7.7), CYS, segs=12), ringbox(0.7, 0.9, 2.0, 2.4, OR, 14),
               ringbox(0.7, 0.8, 5.2, 5.5, CY, 14)]
    p4 = part("p04_towers", tw)
    pipes = [tb([(s * 2.2, 2.0, 1.1), (s * 1.6, 1.2, 1.1), (s * 0.5, -0.2, 1.2)], 0.16, OR, 6) for s in (-1, 1)]
    p5 = part("p05_pipes", pipes)
    return build("bld_reactor", [p0, p1, p2, p3, p4, p5], (0, -4.3, 0), smoke=(2.2, 2.65, 8.2))


def bld_maglev():
    p0 = part("p00_platform", bx((9.0, 4.8, 0.3), (0, 0, 0.15), DK, bev=0.08), bx((8.0, 2.6, 0.3), (0, 1.0, 0.45), W2, bev=0.06),
              bx((8.0, 0.2, 0.06), (0, -0.2, 0.62), OR), bx((1.8, 1.1, 0.2), (0, -1.9, 0.38), W2))
    ry, rz = -1.2, 1.55
    py = []
    for x in (-3.5, 0, 3.5):
        py += [cy(0.42, 1.2, (x, ry, 0.3), W, segs=8, r2=0.26), bx((0.9, 0.8, 0.2), (x, ry, 1.45), W2)]
    p1 = part("p01_rail", py, bx((9.4, 0.75, 0.32), (0, ry, rz + 0.16), W, bev=0.06),
              bx((9.4, 0.4, 0.14), (0, ry, rz + 0.37), CY), bx((9.3, 0.84, 0.12), (0, ry, rz + 0.1), CY))
    ribs = []
    ell = lambda a, k=1.0: (2.35 * k * cos(rad(a)), 4.95 * k * sin(rad(a)) if False else (0.3 + 4.8 * k * sin(rad(a))))
    for x in (-2.6, 2.6):
        pts = [(x, ell(a)[0], ell(a)[1]) for a in range(180, -1, -15)]
        ribs.append(tb(pts, 0.26, W, 8))
        ribs += [cy(0.42, 0.3, (x, s * 2.35, 0.3), OR, segs=8) for s in (-1, 1)]
    p2 = part("p02_arch", ribs)
    can = []
    angs = list(range(0, 111, 10))
    pts = [(0, ell(a, 1.0)[0], ell(a, 1.0)[1] + 0.02) for a in angs]
    for i in range(len(pts) - 1):
        m = GL if 3 <= i <= 8 else W
        can.append(beam(pts[i], pts[i + 1], 5.2, m, 0.1))
    can.append(bx((5.0, 0.1, 0.14), (0, ell(110)[0] - 0.05, ell(110)[1] + 0.05), CY, rot=(-20, 0, 0)))
    p3 = part("p03_canopy", can)
    px, pz = 0.2, rz + 0.42 + 0.62
    pz += 0.1
    pod = [sp(1.0, (px, ry, pz), W, (2.2, 0.72, 0.7), segs=14, rings=8),
           sp(1.0, (px, ry, pz + 0.12), CYS, (1.75, 0.75, 0.42), segs=12, rings=6),
           sp(1.0, (px, ry, pz - 0.2), OR, (2.23, 0.74, 0.2), segs=14, rings=4),
           bx((2.6, 0.5, 0.14), (px, ry, rz + 0.48), DK)]
    p4 = part("p04_pod", pod)
    sg = [cy(0.14, 2.6, (4.0, 1.4, 0.3), W, segs=6), bx((0.9, 0.2, 0.9), (4.0, 1.4, 3.2), DK2, bev=0.05),
          bx((0.66, 0.24, 0.66), (4.0, 1.4, 3.2), ORG),
          cy(0.14, 2.0, (-4.0, 1.4, 0.3), W, segs=6), sp(0.26, (-4.0, 1.4, 2.5), CY, segs=8, rings=6)]
    p5 = part("p05_signs", sg)
    return build("bld_maglev", [p0, p1, p2, p3, p4, p5], (0, -2.9, 0))


# =================================================================== AGE 9 ==
def wedge(x0, x1, y0, y1, z0, zt0, zt1, m):
    """Slab whose top slopes from zt0 (at x0) to zt1 (at x1)."""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, zt0), (x1, y0, zt1), (x1, y1, zt1), (x0, y1, zt0)]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return poly("_", v, f, m)


def gcube(s, loc, rz, m, gm, bev=0.0):
    """Dark cube with a glowing belt."""
    o = join([bx((s, s, s), (0, 0, 0), m, bev=bev), bx((s * 1.04, s * 1.04, s * 0.13), (0, 0, 0), gm)])
    return xform(o, loc, (0, 0, rz))


def bld_core():
    SEAM = mat("#6affc0", 0.3, emit=4.0)
    lines = [beam(pol(2.9, a, 0.62), pol(4.85, a, 0.62), 0.12, NG, 0.06) for a in range(22, 360, 45)]
    lines += [beam(pol(5.15, a, 0.32), pol(6.0, a, 0.32), 0.12, NC, 0.06) for a in range(0, 360, 45)]
    p0 = part("p00_base", cy(6.25, 0.3, (0, 0, 0), SYD, segs=8), cy(5.0, 0.6, (0, 0, 0), SY, segs=8), lines,
              ringbox(3.9, 4.05, 0.58, 0.64, NC, 8), bx((0.7, 3.2, 0.06), (0, -3.4, 0.62), SEAM))
    y = -1.74
    x = -2.84
    l_lines = [path([(-2.3, y, 1.6), (-2.3, y, 7.0), (-1.2, y, 8.1), (-1.2, y, 12.6)], 0.1, NC),
               path([(-0.8, y, 1.2), (-0.8, y, 4.6), (-1.7, y, 5.5), (-1.7, y, 6.4)], 0.1, NP),
               bx((0.5, 0.1, 0.5), (-1.7, y, 10.2), NG), bx((0.3, 0.1, 0.3), (-2.3, y, 9.0), NP),
               path([(x, -0.8, 2.0), (x, -0.8, 8.5), (x, 0.5, 9.8), (x, 0.5, 12.2)], 0.1, NG)]
    p1 = part("p01_slab_west", wedge(-2.8, -0.35, -1.7, 1.7, 0.6, 13.0, 15.2, SY), l_lines)
    x = 2.84
    r_lines = [path([(2.2, y, 2.0), (2.2, y, 9.2), (1.3, y, 10.1), (1.3, y, 14.6)], 0.1, NG),
               path([(0.9, y, 1.6), (0.9, y, 4.0), (1.7, y, 4.8), (1.7, y, 7.4)], 0.1, NC),
               bx((0.5, 0.1, 0.5), (0.95, y, 12.2), NP), bx((0.3, 0.1, 0.3), (2.2, y, 11.4), NC),
               path([(x, -0.9, 1.8), (x, -0.9, 6.0), (x, 0.3, 7.2), (x, 0.3, 12.8)], 0.1, NP),
               path([(x, 0.95, 2.2), (x, 0.95, 10.0)], 0.1, NC), bx((0.1, 0.5, 0.5), (x, -0.9, 9.6), NG)]
    p2 = part("p02_slab_east", bx((2.1, 3.0, 0.5), (1.55, 0, 0.8), SEAM), wedge(0.35, 2.8, -1.7, 1.7, 1.05, 16.0, 13.6, SY), r_lines)
    p3 = part("p03_seam", bx((0.74, 2.9, 15.5), (0, 0, 0.6 + 7.75), SEAM))
    cubes = [tr(4.7, 0.07, (0, 0, 9.0), NC, segs=32, rsegs=4)]
    for k in range(6):
        a = k * 60 + 15
        s = [1.05, 0.7, 0.9, 1.15, 0.65, 0.9][k]
        z = 9.0 + [0.25, -0.4, 0.5, -0.2, 0.45, -0.5][k]
        cubes.append(gcube(s, pol(4.7, a, z), a + 25 * k, SYL, [NC, NP, NG][k % 3]))
    p4 = spin_part("p04_spin_orbit", (0, 0), cubes)
    sh = []
    for i, a in enumerate((45, 135, 225, 315)):
        px, py, _ = pol(4.95, a)
        h = [3.4, 2.6, 2.9, 3.8][i]
        sh += [bx((0.85, 0.85, h), (px, py, 1.1 + h / 2), SY, rot=(0, 0, a)), bx((0.5, 0.5, 0.12), (px, py, 1.1 + h + 0.03), NP, rot=(0, 0, a)),
               bx((0.9, 0.9, 0.12), (px, py, 1.1 + h * 0.6), [NG, NC, NP, NC][i], rot=(0, 0, a)),
               bx((0.5, 0.5, 0.08), (px, py, 0.64), NG, rot=(0, 0, a))]
    p5 = part("p05_shards", sh)
    p6 = part("p06_cap", octa(0.85, 0.95, 0.65, (0, 0, 17.05), NC, segs=4), bx((0.3, 0.3, 0.3), (0, 0, 16.2), SEAM))
    return build("bld_core", [p0, p1, p2, p3, p4, p5, p6], (0, -6.6, 0))


def bld_lattice():
    p0 = part("p00_base", cy(2.9, 0.25, (0, 0, 0), SYD, segs=6), cy(2.35, 0.42, (0, 0, 0), SY, segs=6),
              ringbox(1.7, 1.85, 0.4, 0.46, NG, 6), bx((0.6, 1.0, 0.05), (0, -2.0, 0.44), NG))
    c = 2.0
    posts = [((sx * c, sy * c, 0.25), (sx * c, sy * c, 8.0)) for sx in (-1, 1) for sy in (-1, 1)]
    bars = []
    for z in (3.02, 5.0, 6.82, 8.0):
        bars += [((-c, -c, z), (c, -c, z)), ((c, -c, z), (c, c, z)), ((c, c, z), (-c, c, z)), ((-c, c, z), (-c, -c, z))]
    nodes = [bx((0.3, 0.3, 0.3), (sx * c, sy * c, z), NG) for sx in (-1, 1) for sy in (-1, 1) for z in (3.02, 6.82)]
    nodes += [bx((0.3, 0.3, 0.3), (sx * c, sy * c, z), NC) for sx in (-1, 1) for sy in (-1, 1) for z in (5.0, 8.05)]
    p1 = part("p01_frame", beams(posts, 0.16, SYL), beams(bars, 0.1, SYL), nodes)

    def cell(s, loc, rz, gm):
        o = [bx((s, s, s), (0, 0, 0), SY, bev=0.06), bx((s * 0.6, s + 0.08, s * 0.5), (0, 0, 0.03 * s), gm),
             bx((s + 0.08, s * 0.28, s * 0.6), (0, 0, 0), gm), bx((s * 1.03, s * 1.03, 0.09), (0, 0, -s * 0.38), SYL),
             bx((s * 0.5, s * 0.5, 0.06), (0, 0, s * 0.5), SYL)]
        return xform(join(o), loc, (0, 0, rz))
    p2 = bob_part("p02_bob_cell1", cell(2.15, (0, 0, 1.8), 0, NC))
    p3 = bob_part("p03_bob_cell2", cell(1.8, (0.3, -0.25, 4.0), 22, NG))
    p4 = bob_part("p04_bob_cell3", cell(1.5, (-0.3, 0.2, 5.9), 45, NP))
    p5 = bob_part("p05_bob_cell4", cell(1.15, (0.2, 0.1, 7.5), 12, NC))
    return build("bld_lattice", [p0, p1, p2, p3, p4, p5], (0, -3.1, 0))


def bld_cache():
    p0 = part("p00_base", bx((6.8, 6.4, 0.22), (0, 0, 0.11), SYD), bx((5.6, 5.6, 0.12), (0, 0, 0.28), SY),
              [bx((6.5, 0.1, 0.05), (0, sy * 3.0, 0.24), NG) for sy in (-1, 1)],
              [bx((0.1, 6.1, 0.05), (sx * 3.2, 0, 0.24), NG) for sx in (-1, 1)])
    z0 = 0.34
    p1 = part("p01_joints", bx((4.5, 4.5, 2.0), (0, 0, z0 + 1.1), NG), bx((1.5, 1.5, 0.3), (-0.95, -0.75, z0 + 2.3), NG),
              bx((1.5, 1.5, 0.3), (1.2, 0.95, z0 + 2.3), NG), bx((0.6, 0.6, 0.3), (-0.95, -0.75, z0 + 4.25), NG))
    low = []
    for (x, y, m) in ((-1.3, -1.3, SY), (1.3, -1.35, SYL), (-1.3, 1.3, SYL), (1.35, 1.3, SY)):
        low += [bx((2.2, 2.2, 2.2), (x, y, z0 + 1.1), m, bev=0.05), bx((0.5, 0.08, 0.5), (x + 0.5, y - 1.1, z0 + 1.55), NG),
                bx((0.08, 0.9, 0.12), (x + 1.1 if x > 0 else x - 1.1, y, z0 + 0.6), NG)]
    p2 = part("p02_cubes_low", low)
    side = [bx((1.4, 1.4, 1.4), (2.68, -0.3, 0.22 + 0.7), SYD, bev=0.04), bx((1.44, 0.4, 0.1), (2.68, -0.3, 1.2), NG),
            bx((1.3, 1.3, 1.3), (-2.72, 0.9, 0.22 + 0.65), SYD, bev=0.04), bx((1.34, 0.4, 0.1), (-2.72, 0.9, 1.1), NG)]
    p3 = part("p03_cubes_side", side)
    z1 = z0 + 2.2 + 0.2
    up = [bx((1.8, 1.8, 1.8), (-0.95, -0.75, z1 + 0.9), SYL, bev=0.05), bx((0.5, 0.08, 0.5), (-0.6, -1.65, z1 + 1.2), NG),
          bx((1.8, 1.8, 1.8), (1.2, 0.95, z1 + 0.9), SY, bev=0.05), bx((0.08, 0.5, 0.5), (2.1, 0.6, z1 + 1.2), NG),
          bx((0.5, 0.08, 0.5), (1.5, 0.05, z1 + 1.2), NG)]
    p4 = part("p04_cubes_high", up)
    z2 = z1 + 1.8 + 0.18
    p5 = part("p05_cube_top", xform(join([bx((0.85, 0.85, 0.85), (0, 0, 0), SYD), bx((0.89, 0.89, 0.12), (0, 0, 0), NG)]),
                                    (-0.95, -0.75, z2 + 0.43), (0, 0, 30)))
    return build("bld_cache", [p0, p1, p2, p3, p4, p5], (0, -3.6, 0))


def bld_mindcore():
    BR = mat("#ff62cf", 0.4, emit=1.0)
    HOT = mat("#ffd0f4", 0.3, emit=4.0)
    p0 = part("p00_base", cy(3.7, 0.28, (0, 0, 0), SYD, segs=6), cy(3.1, 0.5, (0, 0, 0), SY, segs=6),
              ringbox(1.9, 2.08, 0.48, 0.54, NP, 6), cy(1.0, 0.08, (0, 0, 0.5), NP, segs=6),
              [beam(pol(2.1, a, 0.52), pol(3.0, a, 0.52), 0.1, NC, 0.05) for a in range(0, 360, 60)])
    arcs = []
    for a in (45, 135, 225, 315):
        d = Vector((cos(rad(a)), sin(rad(a)), 0))
        pts = bez(pol(3.1, a, 0.3), pol(4.5, a, 5.2), pol(1.45, a, 9.5), 10)
        rr = taper(11, 0.5, 0.1)
        arcs.append(tube("_", pts, rr, SY, 4))
        arcs.append(tube("_", [p - d * r * 0.85 for p, r in zip(pts[1:], rr[1:])], [0.07] * 10, NC, 4))
    p1 = part("p01_arcs", arcs)
    cz = 5.5
    lobes = [blob("_", 1.5, (-0.72, 0, cz), (0.82, 1.25, 1.02), BR, seed=3, amount=0.16, freq=1.6, sub=2, smooth=False),
             blob("_", 1.5, (0.72, 0, cz), (0.82, 1.25, 1.02), BR, seed=8, amount=0.16, freq=1.6, sub=2, smooth=False),
             sp(1.0, (0, 0, cz), HOT, (0.42, 1.55, 1.25), segs=10, rings=6),
             octa(0.5, 0.2, 0.9, (0, 0.2, cz - 1.35), HOT, segs=5)]
    p2 = bob_part("p02_bob_core", lobes)
    p3 = part("p03_ring", tr(2.55, 0.08, (0, 0, cz), NC, segs=24, rsegs=4, rot=(18, 0, 0)),
              tr(2.25, 0.06, (0, 0, cz), NG, segs=24, rsegs=4, rot=(-24, 20, 0)))
    p4 = part("p04_cap", octa(0.5, 0.62, 0.5, (0, 0, 9.58), NC, segs=4),
              beams([(pol(1.4, a, 9.45), (0, 0, 9.6)) for a in (45, 135, 225, 315)], 0.06, NP))
    return build("bld_mindcore", [p0, p1, p2, p3, p4], (0, -3.6, 0))


def _ico_parts(R, c, zcut, sub=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=R)
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zcut),
                           plane_no=(0, 0, -1), clear_outer=True)
    edges = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges]
    bm.free()
    return edges


def bld_assembler():
    grid = [bx((4.0, 0.07, 0.05), (0, -2.0 + i * 0.8, 0.46), NG) for i in range(6)]
    grid += [bx((0.07, 4.0, 0.05), (-2.0 + i * 0.8, 0, 0.46), NG) for i in range(6)]
    p0 = part("p00_base", bx((8.2, 6.4, 0.25), (0, 0, 0.125), SYD), bx((4.6, 4.6, 0.2), (0, 0, 0.34), SY), grid)
    legs = []
    for s in (-1, 1):
        legs += [bx((0.9, 1.7, 6.0), (s * 3.62, 0, 0.25 + 3.0), SY), bx((0.94, 0.12, 4.6), (s * 3.62, -0.5, 3.2), NP),
                 bx((0.5, 1.74, 0.12), (s * 3.62, 0, 1.2), NC), bx((1.3, 2.1, 0.3), (s * 3.42, 0, 0.4), SYL)]
    p1 = part("p01_legs", legs)
    p2 = part("p02_bridge", bx((8.14, 1.3, 0.85), (0, 0, 6.25 + 0.425), SYL), bx((7.0, 1.34, 0.1), (0, 0, 6.6), NC),
              bx((0.5, 0.5, 0.12), (-3.2, 0, 7.14), NP), bx((0.5, 0.5, 0.12), (3.2, 0, 7.14), NP))
    hd = [bx((1.5, 1.5, 0.5), (0, 0, 6.0), SY), orient(cy(0.85, 0.9, (0, 0, 0), SYD, segs=4, r2=0.2), (0, 0, -1), (0, 0, 5.75)),
          bx((1.54, 0.3, 0.1), (0, 0, 6.0), NG), sp(0.22, (0, 0, 4.82), NC, segs=8, rings=5)]
    p3 = part("p03_printhead", hd)
    c = Vector((0, 0, 0.44 + 1.5))
    zc = c.z + 0.3
    solid = ico("_", 1.5, c, m=SYL, sub=2, smooth=False)
    cut(solid, (0, 0, zc), (0, 0, 1), cap=True, cap_m=NG)
    wire = beams(_ico_parts(1.5, c, zc), 0.07, NG)
    p4 = part("p04_print", solid, wire, bx((1.2, 0.1, 0.1), (0, -1.42, 1.3), NP), bx((0.1, 1.2, 0.1), (1.42, 0, 1.3), NP))
    p5 = part("p05_beam", cy(0.1, 4.75 - c.z - 1.5, (0, 0, c.z + 1.5), NC, segs=6), cy(0.3, 0.06, (0, 0, zc + 0.02), NC, segs=8),
              tr(0.4, 0.05, (0, 0, 4.2), NC, segs=10, rsegs=4))
    fd = [gcube(0.7, (-2.5, -2.2, 0.85), 15, SYL, NP), gcube(0.55, (-2.45, -2.25, 1.75), 40, SYL, NP),
          gcube(0.4, (-2.5, -2.2, 2.45), 70, SYL, NP), gcube(0.6, (2.5, 2.2, 0.8), 30, SYL, NG)]
    p6 = part("p06_feed", fd)
    return build("bld_assembler", [p0, p1, p2, p3, p4, p5, p6], (0, -3.6, 0))


def bld_synthesizer():
    ORB = mat("#c9ff5a", 0.3, emit=3.2)
    p0 = part("p00_base", cy(3.2, 0.25, (0, 0, 0), SYD, segs=6), cy(2.7, 0.42, (0, 0, 0), SY, segs=6),
              ringbox(2.0, 2.15, 0.4, 0.46, NG, 6))
    p1 = part("p01_bowl", lt([(0.9, 0.4), (1.0, 0.9), (1.7, 1.5), (1.75, 1.75), (1.45, 1.75), (0.6, 1.2), (0, 1.2)], SYL, segs=6),
              ringbox(1.5, 1.72, 1.74, 1.8, NG, 6))
    nz = []
    for a in range(30, 360, 60):
        pts = [Vector(pol(2.75, a, 0.3)), Vector(pol(3.05, a, 2.4)), Vector(pol(2.6, a, 4.0)), Vector(pol(1.75, a, 4.3)), Vector(pol(1.45, a, 3.75))]
        nz.append(tube("_", pts, [0.34, 0.3, 0.26, 0.2, 0.13], SY, 4))
        nz.append(sp(0.17, pol(1.38, a, 3.62), NG, segs=6, rings=4))
        nz.append(bx((0.5, 0.5, 0.1), pol(3.02, a, 2.2), NC, rot=(0, 0, a)))
    p2 = part("p02_nozzles", nz)
    p3 = part("p03_orb", sp(1.1, (0, 0, 2.95), ORB, segs=14, rings=9), tr(1.25, 0.05, (0, 0, 2.95), NG, segs=16, rsegs=4))
    p4 = part("p04_halo", flat(ringbox(1.55, 2.1, 5.05, 5.35, SY, 6)), ringbox(1.6, 1.75, 5.0, 5.06, NC, 6),
              octa(0.42, 0.55, 0.45, (0, 0, 5.65), NP, segs=4))
    tray = [bx((1.5, 0.8, 0.14), (0, -2.35, 0.5), SYL)]
    tray += [bx((0.3, 0.3, 0.3), (x, -2.35, 0.72), NP) for x in (-0.45, 0, 0.45)]
    p5 = part("p05_tray", tray)
    return build("bld_synthesizer", [p0, p1, p2, p3, p4, p5], (0, -3.3, 0))


def bld_dronehive():
    p0 = part("p00_base", cy(2.2, 0.25, (0, 0, 0), SYD, segs=6), cy(1.95, 0.5, (0, 0, 0), SY, segs=6),
              ringbox(1.96, 2.04, 0.3, 0.38, NP, 6))
    r0, r1, z0, z1 = 1.7, 1.2, 0.5, 5.3
    cells = []
    for k in range(6):
        a = 30 + 60 * k
        d = Vector((cos(rad(a)), sin(rad(a)), 0.1)).normalized()
        for j, z in enumerate((1.2, 2.05, 2.9, 3.75, 4.6)):
            t = (z - z0) / (z1 - z0)
            ap = (r0 + (r1 - r0) * t) * cos(rad(30)) + 0.01
            offs = (-0.34, 0.34) if j % 2 == 0 and j < 4 else (0,)
            for o in offs:
                px = ap * cos(rad(a)) - o * sin(rad(a))
                py = ap * sin(rad(a)) + o * cos(rad(a))
                m = NC if (k + j) % 4 == 0 else NP
                cells.append(orient(cy(0.3, 0.08, (0, 0, 0), m, segs=6), d, (px, py, z)))
    p1 = part("p01_tower", cy(r0, z1 - z0, (0, 0, z0), SY, segs=6, r2=r1), cells)
    p2 = part("p02_collar", cy(1.5, 0.25, (0, 0, 5.3), SYL, segs=6), cy(1.0, 0.2, (0, 0, 5.55), SYD, segs=6))
    cr = [flat(ringbox(0.95, 1.55, 5.85, 6.2, SY, 6)), ringbox(1.5, 1.6, 5.95, 6.08, NP, 6)]
    for a in range(0, 360, 60):
        cr.append(tube("_", [Vector(pol(1.3, a, 6.1)), Vector(pol(1.75, a, 6.6)), Vector(pol(1.55, a, 7.2))], [0.22, 0.16, 0.03], SY, 4))
    cr += [octa(0.42, 0.55, 0.5, (0, 0, 6.5), NP, segs=4), beams([(pol(0.95, a, 6.0), (0, 0, 6.0)) for a in (0, 120, 240)], 0.1, SYL)]
    p3 = spin_part("p03_spin_crown", (0, 0), cr)
    dr = []
    for (x, y, z) in ((1.7, -0.9, 4.5), (-1.75, -0.6, 3.1), (0.5, 1.75, 5.0)):
        dr += [octa(0.26, 0.16, 0.16, (x, y, z), SYL, segs=4), sp(0.1, (x, y, z - 0.02), NC, segs=6, rings=4),
               bx((0.7, 0.06, 0.04), (x, y, z + 0.1), SYL), bx((0.06, 0.7, 0.04), (x, y, z + 0.1), SYL)]
    p4 = part("p04_drones", dr)
    return build("bld_dronehive", [p0, p1, p2, p3, p4], (0, -2.5, 0), muzzle=(0, 0, 6.5))


def bld_gridwall():
    p0 = part("p00_rail", bx((4.0, 0.55, 0.18), (0, 0, 0.09), SYD), bx((3.7, 0.14, 0.06), (0, 0, 0.2), NP))
    p1 = part("p01_slabs_low", [bx((1.1, 0.36, 1.05), (x, 0, z), m, bev=0.04) for (x, z, m) in ((-1.4, 0.98, SY), (0, 1.06, SYL), (1.4, 0.98, SY))])
    links = [bx((3.8, 0.1, 0.1), (0, 0, 1.0), NP), bx((3.8, 0.1, 0.1), (0, 0, 1.72), NP)]
    links += [bx((0.1, 0.1, 2.3), (x, 0, 1.25), NP) for x in (-0.7, 0.7)]
    links += [bx((0.1, 0.1, 1.6), (x, 0, 0.9), NP) for x in (-1.95, 1.95)]
    p2 = part("p02_links", links)
    p3 = part("p03_slabs_top", [bx((1.3, 0.36, 0.9), (x, 0, z), m, bev=0.04) for (x, z, m) in ((-0.7, 2.3, SYL), (0.7, 2.35, SY))],
              [bx((0.45, 0.36, 0.7), (x, 0, 2.2), SYD) for x in (-1.75, 1.75)])
    return build("bld_gridwall", [p0, p1, p2, p3], (0, -0.8, 0))


def bld_warpgate():
    cz = 5.2

    def half(lower, m, r_in, r_out, d):
        o = flat(ringbox(r_in, r_out, -d, d, m, 12))
        xform(o, (0, 0, cz), (90, 0, 0))
        cut(o, (0, 0, cz), (0, 0, 1 if lower else -1))
        return o
    lines = [beam((sx * 1.2, -2.2, 0.42), (sx * 1.2, -0.6, 0.42), 0.12, NC, 0.05) for sx in (-1, 1)]
    lines += [beam((sx * x, -2.2, 0.42), (sx * x, 2.2, 0.42), 0.1, NG, 0.05) for sx in (-1, 1) for x in (3.2, 4.9)]
    p0 = part("p00_base", bx((10.5, 4.6, 0.25), (0, 0, 0.125), SYD), bx((9.6, 3.6, 0.15), (0, 0, 0.32), SY),
              bx((5.0, 1.9, 1.0), (0, 0, 0.75), SYL, bev=0.06), bx((2.2, 2.0, 0.1), (0, -1.3, 0.42), NC), lines)
    p1 = part("p01_ring_low", half(True, SY, 4.05, 5.0, 0.55), half(True, NC, 3.95, 4.12, 0.6), half(True, SYL, 4.8, 5.06, 0.3))
    fins = []
    for sx in (-1, 1):
        x = sx * 4.75
        v = [(x - 0.22, -2.25, 0.25), (x + 0.22, -2.25, 0.25), (x + 0.22, 2.25, 0.25), (x - 0.22, 2.25, 0.25),
             (x - 0.22, -0.5, 4.4), (x + 0.22, -0.5, 4.4), (x + 0.22, 0.5, 4.4), (x - 0.22, 0.5, 4.4)]
        fins.append(poly("_", v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], SY))
        fins += [beam((x + sx * 0.24, -2.0, 0.6), (x + sx * 0.24, -0.55, 4.1), 0.08, NP),
                 beam((x + sx * 0.24, 2.0, 0.6), (x + sx * 0.24, 0.55, 4.1), 0.08, NP),
                 bx((0.5, 1.1, 0.14), (x, 0, 4.47), NP)]
    p2 = part("p02_fins", fins)
    p3 = part("p03_ring_high", half(False, SY, 4.05, 5.0, 0.55), half(False, NC, 3.95, 4.12, 0.6), half(False, SYL, 4.8, 5.06, 0.3))
    D1 = mat("#22c8f0", 0.2, emit=1.6)
    D2 = mat("#7af0ff", 0.2, emit=2.6)
    D3 = mat("#eaffff", 0.2, emit=4.0)
    disc = []
    for (r, th, m, n) in ((3.98, 0.12, D1, 12), (2.9, 0.18, D2, 12), (1.6, 0.24, D3, 12)):
        o = cy(r, th, (0, 0, -th / 2), m, segs=n, rot=(0, 0, 0.001))
        disc.append(xform(o, (0, 0, cz), (90, 0, 0)))
    for (r, m) in ((3.45, NP), (2.25, D3)):
        o = flat(ringbox(r - 0.07, r + 0.07, -0.13, 0.13, m, 12))
        disc.append(xform(o, (0, 0, cz), (90, 0, 0)))
    p4 = part("p04_disc", disc)
    fl = []
    for a in (45, 135):
        c = Vector((5.75 * cos(rad(a)), 0, cz + 5.75 * sin(rad(a))))
        fl.append(bx((1.5, 0.4, 0.5), c, SYL, rot=(0, -a, 0)))
        fl.append(bx((1.0, 0.46, 0.12), c, NP, rot=(0, -a, 0)))
    for a in (0, 180, 90):
        c = Vector((5.0 * cos(rad(a)), 0, cz + 5.0 * sin(rad(a))))
        fl.append(bx((0.5, 1.5, 0.5) if a != 90 else (0.9, 1.5, 0.5), c - Vector((0.24 * cos(rad(a)), 0, 0.26 * sin(rad(a)))), NG if a == 90 else NC))
    p5 = part("p05_nodes", fl)
    return build("bld_warpgate", [p0, p1, p2, p3, p4, p5], (0, -2.6, 0), pad=(0, -3.6, 0))


def bld_harvester():
    p0 = part("p00_pit", flat(ringbox(1.5, 3.7, 0, 0.22, SYD, 6)), flat(ringbox(1.15, 1.75, 0, 0.45, SY, 6)),
              cy(1.2, 0.15, (0, 0, 0), NG, segs=6), ringbox(2.6, 2.75, 0.2, 0.26, NG, 6))
    legs = []
    for a in (90, 210, 330):
        f, k, h = Vector(pol(3.25, a, 0.2)), Vector(pol(3.3, a, 3.5)), Vector(pol(1.1, a, 5.25))
        legs += [beam(f, k, 0.42, SY, 0.5), beam(k, h, 0.36, SY, 0.44), bx((0.62, 0.62, 0.62), k, SYL, rot=(0, 0, a)),
                 bx((0.68, 0.68, 0.14), k, NC, rot=(0, 0, a)), bx((0.95, 0.75, 0.3), pol(3.25, a, 0.15), SYL, rot=(0, 0, a)),
                 beam(f + Vector((0, 0, 0.5)), k - Vector((0, 0, 0.5)), 0.5, NG, 0.08)]
    p1 = part("p01_legs", legs)
    hub = [cy(1.5, 0.75, (0, 0, 4.85), SY, segs=6), cy(1.5, 0.8, (0, 0, 5.6), SYL, segs=6, r2=0.75),
           lt([(0.85, 4.3), (1.5, 4.85)], SYD, segs=6), ringbox(1.46, 1.56, 5.1, 5.3, NG, 6),
           bx((0.3, 0.3, 0.75), (0, 0, 6.4 + 0.3), SY), bx((0.36, 0.36, 0.14), (0, 0, 6.75), NP),
           octa(0.2, 0.25, 0.2, (0, 0, 7.2 - 0.25), NP, segs=4)]
    p2 = part("p02_hub", hub)
    dr = [orient(cy(0.85, 1.0, (0, 0, 0), SYL, segs=6, r2=0.22), (0, 0, -1), (0, 0, 4.3)),
          cy(0.17, 3.3, (0, 0, 0.1), NG, segs=6)]
    for i, z in enumerate((0.9, 1.8, 2.7)):
        dr.append(xform(flat(ringbox(0.42, 0.6, -0.06, 0.06, NG, 6)), (0, 0, z), (0, 0, i * 20)))
        dr.append(bx((0.2, 0.2, 0.2), pol(0.6, i * 120 + 30, z), NC))
    p3 = spin_part("p03_spin_drill", (0, 0), dr)
    p4 = part("p04_collectors", gcube(0.7, (2.3, -1.6, 0.6), 20, SYL, NG), gcube(0.5, (2.35, -1.55, 1.35), 50, SYL, NG),
              gcube(0.6, (-2.4, -1.4, 0.55), 10, SYL, NG))
    return build("bld_harvester", [p0, p1, p2, p3, p4], (0, -3.9, 0))


def bld_telepad():
    GLO = mat("#7af0ff", 0.3, emit=1.6)
    p0 = part("p00_pad", cy(3.2, 0.22, (0, 0, 0), SYD, segs=6), cy(2.8, 0.42, (0, 0, 0), SY, segs=6),
              [beam(pol(2.3, a, 0.44), pol(3.1, a, 0.24), 0.12, NC, 0.05) for a in range(0, 360, 60)])
    p1 = part("p01_ring", tr(2.05, 0.11, (0, 0, 0.5), NC, segs=24, rsegs=5), cy(1.7, 0.06, (0, 0, 0.42), GLO, segs=6),
              cy(0.9, 0.1, (0, 0, 0.42), mat("#eaffff", 0.2, emit=3.5), segs=6), ringbox(1.25, 1.35, 0.42, 0.5, NP, 6))
    prs = []
    for i, a in enumerate((90, 210, 330)):
        d = Vector((cos(rad(a)), sin(rad(a)), 0))
        pts = [Vector(pol(2.75, a, 1.0)), Vector(pol(2.85, a, 1.7)), Vector(pol(2.45, a, 2.6)), Vector(pol(1.75, a, 3.18))]
        o = [tube("_", pts, [0.1, 0.42, 0.34, 0.04], SY, 4),
             tube("_", [p - d * r * 0.9 for p, r in zip(pts[1:], [0.42, 0.34, 0.1])], 0.07, NC, 4),
             octa(0.16, 0.2, 0.2, pol(2.75, a, 0.72), NC, segs=4)]
        prs.append(bob_part("p%02d_bob_prong%d" % (i + 2, i + 1), o))
    return build("bld_telepad", [p0, p1] + prs, (0, -3.2, 0))


def bld_arena():
    p0 = part("p00_base", cy(3.8, 0.22, (0, 0, 0), SYD, segs=6), cy(3.3, 0.36, (0, 0, 0), SY, segs=6),
              [beam(pol(2.3, a, 0.38), pol(3.7, a, 0.24), 0.12, NP, 0.05) for a in range(0, 360, 60)])
    A1 = mat("#ff86e0", 0.3, emit=2.2)
    A2 = mat("#8af4ff", 0.3, emit=2.2)
    duel = []
    for (x, m, s) in ((-0.7, A1, 1), (0.7, A2, -1)):
        duel += [cy(0.26, 0.75, (x, -0.2, 1.0), m, segs=6, r2=0.12), sp(0.2, (x, -0.2, 1.95), m, segs=6, rings=4),
                 beam((x + s * 0.2, -0.2, 1.5), (x + s * 0.72, -0.2, 2.25), 0.07, mat("#ffffff", 0.2, emit=4.0))]
    p1 = part("p01_duelring", cy(2.0, 0.6, (0, -0.2, 0.36), SYL, segs=6), tr(1.62, 0.1, (0, -0.2, 1.0), NP, segs=20, rsegs=5),
              cy(1.3, 0.05, (0, -0.2, 0.96), SY, segs=6), duel)

    def plat(x, y, z, r, gm, rz=0):
        return [cy(r, 0.26, (x, y, z), SY, segs=6), cy(r * 0.72, 0.1, (x, y, z - 0.1), gm, segs=6),
                xform(flat(ringbox(r * 0.7, r * 0.84, z + 0.26, z + 0.31, gm, 6)), (x, y, 0))]
    p2 = part("p02_plats_low", plat(-2.6, -1.5, 1.3, 0.95, NG), plat(2.65, -1.2, 1.7, 0.9, NC), plat(0, 2.75, 1.5, 1.0, NG))
    p3 = part("p03_plats_high", plat(-2.55, 1.3, 2.8, 0.85, NC), plat(2.5, 1.55, 3.3, 0.85, NG), plat(-0.2, 2.5, 4.3, 0.75, NP))
    py = []
    for (x, h) in ((-1.5, 5.4), (1.45, 4.6)):
        py += [bx((0.55, 0.55, h), (x, 3.0 - 0.45, 0.22 + h / 2), SY), bx((0.6, 0.12, h * 0.7), (x, 3.0 - 0.45, 0.4 + h * 0.5), NC),
               gcube(0.5, (x, 2.55, 0.22 + h + 0.52), 30, SYL, NP)]
    p4 = part("p04_pylons", py)
    return build("bld_arena", [p0, p1, p2, p3, p4], (0, -3.6, 0))


# ================================================================== AGE 10 ==
def cres(p0, p1, p2, r0, r1, ang, fl=0.6, n=12, segs=8, m=None, ridge=True, glow=None, ease=0.85, loc=(0, 0, 0)):
    """Crescent spire: bezier in the local XZ plane (points are (radius, z)),
    blade-flattened, then turned to `ang` degrees about Z."""
    pts = bez((p0[0], 0, p0[1]), (p1[0], 0, p1[1]), (p2[0], 0, p2[1]), n)
    rr = taper(n + 1, r0, r1, ease)
    objs = [tube("_", pts, rr, m or LW, segs)]
    if ridge:
        objs.append(tube("_", [p + Vector((r * 0.8, 0, 0)) for p, r in zip(pts, rr)], [r * 0.34 for r in rr], LG, 5))
    if glow is not None:
        k = int(n * 0.8)
        objs.append(tube("_", [p - Vector((r * 0.88, 0, 0)) for p, r in zip(pts[1:k], rr[1:k])], [r * 0.22 for r in rr[1:k]], glow, 4))
    o = join(objs)
    return xform(o, loc, (0, 0, ang), (1, fl, 1))


def moon(c, R, a0, a1, rmax, m, fl=0.6, n=14, segs=8, plane="xz", ridge=None):
    """Crescent-moon: arc with a fat middle and pointed tips."""
    pts = arc(c, R, a0, a1, n, plane)
    rr = lune(n + 1, rmax)
    o = [tube("_", pts, rr, m, segs)]
    if ridge is not None:
        cc = Vector(c)
        o.append(tube("_", [p + (p - cc).normalized() * r * 0.8 for p, r in zip(pts, rr)], [r * 0.32 for r in rr], ridge, 5))
    o = join(o)
    cc = Vector(c)
    sc = (1, fl, 1) if plane == "xz" else (fl, 1, 1)
    o.data.transform(Matrix.Translation(cc) @ Matrix.Diagonal(Vector((*sc, 1))) @ Matrix.Translation(-cc))
    o.data.update()
    return o


def gem(r, up, dn, loc, m_up=None, m_dn=None, segs=6):
    m_up = m_up or LVS
    m_dn = m_dn or LV
    a = flat(lathe("_", [(r, 0), (0, up)], loc, m_up, (0, 0, 0), segs))
    b = flat(lathe("_", [(0, -dn), (r, 0)], loc, m_dn, (0, 0, 0), segs))
    return join([a, b])


def arch(a, r, z, w, h, m, depth=0.22):
    """Round-topped glowing opening on a drum of radius r, facing angle a."""
    d = Vector((cos(rad(a)), sin(rad(a)), 0))
    p = Vector(pol(r, a, z + (h - w / 2) / 2))
    o = [bx((depth, w, h - w / 2), p, m, rot=(0, 0, a)),
         orient(cy(w / 2, depth, (0, 0, -depth / 2), m, segs=12), d, pol(r, a, z + h - w / 2))]
    return o


def lantern(x, y, z, h=1.5, m=None):
    return [cy(0.16, 0.15, (x, y, z), LG, segs=8), cy(0.07, h, (x, y, z), LG, segs=6),
            moon((x, y, z + h + 0.3), 0.32, 200, 340, 0.09, LG, fl=1.0, n=8, segs=5),
            gem(0.2, 0.34, 0.26, (x, y, z + h + 0.36), None, m)]


def bld_sanctum():
    p0 = part("p00_dais", cy(7.25, 0.4, (0, 0, 0), LW, segs=32), ringbox(6.95, 7.25, 0.25, 0.5, LG, 32),
              cy(5.7, 0.8, (0, 0, 0), LW2, segs=32), ringbox(5.48, 5.7, 0.7, 0.87, LG, 32), ringbox(4.2, 4.5, 0.8, 0.85, LV, 32),
              bx((2.6, 1.3, 0.6), (0, -6.0, 0.3), LW), bx((2.6, 0.7, 0.3), (0, -6.85, 0.15), LW),
              [beam(pol(4.55, a, 0.83), pol(5.4, a, 0.83), 0.14, LV, 0.05) for a in range(30, 360, 60)])
    ar = []
    for a in range(0, 360, 45):
        if a == 270:
            ar += arch(a, 2.98, 0.8, 1.3, 2.0, LV, 0.3)
            ar += [bx((0.2, 0.3, 2.1), (sx * 0.78, -3.0, 1.85), LG) for sx in (-1, 1)]
        else:
            ar += arch(a, 2.98, 1.2, 0.7, 1.5, LVS)
    p1 = part("p01_rotunda", cy(3.0, 2.5, (0, 0, 0.8), LW, segs=24), ar, ringbox(2.9, 3.3, 3.25, 3.55, LG, 24),
              dome(3.05, 1.6, (0, 0, 3.55), LW, segs=24, rings=5, a1=68), ringbox(1.0, 1.35, 4.95, 5.15, LG, 16),
              cy(1.1, 0.12, (0, 0, 4.95), LV, segs=16), cy(0.22, 4.4, (0, 0, 5.0), LVS, segs=8, r2=0.1))
    sps = []
    for i, a in enumerate((90, 210, 330)):
        o = cres((5.9, 0.45), (7.95, 11.0), (1.7, 21.95), 1.25, 0.06, a, fl=0.55, n=14, segs=8, glow=LV)
        sps.append(part("p%02d_spire%d" % (i + 2, i + 1), o))
    cz = 11.7
    cr = [gem(1.75, 3.3, 2.4, (0, 0, cz), LVS, LV, 6), tr(1.78, 0.1, (0, 0, cz), LG, segs=6, rsegs=4)]
    cr += [gem(0.3, 0.7, 0.5, pol(2.5, a, cz + dz), LVS, LV, 4) for a, dz in ((40, 1.6), (160, -1.3), (280, 0.9))]
    p5 = bob_part("p05_bob_crystal", cr)
    halo = [tr(3.5, 0.16, (0, 0, cz - 0.3), LG, segs=32, rsegs=6), tr(2.85, 0.09, (0, 0, cz - 0.3), LG, segs=28, rsegs=4, rot=(24, 0, 0))]
    halo += [gem(0.26, 0.4, 0.4, pol(3.5, a, cz - 0.3), LVS, LV, 4) for a in range(0, 360, 60)]
    p6 = spin_part("p06_spin_halo", (0, 0), halo)
    lan = []
    for a in (30, 150, 248, 292):
        x, y, _ = pol(6.35, a)
        lan += lantern(x, y, 0.4, 1.9)
    for sx in (-1, 1):
        lan.append(cres((0, 0.8), (0.9, 2.4), (0.1, 4.0), 0.34, 0.03, 90 + sx * 90, fl=0.7, n=8, segs=6, loc=(sx * 2.0, -5.3, 0)))
        lan.append(gem(0.24, 0.4, 0.3, (sx * 1.85, -5.3, 4.45), LVS, LV, 4))
    p7 = part("p07_lanterns", lan)
    return build("bld_sanctum", [p0, p1] + sps + [p5, p6, p7], (0, -7.6, 0))


def bld_lightspire():
    p0 = part("p00_base", cy(2.6, 0.25, (0, 0, 0), LW, segs=20), ringbox(2.38, 2.6, 0.15, 0.32, LG, 20), cy(2.1, 0.42, (0, 0, 0), LW2, segs=20))
    prof = [(1.55, 0.35), (1.9, 1.6), (1.78, 3.0), (1.32, 5.0), (0.95, 7.0), (0.74, 8.6)]

    def rad_at(z):
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            if z0 <= z <= z1:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return prof[-1][0]
    wins = []
    for i in range(11):
        z = 2.4 + i * 0.56
        a = -90 + 52 + i * 47
        r = rad_at(z)
        wins.append(sp(1.0, pol(r, a, z), LVS if i % 2 else LV, (0.1, 0.2, 0.34), segs=8, rings=5, rot=(0, 0, a)))
    door = arch(270, 1.72, 0.4, 0.95, 1.7, LV, 0.5)
    door += [tb([(0.6 * cos(rad(a)), -1.92, 1.62 + 0.6 * sin(rad(a))) for a in range(0, 181, 30)], 0.09, LG, 5),
             bx((0.14, 0.3, 1.25), (-0.6, -1.85, 1.0), LG), bx((0.14, 0.3, 1.25), (0.6, -1.85, 1.0), LG)]
    p1 = part("p01_body", lt(prof, LW, segs=18), wins, door)
    p2 = part("p02_balcony", ringbox(1.2, 1.85, 4.55, 4.72, LG, 18), tr(1.8, 0.07, (0, 0, 5.0), LG, segs=18, rsegs=4),
              beams([(pol(1.8, a, 4.7), pol(1.8, a, 5.0)) for a in range(0, 360, 40)], 0.06, LG),
              ringbox(1.7, 1.95, 1.5, 1.72, LG, 18), ringbox(0.9, 1.08, 6.9, 7.05, LG, 14))
    p3 = part("p03_crown", cy(0.74, 0.75, (0, 0, 8.5), LG, segs=14, r2=1.25), cy(1.05, 0.08, (0, 0, 9.22), LV, segs=14),
              [gem(0.14, 0.3, 0.2, pol(1.25, a, 9.3), LVS, LV, 4) for a in range(0, 360, 60)])
    p4 = part("p04_cap", lt([(0, 9.75), (0.72, 10.05), (0.62, 10.4), (0.2, 10.85), (0, 11.2)], LW, segs=12),
              tr(0.7, 0.07, (0, 0, 10.08), LG, segs=12, rsegs=4), gem(0.22, 0.3, 0.3, (0, 0, 9.72), LVS, LV, 4))
    return build("bld_lightspire", [p0, p1, p2, p3, p4], (0, -2.9, 0))


def bld_reliquary():
    p0 = part("p00_base", cy(3.4, 0.3, (0, 0, 0), LW, segs=24), ringbox(3.15, 3.4, 0.18, 0.38, LG, 24), cy(2.95, 0.6, (0, 0, 0), LW2, segs=24))
    st = [cy(1.6, 0.45, (0, 0, 0.6), LW, segs=14), ringbox(1.45, 1.62, 0.95, 1.08, LG, 14), cy(1.3, 0.1, (0, 0, 1.0), LVD, segs=12)]
    for (x, y, r, h) in ((0, 0, 0.55, 1.5), (-0.75, -0.35, 0.36, 0.9), (0.7, -0.45, 0.4, 1.0), (0.3, 0.75, 0.38, 1.0), (-0.55, 0.65, 0.32, 0.8)):
        st.append(gem(r, h, r * 0.9, (x, y, 1.1 + r * 0.9), LVS, LV, 6))
    for (x, y) in ((0.95, 0.35), (-1.0, 0.15), (0.05, -0.95)):
        st.append(sp(0.26, (x, y, 1.3), MOLT, segs=8, rings=6))
    p1 = part("p01_stores", st)
    R, H, z0 = 2.85, 4.5, 0.6
    ribs = [tb([(R * cos(rad(e)) * cos(rad(a)), R * cos(rad(e)) * sin(rad(a)), z0 + H * sin(rad(e))) for e in range(0, 86, 12)], 0.17, LG, 6)
            for a in range(22, 360, 45)]
    p2 = part("p02_ribs", ribs, tr(R, 0.16, (0, 0, z0 + 0.1), LG, segs=24, rsegs=5),
              tr(R * cos(rad(30)), 0.1, (0, 0, z0 + H * sin(rad(30))), LG, segs=24, rsegs=4))
    p3 = part("p03_cap", shell(dome(R + 0.02, H + 0.02, (0, 0, z0), LW, segs=24, rings=4, a0=46, a1=90), 0.12, LW2),
              ringbox(R * cos(rad(46)) - 0.05, R * cos(rad(46)) + 0.14, z0 + H * sin(rad(46)) - 0.12, z0 + H * sin(rad(46)) + 0.08, LG, 24))
    p4 = part("p04_finial", cy(0.4, 0.3, (0, 0, 5.05), LG, segs=10), gem(0.4, 0.75, 0.4, (0, 0, 5.65), LVS, LV, 6))
    ur = []
    for sx in (-1, 1):
        x, y = sx * 2.0, -2.35
        ur += [lt([(0.2, 0.3), (0.42, 0.7), (0.3, 1.15), (0.36, 1.3), (0.2, 1.3)], LG, loc=(x, y, 0), segs=10),
               sp(0.24, (x, y, 1.42), LV, segs=8, rings=6)]
    p5 = part("p05_urns", ur)
    return build("bld_reliquary", [p0, p1, p2, p3, p4, p5], (0, -3.6, 0))


def spiral(turns, z0, z1, r_in, ro0, ro1, thick, m, n=44, a0=0.0):
    verts, faces, edge = [], [], []
    for i in range(n + 1):
        t = i / n
        a = rad(a0) + t * turns * 2 * pi
        z = z0 + (z1 - z0) * t
        ro = ro0 + (ro1 - ro0) * t
        c, s = cos(a), sin(a)
        verts += [(r_in * c, r_in * s, z - thick), (ro * c, ro * s, z - thick), (ro * c, ro * s, z), (r_in * c, r_in * s, z)]
        edge.append(Vector((ro * c, ro * s, z)))
    for i in range(n):
        a = i * 4
        b = a + 4
        faces += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3), (a + 3, b + 3, b, a)]
    faces += [(0, 1, 2, 3), (n * 4 + 3, n * 4 + 2, n * 4 + 1, n * 4)]
    return poly("_", verts, faces, m), edge


def bld_archive():
    p0 = part("p00_base", cy(4.2, 0.3, (0, 0, 0), LW, segs=28), ringbox(3.95, 4.2, 0.18, 0.38, LG, 28), cy(3.6, 0.5, (0, 0, 0), LW2, segs=28),
              ringbox(2.6, 2.8, 0.5, 0.54, LV, 24))
    p1 = part("p01_core", cy(0.6, 9.7, (0, 0, 0.5), LW, segs=12, r2=0.42), ringbox(0.5, 0.75, 3.0, 3.2, LG, 12),
              ringbox(0.45, 0.68, 6.2, 6.4, LG, 12), cy(0.85, 0.4, (0, 0, 0.5), LG, segs=12),
              arch(270, 0.55, 0.5, 0.5, 1.2, LV, 0.3))
    turns = 2.25
    ramp, edge = spiral(turns, 1.0, 9.3, 0.45, 3.75, 1.35, 0.2, LW, n=54, a0=250)
    shelves = []
    n = 16
    for i in range(n):
        t = (i + 0.5) / n
        a = 250 + t * turns * 360
        z = 1.0 + 8.3 * t
        ro = 3.75 - 2.4 * t
        shelves.append(bx((0.16, 0.5, 0.5), pol(ro - 0.2, a, z + 0.27), LVS if i % 3 else MOLT, rot=(0, 0, a)))
    p2 = part("p02_spiral", ramp, tube("_", edge, 0.1, LG, 5), shelves)
    tabs = []
    for i in range(8):
        a = i * 45
        z = 5.2 + (i % 4) * 0.95
        R = 3.75 - (i % 4) * 0.25
        tabs.append(bx((0.16, 0.8, 1.15), pol(R, a, z), LVS if i % 2 else LV, rot=(0, 0, a)))
        tabs.append(bx((0.2, 0.86, 0.1), pol(R, a, z + 0.62), LG, rot=(0, 0, a)))
    p3 = spin_part("p03_spin_tablets", (0, 0), tabs)
    p4 = part("p04_finial", cy(0.42, 0.3, (0, 0, 10.2), LG, segs=10), moon((0, 0, 11.25), 0.8, 205, 335, 0.2, LG, fl=0.8, n=10, segs=6),
              gem(0.34, 0.6, 0.45, (0, 0, 11.6), LVS, LV, 6), cy(0.12, 0.3, (0, 0, 10.4), LG, segs=6))
    return build("bld_archive", [p0, p1, p2, p3, p4], (0, -4.5, 0))


def bld_resforge():
    p0 = part("p00_base", cy(4.2, 0.3, (0, 0, 0), LW, segs=28), ringbox(3.95, 4.2, 0.18, 0.38, LG, 28), cy(3.5, 0.48, (0, 0, 0), LW2, segs=28),
              ringbox(2.3, 2.5, 0.48, 0.53, MOLT, 24), ringbox(1.2, 1.32, 0.48, 0.53, LV, 16))
    X = 1.95
    u = arc((0, 0.6, 3.2), X, 180, 360, 12)
    p1 = part("p01_stem", cy(1.0, 0.55, (0, 0.6, 0.48), LG, segs=14, r2=0.7), cy(0.6, 0.6, (0, 0.6, 0.9), LW, segs=12, r2=0.5),
              tube("_", u, 0.5, LW, 10), tr(0.56, 0.12, (0, 0.6, 1.25), LG, segs=12, rsegs=4))
    arms = []
    for s in (-1, 1):
        pts = [Vector((s * X, 0.6, 3.2)), Vector((s * (X + 0.08), 0.6, 5.0)), Vector((s * (X + 0.02), 0.6, 7.0)), Vector((s * (X - 0.2), 0.6, 8.0))]
        arms += [tube("_", pts, [0.5, 0.46, 0.4, 0.3], LW, 10), cy(0.56, 0.28, (s * X, 0.6, 3.15), LG, segs=10),
                 cy(0.46, 0.24, (s * (X + 0.04), 0.6, 6.2), LG, segs=10), sp(0.3, (s * (X - 0.22), 0.6, 8.0 - 0.1), LG, segs=8, rings=6),
                 beam((s * (X - 0.5), 0.6, 3.6), (s * (X - 0.43), 0.6, 7.2), 0.1, LV)]
    p2 = part("p02_arms", arms)
    lz = 5.1
    lig = [sp(0.95, (0, 0.6, lz), MOLT, segs=14, rings=9), sp(0.5, (0, 0.6, lz + 0.1), mat("#fff3c0", 0.3, emit=4.0), (1.4, 1.95, 1.4), segs=8, rings=6),
           tr(1.25, 0.06, (0, 0.6, lz), MOLT, segs=16, rsegs=4, rot=(70, 0, 0)), sp(0.2, (0.9, 0.3, lz + 1.1), MOLT, segs=6, rings=4),
           sp(0.15, (-0.8, 0.8, lz - 1.15), MOLT, segs=6, rings=4)]
    p3 = bob_part("p03_bob_light", lig)
    waves = [tube("_", arc((0, 0.6, lz), R, 205, 335, 8), 0.05, LVS, 4) for R in (1.45,)]
    waves += [tube("_", arc((0, 0.6, lz), R, 35, 145, 8), 0.05, LVS, 4) for R in (1.45, 1.75)]
    an = [bx((1.5, 0.9, 0.55), (0, -2.3, 0.75), LW, bev=0.06), bx((1.8, 1.1, 0.2), (0, -2.3, 1.1), LG, bev=0.04),
          bx((0.8, 0.3, 0.16), (0, -2.3, 1.28), MOLT),
          beam((0.75, -2.5, 1.3), (1.25, -2.6, 2.0), 0.09, LGD), bx((0.4, 0.26, 0.26), (1.27, -2.6, 2.05), LG, rot=(0, 35, 0))]
    for s in (-1, 1):
        x, y = s * 2.9, -1.1
        an += [cy(0.3, 0.3, (x, y, 0.48), LG, segs=8), cy(0.1, 0.8, (x, y, 0.7), LG, segs=6),
               tube("_", arc((x, y, 2.0), 0.4, 180, 360, 6), 0.11, LG, 6),
               cy(0.11, 1.2, (x - 0.4, y, 2.0), LG, segs=6), cy(0.11, 1.2, (x + 0.4, y, 2.0), LG, segs=6),
               sp(0.16, (x, y, 2.5), LV, segs=6, rings=4)]
    p4 = part("p04_anvil", an)
    p5 = part("p05_waves", waves)
    return build("bld_resforge", [p0, p1, p2, p3, p4, p5], (0, -4.5, 0))


def bld_obelisk():
    p0 = part("p00_base", cy(1.9, 0.3, (0, 0, 0), LW, segs=8), ringbox(1.7, 1.9, 0.18, 0.36, LG, 8), cy(1.45, 0.7, (0, 0, 0), LW2, segs=8),
              ringbox(1.3, 1.46, 0.62, 0.76, LG, 8))
    w0, w1, z0, z1 = 1.5, 0.72, 0.7, 7.7
    runes, edges = [], []
    for k in range(4):
        a = k * 90 - 90
        d = Vector((cos(rad(a)), sin(rad(a)), 0))
        b0 = d * (w0 / 2 + 0.02)
        b1 = d * (w1 / 2 + 0.02)
        lo = Vector((b0.x + (b1.x - b0.x) * 0.12, b0.y + (b1.y - b0.y) * 0.12, z0 + 0.84))
        hi = Vector((b0.x + (b1.x - b0.x) * 0.9, b0.y + (b1.y - b0.y) * 0.9, z0 + 6.3))
        runes.append(beam(lo, hi, 0.2, LV, 0.06))
        for j, t in enumerate((0.28, 0.5, 0.72)):
            p = lo + (hi - lo) * t
            runes.append(bx((0.06, 0.5 - j * 0.08, 0.14), p, LVS, rot=(0, 0, a)))
        c0 = Vector((cos(rad(a + 45)), sin(rad(a + 45)), 0)) * (w0 / 2 * 1.414)
        c1 = Vector((cos(rad(a + 45)), sin(rad(a + 45)), 0)) * (w1 / 2 * 1.414)
        edges.append((Vector((c0.x, c0.y, z0)), Vector((c1.x, c1.y, z1))))
    p1 = part("p01_shaft", pyramid("_", w0, w0, z1 - z0, (0, 0, z0), LW, top=w1 / w0), runes, beams(edges, 0.13, LG))
    cz = 9.0
    p2 = part("p02_cradle", cy(0.6, 0.25, (0, 0, 7.65), LG, segs=8),
              moon((0, 0, cz), 1.1, 160, 380, 0.26, LG, fl=0.7, n=12, segs=6, plane="xz"),
              moon((0, 0, cz), 1.1, 160, 380, 0.26, LG, fl=0.7, n=12, segs=6, plane="yz"))
    p3 = bob_part("p03_bob_tip", gem(0.55, 1.2, 0.85, (0, 0, cz), LVS, LV, 4), tr(0.57, 0.05, (0, 0, cz), LG, segs=4, rsegs=4))
    return build("bld_obelisk", [p0, p1, p2, p3], (0, -2.3, 0), muzzle=(0, 0, cz + 0.2))


def bld_lightwall():
    X = 1.72
    p0 = part("p00_feet", [[cy(0.28, 0.2, (s * X, 0, 0), LW, segs=10), ringbox(0.2, 0.3, 0.12, 0.24, LG, 10)] for s in (-1, 1)])
    p1 = part("p01_posts", [[lt([(0.2, 0.2), (0.15, 1.2), (0.12, 2.3), (0.2, 2.45)], LW, loc=(s * X, 0, 0), segs=8),
                             cy(0.2, 0.14, (s * X, 0, 0.7), LG, segs=8), cy(0.16, 0.14, (s * X, 0, 1.9), LG, segs=8)] for s in (-1, 1)])
    veil = [bx((2 * X - 0.24, 0.07, 2.0), (0, 0, 1.3), LV)]
    veil += [bx((0.16, 0.11, 2.0), (x, 0, 1.3), LVS) for x in (-1.1, -0.55, 0, 0.55, 1.1)]
    veil += [bx((2 * X - 0.24, 0.12, 0.08), (0, 0, z), LVS) for z in (0.34, 2.28)]
    p2 = part("p02_veil", veil)
    fin = []
    for s in (-1, 1):
        fin += [moon((s * X, 0, 2.72), 0.28, 200, 340, 0.09, LG, fl=1.0, n=8, segs=5), gem(0.15, 0.25, 0.2, (s * X, 0, 2.75), LVS, LV, 4)]
    p3 = part("p03_finials", fin)
    return build("bld_lightwall", [p0, p1, p2, p3], (0, -0.8, 0))


def bld_bladetemple():
    BL = mat("#e2d6ff", 0.3, emit=3.2)
    p0 = part("p00_base", bx((8.4, 6.6, 0.35), (0, 0, 0.175), LW, bev=0.08), bx((7.4, 5.6, 0.35), (0, 0, 0.52), LW2, bev=0.06),
              bx((2.4, 0.9, 0.5), (0, -3.1, 0.25), LW), bx((7.0, 0.14, 0.05), (0, -2.55, 0.71), LG))
    door = arch(270, 1.42, 0.7, 1.2, 2.2, LV, 0.3)
    p1 = part("p01_cella", bx((5.0, 3.6, 3.0), (0, 0.6, 2.2), LW, bev=0.08), door,
              bx((5.06, 3.66, 0.25), (0, 0.6, 3.3), LG), [bx((0.1, 0.9, 1.6), (2.52, 0.6 + y, 2.0), LVS) for y in (-0.9, 0.9)],
              [bx((0.1, 0.9, 1.6), (-2.52, 0.6 + y, 2.0), LVS) for y in (-0.9, 0.9)])
    cols = []
    for (x, y) in ((-3.1, -2.2), (-1.3, -2.2), (1.3, -2.2), (3.1, -2.2), (-3.1, 0.3), (3.1, 0.3), (-3.1, 2.3), (3.1, 2.3)):
        cols += [cy(0.26, 3.0, (x, y, 0.7), LW, segs=8), cy(0.36, 0.2, (x, y, 0.7), LG, segs=8), cy(0.36, 0.22, (x, y, 3.5), LG, segs=8)]
    p2 = part("p02_columns", cols, bx((7.2, 5.5, 0.35), (0, 0.05, 3.9), LW, bev=0.05), bx((7.3, 5.6, 0.1), (0, 0.05, 4.0), LG))
    roof = moon((0, 0, 8.6), 4.05, 186, 354, 0.95, LW, fl=2.5, n=16, segs=10, plane="xz", ridge=None)
    rim = [tube("_", arc((0, s * 2.25, 8.6), 4.05 + 0.5, 196, 344, 14), lune(15, 0.2, 0.05), LG, 5) for s in (-1, 1)]
    p3 = part("p03_roof", roof, rim, sp(0.22, (-4.02, 0, 9.0), LV, segs=6, rings=4), sp(0.22, (4.02, 0, 9.0), LV, segs=6, rings=4))
    em = []
    for s in (-1, 1):
        a = Vector((s * 1.55, -0.2 * s, 5.35))
        b = Vector((-s * 1.45, -0.2 * s, 8.75))
        d = (b - a).normalized()
        em += [beam(a + d * 0.9, b, 0.3, BL, 0.12), beam(a, a + d * 0.9, 0.14, LGD, 0.14),
               beam(a + d * 0.9 + Vector((0.4 * d.z, 0, -0.4 * d.x)), a + d * 0.9 - Vector((0.4 * d.z, 0, -0.4 * d.x)), 0.16, LG, 0.16),
               sp(0.14, a, LG, segs=6, rings=4)]
    p4 = part("p04_emblem", em)
    st = []
    for s in (-1, 1):
        x, y = s * 3.55, -2.75
        st += [bx((0.6, 0.6, 0.5), (x, y, 0.6), LW, bev=0.04), bx((0.5, 0.14, 0.12), (x, y, 1.05), LG),
               bx((0.12, 0.12, 0.3), (x, y, 0.95), LGD), bx((0.2, 0.07, 1.7), (x, y, 1.95), BL)]
    p5 = part("p05_blades", st)
    return build("bld_bladetemple", [p0, p1, p2, p3, p4, p5], (0, -3.9, 0))


def bld_starharbor():
    a0, a1 = -40, 220
    p0 = part("p00_dock", sector(4.5, 6.0, a0 + 2, a1 - 2, 0, 0.62, LW2, 26), sector(4.45, 6.08, a0 + 2, a1 - 2, 0.42, 0.56, LV, 26),
              sector(4.2, 6.25, a0, a1, 0.62, 1.0, LW, 26), sector(6.05, 6.25, a0, a1, 0.9, 1.08, LG, 26),
              sector(4.2, 4.36, a0, a1, 0.9, 1.08, LG, 26))
    ramps = []
    for s in (-1, 1):
        a = a0 if s > 0 else a1
        tip = Vector(pol(5.22, a, 1.0))
        d = Vector((sin(rad(a)), -cos(rad(a)), 0)) * s
        end = tip + d * 2.0
        ramps.append(beam((tip.x, tip.y, 0.95), (end.x, end.y, 0.02), 1.7, LW, 0.14))
        side = Vector((d.y, -d.x, 0)) * 0.85
        ramps.append(beams([((tip.x + q.x, tip.y + q.y, 1.02), (end.x + q.x, end.y + q.y, 0.08)) for q in (side, -side)], 0.12, LG))
    p1 = part("p01_ramps", ramps)
    p2 = part("p02_berth", cy(3.7, 0.12, (0, 0, 0), LW2, segs=28), ringbox(3.1, 3.5, 0.1, 0.2, LV, 28), ringbox(1.5, 1.7, 0.1, 0.18, LVS, 20),
              [beam(pol(1.75, a, 0.15), pol(3.05, a, 0.15), 0.14, LVS, 0.06) for a in range(45, 360, 90)],
              ringbox(3.5, 3.7, 0.08, 0.22, LG, 28))
    sp_ = cres((5.3, 0.9), (7.2, 7.6), (2.1, 12.15), 0.9, 0.05, 90, fl=0.6, n=14, segs=8, glow=LV)
    p3 = part("p03_mast", sp_, gem(0.36, 0.6, 0.45, (0, 1.95, 11.2), LVS, LV, 6), cy(1.1, 0.3, (0, 5.25, 0.9), LG, segs=12))
    hoops = [tr(2.3, 0.13, (0, 0, 7.6), LG, segs=28, rsegs=5), tr(2.3, 0.07, (0, 0, 7.42), LV, segs=28, rsegs=4),
             tr(1.5, 0.11, (0, 0, 9.0), LG, segs=22, rsegs=5), tr(1.5, 0.06, (0, 0, 8.84), LV, segs=22, rsegs=4)]
    for a in (a0 + 14, a1 - 14):
        x, y, _ = pol(5.2, a)
        hoops += [tr(0.85, 0.12, (x, y, 2.1), LG, segs=16, rsegs=5, rot=(90, 0, a)), tr(0.66, 0.07, (x, y, 2.1), LV, segs=16, rsegs=4, rot=(90, 0, a)),
                  cy(0.22, 0.3, (x, y, 1.0), LG, segs=8)]
    p4 = part("p04_rings", hoops)
    lan = []
    for a in (10, 50, 130, 170):
        x, y, _ = pol(5.75, a)
        lan += lantern(x, y, 1.0, 1.3)
    p5 = part("p05_lanterns", lan)
    return build("bld_starharbor", [p0, p1, p2, p3, p4, p5], (0, -5.4, 0), pad=(0, 0, 0.2))


def bld_aetherwell():
    p0 = part("p00_base", cy(3.7, 0.28, (0, 0, 0), LW, segs=24), ringbox(3.45, 3.7, 0.16, 0.36, LG, 24), cy(3.1, 0.45, (0, 0, 0), LW2, segs=24),
              [beam(pol(2.35, a, 0.47), pol(3.0, a, 0.47), 0.14, LV, 0.05) for a in range(30, 360, 60)])
    p1 = part("p01_well", ringbox(1.6, 2.3, 0.45, 1.35, LW, 20), tr(1.95, 0.2, (0, 0, 1.38), LG, segs=20, rsegs=6),
              cy(1.65, 0.12, (0, 0, 0.95), LV, segs=16), cy(1.0, 0.1, (0, 0, 1.0), LVS, segs=12),
              [gem(0.16, 0.26, 0.2, pol(1.95, a, 1.72), LVS, LV, 4) for a in range(30, 360, 60)])
    ar = [cres((3.15, 0.35), (4.05, 4.2), (1.25, 6.9), 0.55, 0.05, a, fl=0.6, n=12, segs=7, glow=LV) for a in (90, 210, 330)]
    p2 = part("p02_arches", ar)
    p3 = part("p03_lightcolumn", cy(0.62, 7.15, (0, 0, 1.05), LVS, segs=10, r2=0.2),
              tr(1.0, 0.07, (0, 0, 2.3), LV, segs=16, rsegs=4), tr(0.8, 0.06, (0, 0, 5.6), LV, segs=14, rsegs=4),
              tr(0.55, 0.05, (0, 0, 7.0), LV, segs=12, rsegs=4))
    sh = []
    for i in range(6):
        a = i * 60 + 10
        z = 2.7 + (i * 5 % 6) * 0.42
        sh.append(gem(0.24 + 0.05 * (i % 3), 0.6 + 0.12 * (i % 2), 0.45, pol(1.75, a, z), LVS, LV, 4))
    sh.append(tr(1.75, 0.035, (0, 0, 3.8), LG, segs=20, rsegs=4, rot=(8, 0, 0)))
    p4 = spin_part("p04_spin_shards", (0, 0), sh)
    return build("bld_aetherwell", [p0, p1, p2, p3, p4], (0, -4.0, 0))


def bld_choir():
    NOTE = mat("#ffe58a", 0.3, emit=2.6)
    cx, cz, R = 0.45, 4.35, 3.0
    p0 = part("p00_base", cy(3.2, 0.28, (0, 0, 0), LW, segs=24), ringbox(2.95, 3.2, 0.16, 0.36, LG, 24), cy(2.6, 0.45, (0, 0, 0), LW2, segs=24),
              ringbox(1.7, 1.85, 0.45, 0.5, LV, 20))
    p1 = part("p01_pedestal", cy(1.0, 0.45, (cx, 0, 0.45), LG, segs=12, r2=0.7), cy(0.6, 0.3, (cx, 0, 0.85), LW, segs=10),
              lt([(0.5, 0.45), (0.75, 0.6), (0.8, 0.85), (0.6, 0.85), (0.3, 0.6)], LG, loc=(-1.7, -1.5, 0), segs=10),
              cy(0.6, 0.06, (-1.7, -1.5, 0.74), LV, segs=10))
    p2 = part("p02_crescent", moon((cx, 0, cz), R, 48, 312, 0.56, LW, fl=0.75, n=18, segs=8, ridge=LG),
              gem(0.2, 0.36, 0.26, (cx + R * cos(rad(48)) + 0.05, 0, cz + R * sin(rad(48)) + 0.3), LVS, LV, 4))
    st = []
    Ri = R - 0.42
    for i, x in enumerate((-1.45, -0.95, -0.45, 0.05, 0.55, 1.05, 1.55, 2.05)):
        dz = math.sqrt(max(Ri * Ri - (x - cx) ** 2, 0.01))
        st.append(beam((x, 0, cz - dz), (x, 0, cz + dz), 0.075, LVS if i % 2 else LV))
    p3 = part("p03_strings", st)

    def note(x, y, z, s, m, two=False):
        o = [sp(0.26 * s, (x, y, z), m, (1.25, 0.8, 0.95), segs=8, rings=6, rot=(0, -20, 0)),
             beam((x + 0.27 * s, y, z + 0.05), (x + 0.27 * s, y, z + 1.0 * s), 0.07 * s, m)]
        if two:
            o += [sp(0.26 * s, (x + 0.75 * s, y, z + 0.2 * s), m, (1.25, 0.8, 0.95), segs=8, rings=6, rot=(0, -20, 0)),
                  beam((x + 1.02 * s, y, z + 0.25 * s), (x + 1.02 * s, y, z + 1.2 * s), 0.07 * s, m),
                  beam((x + 0.27 * s, y, z + 0.95 * s), (x + 1.02 * s, y, z + 1.15 * s), 0.07 * s, m, 0.2 * s)]
        else:
            o.append(beam((x + 0.27 * s, y, z + 0.95 * s), (x + 0.62 * s, y, z + 0.6 * s), 0.07 * s, m, 0.16 * s))
        return o
    p4 = bob_part("p04_bob_note1", note(-2.0, -1.2, 5.6, 1.0, NOTE, True))
    p5 = bob_part("p05_bob_note2", note(1.7, -1.5, 3.0, 0.9, LVS), note(-0.6, 1.2, 7.3, 0.8, NOTE))
    return build("bld_choir", [p0, p1, p2, p3, p4, p5], (0, -3.5, 0))


def bld_garden():
    STEM = mat("leaf_teal")
    MOSS = mat("#49c7a0")
    MINT = mat("#a6ffe2", 0.4, emit=1.2)
    PINK = mat("#ff9ae0", 0.3, emit=2.2)
    GOLD = mat("#ffe07a", 0.3, emit=2.5)
    WATER = mat("#8f9bff", 0.2, emit=0.8)
    cols = [LV, PINK, GOLD, LVS]

    def flora(cx, cy_, z, r, seed, n):
        o = []
        for i in range(n):
            a = seed * 77 + i * 360 / n
            rr = r * (0.35 + 0.5 * ((i * 37 + seed * 13) % 10) / 10)
            x, y, _ = pol(rr, a)
            h = 0.5 + 0.55 * ((i * 53 + seed * 7) % 10) / 10
            top = (cx + x * 1.08, cy_ + y * 1.08, z + h)
            o += [beam((cx + x, cy_ + y, z), top, 0.07, STEM), sp(0.19, top, cols[(i + seed) % 4], segs=8, rings=5)]
        o.append(blob("_", r * 0.42, (cx, cy_, z + 0.15), (1, 1, 0.6), MOSS, seed=seed, sub=1, smooth=True))
        o.append(blob("_", r * 0.3, (cx + r * 0.45, cy_ - r * 0.3, z + 0.1), (1, 1, 0.6), MINT, seed=seed + 3, sub=1, smooth=True))
        return o

    def terrace(cx, cy_, z0, r):
        return [lt([(0, z0), (r * 0.5, z0 + 0.1), (r, z0 + 0.5), (r, z0 + 0.62), (r - 0.14, z0 + 0.62), (r - 0.16, z0 + 0.5), (0, z0 + 0.5)],
                   LW, loc=(cx, cy_, 0), segs=18),
                tr(r, 0.08, (cx, cy_, z0 + 0.62), LG, segs=18, rsegs=4), cy(r - 0.16, 0.06, (cx, cy_, z0 + 0.5), MOSS, segs=14),
                gem(r * 0.16, 0.05, 0.3, (cx, cy_, z0 + 0.02), LVS, LV, 6)]
    p0 = part("p00_pool", cy(3.7, 0.25, (0, 0, 0), LW, segs=24), ringbox(3.4, 3.7, 0.14, 0.36, LG, 24), cy(3.38, 0.3, (0, 0, 0), WATER, segs=24),
              [sp(0.16, (x, y, 0.34), GOLD, (1, 1, 0.5), segs=6, rings=4) for (x, y) in ((-2.6, -1.6), (2.4, -2.0), (2.9, 0.6), (-2.2, 2.3), (0.4, -3.0))],
              [cy(0.4, 0.04, (x, y, 0.3), MOSS, segs=7) for (x, y) in ((-2.3, -1.9), (2.75, -1.7), (-0.2, -2.9))])
    T = [(0.4, -0.7, 0.7, 2.25), (-1.55, 1.0, 1.95, 1.7), (1.5, 1.4, 3.15, 1.25)]
    p1 = part("p01_terrace_low", terrace(*T[0]), flora(T[0][0], T[0][1], T[0][2] + 0.54, T[0][3] - 0.3, 1, 9))
    p2 = part("p02_terrace_mid", terrace(*T[1]), flora(T[1][0], T[1][1], T[1][2] + 0.54, T[1][3] - 0.3, 2, 7))
    p3 = part("p03_terrace_top", terrace(*T[2]), flora(T[2][0], T[2][1], T[2][2] + 0.54, T[2][3] - 0.3, 3, 5),
              cy(0.07, 0.7, (T[2][0], T[2][1], 3.7), STEM, segs=5), gem(0.28, 0.5, 0.35, (T[2][0], T[2][1], 4.5), LVS, LV, 6))
    falls = [beam((T[2][0] - 1.0, T[2][1] - 0.5, T[2][2] + 0.55), (T[2][0] - 1.05, T[2][1] - 0.55, T[0][2] + 0.55), 0.14, LVS, 0.07),
             beam((T[1][0] - 0.3, T[1][1] - 1.55, T[1][2] + 0.55), (T[1][0] - 0.3, T[1][1] - 1.6, 0.3), 0.14, LVS, 0.07),
             beam((T[0][0] + 1.6, T[0][1] - 1.45, T[0][2] + 0.55), (T[0][0] + 1.62, T[0][1] - 1.48, 0.3), 0.14, LVS, 0.07),
             beam((T[1][0] + 1.3, T[1][1] - 0.9, T[1][2] + 0.55), (T[1][0] + 1.32, T[1][1] - 0.92, T[0][2] + 0.55), 0.12, LVS, 0.07)]
    p4 = part("p04_lightfalls", falls)
    return build("bld_garden", [p0, p1, p2, p3, p4], (0, -4.0, 0))


AGE8 = [bld_nexus, bld_habpod, bld_vault, bld_spire, bld_nanoforge, bld_biodome, bld_holo, bld_laser, bld_fence,
        bld_simchamber, bld_launchpad, bld_reactor, bld_maglev]
AGE9 = [bld_core, bld_lattice, bld_cache, bld_mindcore, bld_assembler, bld_synthesizer, bld_dronehive, bld_gridwall,
        bld_warpgate, bld_harvester, bld_telepad, bld_arena]
AGE10 = [bld_sanctum, bld_lightspire, bld_reliquary, bld_archive, bld_resforge, bld_obelisk, bld_lightwall,
         bld_bladetemple, bld_starharbor, bld_aetherwell, bld_choir, bld_garden]

# ------------------------------------------------------------------- spec --
# id: (footprint, height, hub, required flags, required empties)
SPEC = {
    "bld_nexus": (12.5, 14, 1, [], ["beam"]), "bld_habpod": (5.8, 5.2, 0, [], []), "bld_vault": (6.8, 5.2, 0, [], []),
    "bld_spire": (6.2, 16, 0, ["spin_ring"], []), "bld_nanoforge": (8.4, 7.2, 0, ["spin_arm"], []),
    "bld_biodome": (8.4, 6.2, 0, [], []), "bld_holo": (6.8, 7.2, 0, ["bob_holo"], []),
    "bld_laser": (3.8, 6.6, 0, ["spin_head"], ["muzzle"]), "bld_fence": (4.0, 2.6, 0, [], []),
    "bld_simchamber": (7.4, 6.2, 0, [], []), "bld_launchpad": (10.5, 6.4, 0, [], ["pad"]),
    "bld_reactor": (7.8, 8.2, 0, [], []), "bld_maglev": (9.4, 5.2, 0, [], []),
    "bld_core": (12.5, 18, 1, ["spin_orbit"], []), "bld_lattice": (5.8, 8.2, 0, ["bob"], []),
    "bld_cache": (6.8, 5.6, 0, [], []), "bld_mindcore": (7.4, 10.2, 0, ["bob_core"], []),
    "bld_assembler": (8.2, 7.2, 0, [], []), "bld_synthesizer": (6.4, 6.2, 0, [], []),
    "bld_dronehive": (4.4, 7.2, 0, ["spin_crown"], ["muzzle"]), "bld_gridwall": (4.0, 2.8, 0, [], []),
    "bld_warpgate": (10.5, 10.2, 0, [], ["pad"]), "bld_harvester": (7.4, 7.2, 0, ["spin_drill"], []),
    "bld_telepad": (6.4, 3.2, 0, ["bob"], []), "bld_arena": (7.6, 6.2, 0, [], []),
    "bld_sanctum": (14.5, 22, 1, ["bob_crystal", "spin_halo"], []), "bld_lightspire": (5.2, 11.2, 0, [], []),
    "bld_reliquary": (6.8, 6.4, 0, [], []), "bld_archive": (8.4, 12.2, 0, ["spin_tablets"], []),
    "bld_resforge": (8.4, 8.2, 0, ["bob"], []), "bld_obelisk": (3.8, 10.2, 0, ["bob_tip"], ["muzzle"]),
    "bld_lightwall": (4.0, 3.0, 0, [], []), "bld_bladetemple": (8.4, 9.2, 0, [], []),
    "bld_starharbor": (12.5, 12.2, 0, [], ["pad"]), "bld_aetherwell": (7.4, 8.2, 0, ["spin_shards"], []),
    "bld_choir": (6.4, 8.2, 0, ["bob"], []), "bld_garden": (7.4, 5.0, 0, [], []),
}


def base_name(n):
    return re.sub(r"\.\d+$", "", n)


def validate():
    ok = True
    for root in models():
        mid = root.name
        fp, ht, hub, flags, emps = SPEC[mid]
        msgs = []
        lo, hi = bounds(root)
        sx, sy, sz = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
        foot = max(sx, sy)
        if abs(foot - fp) / fp > 0.06:
            msgs.append("footprint %.2f (spec %.1f)" % (foot, fp))
        if abs(sz - ht) / ht > 0.05:
            msgs.append("height %.2f (spec %.1f)" % (sz, ht))
        if abs(lo.z) > 0.02:
            msgs.append("base z=%.3f" % lo.z)
        if abs(lo.x + hi.x) / 2 > fp * 0.06:
            msgs.append("x off-centre %.2f" % ((lo.x + hi.x) / 2))
        if abs(lo.y + hi.y) / 2 > fp * 0.12:
            msgs.append("y off-centre %.2f" % ((lo.y + hi.y) / 2))
        t = model_tris(root)
        if t > (6000 if hub else 3500):
            msgs.append("tris %d" % t)
        kids = list(root.children)
        meshes = sorted([c for c in kids if c.type == "MESH"], key=lambda c: c.name)
        names = [base_name(c.name) for c in meshes]
        if not 4 <= len(meshes) <= 10:
            msgs.append("%d parts" % len(meshes))
        for i, nm in enumerate(names):
            if not nm.startswith("p%02d_" % i):
                msgs.append("part name %s (expected p%02d_)" % (nm, i))
        allflags = set()
        for c, nm in zip(meshes, names):
            fl = [f for f in ("spin", "roll", "bob") if f in nm[4:]]
            allflags.update(fl)
            vs = [v.co for v in c.data.vertices]
            mnz = min(v.z for v in vs)
            cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
            cyy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
            if c.children:
                msgs.append("%s has children" % nm)
            if not fl:
                if abs(mnz) > 1e-3 or abs(cx) > 1e-3 or abs(cyy) > 1e-3:
                    msgs.append("%s origin not at base centre" % nm)
            if any(abs(a) > 1e-6 for a in c.rotation_euler) or any(abs(s - 1) > 1e-6 for s in c.scale):
                msgs.append("%s has rot/scale" % nm)
        for f in flags:
            if not any(f in nm for nm in names):
                msgs.append("missing flag part %s" % f)
        want = set(f.split("_")[0] for f in flags)
        if allflags - want:
            msgs.append("unexpected flags %s" % sorted(allflags - want))
        enames = {base_name(c.name): c for c in kids if c.type == "EMPTY"}
        for e in ["door"] + emps:
            if e not in enames:
                msgs.append("missing empty %s" % e)
        d = enames.get("door")
        if d is not None and (d.location.y >= 0 or abs(d.location.z) > 1e-6):
            msgs.append("door not on ground in front")
        if msgs:
            ok = False
        print("[check] %-18s %s  parts=%d tris=%d  %.2f x %.2f x %.2f  %s" % (
            mid, "OK " if not msgs else "BAD", len(meshes), t, sx, sy, sz, "; ".join(msgs)))
    return ok


# ------------------------------------------------------------------- main --
PER = int(os.environ.get("WO_PER", "7"))


def main():
    out = sys.argv[-1]
    only = os.environ.get("WO_ONLY", "").strip()
    ages = {"8": AGE8, "9": AGE9, "10": AGE10}
    todo = []
    if only:
        for tok in only.split(","):
            tok = tok.strip()
            if tok in ages:
                todo += ages[tok]
            else:
                todo += [f for f in AGE8 + AGE9 + AGE10 if f.__name__ == tok]
    else:
        todo = AGE8 + AGE9 + AGE10
    for f in todo:
        f()
    validate()
    if not os.environ.get("WO_NOPREVIEW"):
        os.makedirs(out, exist_ok=True)
        tag = ("_" + only.replace(",", "+").replace("bld_", "")) if only else ""
        for label, fns in (("a8", AGE8), ("a9", AGE9), ("a10", AGE10)):
            ids = [f.__name__ for f in fns if f in todo]
            n = len(ids)
            if not n:
                continue
            k = math.ceil(n / PER)
            per = math.ceil(n / k)
            for i in range(k):
                chunk = ids[i * per:(i + 1) * per]
                cols = math.ceil(len(chunk) / 2) if len(chunk) > 4 else len(chunk)

                def ratio(mid):
                    root = [r for r in models() if r.name == mid][0]
                    lo, hi = bounds(root)
                    return (hi.z - lo.z) / max(hi.x - lo.x, hi.y - lo.y)
                chunk.sort(key=ratio, reverse=True)
                order = {mid: j for j, mid in enumerate(chunk)}
                wo._models.sort(key=lambda r: order.get(r.name, 99))
                preview(os.path.join(out, "bld_c_%s_%d%s.png" % (label, i + 1, tag)), names=chunk, cols=cols,
                        res=(2000, 1250 if len(chunk) > 4 else 800))
    if not only:
        export_pack(os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models", "bld_c.glb")))


main()
