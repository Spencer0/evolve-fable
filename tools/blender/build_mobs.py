"""Wild Origins — pack `mobs`: wildlife and enemies (24 models).

Run:  python3 tools/blender/build_mobs.py <preview_dir>

Optional environment variables for fast iteration:
  MOBS_ONLY=mob_wolf,mob_deer   build + preview only these (no export)
  MOBS_BACK=1                   also render the sheets from behind
"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wo
from wo import *

reset()

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(REPO, "assets", "models", "mobs.glb")
PREVIEW_DIR = sys.argv[-1] if len(sys.argv) > 1 and not sys.argv[-1].endswith(".py") else None

RES = (2400, 1340) if os.environ.get("MOBS_HI") else (1800, 1000)
SIDES = ((1, "L"), (-1, "R"))          # +X is the creature's left


# ============================================================== helpers ====
def M(c, rough=0.85, emit=0.0, metal=0.0):
    return mat(c, rough, emit, metal)


def sp(r, loc, scale=(1, 1, 1), m="white", rot=(0, 0, 0), segs=12, rings=8):
    """Ellipsoid shorthand. With r=1, `scale` is simply the three radii."""
    return sphere("p", r, loc, scale, m, rot, segs, rings)


def _align(d):
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()


def spike(p0, p1, r, m, segs=6, cap=False):
    """Cone from base centre p0 to tip p1 (open base unless cap=True):
    teeth, claws, bristles, horns, shaggy fur tufts."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r, radius2=0.0001, depth=L)
    bmesh.ops.translate(bm, vec=(0, 0, L / 2), verts=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p0) @ _align(d), verts=bm.verts)
    return wo._finish("spike", bm, m, True, 50)


def dab(pos, r, normal, m, flat=0.3, segs=8, rings=5, stretch=(1, 1)):
    """Flattened ellipsoid lying on a surface with the given normal: spots,
    patches, markings, scales."""
    ob = sphere("dab", r, (0, 0, 0), (stretch[0], stretch[1], flat), m, segs=segs, rings=rings)
    ob.data.transform(Matrix.Translation(Vector(pos)) @ _align(normal))
    ob.data.update()
    return ob


def ell_pt(c, radii, d):
    """Point and outward normal on the ellipsoid (centre c, radii) in direction d."""
    d = Vector(d).normalized()
    p = Vector((c[0] + radii[0] * d.x, c[1] + radii[1] * d.y, c[2] + radii[2] * d.z))
    n = Vector((d.x / radii[0], d.y / radii[1], d.z / radii[2])).normalized()
    return p, n


def _secs5(secs):
    return [((0.0,) + tuple(s)) if len(s) == 4 else tuple(s) for s in secs]


def loft(name, secs, m, segs=12, cap0=0.7, cap1=0.7, belly=None, bfrac=0.3):
    """Body lofted along Y through elliptical cross-sections.
    secs: [(y, z, rx, rz)] or [(x, y, z, rx, rz)], ordered front (-Y) to back.
    cap0/cap1 > 0 close the ends with a dome of that relative length (0 = flat
    cap). `belly` paints the bottom `bfrac` of the circumference another colour."""
    S = _secs5(secs)

    def dome(s, sign, cap):
        x, y, z, rx, rz = s
        d = cap * (rx + rz) / 2
        out = []
        for t in (35, 65):
            a = math.radians(t)
            out.append((x, y + sign * d * math.sin(a), z, rx * math.cos(a), rz * math.cos(a)))
        out.append((x, y + sign * d, z, 0, 0))
        return out
    full = []
    if cap0 > 0:
        full += list(reversed(dome(S[0], -1, cap0)))
    full += S
    if cap1 > 0:
        full += dome(S[-1], 1, cap1)
    bm = bmesh.new()
    vr = []
    for (x, y, z, rx, rz) in full:
        if rx <= 1e-6:
            vr.append([bm.verts.new((x, y, z))])
        else:
            vr.append([bm.verts.new((x + rx * math.cos(2 * math.pi * k / segs), y,
                                     z + rz * math.sin(2 * math.pi * k / segs))) for k in range(segs)])

    def isbelly(k):
        mid = (k + 0.5) * 2 * math.pi / segs
        diff = abs(((mid - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi)
        return diff < math.pi * bfrac
    for a, b in zip(vr[:-1], vr[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[j], b[0]))
            else:
                f = bm.faces.new((a[k], a[j], b[j], b[k]))
            if belly is not None and isbelly(k):
                f.material_index = 1
    if cap0 <= 0:
        bm.faces.new(list(reversed(vr[0])))
    if cap1 <= 0:
        bm.faces.new(vr[-1])
    ob = wo._finish(name, bm, m, True, 60)
    if belly is not None:
        ob.data.materials.append(belly)
    return ob


def loft_pt(secs, y, ang):
    """Point + normal on a loft surface at position y; ang in degrees measured
    from the top of the back (0) toward +X (90 = the creature's left flank)."""
    S = _secs5(secs)
    if y <= S[0][1]:
        s = S[0]
    elif y >= S[-1][1]:
        s = S[-1]
    else:
        for a, b in zip(S[:-1], S[1:]):
            if a[1] <= y <= b[1]:
                t = (y - a[1]) / max(b[1] - a[1], 1e-9)
                s = tuple(a[i] + (b[i] - a[i]) * t for i in range(5))
                break
    x, _, z, rx, rz = s
    a = math.radians(ang)
    p = Vector((x + rx * math.sin(a), y, z + rz * math.cos(a)))
    n = Vector((math.sin(a) / rx, 0, math.cos(a) / rz)).normalized()
    return p, n


def band(secs, y, a0, a1, w, m, n=8, lift=0.014, sink=0.02, slant=0.0, taper=True):
    """Marking stripe hugging a loft body: a shallow tent-shaped ribbon running
    around the body at position y from angle a0 to a1 (degrees, 0 = top)."""
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        t = i / n
        a = a0 + (a1 - a0) * t
        yy = y + slant * (t - 0.5)
        p, nn = loft_pt(secs, yy, a)
        wi = w * (max(0.12, math.sin(math.pi * t) ** 0.7) if taper else 1.0)
        yv = Vector((0, 1, 0))
        rows.append((bm.verts.new(p - yv * wi / 2 - nn * sink), bm.verts.new(p + nn * lift),
                     bm.verts.new(p + yv * wi / 2 - nn * sink)))
    for r0, r1 in zip(rows[:-1], rows[1:]):
        bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((r0[1], r0[2], r1[2], r1[1]))
    return wo._finish("band", bm, m, True, 80)


def plate(pts, t, m, plane="xy", at=0.0):
    """Flat slab: 2D outline `pts` extruded to thickness t, centred at `at`
    on the plane's normal axis. plane 'xy' (wings), 'yz' (fins), 'xz'."""
    def mp(u, v, w):
        if plane == "xy":
            return (u, v, w)
        if plane == "yz":
            return (w, u, v)
        return (u, w, v)
    bm = bmesh.new()
    lo = [bm.verts.new(mp(u, v, at - t / 2)) for (u, v) in pts]
    hi = [bm.verts.new(mp(u, v, at + t / 2)) for (u, v) in pts]
    n = len(pts)
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return wo._finish("plate", bm, m, False)


def paint(ob, m, test):
    """Give the faces whose centre passes `test(Vector)` another flat colour."""
    me = ob.data
    if m.name not in [x.name for x in me.materials]:
        me.materials.append(m)
    idx = [x.name for x in me.materials].index(m.name)
    for p in me.polygons:
        if test(p.center):
            p.material_index = idx
    return ob


def eyeb(loc, r, look=(0, -1, 0), white="eye_white", pupil=0.55, pm="eye_dark", segs=8, emit=0.0):
    """Eyeball with pupil; coloured / glowing variants of wo.eye()."""
    look = Vector(look).normalized()
    w = sphere("e", r, loc, m=mat(white, 0.3, emit), segs=segs, rings=max(5, segs - 3))
    if pupil <= 0:
        return w
    p = sphere("ep", r * pupil, Vector(loc) + look * r * 0.62, m=mat(pm, 0.2), segs=max(6, segs - 2), rings=max(4, segs - 5))
    return join([w, p], "eye")


def brow(loc, r, side, m, tilt=0.45, look=(0, -1, 0), thick=0.3):
    """Angry brow bar over an eye: inner end low, outer end high (tilt > 0).
    tilt < 0 gives a soft, worried brow."""
    L = Vector(loc)
    f = Vector(look).normalized()
    c = L + f * r * 0.5 + Vector((0, 0, r * 0.72))
    a = c + Vector((-side * r * 1.0, -r * 0.2, -r * tilt))
    b = c + Vector((side * r * 1.0, r * 0.4, r * tilt))
    return tube("brow", [a, b], r * thick, m, segs=6)


def mk_leg(name, x, y, zt, r0, r1, m, foot="paw", fm=None, thigh=None, claws=0, cm=None,
           segs=10, dy=0.0, pv=None, extra=()):
    """Shared leg builder: a straight tapered leg from (x, y, zt) down to the
    ground with a foot, returned with its origin at the top (the hip joint).
    foot: 'paw' (rounded, optional claws), 'hoof', 'pad' (elephant) or None.
    thigh: (rx, ry, rz, dx, dy, dz) extra muscle ellipsoid near the top."""
    fm = fm or m
    parts = []
    fy = y + dy

    def shaft(zb):
        return tube("l", [(x, y, zt + r0 * 0.55), (x, y, zt), (x, fy, zb)], [r0 * 0.6, r0, r1], m, segs)
    if foot == "hoof":
        hh = r1 * 1.5
        parts.append(shaft(hh * 0.8))
        parts.append(cyl("h", r1 * 1.25, hh, (x, fy - r1 * 0.1, 0), fm, segs=segs, r2=r1 * 1.0))
    elif foot == "paw":
        parts.append(shaft(r1 * 0.5))
        pr = r1 * 1.3
        parts.append(sphere("p", pr, (x, fy - r1 * 0.55, pr * 0.62), (1.0, 1.3, 0.62), fm, segs=segs, rings=5))
        for i in range(claws):
            cx = x + (i - (claws - 1) / 2) * pr * 0.62
            parts.append(spike((cx, fy - r1 * 0.55 - pr * 0.95, pr * 0.5),
                               (cx, fy - r1 * 0.55 - pr * 1.75, pr * 0.06), pr * 0.26, cm or "bone", 5))
    elif foot == "pad":
        parts.append(shaft(r1 * 0.5))
        parts.append(cyl("h", r1 * 1.12, r1 * 0.7, (x, fy, 0), m, segs=segs, r2=r1 * 1.02))
        for i in range(3):
            a = math.radians(-90 + (i - 1) * 38)
            parts.append(sphere("n", r1 * 0.3, (x + math.cos(a) * r1 * 1.05, fy + math.sin(a) * r1 * 1.05, r1 * 0.3),
                                (1, 0.6, 1), fm, segs=6, rings=4))
    else:
        parts.append(limb("l", (x, y, zt), (x, fy, r1), r0, r1, m, segs))
    if thigh:
        rx, ry, rz, ox, oy, oz = thigh
        parts.append(sphere("t", 1, (x + ox, y + oy, zt + oz), (rx, ry, rz), m, segs=segs, rings=6))
    parts.extend(extra)
    ob = join(parts, name)
    pivot(ob, pv or (x, y, zt))
    return ob


def assemble(mid, body, bp, head=None, hp=None, legs=(), tail=None, tp=None, kids=()):
    """Shared quadruped / creature assembly per the node contract:
    <id> -> body -> head, tail, extra kids (already pivoted); legs under <id>."""
    body.name = "body"
    pivot(body, bp)
    if head is not None:
        head.name = "head"
        pivot(head, hp)
        parent(head, body)
    if tail is not None:
        tail.name = "tail"
        pivot(tail, tp)
        parent(tail, body)
    for k in kids:
        parent(k, body)
    return model(mid, [body] + list(legs))


# ======================================================= small critters ====
def mob_beetle():
    pur = M("#7a3fd0", 0.22)
    pur_d = M("#55309c", 0.3)
    dark = M("#2a1c40", 0.35)
    hi = M("#b48af0", 0.2)
    C = (0, 0.068, 0.112)
    R = (0.098, 0.107, 0.083)
    ab = sp(1, C, R, pur, segs=14, rings=9)
    seam = sp(1, C, (0.008, R[1] * 1.01, R[2] * 1.04), dark, segs=6, rings=8)
    bits = [ab, seam]
    for s in (1, -1):
        p, n = ell_pt(C, R, (s * 0.5, -0.25, 0.8))
        bits.append(dab(p, 0.024, n, hi, 0.25, stretch=(0.8, 1.6)))
    bits.append(sp(1, (0, -0.045, 0.104), (0.088, 0.056, 0.068), pur_d))
    body = join(bits, "body")
    hd = [sp(1, (0, -0.1, 0.086), (0.06, 0.042, 0.042), dark)]
    for s in (1, -1):
        hd.append(eyeb((s * 0.043, -0.122, 0.106), 0.021, (s * 0.4, -1, 0.4), segs=10))
        hd.append(tube("pin", [(s * 0.028, -0.115, 0.08), (s * 0.078, -0.138, 0.086), (s * 0.086, -0.175, 0.094),
                               (s * 0.04, -0.2, 0.1)], [0.017, 0.017, 0.014, 0.003], pur, 6))
        hd.append(spike((s * 0.08, -0.15, 0.088), (s * 0.042, -0.158, 0.094), 0.011, pur, 5))
    head = join(hd, "head")
    legs = []
    for s, sn in SIDES:
        for nm, y0, y1, y2 in (("F", -0.05, -0.085, -0.115), ("M1", 0.02, 0.02, 0.025), ("B", 0.09, 0.125, 0.16)):
            lg = tube("leg", [(s * 0.06, y0, 0.07), (s * 0.125, y1, 0.108), (s * 0.158, y2, 0.008)],
                      [0.014, 0.012, 0.007], dark, 6)
            lg.name = "leg" + nm + sn
            pivot(lg, (s * 0.06, y0, 0.07))
            legs.append(lg)
    return assemble("mob_beetle", body, (0, 0.03, 0.1), head, (0, -0.075, 0.09), legs)


def mob_crab():
    red = M("#f0522a", 0.5)
    red_l = M("#ff8a50", 0.5)
    red_d = M("#c2381c", 0.5)
    pale = M("#ffd8a8", 0.7)
    C = (0, 0.02, 0.125)
    R = (0.165, 0.118, 0.085)
    shell = sp(1, C, R, red, segs=16, rings=9)
    paint(shell, pale, lambda c: c.z < 0.092)
    bits = [shell]
    for d in ((0.5, 0.25, 0.8), (-0.5, 0.25, 0.8), (0, 0.6, 0.75), (0.2, -0.2, 0.9), (-0.2, -0.2, 0.9)):
        p, n = ell_pt(C, R, d)
        bits.append(dab(p, 0.026, n, red_l, 0.25))
    body = join(bits, "body")
    hd = []
    for s in (1, -1):
        hd.append(tube("st", [(s * 0.055, -0.06, 0.16), (s * 0.068, -0.085, 0.255)], 0.012, red_l, 8))
        hd.append(eyeb((s * 0.068, -0.09, 0.264), 0.037, (s * 0.1, -1, 0.1), pupil=0.6, segs=12))
    head = join(hd, "head")
    arms = []
    for s, sn in SIDES:
        a = [limb("a", (s * 0.135, -0.05, 0.11), (s * 0.2, -0.13, 0.12), 0.03, 0.034, red, 8),
             sp(1, (s * 0.205, -0.17, 0.125), (0.062, 0.072, 0.056), red),
             spike((s * 0.222, -0.2, 0.14), (s * 0.19, -0.305, 0.148), 0.04, red, 7),
             spike((s * 0.185, -0.2, 0.108), (s * 0.168, -0.285, 0.112), 0.026, pale, 6)]
        arm = join(a, "arm" + sn)
        pivot(arm, (s * 0.135, -0.05, 0.11))
        arms.append(arm)
    legs = []
    for s, sn in SIDES:
        for nm, y0, y1, y2 in (("F", 0.01, 0.0, -0.015), ("B", 0.075, 0.105, 0.135)):
            lg = tube("leg", [(s * 0.13, y0, 0.1), (s * 0.205, y1, 0.14), (s * 0.248, y2, 0.006)],
                      [0.024, 0.02, 0.006], red_d, 6)
            lg.name = "leg" + nm + sn
            pivot(lg, (s * 0.13, y0, 0.1))
            legs.append(lg)
    return assemble("mob_crab", body, (0, 0.02, 0.12), head, (0, -0.065, 0.17), legs, kids=arms)


def mob_snake():
    grn = M("#4cb648", 0.5)
    grn_d = M("#2f7a3a", 0.5)
    yel = M("#f4dc5a", 0.6)
    # joints along Y: head | body | seg1..seg5
    J = [-0.56, -0.33, -0.105, 0.12, 0.345, 0.57, 0.78]
    RX = [0.088, 0.09, 0.088, 0.08, 0.068, 0.054, 0.012]
    RZ = [0.074, 0.078, 0.076, 0.07, 0.06, 0.048, 0.012]
    segs = []
    for i in range(6):
        y0, y1 = J[i], J[i + 1]
        ym = (y0 + y1) / 2
        rx = (RX[i] + RX[i + 1]) / 2
        rz = (RZ[i] + RZ[i + 1]) / 2
        sec = [(y0, RZ[i], RX[i], RZ[i]), (ym, rz * 1.02, rx * 1.04, rz * 1.02), (y1, RZ[i + 1], RX[i + 1], RZ[i + 1])]
        ob = loft("seg", sec, grn, segs=10, cap0=0.55, cap1=0.55 if i < 5 else 1.5, belly=yel, bfrac=0.3)
        mark = dab((0, ym, rz * 2.02 - 0.004), rx * 0.62, (0, 0, 1), grn_d, 0.3, stretch=(1, 1.35))
        ob = join([ob, mark], "body" if i == 0 else "seg%d" % i)
        segs.append(ob)
    # head: flat wedge
    hs = [(-0.775, 0.06, 0.05, 0.036), (-0.7, 0.07, 0.092, 0.058), (-0.63, 0.078, 0.102, 0.07), (-0.57, 0.076, 0.085, 0.07)]
    hd = [loft("h", hs, grn, segs=10, cap0=0.6, cap1=0.4, belly=yel, bfrac=0.3)]
    for s in (1, -1):
        e = (s * 0.06, -0.675, 0.125)
        hd.append(eyeb(e, 0.036, (s * 0.5, -1, 0.3), white="#fff27a", pupil=0.5))
        hd.append(brow(e, 0.036, s, grn_d, 0.5, (s * 0.5, -1, 0.3), 0.34))
        hd.append(tube("tg", [(0, -0.79, 0.052), (0, -0.83, 0.046), (s * 0.022, -0.865, 0.05)],
                       [0.008, 0.008, 0.003], M("tongue"), 5))
    head = join(hd, "head")
    body = segs[0]
    pivot(body, (0, (J[0] + J[1]) / 2, RZ[0]))
    pivot(head, (0, J[0], RZ[0]))
    parent(head, body)
    prev = body
    for i in range(1, 6):
        pivot(segs[i], (0, J[i], RZ[i]))
        parent(segs[i], prev)
        prev = segs[i]
    return model("mob_snake", [body])


def mob_hawk():
    brn = M("#8a5a34")
    brn_d = M("#5a3820")
    brn_l = M("#b98a54")
    cream = M("#f2e2c0")
    yel = M("#f6c020", 0.5)
    bs = [(-0.2, 0.155, 0.085, 0.085), (-0.1, 0.15, 0.125, 0.118), (0.02, 0.15, 0.125, 0.115),
          (0.14, 0.155, 0.09, 0.078), (0.22, 0.16, 0.05, 0.04)]
    body = loft("b", bs, brn, segs=12, cap0=0.6, cap1=0.5, belly=cream, bfrac=0.36)
    bits = [body]
    for s in (1, -1):        # tucked talons
        bits.append(sp(1, (s * 0.05, 0.0, 0.03), (0.03, 0.045, 0.03), yel, segs=8, rings=5))
        for k in (-1, 0, 1):
            bits.append(spike((s * 0.05 + k * 0.018, -0.03, 0.03), (s * 0.05 + k * 0.024, -0.075, 0.008), 0.009, "eye_dark", 4))
    # chest flecks
    for (x, y) in ((0.05, -0.12), (-0.05, -0.12), (0, -0.06), (0.07, -0.02), (-0.07, -0.02)):
        p, n = loft_pt(bs, y, 180 - x * 500)
        bits.append(dab(p, 0.016, n, brn, 0.3, segs=6, rings=4))
    body = join(bits, "body")
    hd = [sp(1, (0, -0.265, 0.215), (0.095, 0.1, 0.092), brn, segs=14, rings=9)]
    paint(hd[0], cream, lambda c: c.z < 0.2 and c.y < -0.25)
    hd.append(tube("bk", [(0, -0.33, 0.212), (0, -0.39, 0.208), (0, -0.425, 0.185), (0, -0.428, 0.15)],
                   [0.04, 0.032, 0.022, 0.004], yel, 8))
    hd.append(sp(1, (0, -0.424, 0.166), (0.014, 0.016, 0.022), "eye_dark", segs=6, rings=4))
    for s in (1, -1):
        e = (s * 0.062, -0.325, 0.238)
        hd.append(eyeb(e, 0.03, (s * 0.6, -1, 0.2), white="#ffe24a", pupil=0.5))
        hd.append(brow(e, 0.032, s, brn_d, 0.5, (s * 0.6, -1, 0.2), 0.36))
    head = join(hd, "head")
    wings = []
    for s, sn in SIDES:
        z = 0.2
        w = [plate([(s * 0.06, -0.15), (s * 0.3, -0.2), (s * 0.5, -0.16), (s * 0.56, -0.06), (s * 0.44, 0.04),
                    (s * 0.06, 0.1)], 0.03, brn, at=z)]
        w.append(limb("arm", (s * 0.07, -0.11, z), (s * 0.5, -0.14, z), 0.045, 0.028, brn, 8))
        # secondaries (trailing edge) and primaries (splayed finger feathers)
        for i in range(5):
            x = 0.1 + i * 0.08
            w.append(sp(1, (s * x, 0.075 - i * 0.012, z - 0.006), (0.05, 0.115, 0.012), brn_l if i % 2 else cream,
                        rot=(0, 0, s * (-4 * i)), segs=6, rings=4))
        for i in range(5):
            a = math.radians(-25 + i * 24)       # 0 = straight out along X
            cx, cy = 0.5, -0.07
            L = 0.105 - abs(i - 1.5) * 0.008
            px, py = cx + math.cos(a) * L * 0.8, cy + math.sin(a) * L * 0.8
            w.append(sp(1, (s * px, py, z - 0.004), (L, 0.036, 0.011), brn_d,
                        rot=(0, 0, s * math.degrees(a)), segs=6, rings=4))
        wing = join(w, "wing" + sn)
        pivot(wing, (s * 0.09, -0.04, z))
        wings.append(wing)
    tl = []
    for i in range(5):
        a = math.radians((i - 2) * 16)
        cx, cy = math.sin(a), math.cos(a)
        tl.append(sp(1, (cx * 0.13, 0.19 + cy * 0.13, 0.165), (0.04, 0.14, 0.012), brn if i % 2 else brn_l,
                     rot=(0, 0, -math.degrees(a)), segs=6, rings=4))
        tl.append(sp(1, (cx * 0.235, 0.19 + cy * 0.235, 0.166), (0.036, 0.035, 0.013), brn_d,
                     rot=(0, 0, -math.degrees(a)), segs=6, rings=4))
    tail = join(tl, "tail")
    return assemble("mob_hawk", body, (0, 0, 0.15), head, (0, -0.2, 0.19), [], tail, (0, 0.2, 0.16), kids=wings)


def mob_rabbit():
    fur = M("#cf9f6c")
    fur_d = M("#b07f50")
    wht = M("fur_white")
    pink = M("#f4a6b0")
    C = (0, 0.045, 0.108)
    R = (0.098, 0.118, 0.1)
    b = sp(1, C, R, fur, segs=14, rings=9)
    paint(b, wht, lambda c: c.z < 0.07)
    body = b
    hd = [sp(1, (0, -0.1, 0.165), (0.085, 0.082, 0.076), fur, segs=14, rings=9)]
    for s in (1, -1):
        hd.append(sp(1, (s * 0.03, -0.158, 0.143), (0.036, 0.03, 0.028), wht, segs=10, rings=6))       # cheeks
        hd.append(sp(1, (s * 0.042, -0.082, 0.285), (0.026, 0.014, 0.068), fur, rot=(-8, s * 10, 0), segs=10, rings=7))
        hd.append(sp(1, (s * 0.042, -0.091, 0.285), (0.016, 0.008, 0.052), pink, rot=(-8, s * 10, 0), segs=8, rings=5))
        hd.append(eyeb((s * 0.058, -0.148, 0.185), 0.026, (s * 0.7, -1, 0.15), pupil=0.8, segs=12))
        hd.append(sp(0.007, (s * 0.068, -0.172, 0.195), m=M("white", 0.2), segs=5, rings=3))            # sparkle
    hd.append(sp(1, (0, -0.186, 0.156), (0.014, 0.01, 0.01), pink, segs=6, rings=4))
    head = join(hd, "head")
    tail = sp(1, (0, 0.165, 0.1), (0.042, 0.04, 0.042), wht, segs=10, rings=6)
    legs = []
    for s, sn in SIDES:
        legs.append(mk_leg("legF" + sn, s * 0.052, -0.045, 0.075, 0.026, 0.022, fur, fm=wht, segs=8))
        hl = [sp(1, (s * 0.08, 0.075, 0.075), (0.045, 0.07, 0.07), fur, segs=10, rings=6),
              sp(1, (s * 0.085, 0.02, 0.02), (0.03, 0.07, 0.02), wht, segs=10, rings=5)]
        lg = join(hl, "legB" + sn)
        pivot(lg, (s * 0.08, 0.08, 0.1))
        legs.append(lg)
    return assemble("mob_rabbit", body, (0, 0.04, 0.1), head, (0, -0.07, 0.13), legs, tail, (0, 0.14, 0.1))


def mob_boar():
    fur = M("#8a5a38")
    fur_d = M("#4a3022")
    fur_l = M("#b0805a")
    pink = M("#e8968a")
    bs = [(-0.3, 0.42, 0.24, 0.24), (-0.12, 0.43, 0.285, 0.285), (0.1, 0.42, 0.275, 0.265), (0.3, 0.4, 0.22, 0.21)]
    body = loft("b", bs, fur, segs=14, cap0=0.6, cap1=0.6, belly=fur_l, bfrac=0.25)
    bits = [body]
    for i in range(7):                   # mohawk
        y = -0.36 + i * 0.105
        p, n = loft_pt(bs, y, 0)
        h = 0.12 - abs(i - 2) * 0.012
        bits.append(spike((0, y, p.z - 0.04), (0, y + 0.05, p.z + h), 0.05, fur_d, 6))
    body = join(bits, "body")
    hd = [sp(1, (0, -0.36, 0.37), (0.21, 0.2, 0.2), fur, segs=14, rings=9)]
    hd.append(cyl("sn", 0.115, 0.14, (0, -0.44, 0.31), fur_l, rot=(96, 0, 0), segs=12, r2=0.09))
    hd.append(cyl("sd", 0.092, 0.025, (0, -0.575, 0.296), pink, rot=(96, 0, 0), segs=12, r2=0.085))
    for s in (1, -1):
        hd.append(sp(1, (s * 0.032, -0.602, 0.296), (0.016, 0.008, 0.024), fur_d, segs=6, rings=4))
        hd.append(tube("tk", [(s * 0.085, -0.5, 0.265), (s * 0.15, -0.53, 0.285), (s * 0.165, -0.535, 0.37)],
                       [0.032, 0.028, 0.006], M("bone", 0.5), 7))
        e = (s * 0.1, -0.515, 0.445)
        hd.append(eyeb(e, 0.034, (s * 0.4, -1, 0.3), pupil=0.5))
        hd.append(brow(e, 0.036, s, fur_d, 0.55, (s * 0.4, -1, 0.3), 0.38))
        hd.append(spike((s * 0.13, -0.3, 0.5), (s * 0.2, -0.3, 0.65), 0.06, fur_d, 6))               # ears
    for i in range(2):                   # head tuft continuing the mohawk
        hd.append(spike((0, -0.42 + i * 0.08, 0.53), (0, -0.4 + i * 0.08, 0.68 + i * 0.03), 0.045, fur_d, 6))
    head = join(hd, "head")
    tail = tube("tail", [(0, 0.42, 0.5), (0, 0.5, 0.55), (0.03, 0.53, 0.5), (0, 0.55, 0.46)], [0.022, 0.018, 0.015, 0.02], fur_d, 6)
    legs = []
    for s, sn in SIDES:
        legs.append(mk_leg("legF" + sn, s * 0.16, -0.2, 0.32, 0.085, 0.06, fur, "hoof", fur_d))
        legs.append(mk_leg("legB" + sn, s * 0.15, 0.27, 0.32, 0.085, 0.06, fur, "hoof", fur_d,
                           thigh=(0.09, 0.12, 0.13, 0, 0, 0.02)))
    return assemble("mob_boar", body, (0, 0, 0.42), head, (0, -0.3, 0.42), legs, tail, (0, 0.42, 0.5))



# ============================================================ quadrupeds ====
def fringe(secs, ys, ang, length, r, m, out=0.25, segs=5):
    """Row of shaggy fur tufts hanging from a loft body at angle `ang`."""
    o = []
    for y in ys:
        p, n = loft_pt(secs, y, ang)
        o.append(spike(p - n * r * 1.15, p + n * length * out + Vector((0, 0, -length)), r, m, segs))
    return o


def ring(c, r, h, m, segs=10):
    """Short open band around a vertical limb centred at c (leg stripes, cuffs)."""
    return cyl("ring", r, h, (c[0], c[1], c[2] - h / 2), m, segs=segs, caps=False)


def mob_deer():
    tan = M("#d99a58")
    tan_d = M("#b87a40")
    wht = M("fur_white")
    dark = M("#3c2a20")
    horn = M("#f0dcae", 0.6)
    bs = [(-0.3, 0.75, 0.19, 0.225), (-0.08, 0.73, 0.23, 0.24), (0.2, 0.73, 0.225, 0.23), (0.42, 0.76, 0.195, 0.205)]
    bits = [loft("b", bs, tan, segs=14, cap0=0.65, cap1=0.65, belly=wht, bfrac=0.27)]
    k = 0
    for y in (-0.2, -0.02, 0.16, 0.34):                 # white spots on the back
        for a in ((-50, -20, 20, 50) if k % 2 else (-36, 36, 66, -66)):
            p, n = loft_pt(bs, y + (0.04 if abs(a) > 40 else 0), a)
            bits.append(dab(p, 0.04, n, wht, 0.25, segs=6, rings=3))
        k += 1
    body = join(bits, "body")
    hd = [limb("neck", (0, -0.36, 0.8), (0, -0.5, 1.13), 0.15, 0.1, tan, 10)]
    paint(hd[0], wht, lambda c: c.y < -0.5 and c.z < 1.02)
    sk = sp(1, (0, -0.54, 1.2), (0.105, 0.125, 0.1), tan, segs=14, rings=9)
    hd.append(sk)
    mz = limb("mz", (0, -0.6, 1.175), (0, -0.705, 1.125), 0.068, 0.05, tan, 10)
    paint(mz, wht, lambda c: c.z < 1.12)
    hd.append(mz)
    hd.append(sp(1, (0, -0.748, 1.135), (0.028, 0.02, 0.022), dark, segs=8, rings=5))
    for s in (1, -1):
        e = (s * 0.082, -0.605, 1.235)
        hd.append(eyeb(e, 0.04, (s * 0.75, -1, 0.1), pupil=0.82, segs=12))
        hd.append(sp(0.011, (s * 0.1, -0.642, 1.252), m=M("white", 0.2), segs=5, rings=3))
        hd.append(sp(1, (s * 0.175, -0.49, 1.275), (0.085, 0.024, 0.048), tan, rot=(0, -s * 28, -s * 12), segs=10, rings=6))
        hd.append(sp(1, (s * 0.178, -0.505, 1.277), (0.06, 0.014, 0.03), M("#f4b8a8"), rot=(0, -s * 28, -s * 12), segs=8, rings=5))
        hd.append(tube("an", [(s * 0.05, -0.5, 1.27), (s * 0.1, -0.47, 1.38), (s * 0.19, -0.46, 1.45), (s * 0.23, -0.5, 1.53)],
                       [0.026, 0.023, 0.02, 0.007], horn, 6))
        hd.append(tube("an", [(s * 0.095, -0.47, 1.37), (s * 0.085, -0.56, 1.43), (s * 0.09, -0.6, 1.5)],
                       [0.02, 0.017, 0.006], horn, 6))
        hd.append(tube("an", [(s * 0.18, -0.46, 1.44), (s * 0.2, -0.38, 1.5), (s * 0.19, -0.36, 1.56)],
                       [0.018, 0.015, 0.006], horn, 6))
    head = join(hd, "head")
    tl = [sp(1, (0, 0.62, 0.86), (0.06, 0.1, 0.055), tan, rot=(-35, 0, 0), segs=8, rings=6),
          sp(1, (0, 0.645, 0.835), (0.055, 0.095, 0.045), wht, rot=(-35, 0, 0), segs=8, rings=6)]
    tail = join(tl, "tail")
    legs = []
    for s, sn in SIDES:
        legs.append(mk_leg("legF" + sn, s * 0.125, -0.27, 0.64, 0.09, 0.052, tan, "hoof", dark,
                           thigh=(0.09, 0.12, 0.15, 0, 0, 0.02)))
        legs.append(mk_leg("legB" + sn, s * 0.13, 0.4, 0.64, 0.095, 0.052, tan, "hoof", dark,
                           thigh=(0.105, 0.16, 0.19, 0, -0.01, 0.03)))
    return assemble("mob_deer", body, (0, 0.05, 0.74), head, (0, -0.36, 0.8), legs, tail, (0, 0.56, 0.86))


def mob_wolf():
    gry = M("#7e8590")
    gry_d = M("#555b66")
    gry_l = M("#d5d9de")
    dark = M("#26262c")
    bs = [(-0.28, 0.53, 0.17, 0.2), (-0.08, 0.525, 0.175, 0.195), (0.14, 0.545, 0.145, 0.155), (0.31, 0.54, 0.15, 0.165)]
    bits = [loft("b", bs, gry, segs=14, cap0=0.65, cap1=0.6, belly=gry_l, bfrac=0.26)]
    bits.append(sp(1, (0, -0.3, 0.62), (0.18, 0.17, 0.19), gry_d, segs=12, rings=8))          # neck ruff
    for i in range(5):                                                                        # hackles
        y = -0.36 + i * 0.1
        bits.append(spike((0, y, 0.72 - i * 0.012), (0, y + 0.09, 0.86 - i * 0.03), 0.06, gry_d, 6))
    for s in (1, -1):
        for i in range(3):
            bits.append(spike((s * 0.13, -0.32 + i * 0.05, 0.58 - i * 0.07), (s * 0.24, -0.24 + i * 0.05, 0.5 - i * 0.08), 0.055, gry_d, 5))
    body = join(bits, "body")
    hd = [sp(1, (0, -0.47, 0.68), (0.14, 0.15, 0.125), gry, segs=14, rings=9)]
    up = limb("up", (0, -0.55, 0.665), (0, -0.685, 0.64), 0.078, 0.052, gry_l, 10)
    hd.append(up)
    hd.append(sp(1, (0, -0.585, 0.715), (0.055, 0.09, 0.035), gry, segs=8, rings=5))          # snout bridge
    hd.append(sp(1, (0, -0.73, 0.66), (0.032, 0.026, 0.026), dark, segs=8, rings=5))          # nose
    hd.append(limb("jaw", (0, -0.5, 0.6), (0, -0.655, 0.555), 0.055, 0.036, gry_l, 8))
    hd.append(sp(1, (0, -0.58, 0.6), (0.04, 0.085, 0.025), M("#8a1c2a"), segs=8, rings=4))    # mouth
    for s in (1, -1):
        hd.append(spike((s * 0.036, -0.69, 0.625), (s * 0.036, -0.695, 0.565), 0.014, "white", 5))     # fangs
        hd.append(spike((s * 0.028, -0.645, 0.578), (s * 0.03, -0.65, 0.625), 0.011, "white", 5))
        for i in range(2):
            hd.append(spike((s * 0.05, -0.63 + i * 0.04, 0.625), (s * 0.052, -0.63 + i * 0.04, 0.585), 0.011, "white", 4))
        e = (s * 0.075, -0.585, 0.735)
        hd.append(eyeb(e, 0.033, (s * 0.45, -1, 0.25), white="#ffd23a", pupil=0.5))
        hd.append(brow(e, 0.036, s, gry_d, 0.6, (s * 0.45, -1, 0.25), 0.36))
        hd.append(spike((s * 0.09, -0.42, 0.74), (s * 0.115, -0.4, 0.92), 0.062, gry_d, 6))            # ears
        hd.append(spike((s * 0.09, -0.435, 0.75), (s * 0.112, -0.42, 0.88), 0.04, M("#e8a8a0"), 5))
        hd.append(spike((s * 0.1, -0.46, 0.63), (s * 0.21, -0.42, 0.58), 0.06, gry_l, 5))              # cheek ruff
    head = join(hd, "head")
    tl = [tube("t", [(0, 0.4, 0.6), (0, 0.52, 0.6), (0, 0.63, 0.53), (0, 0.69, 0.43)], [0.055, 0.1, 0.1, 0.05], gry, 8),
          sp(1, (0, 0.685, 0.43), (0.06, 0.065, 0.08), gry_d, rot=(-35, 0, 0), segs=8, rings=5)]
    tail = join(tl, "tail")
    legs = []
    for s, sn in SIDES:
        legs.append(mk_leg("legF" + sn, s * 0.115, -0.26, 0.46, 0.07, 0.048, gry, fm=gry_l, claws=3, cm=dark,
                           thigh=(0.08, 0.1, 0.13, 0, 0, 0.02)))
        legs.append(mk_leg("legB" + sn, s * 0.115, 0.33, 0.46, 0.07, 0.048, gry, fm=gry_l, claws=3, cm=dark,
                           thigh=(0.09, 0.13, 0.15, 0, -0.02, 0.03)))
    return assemble("mob_wolf", body, (0, 0, 0.53), head, (0, -0.38, 0.64), legs, tail, (0, 0.4, 0.6))


def mob_tiger():
    org = M("#f58a22")
    org_d = M("#d96c12")
    wht = M("fur_white")
    blk = M("#2a2022")
    bs = [(-0.5, 0.69, 0.24, 0.26), (-0.2, 0.68, 0.265, 0.275), (0.2, 0.67, 0.235, 0.245), (0.5, 0.68, 0.235, 0.255)]
    bits = [loft("b", bs, org, segs=16, cap0=0.65, cap1=0.6, belly=wht, bfrac=0.25)]
    for i, y in enumerate((-0.52, -0.33, -0.14, 0.05, 0.24, 0.43, 0.6)):
        bits.append(band(bs, y, -62, 62, 0.085, blk, n=8, slant=0.0))
        if i < 6:
            for s in (1, -1):
                bits.append(band(bs, y + 0.095, s * 60, s * 118, 0.06, blk, n=5))
    body = join(bits, "body")
    HC = (0, -0.78, 0.83)
    HR = (0.225, 0.22, 0.2)
    hd = [sp(1, HC, HR, org, segs=14, rings=8)]
    for s in (1, -1):
        hd.append(sp(1, (s * 0.062, -0.955, 0.755), (0.085, 0.075, 0.07), wht, segs=8, rings=5))       # muzzle
        hd.append(spike((s * 0.15, -0.82, 0.74), (s * 0.33, -0.76, 0.68), 0.09, wht, 6))               # cheek ruff
        hd.append(spike((s * 0.15, -0.8, 0.8), (s * 0.31, -0.74, 0.82), 0.07, org, 6))
        er = sp(1, (s * 0.15, -0.72, 1.01), (0.085, 0.045, 0.085), org, segs=8, rings=5)                # ears
        paint(er, blk, lambda c: c.y > -0.7)
        hd.append(er)
        hd.append(sp(1, (s * 0.15, -0.75, 1.01), (0.05, 0.02, 0.05), wht, segs=6, rings=4))
        e = (s * 0.098, -0.935, 0.895)
        hd.append(eyeb(e, 0.042, (s * 0.35, -1, 0.25), white="#e8f06a", pupil=0.5))
        hd.append(brow(e, 0.046, s, blk, 0.55, (s * 0.35, -1, 0.25), 0.3))
        hd.append(spike((s * 0.05, -1.0, 0.72), (s * 0.052, -1.0, 0.62), 0.02, "white", 5))            # fangs
        for d in ((s * 0.55, -0.5, 0.75), (s * 0.85, -0.2, 0.5)):                                       # head stripes
            p, n = ell_pt(HC, HR, d)
            hd.append(dab(p, 0.06, n, blk, 0.2, segs=6, rings=3, stretch=(0.35, 1.2)))
    for dy in (-0.25, 0.1, 0.45):
        p, n = ell_pt(HC, HR, (0, dy - 0.3, 1))
        hd.append(dab(p, 0.055, n, blk, 0.2, segs=6, rings=3, stretch=(1.3, 0.35)))
    hd.append(sp(1, (0, -0.94, 0.7), (0.07, 0.06, 0.045), wht, segs=6, rings=4))                       # chin
    hd.append(sp(1, (0, -1.02, 0.795), (0.04, 0.025, 0.028), M("#e8788a"), segs=6, rings=4))           # nose
    head = join(hd, "head")
    tpts = [(0, 0.66, 0.78), (0, 0.86, 0.66), (0, 1.0, 0.62), (0, 1.09, 0.72), (0, 1.1, 0.9)]
    tl = [tube("t", tpts, [0.06, 0.055, 0.05, 0.05, 0.045], org, 8)]
    for a, b in ((tpts[1], tpts[2]), (tpts[2], tpts[3]), (tpts[3], tpts[4])):
        m_ = (Vector(a) + Vector(b)) / 2
        tl.append(sp(0.062, m_, (1, 1, 1), blk, segs=6, rings=4))
    tl.append(sp(0.058, (0, 1.1, 0.93), (1, 1, 1.3), blk, segs=6, rings=4))
    tail = join(tl, "tail")
    legs = []
    for s, sn in SIDES:
        for nm, y, th in (("F", -0.45, (0.11, 0.14, 0.18, 0, 0, 0.03)), ("B", 0.5, (0.125, 0.18, 0.21, 0, -0.03, 0.05))):
            ex = [ring((s * 0.17, y, 0.42), 0.097, 0.05, blk, 8), ring((s * 0.17, y, 0.28), 0.09, 0.05, blk, 8)]
            legs.append(mk_leg("leg" + nm + sn, s * 0.17, y, 0.6, 0.1, 0.075, org, fm=wht, claws=3, cm="bone",
                               thigh=th, extra=ex, segs=8))
    return assemble("mob_tiger", body, (0, 0, 0.68), head, (0, -0.62, 0.76), legs, tail, (0, 0.66, 0.78))


def mob_bear():
    brn = M("#7a4c2a")
    brn_d = M("#5a361c")
    brn_l = M("#c8965e")
    dark = M("#221a18")
    bs = [(-0.55, 0.84, 0.38, 0.42), (-0.3, 0.9, 0.46, 0.5), (0.15, 0.85, 0.47, 0.47), (0.58, 0.78, 0.42, 0.43)]
    bits = [loft("b", bs, brn, segs=16, cap0=0.6, cap1=0.6)]
    bits.append(sp(1, (0, -0.3, 1.18), (0.4, 0.42, 0.32), brn, segs=12, rings=7))            # shoulder hump
    for i in range(4):
        bits.append(spike((0, -0.52 + i * 0.17, 1.38), (0, -0.4 + i * 0.17, 1.58 - abs(i - 1) * 0.035), 0.11, brn_d, 6))
    body = join(bits, "body")
    hd = [sp(1, (0, -0.84, 0.88), (0.3, 0.29, 0.27), brn, segs=14, rings=8)]
    hd.append(limb("mz", (0, -0.98, 0.8), (0, -1.1, 0.76), 0.15, 0.115, brn_l, 10))
    hd.append(sp(1, (0, -1.2, 0.8), (0.06, 0.04, 0.045), dark, segs=8, rings=5))
    hd.append(sp(1, (0, -1.1, 0.69), (0.075, 0.08, 0.03), M("#6a1420"), segs=8, rings=4))    # mouth
    hd.append(limb("jaw", (0, -0.95, 0.68), (0, -1.1, 0.64), 0.09, 0.07, brn_l, 8))
    for s in (1, -1):
        hd.append(spike((s * 0.07, -1.16, 0.73), (s * 0.07, -1.17, 0.64), 0.028, "white", 5))
        hd.append(spike((s * 0.055, -1.12, 0.68), (s * 0.058, -1.13, 0.745), 0.022, "white", 5))
        hd.append(sp(1, (s * 0.22, -0.78, 1.12), (0.1, 0.06, 0.1), brn_d, segs=10, rings=6))  # ears
        hd.append(sp(1, (s * 0.22, -0.815, 1.12), (0.06, 0.03, 0.06), brn_l, segs=8, rings=5))
        e = (s * 0.125, -1.065, 0.965)
        hd.append(eyeb(e, 0.042, (s * 0.3, -1, 0.3), pupil=0.55))
        hd.append(brow(e, 0.048, s, brn_d, 0.6, (s * 0.3, -1, 0.3), 0.36))
    head = join(hd, "head")
    tail = sp(1, (0, 0.9, 0.95), (0.1, 0.1, 0.09), brn_d, segs=8, rings=5)
    legs = []
    for s, sn in SIDES:
        legs.append(mk_leg("legF" + sn, s * 0.3, -0.5, 0.72, 0.2, 0.15, brn, fm=brn_d, claws=4, cm="bone",
                           thigh=(0.22, 0.25, 0.3, 0.02, 0, 0.05), segs=10))
        legs.append(mk_leg("legB" + sn, s * 0.3, 0.52, 0.7, 0.2, 0.15, brn, fm=brn_d, claws=4, cm="bone",
                           thigh=(0.24, 0.3, 0.32, 0.02, 0, 0.05), segs=10))
    return assemble("mob_bear", body, (0, 0, 0.85), head, (0, -0.68, 0.85), legs, tail, (0, 0.85, 0.92))


def mob_croc():
    grn = M("#58a844")
    grn_d = M("#2f7036")
    grn_l = M("#86c858")
    pale = M("#ece2a0")
    bs = [(-0.75, 0.27, 0.23, 0.17), (-0.4, 0.3, 0.33, 0.22), (0.0, 0.3, 0.36, 0.23), (0.35, 0.28, 0.3, 0.2),
          (0.58, 0.25, 0.21, 0.165)]
    bits = [loft("b", bs, grn, segs=14, cap0=0.4, cap1=0.4, belly=pale, bfrac=0.3)]
    for i in range(7):                                    # back scutes: three rows
        y = -0.62 + i * 0.19
        for a in (-32, 0, 32):
            p, n = loft_pt(bs, y + (0.09 if a else 0), a)
            bits.append(spike(p - n * 0.03 + Vector((0, -0.05, 0)), p + n * 0.085 + Vector((0, 0.05, 0)), 0.065, grn_d, 4))
    body = join(bits, "body")
    ts = [(0.52, 0.25, 0.2, 0.165), (0.85, 0.2, 0.15, 0.14), (1.2, 0.155, 0.095, 0.115), (1.5, 0.12, 0.04, 0.08)]
    tl = [loft("t", ts, grn, segs=10, cap0=0.4, cap1=1.5, belly=pale, bfrac=0.3)]
    for i in range(9):
        y = 0.58 + i * 0.115
        p, n = loft_pt(ts, y, 0)
        h = 0.11 - i * 0.006
        tl.append(spike((0, y - 0.05, p.z - 0.03), (0, y + 0.05, p.z + h), 0.05, grn_d, 4))
    tail = join(tl, "tail")
    hd = [sp(1, (0, -0.9, 0.3), (0.25, 0.23, 0.17), grn, segs=14, rings=8)]
    us = [(-1.52, 0.3, 0.105, 0.05), (-1.3, 0.3, 0.115, 0.055), (-1.05, 0.31, 0.17, 0.08), (-0.9, 0.32, 0.22, 0.1)]
    hd.append(loft("up", us, grn, segs=10, cap0=0.8, cap1=0.3))
    ls = [(-1.48, 0.17, 0.09, 0.04), (-1.3, 0.165, 0.1, 0.045), (-1.05, 0.17, 0.155, 0.06), (-0.9, 0.19, 0.2, 0.08)]
    hd.append(loft("lo", ls, pale, segs=10, cap0=0.8, cap1=0.3))
    hd.append(sp(1, (0, -1.2, 0.235), (0.09, 0.3, 0.03), M("#8a1c2a"), segs=8, rings=4))               # mouth
    for s in (1, -1):
        hd.append(sp(1, (s * 0.05, -1.54, 0.34), (0.035, 0.04, 0.03), grn_d, segs=6, rings=4))         # nostrils
        for i in range(6):
            y = -1.5 + i * 0.105
            x = 0.095 + i * 0.012
            hd.append(spike((s * x, y, 0.275), (s * (x + 0.01), y, 0.195), 0.022, "white", 4))
            hd.append(spike((s * (x - 0.004), y + 0.052, 0.19), (s * (x + 0.008), y + 0.052, 0.265), 0.019, "white", 4))
        hd.append(sp(1, (s * 0.13, -0.93, 0.44), (0.085, 0.1, 0.075), grn, segs=10, rings=6))          # eye turrets
        e = (s * 0.145, -0.985, 0.47)
        hd.append(eyeb(e, 0.052, (s * 0.5, -1, 0.3), white="#ffe24a", pupil=0.5))
        hd.append(brow(e, 0.056, s, grn_d, 0.5, (s * 0.5, -1, 0.3), 0.36))
    head = join(hd, "head")
    legs = []
    for s, sn in SIDES:
        for nm, y in (("F", -0.45), ("B", 0.36)):
            top = (s * 0.27, y, 0.2)
            ft = (s * 0.47, y - 0.04, 0.07)
            lg = [limb("l", top, ft, 0.1, 0.075, grn, 8),
                  sp(1, (s * 0.49, y - 0.1, 0.045), (0.1, 0.13, 0.045), grn_d, segs=8, rings=5)]
            for k in (-1, 0, 1):
                lg.append(spike((s * 0.49 + k * 0.055, y - 0.2, 0.04), (s * 0.49 + k * 0.07, y - 0.3, 0.012), 0.024, "bone", 4))
            ob = join(lg, "leg" + nm + sn)
            pivot(ob, top)
            legs.append(ob)
    return assemble("mob_croc", body, (0, -0.05, 0.28), head, (0, -0.75, 0.27), legs, tail, (0, 0.55, 0.25))


def mob_mammoth():
    brn = M("#8a5634")
    brn_d = M("#623a22")
    brn_l = M("#aa7448")
    ivory = M("#f6ecd2", 0.5)
    dark = M("#2a1c16")
    bs = [(-0.8, 1.95, 0.8, 0.9), (-0.3, 2.05, 0.95, 1.05), (0.5, 1.9, 0.95, 0.95), (1.2, 1.7, 0.8, 0.82)]
    bits = [loft("b", bs, brn, segs=16, cap0=0.6, cap1=0.6)]
    ys = [-1.0 + i * 0.26 for i in range(10)]
    for s in (1, -1):                                     # shaggy skirt, two layers
        bits += fringe(bs, ys, s * 105, 0.75, 0.24, brn_d, 0.1, 5)
        bits += fringe(bs, [y + 0.13 for y in ys[:-1]], s * 78, 0.6, 0.22, brn_l, 0.25, 5)
    for i in range(5):                                    # back mane
        y = -0.7 + i * 0.42
        p, n = loft_pt(bs, y, 0)
        bits.append(spike((0, y - 0.1, p.z - 0.12), (0, y + 0.22, p.z + 0.2), 0.22, brn_d, 6))
    for i in range(5):                                    # rump fringe
        x = (i - 2) * 0.3
        bits.append(spike((x, 1.35, 1.7 - abs(x) * 0.2), (x * 1.1, 1.72, 0.95 - abs(x) * 0.1), 0.26, brn_d, 5))
    body = join(bits, "body")
    hd = [sp(1, (0, -1.25, 2.3), (0.62, 0.6, 0.72), brn, segs=16, rings=10)]
    hd.append(sp(1, (0, -1.22, 2.95), (0.36, 0.36, 0.3), brn_d, segs=12, rings=7))                     # domed crown
    for i in range(5):
        a = math.radians(-60 + i * 30)
        hd.append(spike((math.sin(a) * 0.2, -1.3, 3.0), (math.sin(a) * 0.5, -1.55 + abs(i - 2) * 0.06, 2.72), 0.17, brn_d, 5))
    hd.append(tube("trunk", [(0, -1.68, 2.1), (0, -1.92, 1.55), (0, -1.95, 0.95), (0, -1.86, 0.45), (0, -2.0, 0.22)],
                   [0.3, 0.26, 0.2, 0.15, 0.11], brn_l, 10))
    for s in (1, -1):
        hd.append(tube("tusk", [(s * 0.36, -1.6, 1.75), (s * 0.56, -1.74, 1.1), (s * 0.7, -1.95, 0.72),
                                (s * 0.6, -2.15, 0.82), (s * 0.4, -2.2, 1.2)], [0.15, 0.14, 0.12, 0.09, 0.02], ivory, 8))
        hd.append(sp(1, (s * 0.64, -1.1, 2.35), (0.1, 0.3, 0.4), brn_d, rot=(0, s * 12, s * 18), segs=10, rings=6))  # ears
        e = (s * 0.4, -1.69, 2.5)
        hd.append(eyeb(e, 0.08, (s * 0.5, -1, 0.1), pupil=0.6))
        hd.append(brow(e, 0.09, s, brn_d, 0.4, (s * 0.5, -1, 0.1), 0.4))
    head = join(hd, "head")
    tl = [tube("t", [(0, 1.72, 1.9), (0, 1.86, 1.6), (0, 1.88, 1.25)], [0.09, 0.07, 0.06], brn, 6),
          spike((0, 1.88, 1.35), (0, 1.9, 0.9), 0.14, brn_d, 6)]
    tail = join(tl, "tail")
    legs = []
    for s, sn in SIDES:
        for nm, y in (("F", -0.62), ("B", 1.0)):
            ex = []
            for k in range(6):                            # shaggy cuff
                a = k * math.pi / 3
                ex.append(spike((s * 0.55 + math.cos(a) * 0.25, y + math.sin(a) * 0.25, 1.25),
                                (s * 0.55 + math.cos(a) * 0.42, y + math.sin(a) * 0.42, 0.55), 0.22, brn_d, 5))
            legs.append(mk_leg("leg" + nm + sn, s * 0.55, y, 1.4, 0.38, 0.3, brn, "pad", ivory, segs=12, extra=ex))
    return assemble("mob_mammoth", body, (0, 0.2, 1.9), head, (0, -1.0, 2.2), legs, tail, (0, 1.72, 1.9))



# ================================================= monsters and machines ====
def rock(r, loc, scale, m, seed=0, sub=1, amount=0.16):
    """Faceted boulder."""
    return blob("rock", r, loc, scale, m, seed=seed, amount=amount, freq=1.1, sub=sub, smooth=False)


def flat_bottom(ob, z=0.0):
    for v in ob.data.vertices:
        if v.co.z < z:
            v.co.z = z
    ob.data.update()
    return ob


def rivets(pts, n, r, m):
    """Cheap pyramid studs at `pts`, all pointing along normal n."""
    n = Vector(n).normalized()
    return [spike(Vector(p) - n * r * 0.3, Vector(p) + n * r * 0.9, r, m, 4) for p in pts]


def mob_spider():
    blk = M("#2b2633", 0.45)
    blk_l = M("#4a4158", 0.5)
    red = M("#e8283c", 0.4)
    glow = M("#ff5a3a", 0.3, emit=1.6)
    AC = (0, 0.33, 0.56)
    AR = (0.36, 0.42, 0.33)
    bits = [sp(1, AC, AR, blk, segs=16, rings=10)]
    for d, r, st in (((0, -0.25, 1), 0.13, (1, 1.2)), ((0, 0.4, 0.9), 0.1, (1.3, 0.8)), ((0, 0.9, 0.45), 0.07, (1, 1)),
                     ((0.7, 0.1, 0.7), 0.06, (1, 1)), ((-0.7, 0.1, 0.7), 0.06, (1, 1)),
                     ((0.7, 0.7, 0.45), 0.05, (1, 1)), ((-0.7, 0.7, 0.45), 0.05, (1, 1))):
        p, n = ell_pt(AC, AR, d)
        bits.append(dab(p, r, n, red, 0.22, segs=8 if r > 0.08 else 6, rings=4, stretch=st))
    bits.append(sp(1, (0, -0.2, 0.46), (0.27, 0.3, 0.2), blk_l, segs=12, rings=7))
    bits.append(spike((0, 0.7, 0.5), (0, 0.84, 0.38), 0.08, blk_l, 6))                                  # spinneret
    body = join(bits, "body")
    HC = (0, -0.45, 0.46)
    HR = (0.21, 0.17, 0.17)
    hd = [sp(1, HC, HR, blk, segs=12, rings=8)]
    for s in (1, -1):
        for d, r in (((s * 0.38, -1, 0.3), 0.062), ((s * 0.95, -0.7, 0.4), 0.04), ((s * 0.3, -0.7, 0.9), 0.032),
                     ((s * 0.75, -0.45, 0.85), 0.028)):
            p, n = ell_pt(HC, HR, d)
            hd.append(sp(r, p + n * r * 0.2, m=glow, segs=8, rings=5))
        hd.append(sp(1, (s * 0.07, -0.575, 0.375), (0.055, 0.05, 0.085), blk_l, segs=8, rings=5))       # chelicerae
        hd.append(spike((s * 0.07, -0.59, 0.33), (s * 0.035, -0.64, 0.17), 0.036, "bone", 6))
        hd.append(tube("palp", [(s * 0.15, -0.52, 0.42), (s * 0.2, -0.66, 0.4), (s * 0.17, -0.72, 0.28)], [0.035, 0.03, 0.012], blk_l, 6))
    head = join(hd, "head")
    legs = []
    spec = (("F", -0.36, -0.6, -0.78), ("M1", -0.24, -0.3, -0.36), ("M2", -0.12, 0.06, 0.2), ("B", 0.0, 0.4, 0.74))
    for s, sn in SIDES:
        for i, (nm, y0, y1, y2) in enumerate(spec):
            kx = 0.5 if i in (0, 3) else 0.56
            fx = 0.72 if i in (0, 3) else 0.78
            kz = 0.93 if i in (0, 3) else 0.86
            lg = [tube("l", [(s * 0.2, y0, 0.44), (s * kx, y1, kz), (s * fx, y2, 0.024)], [0.08, 0.065, 0.024], blk, 6),
                  sp(0.085, (s * kx, y1, kz - 0.01), m=red, segs=6, rings=4)]
            ob = join(lg, "leg" + nm + sn)
            pivot(ob, (s * 0.2, y0, 0.44))
            legs.append(ob)
    return assemble("mob_spider", body, (0, 0.1, 0.5), head, (0, -0.35, 0.46), legs)


def mob_shark():
    blu = M("#6c8cb0", 0.5)
    blu_d = M("#4a6a90", 0.5)
    wht = M("#f2f6fa", 0.5)
    bs = [(-1.22, -0.2, 0.1, 0.08), (-1.0, -0.2, 0.23, 0.2), (-0.6, -0.22, 0.33, 0.3), (-0.1, -0.22, 0.36, 0.32),
          (0.4, -0.2, 0.27, 0.25), (0.88, -0.16, 0.12, 0.13)]
    bits = [loft("b", bs, blu, segs=14, cap0=0.9, cap1=0.3, belly=wht, bfrac=0.36)]
    bits.append(plate([(-0.32, 0.02), (0.06, 0.6), (0.26, 0.6), (0.2, 0.3), (0.3, 0.02)], 0.07, blu_d, "yz"))      # dorsal fin
    bits.append(plate([(0.5, 0.0), (0.68, 0.2), (0.76, 0.19), (0.76, 0.0)], 0.05, blu_d, "yz"))                   # 2nd dorsal
    for s in (1, -1):
        fin = plate([(0, -0.14), (s * 0.5, 0.2), (s * 0.5, 0.32), (0, 0.16)], 0.05, blu_d)
        xform(fin, (s * 0.26, -0.42, -0.36), (0, s * 28, 0))
        bits.append(fin)
        fin = plate([(0, -0.08), (s * 0.2, 0.1), (s * 0.2, 0.16), (0, 0.08)], 0.04, blu_d)
        xform(fin, (s * 0.16, 0.45, -0.38), (0, s * 35, 0))
        bits.append(fin)
        e = (s * 0.215, -1.0, -0.11)
        bits.append(eyeb(e, 0.05, (s * 0.7, -1, 0.2), pupil=0.6))
        bits.append(brow(e, 0.056, s, blu_d, 0.55, (s * 0.7, -1, 0.2), 0.36))
        for i in range(3):                                                                              # gills
            p, n = loft_pt(bs, -0.62 + i * 0.09, s * 92)
            bits.append(dab(p, 0.07, n, blu_d, 0.15, segs=6, rings=3, stretch=(1.2, 0.22)))
        for i in range(6):                                                                              # teeth
            y = -1.2 + i * 0.07
            x = 0.085 + i * 0.03
            bits.append(spike((s * x, y, -0.27), (s * x, y + 0.01, -0.35), 0.03, "white", 4))
            bits.append(spike((s * (x - 0.01), y + 0.035, -0.35), (s * (x - 0.01), y + 0.035, -0.285), 0.025, "white", 4))
    bits.append(sp(1, (0, -1.02, -0.315), (0.19, 0.24, 0.035), M("#7a1424"), segs=10, rings=4))         # mouth
    bits.append(sp(1, (0, -1.0, -0.37), (0.17, 0.2, 0.05), wht, segs=10, rings=4))                      # lower jaw
    body = join(bits, "body")
    tl = [loft("t", [(0.82, -0.16, 0.13, 0.14), (1.1, -0.1, 0.06, 0.09)], blu, segs=10, cap0=0.3, cap1=0.6),
          plate([(0.95, -0.06), (1.12, 0.1), (1.4, 0.52), (1.5, 0.5), (1.3, -0.08), (1.42, -0.52), (1.35, -0.55),
                 (1.08, -0.3), (0.95, -0.2)], 0.06, blu_d, "yz")]
    tail = join(tl, "tail")
    return assemble("mob_shark", body, (0, -0.1, -0.2), None, None, [], tail, (0, 0.85, -0.16))


def mob_golem():
    st = M("#8f9aa6")
    st_d = M("#66717e")
    st_l = M("#b9c3cc")
    moss = M("#4f9a3a")
    moss_l = M("#86c84a")
    glow = M("neon_cyan", 0.3, emit=2.0)
    dark = M("#20262e")
    # body
    bits = [rock(0.78, (0, 0.02, 1.85), (0.9, 0.72, 0.85), st, seed=1, sub=2),
            rock(0.5, (0, 0, 1.15), (1.0, 0.8, 0.6), st_d, seed=2, sub=1),
            rock(0.3, (0.3, -0.38, 2.05), (1, 0.6, 0.9), st_l, seed=3, sub=1),
            rock(0.3, (-0.32, -0.36, 2.0), (1, 0.6, 0.9), st_l, seed=4, sub=1)]
    bits.append(sp(1, (0, -0.5, 1.62), (0.14, 0.08, 0.16), glow, segs=8, rings=5))                      # core
    for pts in ([(0, -0.56, 1.75), (0.1, -0.6, 1.9), (0.02, -0.58, 2.05), (0.12, -0.5, 2.25)],
                [(0, -0.55, 1.5), (-0.14, -0.55, 1.38), (-0.08, -0.5, 1.22)],
                [(0.1, -0.56, 1.6), (0.3, -0.52, 1.52), (0.42, -0.44, 1.6)],
                [(-0.1, -0.56, 1.66), (-0.3, -0.5, 1.72), (-0.4, -0.42, 1.62)]):
        bits.append(tube("crack", pts, 0.035, glow, 4))
    bits.append(blob("moss", 0.4, (0.1, 0.25, 2.42), (1.2, 0.9, 0.35), moss, seed=5, sub=1, amount=0.15))
    body = join(bits, "body")
    hd = [rock(0.34, (0, -0.08, 2.5), (1.0, 0.95, 0.85), st_l, seed=7, sub=1),
          box("jaw", (0.42, 0.3, 0.16), (0, -0.2, 2.3), st_d, bev=0.04),
          box("sock", (0.44, 0.1, 0.13), (0, -0.36, 2.52), dark),
          box("brow", (0.56, 0.2, 0.1), (0, -0.34, 2.63), st_d, rot=(12, 0, 0), bev=0.03),
          blob("moss", 0.22, (-0.05, 0.0, 2.76), (1.2, 1.0, 0.4), moss_l, seed=8, sub=1, amount=0.15)]
    for s in (1, -1):
        hd.append(sp(1, (s * 0.12, -0.4, 2.52), (0.07, 0.04, 0.05), glow, rot=(0, s * 14, 0), segs=8, rings=4))
    head = join(hd, "head")
    arms = []
    for s, sn in SIDES:
        a = [rock(0.4, (s * 0.78, 0, 2.3), (0.9, 0.95, 0.85), st, seed=10 + s, sub=2, amount=0.13),
             blob("moss", 0.36, (s * 0.8, 0.02, 2.56), (1.0, 1.0, 0.42), moss, seed=12 + s, sub=1, amount=0.15),
             blob("moss", 0.16, (s * 0.92, -0.2, 2.5), (1, 1, 0.6), moss_l, seed=14 + s, sub=1, amount=0.15),
             rock(0.24, (s * 0.82, 0, 1.75), (0.9, 0.9, 1.3), st_d, seed=16 + s, sub=1),
             rock(0.36, (s * 0.84, -0.04, 1.15), (0.9, 1.0, 1.15), st, seed=18 + s, sub=1),
             tube("crack", [(s * 0.9, -0.36, 1.35), (s * 0.82, -0.4, 1.15), (s * 0.92, -0.38, 0.98)], 0.035, glow, 4)]
        arm = join(a, "arm" + sn)
        pivot(arm, (s * 0.78, 0, 2.25))
        parent_later = arm
        arms.append(arm)
    legs = []
    for s, sn in SIDES:
        l = [rock(0.3, (s * 0.36, 0, 0.8), (0.95, 0.95, 1.1), st_d, seed=20 + s, sub=1),
             flat_bottom(rock(0.4, (s * 0.38, -0.06, 0.3), (0.95, 1.2, 0.85), st, seed=22 + s, sub=1)),
             blob("moss", 0.14, (s * 0.5, -0.3, 0.52), (1, 1, 0.5), moss, seed=24 + s, sub=1, amount=0.15)]
        leg = join(l, "leg" + sn)
        pivot(leg, (s * 0.36, 0, 1.0))
        legs.append(leg)
    return assemble("mob_golem", body, (0, 0, 1.05), head, (0, 0, 2.3), legs, kids=arms)


def mob_steamtank():
    iron = M("#6b757f", 0.5, metal=0.3)
    iron_d = M("#434a53", 0.6, metal=0.3)
    iron_l = M("#98a3ad", 0.45, metal=0.3)
    brass = M("brass", 0.4, metal=0.4)
    copper = M("copper", 0.45, metal=0.4)
    red = M("#b8362e", 0.6)
    glow = M("#ffb030", 0.3, emit=2.0)
    blk = M("#22242a", 0.7)
    b = [box("ch", (1.5, 2.6, 0.5), (0, 0, 0.62), iron_d, bev=0.05),
         box("up", (1.72, 2.2, 0.5), (0, 0.15, 1.05), red, bev=0.08),
         poly("gl", [(-0.86, -0.95, 1.3), (0.86, -0.95, 1.3), (0.86, -1.42, 0.6), (-0.86, -1.42, 0.6), (-0.86, -0.95, 0.6), (0.86, -0.95, 0.6)],
              [(0, 1, 2, 3), (3, 2, 5, 4), (4, 5, 1, 0), (0, 3, 4), (1, 5, 2)], iron),
         box("bump", (1.8, 0.16, 0.2), (0, -1.42, 0.52), brass, bev=0.05),
         box("trim", (1.76, 2.24, 0.08), (0, 0.15, 1.3), iron_d, bev=0.02)]
    # boiler + stack
    b.append(cyl("boil", 0.42, 1.05, (0, 0.2, 1.56), copper, rot=(-90, 0, 0), segs=14))
    b.append(sp(1, (0, 1.25, 1.56), (0.42, 0.14, 0.42), copper, segs=14, rings=6))
    for y in (0.3, 0.72, 1.14):
        b.append(cyl("bd", 0.445, 0.09, (0, y, 1.56), brass, rot=(-90, 0, 0), segs=14, caps=False))
    b.append(cyl("stk", 0.15, 0.5, (0, 0.72, 1.9), blk, segs=10, r2=0.18))
    b.append(cyl("stk2", 0.22, 0.12, (0, 0.72, 2.3), brass, segs=10, r2=0.25))
    b.append(tube("pipe", [(0.5, 0.4, 1.3), (0.5, 0.4, 1.75), (0.38, 0.4, 1.9)], 0.06, brass, 6))
    b.append(tube("pipe", [(-0.5, 0.9, 1.3), (-0.5, 0.9, 1.72), (-0.38, 0.9, 1.86)], 0.06, brass, 6))
    for s in (1, -1):
        rv = []
        for i in range(7):
            y = -0.8 + i * 0.32
            rv.append((s * 0.86, y, 1.2))
            rv.append((s * 0.86, y, 0.9))
        b += rivets(rv, (s, 0, 0), 0.05, iron_l)
        # headlamp "eyes" on the glacis with heavy angry lids
        b.append(cyl("lamp", 0.17, 0.16, (s * 0.5, -1.06, 1.08), brass, rot=(56, 0, 0), segs=10))
        b.append(cyl("lens", 0.125, 0.03, (s * 0.5, -1.19, 0.99), glow, rot=(56, 0, 0), segs=10))
        b.append(box("lid", (0.44, 0.2, 0.1), (s * 0.5, -1.12, 1.2), iron_d, rot=(-30, s * -22, 0), bev=0.02, bev_segs=1))
    body = join(b, "body")
    # turret
    t = [cyl("tb", 0.56, 0.36, (0, -0.35, 1.3), iron, segs=14),
         lathe("td", [(0.56, 0), (0.5, 0.16), (0.3, 0.3), (0, 0.34)], (0, -0.35, 1.66), iron_l, segs=14),
         cyl("ring", 0.6, 0.1, (0, -0.35, 1.3), brass, segs=14),
         cyl("hatch", 0.2, 0.08, (0.08, -0.2, 1.95), brass, segs=10),
         cyl("can", 0.15, 0.95, (0, -0.8, 1.55), iron_d, rot=(90, 0, 0), segs=10),
         cyl("mant", 0.24, 0.22, (0, -0.74, 1.55), brass, rot=(90, 0, 0), segs=10),
         cyl("muz", 0.2, 0.18, (0, -1.6, 1.55), iron, rot=(90, 0, 0), segs=10),
         cyl("bore", 0.11, 0.02, (0, -1.77, 1.55), blk, rot=(90, 0, 0), segs=8)]
    for a in (20, 65, 110, 155, 200, 245, 290, 335):
        a = math.radians(a)
        if math.sin(a) > -0.5:
            t += rivets([(math.cos(a) * 0.55, -0.35 + math.sin(a) * 0.55, 1.52)], (math.cos(a), math.sin(a), 0), 0.05, brass)
    head = join(t, "head")
    wheels = []
    for s, sn in SIDES:
        for nm, y, r in (("f", -0.98, 0.4), ("m", -0.14, 0.4), ("b", 0.82, 0.56)):
            w = 0.3
            x = s * 0.93
            wp = [cyl("w", r, w, (x - w / 2, y, r), iron_d, rot=(0, 90, 0), segs=14),
                  cyl("w2", r * 0.78, w + 0.06, (x - w / 2 - 0.03, y, r), iron, rot=(0, 90, 0), segs=12),
                  cyl("hub", r * 0.3, w + 0.16, (x - w / 2 - 0.08, y, r), brass, rot=(0, 90, 0), segs=8)]
            wp += rivets([(x + s * (w / 2 + 0.03), y + math.cos(k * math.pi / 3) * r * 0.56,
                           r + math.sin(k * math.pi / 3) * r * 0.56) for k in range(6)], (s, 0, 0), 0.055, brass)
            ob = join(wp, "roll_" + nm + sn.lower())
            pivot(ob, (x, y, r))
            wheels.append(ob)
    root = assemble("mob_steamtank", body, (0, 0, 0.9), head, (0, -0.35, 1.3), wheels)
    parent(empty("smoke", (0, 0.72, 2.45)), body)
    return root


def mob_warbot():
    olv = M("#6f7f3c", 0.6)
    olv_d = M("#4c5a2a", 0.6)
    olv_l = M("#94a456", 0.6)
    stl = M("#9aa4ae", 0.4, metal=0.4)
    stl_d = M("#50565e", 0.5, metal=0.4)
    glow = M("#ff3a2a", 0.3, emit=2.5)
    blk = M("#202328", 0.6)
    b = [box("pel", (0.95, 0.62, 0.36), (0, 0, 1.55), stl_d, bev=0.06, bev_segs=1),
         cyl("waist", 0.3, 0.3, (0, 0, 1.68), stl, segs=10),
         box("torso", (1.34, 0.95, 0.9), (0, 0.02, 2.36), olv, bev=0.12),
         box("chest", (0.9, 0.2, 0.5), (0, -0.48, 2.42), olv_l, rot=(-8, 0, 0), bev=0.05, bev_segs=1),
         box("pack", (0.9, 0.36, 0.7), (0, 0.6, 2.45), olv_d, bev=0.06, bev_segs=1),
         box("vent", (0.6, 0.06, 0.07), (0, -0.59, 2.3), blk),
         box("vent", (0.6, 0.06, 0.07), (0, -0.6, 2.44), blk),
         cyl("exh", 0.09, 0.5, (0.3, 0.7, 2.7), stl_d, segs=8),
         cyl("exh", 0.09, 0.5, (-0.3, 0.7, 2.7), stl_d, segs=8),
         box("star", (0.2, 0.04, 0.2), (0.28, -0.6, 2.6), M("paint_yellow"), rot=(-8, 45, 0))]
    body = join(b, "body")
    h = [cyl("neck", 0.16, 0.14, (0, -0.1, 2.8), stl_d, segs=8),
         box("pod", (0.62, 0.56, 0.3), (0, -0.14, 3.02), olv_d, bev=0.08, bev_segs=1),
         box("visor", (0.5, 0.06, 0.1), (0, -0.42, 3.03), glow),
         box("lid", (0.58, 0.14, 0.07), (0, -0.4, 3.13), olv, rot=(10, 0, 0)),
         cyl("ant", 0.018, 0.14, (0.24, 0.08, 3.14), stl, segs=5),
         sp(0.035, (0.24, 0.08, 3.3), m=glow, segs=6, rings=4),
         box("sens", (0.14, 0.2, 0.14), (-0.36, -0.14, 3.02), stl, bev=0.03, bev_segs=1)]
    head = join(h, "head")
    arms = []
    for s, sn in SIDES:
        x = s * 0.88
        a = [sp(1, (x, 0, 2.5), (0.27, 0.3, 0.27), stl, segs=10, rings=6),
             box("pad", (0.4, 0.62, 0.3), (s * 0.92, 0, 2.66), olv, rot=(0, s * -14, 0), bev=0.07, bev_segs=1),
             cyl("up", 0.13, 0.6, (x, 0, 1.85), stl_d, segs=8),
             box("gun", (0.36, 0.7, 0.38), (x, -0.08, 1.75), olv_d, bev=0.06, bev_segs=1)]
        if s > 0:        # left: heavy cannon
            a.append(cyl("bar", 0.11, 0.6, (x, -0.4, 1.76), stl_d, rot=(90, 0, 0), segs=10))
            a.append(cyl("muz", 0.15, 0.16, (x, -0.92, 1.76), stl, rot=(90, 0, 0), segs=10))
            a.append(cyl("bore", 0.08, 0.02, (x, -1.07, 1.76), blk, rot=(90, 0, 0), segs=8))
        else:            # right: triple rotary gun
            for k in range(3):
                ang = k * 2 * math.pi / 3 + math.pi / 2
                a.append(cyl("bar", 0.045, 0.66, (x + math.cos(ang) * 0.08, -0.4, 1.76 + math.sin(ang) * 0.08), stl, rot=(90, 0, 0), segs=6))
            a.append(cyl("cl", 0.15, 0.08, (x, -0.7, 1.76), stl_d, rot=(90, 0, 0), segs=10))
            a.append(cyl("cl", 0.15, 0.08, (x, -0.98, 1.76), stl_d, rot=(90, 0, 0), segs=10))
        a.append(box("lamp", (0.1, 0.05, 0.06), (x, -0.44, 1.93), glow))
        arm = join(a, "arm" + sn)
        pivot(arm, (x, 0, 2.5))
        arms.append(arm)
    legs = []
    for s, sn in SIDES:
        x = s * 0.42
        l = [sp(1, (x, 0, 1.5), (0.22, 0.22, 0.22), stl, segs=10, rings=6),
             box("th", (0.36, 0.44, 0.62), (x, 0, 1.2), olv, bev=0.07, bev_segs=1),
             box("knee", (0.42, 0.2, 0.3), (x, -0.24, 0.9), olv_l, bev=0.06, bev_segs=1),
             cyl("shin", 0.14, 0.7, (x, 0, 0.2), stl_d, segs=8),
             box("sh", (0.32, 0.36, 0.46), (x, 0.02, 0.56), olv_d, bev=0.06, bev_segs=1),
             box("foot", (0.5, 0.86, 0.22), (x, -0.1, 0.11), stl_d, bev=0.06, bev_segs=1),
             box("toe", (0.52, 0.3, 0.16), (x, -0.42, 0.2), olv, rot=(-18, 0, 0), bev=0.04, bev_segs=1)]
        leg = join(l, "leg" + sn)
        pivot(leg, (x, 0, 1.5))
        legs.append(leg)
    return assemble("mob_warbot", body, (0, 0, 1.5), head, (0, -0.1, 2.82), legs, kids=arms)


def mob_drone():
    hull = M("#3c424e", 0.5, metal=0.3)
    hull_l = M("#727c8c", 0.45, metal=0.3)
    acc = M("#e8a020", 0.5)
    glow = M("#ff3020", 0.3, emit=3.0)
    blk = M("#1c1e24", 0.6)
    b = [sp(1, (0, 0, 0.0), (0.26, 0.32, 0.15), hull, segs=14, rings=8),
         sp(1, (0, 0.02, 0.08), (0.18, 0.22, 0.11), hull_l, segs=12, rings=6),
         sp(0.1, (0, -0.25, -0.02), m=blk, segs=10, rings=6),
         sp(0.07, (0, -0.31, -0.02), m=glow, segs=8, rings=5),
         cyl("gun", 0.035, 0.26, (0, -0.1, -0.2), blk, rot=(90, 0, 0), segs=6),
         box("gm", (0.1, 0.16, 0.1), (0, -0.06, -0.17), hull_l, bev=0.02),
         cyl("ant", 0.012, 0.18, (0.06, 0.16, 0.12), hull_l, segs=4),
         box("stripe", (0.2, 0.08, 0.03), (0, 0.2, 0.135), acc)]
    hubs = []
    for i, (sx, sy) in enumerate(((1, -1), (-1, -1), (-1, 1), (1, 1))):
        hx, hy = sx * 0.37, sy * 0.37
        b.append(limb("arm", (sx * 0.14, sy * 0.16, 0.03), (hx, hy, 0.06), 0.05, 0.04, hull_l, 6))
        b.append(cyl("mot", 0.06, 0.14, (hx, hy, -0.02), hull, segs=8))
        b.append(torus("grd", 0.215, 0.02, (hx, hy, 0.1), acc, segs=14, rsegs=4))
        b.append(tube("skid", [(hx, hy, -0.02), (hx * 1.02, hy * 1.02, -0.26)], 0.018, blk, 4))
        b.append(sp(0.035, (hx * 1.02, hy * 1.02, -0.265), m=acc, segs=6, rings=4))
        hubs.append((hx, hy))
    body = join(b, "body")
    rot = []
    for (hx, hy), nm in zip(hubs, "abcd"):
        r = [cyl("hub", 0.035, 0.06, (hx, hy, 0.11), blk, segs=6),
             box("bl", (0.38, 0.055, 0.012), (hx, hy, 0.15), hull_l, rot=(8, 0, 20)),
             box("bl", (0.38, 0.055, 0.012), (hx, hy, 0.15), hull_l, rot=(8, 0, 110))]
        ob = join(r, "spin_" + nm)
        pivot(ob, (hx, hy, 0.14))
        rot.append(ob)
    return assemble("mob_drone", body, (0, 0, 0), kids=rot)



def mob_alien():
    pur = M("#7c3cc4", 0.35)
    pur_d = M("#4c2688", 0.4)
    teal = M("#22c4aa", 0.4)
    teal_d = M("#148a82", 0.4)
    glow = M("#52ff4a", 0.3, emit=1.2)
    bone = M("#eef4c8", 0.5)
    bs = [(-0.4, 0.78, 0.4, 0.36), (-0.05, 0.84, 0.54, 0.46), (0.35, 0.82, 0.48, 0.42), (0.62, 0.74, 0.3, 0.27)]
    bits = [loft("b", bs, pur_d, segs=14, cap0=0.5, cap1=0.5, belly=teal, bfrac=0.36)]
    for (y, z, rx, ry, rz, m_) in ((-0.3, 1.02, 0.47, 0.32, 0.27, pur), (0.1, 1.08, 0.52, 0.34, 0.3, pur), (0.48, 0.98, 0.4, 0.3, 0.25, pur)):
        bits.append(sp(1, (0, y, z), (rx, ry, rz), m_, segs=12, rings=7))
        bits.append(spike((0, y - 0.05, z + rz * 0.8), (0, y + 0.16, z + rz + 0.3), 0.11, teal, 6))
        for s in (1, -1):
            bits.append(spike((s * rx * 0.75, y, z + rz * 0.4), (s * (rx + 0.2), y + 0.1, z + rz * 0.9), 0.09, teal, 5))
    body = join(bits, "body")
    HC = (0, -0.6, 0.7)
    HR = (0.33, 0.27, 0.25)
    hd = [sp(1, HC, HR, pur, segs=12, rings=8)]
    hd.append(sp(1, (0, -0.52, 0.86), (0.3, 0.26, 0.16), pur_d, segs=10, rings=6))                      # brow plate
    for d, r in (((0, -1, 0.25), 0.1), ((0.55, -1, 0.5), 0.062), ((-0.55, -1, 0.5), 0.062), ((0.9, -0.8, 0.05), 0.05),
                 ((-0.9, -0.8, 0.05), 0.05), ((0.32, -1, -0.25), 0.04), ((-0.32, -1, -0.25), 0.04)):
        p, n = ell_pt(HC, HR, d)
        hd.append(sp(r, p + n * r * 0.15, m=glow, segs=8, rings=5))
    for s in (1, -1):
        hd.append(tube("mand", [(s * 0.17, -0.76, 0.58), (s * 0.36, -0.93, 0.52), (s * 0.33, -1.05, 0.47), (s * 0.13, -1.09, 0.44)],
                       [0.085, 0.075, 0.055, 0.012], teal, 7))
        hd.append(spike((s * 0.35, -0.97, 0.5), (s * 0.2, -0.96, 0.48), 0.035, bone, 5))
        hd.append(spike((s * 0.2, -0.4, 0.9), (s * 0.36, -0.3, 1.2), 0.07, teal, 5))                    # horns
    head = join(hd, "head")
    tl = [tube("t", [(0, 0.7, 0.72), (0, 0.9, 0.8), (0, 0.97, 1.02), (0, 0.9, 1.2)], [0.15, 0.12, 0.09, 0.06], pur_d, 8),
          sp(0.085, (0, 0.89, 1.22), m=teal, segs=8, rings=5),
          spike((0, 0.88, 1.24), (0, 0.66, 1.38), 0.055, glow, 6)]
    tail = join(tl, "tail")
    legs = []
    for s, sn in SIDES:
        for nm, y0, y1, y2 in (("F", -0.24, -0.42, -0.56), ("B", 0.36, 0.52, 0.66)):
            top = (s * 0.4, y0, 0.84)
            kn = (s * 0.84, y1, 1.3)
            ft = (s * 0.96, y2, 0.09)
            lg = [limb("u", top, kn, 0.15, 0.11, pur, 8),
                  sp(0.14, kn, m=teal, segs=8, rings=5),
                  spike((kn[0], kn[1], kn[2] + 0.06), (kn[0] + s * 0.1, kn[1], kn[2] + 0.34), 0.085, teal, 5),
                  tube("lo", [kn, (s * 0.94, (y1 + y2) / 2, 0.6), ft], [0.13, 0.13, 0.075], pur_d, 8),
                  sp(1, (ft[0], ft[1], 0.07), (0.1, 0.11, 0.07), teal_d, segs=8, rings=4)]
            for a in (-110, -70, 70):
                a = math.radians(a + (0 if s > 0 else 0))
                lg.append(spike((ft[0] + math.cos(a) * 0.05, ft[1] + math.sin(a) * 0.05, 0.07),
                                (ft[0] + math.cos(a) * 0.26, ft[1] + math.sin(a) * 0.26, 0.012), 0.045, bone, 5))
            ob = join(lg, "leg" + nm + sn)
            pivot(ob, top)
            legs.append(ob)
    return assemble("mob_alien", body, (0, 0.1, 0.82), head, (0, -0.42, 0.74), legs, tail, (0, 0.7, 0.72))


def mob_wraith():
    robe = M("#2e2844")
    robe_d = M("#1c1828")
    robe_l = M("#51457a")
    glow = M("#ff3ad0", 0.3, emit=3.0)
    bone = M("#d2c8e4", 0.5)
    void = M("#09070d")

    def bend(z):
        return (1 - z) ** 2 * 0.38 if z < 1.0 else 0.0
    b = lathe("robe", [(0.0, 0.0), (0.05, 0.12), (0.13, 0.45), (0.28, 0.9), (0.4, 1.35), (0.44, 1.7), (0.34, 1.9), (0.0, 1.98)],
              m=robe, segs=12)
    for v in b.data.vertices:
        v.co.y += bend(v.co.z)
        v.co.x += math.sin(v.co.z * 7) * 0.04 * max(0, 1 - v.co.z)
    bits = [b]
    for k in range(10):                                   # tattered hem layers
        a = k * math.pi / 5 + 0.2
        ca, sa = math.cos(a), math.sin(a)
        h = 0.5 + (k * 37 % 5) * 0.07
        bits.append(spike((ca * 0.25, sa * 0.25, 1.15), (ca * 0.5, sa * 0.5 + 0.06, 1.15 - h), 0.14, robe_d, 5))
        a += 0.3
        ca, sa = math.cos(a), math.sin(a)
        bits.append(spike((ca * 0.33, sa * 0.33, 1.6), (ca * 0.56, sa * 0.56, 1.6 - h * 0.8), 0.15, robe_l if k % 2 else robe, 5))
    bits.append(sp(1, (0, 0.02, 1.8), (0.56, 0.4, 0.2), robe_l, segs=12, rings=6))                      # mantle
    bits.append(sp(1, (0, -0.34, 1.5), (0.21, 0.1, 0.27), void, segs=8, rings=5))
    bits.append(sp(0.13, (0, -0.4, 1.5), m=glow, segs=10, rings=6))
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        bits.append(spike((math.cos(a) * 0.1, -0.42, 1.5 + math.sin(a) * 0.1), (math.cos(a) * 0.3, -0.4, 1.5 + math.sin(a) * 0.3), 0.04, glow, 4))
    body = join(bits, "body")
    hd = [sp(1, (0, 0.02, 2.1), (0.3, 0.33, 0.31), robe_l, segs=12, rings=8),
          spike((0, 0.1, 2.28), (0, 0.42, 2.44), 0.2, robe_l, 6),
          sp(1, (0, -0.17, 2.07), (0.215, 0.2, 0.235), void, segs=10, rings=6),
          torus("rim", 0.235, 0.05, (0, -0.2, 2.08), robe, rot=(80, 0, 0), segs=12, rsegs=5, scale=(1, 1, 1))]
    for s in (1, -1):
        hd.append(sp(1, (s * 0.09, -0.355, 2.1), (0.065, 0.03, 0.032), glow, rot=(0, s * 24, 0), segs=8, rings=4))
    head = join(hd, "head")
    arms = []
    for s, sn in SIDES:
        x = s * 0.54
        a = [sp(1, (s * 0.5, 0, 1.8), (0.16, 0.18, 0.14), robe_l, segs=8, rings=5),
             cyl("sl", 0.17, 0.8, (x, 0, 1.0), robe, segs=8, r2=0.1)]
        for k in range(6):
            an = k * math.pi / 3
            a.append(spike((x + math.cos(an) * 0.1, math.sin(an) * 0.1, 1.05), (x + math.cos(an) * 0.17, math.sin(an) * 0.17, 0.78), 0.075, robe_d, 4))
        a.append(sp(1, (x, -0.01, 0.96), (0.085, 0.07, 0.09), bone, segs=8, rings=5))
        for k in range(4):
            dx = (k - 1.5) * 0.045
            a.append(tube("cl", [(x + dx, -0.02, 0.93), (x + dx * 1.7, -0.07 - abs(dx) * 0.3, 0.72), (x + dx * 1.5, -0.03, 0.5)],
                          [0.026, 0.022, 0.004], bone, 5))
        arm = join(a, "arm" + sn)
        pivot(arm, (s * 0.5, 0, 1.8))
        arms.append(arm)
    return assemble("mob_wraith", body, (0, 0, 1.2), head, (0, 0, 1.9), [], kids=arms)


def frustum(w0, d0, z0, w1, d1, z1, m, y0=0.0, y1=0.0, bev=0.0):
    v = [(-w0 / 2, y0 - d0 / 2, z0), (w0 / 2, y0 - d0 / 2, z0), (w0 / 2, y0 + d0 / 2, z0), (-w0 / 2, y0 + d0 / 2, z0),
         (-w1 / 2, y1 - d1 / 2, z1), (w1 / 2, y1 - d1 / 2, z1), (w1 / 2, y1 + d1 / 2, z1), (-w1 / 2, y1 + d1 / 2, z1)]
    ob = poly("fr", v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
    if bev > 0:
        bevel(ob, bev, 1)
    return ob


def mob_titan():
    st = M("#b9b09c")
    st_d = M("#8d8573")
    st_l = M("#dbd4c0")
    gold = M("gold", 0.35, metal=0.5)
    rune = M("#a05cff", 0.3, emit=1.3)
    dark = M("#35303f")
    b = [box("pel", (2.2, 1.2, 0.6), (0, 0, 2.9), st_d, bev=0.1, bev_segs=1),
         box("belt", (2.3, 1.3, 0.24), (0, 0, 3.2), gold, bev=0.05, bev_segs=1),
         box("tab", (0.85, 0.14, 1.35), (0, -0.66, 2.45), st_l, bev=0.04, bev_segs=1),
         box("tr", (0.34, 0.08, 0.34), (0, -0.74, 2.6), rune, rot=(0, 45, 0)),
         box("tabg", (0.9, 0.16, 0.16), (0, -0.66, 1.82), gold),
         cyl("waist", 0.78, 0.55, (0, 0, 3.2), st, segs=8),
         frustum(1.7, 1.1, 3.65, 2.7, 1.6, 5.05, st, bev=0.12),
         box("collar", (2.3, 1.5, 0.26), (0, 0, 5.12), gold, bev=0.08, bev_segs=1),
         frustum(1.0, 0.2, 3.9, 1.6, 0.2, 4.95, st_l, y0=-0.62, y1=-0.8, bev=0.04),
         torus("ring", 0.36, 0.07, (0, -0.83, 4.5), rune, rot=(97, 0, 0), segs=12, rsegs=4),
         sp(1, (0, -0.8, 4.5), (0.16, 0.08, 0.16), rune, segs=8, rings=5)]
    for i in range(3):                                    # back fins
        b.append(spike((0, 0.7, 4.7 - i * 0.5), (0, 1.25 - i * 0.12, 5.1 - i * 0.5), 0.3, gold, 4))
    body = join(b, "body")
    h = [box("hd", (1.0, 1.0, 0.9), (0, -0.05, 5.68), st_l, bev=0.14, bev_segs=1),
         box("face", (0.74, 0.16, 0.56), (0, -0.52, 5.62), st_d, bev=0.04, bev_segs=1),
         box("chin", (0.4, 0.22, 0.3), (0, -0.5, 5.3), gold, bev=0.05, bev_segs=1),
         box("band", (1.1, 1.1, 0.2), (0, -0.05, 6.08), gold, bev=0.04, bev_segs=1)]
    for s in (1, -1):
        h.append(box("eye", (0.26, 0.08, 0.1), (s * 0.19, -0.6, 5.74), rune, rot=(0, s * 16, 0)))
    for k in range(8):                                    # crown of spikes
        a = k * math.pi / 4 + math.pi / 8
        ca, sa = math.cos(a), math.sin(a)
        h.append(spike((ca * 0.42, -0.05 + sa * 0.42, 6.1), (ca * 0.62, -0.05 + sa * 0.62, 6.62 if k % 2 else 6.48), 0.15, gold, 4))
    head = join(h, "head")
    arms = []
    for s, sn in SIDES:
        x = s * 1.52
        a = [sp(1, (x, 0, 5.0), (0.52, 0.62, 0.5), st_l, segs=10, rings=6),
             torus("rim", 0.5, 0.08, (x, 0, 4.82), gold, segs=10, rsegs=4, scale=(1.0, 1.2, 1)),
             spike((x + s * 0.2, 0, 5.3), (x + s * 0.55, 0, 5.85), 0.2, gold, 4),
             cyl("up", 0.34, 1.0, (x, 0, 3.75), st_d, segs=8),
             cyl("fore", 0.5, 1.25, (x, 0, 2.55), st, segs=8, r2=0.42),
             cyl("b1", 0.54, 0.16, (x, 0, 3.6), gold, segs=8),
             cyl("b2", 0.56, 0.16, (x, 0, 2.6), gold, segs=8),
             box("rn", (0.12, 0.08, 0.7), (x, -0.47, 3.18), rune),
             box("fist", (0.8, 0.86, 0.72), (x, 0, 2.2), st_d, bev=0.12, bev_segs=1)]
        arm = join(a, "arm" + sn)
        pivot(arm, (x, 0, 4.95))
        arms.append(arm)
    legs = []
    for s, sn in SIDES:
        x = s * 0.72
        l = [cyl("th", 0.46, 1.25, (x, 0, 1.5), st, segs=8, r2=0.56),
             cyl("shin", 0.62, 1.2, (x, 0, 0.35), st_d, segs=8, r2=0.48),
             box("knee", (0.8, 0.4, 0.55), (x, -0.4, 1.5), gold, bev=0.08, bev_segs=1),
             box("rn", (0.14, 0.08, 0.62), (x, -0.58, 0.9), rune),
             box("foot", (1.2, 1.65, 0.42), (x, -0.15, 0.21), st, bev=0.08, bev_segs=1),
             box("toe", (1.26, 0.36, 0.3), (x, -0.86, 0.17), gold, bev=0.05, bev_segs=1)]
        leg = join(l, "leg" + sn)
        pivot(leg, (x, 0, 2.7))
        legs.append(leg)
    return assemble("mob_titan", body, (0, 0, 2.8), head, (0, 0, 5.25), legs, kids=arms)


# ====================================================== ambient critters ====
def amb_butterfly():
    dk = M("#2a2040")
    c1 = M("#ffb020", 0.6)
    c2 = M("#ff4aa0", 0.6)
    b = [sphere("b", 1, (0, 0, 0.016), (0.012, 0.05, 0.012), dk, segs=6, rings=4)]
    for s in (1, -1):
        b.append(spike((s * 0.005, -0.045, 0.02), (s * 0.03, -0.085, 0.036), 0.004, dk, 3))
    body = join(b, "body")
    wings = []
    for s, sn in SIDES:
        w = [plate([(s * 0.008, -0.012), (s * 0.05, -0.08), (s * 0.118, -0.088), (s * 0.125, -0.03), (s * 0.07, 0.004)], 0.004, c1, at=0.022),
             plate([(s * 0.008, 0.0), (s * 0.075, 0.01), (s * 0.1, 0.05), (s * 0.06, 0.088), (s * 0.02, 0.05)], 0.004, c2, at=0.02),
             plate([(s * 0.085, -0.086), (s * 0.118, -0.088), (s * 0.125, -0.03)], 0.006, dk, at=0.022),
             plate([(s * 0.05, 0.03), (s * 0.075, 0.035), (s * 0.07, 0.06), (s * 0.045, 0.055)], 0.006, M("#fff4c0"), at=0.02)]
        ob = join(w, "wing" + sn)
        pivot(ob, (s * 0.008, 0, 0.02))
        wings.append(ob)
    return assemble("amb_butterfly", body, (0, 0, 0.016), kids=wings)


def amb_bird():
    blu = M("#3a8cf0")
    blu_d = M("#2460c0")
    org = M("#ff9a3a")
    b = sphere("b", 1, (0, 0.01, 0.088), (0.07, 0.1, 0.068), blu, segs=8, rings=5)
    paint(b, org, lambda c: c.z < 0.1 and c.y < 0.0)
    bits = [b, sphere("h", 0.056, (0, -0.085, 0.152), m=blu, segs=6, rings=4),
            spike((0, -0.13, 0.15), (0, -0.19, 0.138), 0.02, M("paint_yellow"), 4),
            plate([(-0.028, 0.08), (0.028, 0.08), (0.045, 0.2), (-0.045, 0.2)], 0.008, blu_d, at=0.095)]
    for s in (1, -1):
        bits.append(box("e", (0.014, 0.014, 0.018), (s * 0.046, -0.112, 0.165), "eye_dark"))
        bits.append(spike((s * 0.025, 0.0, 0.035), (s * 0.025, -0.012, 0.0), 0.008, org, 3))
    body = join(bits, "body")
    wings = []
    for s, sn in SIDES:
        w = plate([(s * 0.05, -0.05), (s * 0.15, -0.065), (s * 0.2, -0.015), (s * 0.165, 0.05), (s * 0.05, 0.06)], 0.01, blu_d, at=0.115)
        w.name = "wing" + sn
        pivot(w, (s * 0.055, 0, 0.115))
        wings.append(w)
    return assemble("amb_bird", body, (0, 0, 0.09), kids=wings)


def amb_fish():
    org = M("#ff7a1a", 0.5)
    wht = M("#fff6e6", 0.5)
    dk = M("#2a1c18")
    fs = [(-0.2, 0.1, 0.012, 0.02), (-0.15, 0.1, 0.04, 0.062), (-0.09, 0.1, 0.052, 0.086), (-0.02, 0.1, 0.052, 0.09),
          (0.05, 0.1, 0.04, 0.07), (0.11, 0.1, 0.018, 0.034)]
    b = loft("m", fs, org, segs=6, cap0=0, cap1=0)
    paint(b, wht, lambda c: abs(c.y + 0.12) < 0.012 or abs(c.y - 0.015) < 0.012)
    bits = [b,
            plate([(0.1, 0.1), (0.2, 0.18), (0.175, 0.1), (0.2, 0.02)], 0.012, org, "yz"),
            plate([(-0.09, 0.175), (0.0, 0.225), (0.05, 0.165)], 0.01, org, "yz")]
    for s in (1, -1):
        bits.append(plate([(-0.06, 0.07), (0.0, 0.03), (-0.005, 0.085)], 0.008, org, "yz", at=s * 0.056))
        bits.append(box("e", (0.014, 0.034, 0.034), (s * 0.037, -0.152, 0.118), wht))
        bits.append(box("p", (0.014, 0.018, 0.018), (s * 0.043, -0.156, 0.118), dk))
    main_ = join(bits, "main")
    xform(main_, (0, 0, -0.02))
    pivot(main_, (0, -0.04, 0.08))
    return model("amb_fish", [main_])


# ================================================================ driver ====
BUILDERS = [mob_beetle, mob_crab, mob_snake, mob_hawk, mob_rabbit, mob_boar,
            mob_deer, mob_wolf, mob_tiger, mob_bear, mob_croc, mob_mammoth,
            mob_spider, mob_shark, mob_golem, mob_steamtank, mob_warbot, mob_drone,
            mob_alien, mob_wraith, mob_titan, amb_butterfly, amb_bird, amb_fish]

# expected bounding sizes (x / y / z extents) from SPEC.md, and tri budgets
SIZES = {
    "mob_beetle": dict(y=0.35, z=0.2), "mob_crab": dict(x=0.5, z=0.3), "mob_snake": dict(y=1.6),
    "mob_hawk": dict(x=1.3), "mob_rabbit": dict(y=0.4, z=0.35), "mob_boar": dict(y=1.1, z=0.8),
    "mob_deer": dict(y=1.5, z=1.5), "mob_wolf": dict(y=1.4, z=0.9), "mob_tiger": dict(y=2.2, z=1.1),
    "mob_bear": dict(y=2.2, z=1.5), "mob_croc": dict(y=3.2, z=0.6), "mob_mammoth": dict(y=4.0, z=3.2),
    "mob_spider": dict(y=1.6, z=1.0), "mob_shark": dict(y=2.8), "mob_golem": dict(x=2.2, z=2.8),
    "mob_steamtank": dict(y=3.0, z=2.4), "mob_warbot": dict(x=2.2, z=3.2), "mob_drone": dict(x=1.2, z=0.6),
    "mob_alien": dict(y=2.0, z=1.6), "mob_wraith": dict(x=1.4, z=2.4), "mob_titan": dict(x=4.0, z=6.5),
    "amb_butterfly": dict(x=0.25), "amb_bird": dict(x=0.4), "amb_fish": dict(y=0.4),
}
NO_GROUND = {"mob_shark", "mob_drone"}


def tree(o, d=0):
    out = ["  " * d + o.name + ("" if o.type == "MESH" else " [E]")]
    for c in sorted(o.children, key=lambda c: c.name):
        out += tree(c, d + 1)
    return out


def check():
    ok = True
    for r in models():
        lo, hi = bounds(r)
        ext = dict(x=hi.x - lo.x, y=hi.y - lo.y, z=hi.z - lo.z)
        msgs = []
        for ax, want in SIZES.get(r.name, {}).items():
            if abs(ext[ax] - want) > want * 0.1:
                msgs.append("%s=%.2f want %.2f" % (ax, ext[ax], want))
        if r.name not in NO_GROUND and abs(lo.z) > 0.012 * max(1.0, ext["z"]):
            msgs.append("minz=%.3f" % lo.z)
        budget = 200 if r.name.startswith("amb_") else 3000
        t = model_tris(r)
        if t > budget:
            msgs.append("tris %d > %d" % (t, budget))
        stack = [r]
        while stack:
            o = stack.pop()
            stack.extend(o.children)
            if tuple(o.rotation_euler) != (0, 0, 0) or tuple(o.scale) != (1, 1, 1):
                msgs.append("xform on " + o.name)
        print("[mobs] %-14s tris=%4d x=%.2f y=%.2f z=%.2f (z %.2f..%.2f)  %s" % (
            r.name, t, ext["x"], ext["y"], ext["z"], lo.z, hi.z, ("!! " + "; ".join(msgs)) if msgs else "ok"))
        print("        " + " | ".join(s.strip() for s in tree(r)[1:]))
        ok = ok and not msgs
    return ok


def main():
    only = [s for s in os.environ.get("MOBS_ONLY", "").split(",") if s]
    built = []
    for fn in BUILDERS:
        if only and fn.__name__ not in only:
            continue
        fn()
        built.append(fn.__name__)
    check()
    lift = {"mob_shark": 0.66, "mob_drone": 0.32}          # preview only: show what sits below z = 0
    lifted = [(c, lift[r.name]) for r in models() if r.name in lift for c in r.children]
    for c, dz in lifted:
        c.location.z += dz
    if PREVIEW_DIR:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        per = 6
        for i in range(0, len(built), per):
            names = built[i:i + per]
            tag = "sel" if only else "%d" % (i // per + 1)
            preview(os.path.join(PREVIEW_DIR, "mobs_%s.png" % tag) if not only or len(built) <= per
                    else os.path.join(PREVIEW_DIR, "mobs_sel%d.png" % (i // per + 1)), names, cols=min(3, len(names)), res=RES)
            if os.environ.get("MOBS_BACK"):
                preview(os.path.join(PREVIEW_DIR, "mobs_%s_back.png" % tag), names, cols=min(3, len(names)), spin=145, res=RES)
    for c, dz in lifted:
        c.location.z -= dz
    if not only:
        os.makedirs(os.path.dirname(GLB), exist_ok=True)
        export_pack(GLB)


main()
