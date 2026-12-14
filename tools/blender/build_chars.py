"""Wild Origins — pack `chars`: the ten playable species (char_s1 .. char_s10).

Run:  python3 tools/blender/build_chars.py <preview_dir>

Every character follows the biped contract of SPEC.md:

    char_sN                 top-level empty
      body                  torso mesh, origin at the hip centre
        head                origin at the neck
        armL armR           origin at the shoulder, hanging straight down
          handR             EMPTY (child of armR) at the grip point
        tail                (s1, s2) origin at the tail base
        carry               EMPTY where a carried load sits
        hero_*              hero-only accessories
      legL legR             origin at the hip joint

Characters are authored at a convenient scale (roughly 1 unit tall) and
`Rig.finish(height)` scales them so the standing height (everything except the
tail and the hero accessories) matches the table in SPEC.md exactly.
"""
import sys
import os
import math
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wo import *  # noqa: E402,F401
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402

reset()

# ------------------------------------------------------------- materials --


def M(c, rough=0.85, emit=0.0, metal=0.0):
    return mat(c, rough, emit, metal)


EYE_W = lambda: M("eye_white", 0.3)
EYE_D = lambda: M("eye_dark", 0.2)


# --------------------------------------------------------- local helpers --
def _mk(name, bm, m, smooth=True, angle=50, recalc=False):
    """Finish a bmesh whose face winding is already correct."""
    me = bpy.data.meshes.new(name)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(m if not isinstance(m, (str, tuple)) else mat(m))
    set_smooth(ob, smooth, angle)
    return ob


def mirror(ob, name=None):
    """X-mirrored copy of a mesh object that still sits at the origin."""
    me = ob.data.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=bm.verts)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name or ob.name + "_m", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def capsule(name, p0, p1, r0=0.1, r1=None, m="white", segs=10, n=2):
    """Like wo.limb but with a selectable number of cap rings (cheaper)."""
    if r1 is None:
        r1 = r0
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    prof = []
    for i in range(n + 1):
        a = math.pi / 2 * (1 - i / n)
        prof.append((r0 * math.cos(a) if i > 0 else 0.0, -r0 * math.sin(a)))
    for i in range(n + 1):
        a = math.pi / 2 * (i / n)
        prof.append((r1 * math.cos(a) if i < n else 0.0, L + r1 * math.sin(a)))
    ob = lathe(name, prof, m=m, segs=segs)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized()) if L > 1e-6 else None
    Mx = Matrix.Translation(p0) @ (q.to_matrix().to_4x4() if q else Matrix.Identity(4))
    ob.data.transform(Mx)
    ob.data.update()
    return ob


def cyl_dir(name, p0, p1, r0, r1=None, m="white", segs=10):
    """Flat-ended cylinder / frustum from p0 to p1."""
    if r1 is None:
        r1 = r0
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    ob = lathe(name, [(0, 0), (r0, 0), (r1, d.length), (0, d.length)], m=m, segs=segs)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    ob.data.transform(Matrix.Translation(p0) @ q.to_matrix().to_4x4())
    ob.data.update()
    return ob


def spike(name, p0, p1, r, m, segs=5):
    """Cheap pointed tuft / horn / tooth."""
    return capsule(name, p0, p1, r, r * 0.12, m, segs=segs, n=1)


def bead(name, r, loc, m, scale=(1, 1, 1)):
    """Cheapest round blob (20 tris)."""
    return ico(name, r, loc, scale, m, sub=1)


def clampz(ob, z0=0.0):
    """Flatten everything below z0 (flat soles standing exactly on the ground)."""
    for v in ob.data.vertices:
        if v.co.z < z0:
            v.co.z = z0
    ob.data.update()
    return ob


def rot_about(ob, pt, rot=(0, 0, 0), scale=(1, 1, 1)):
    """Rotate / scale a mesh about a point (degrees, XYZ euler)."""
    pt = Vector(pt)
    Mx = Matrix.Translation(pt) @ wo_xf(rot=rot, scale=scale) @ Matrix.Translation(-pt)
    ob.data.transform(Mx)
    ob.data.update()
    return ob


def wo_xf(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    import wo
    return wo._xf(loc, rot, scale)


def prof_r(prof, z):
    """Radius of a lathe profile [(r, z), ...] at height z (linear)."""
    if z <= prof[0][1]:
        return prof[0][0]
    for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return prof[-1][0]


class Torso:
    """An elliptical lathe body; gives surface points for attaching clothes."""

    def __init__(self, prof, wx=1.0, sy=0.82, cy=0.0):
        self.prof = prof
        self.wx = wx
        self.sy = sy
        self.cy = cy

    def r(self, z):
        return prof_r(self.prof, z)

    def surf(self, az, z, off=0.0):
        """Point on the surface at azimuth `az` degrees (0 = front/-Y,
        90 = +X / the character's left, 180 = back)."""
        a = math.radians(az)
        rr = self.r(z) + off
        return Vector((math.sin(a) * rr * self.wx, self.cy - math.cos(a) * rr * self.sy, z))

    def at_x(self, x, z, front=True, off=0.0):
        """Surface point at a given x (clamped) on the front or the back."""
        rr = self.r(z) + off
        rx, ry = max(rr * self.wx, 1e-4), rr * self.sy
        x = max(-0.82 * rx, min(0.82 * rx, x))
        y = ry * math.sqrt(max(0.0, 1 - (x / rx) ** 2))
        return Vector((x, self.cy + (-y if front else y), z))


def on(c, rad, az, el, k=1.0):
    """Point on an ellipsoid (centre c, radii rad) at azimuth/elevation in
    degrees (az 0 = front, 90 = +X). Returns (point, direction)."""
    a = math.radians(az)
    e = math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    return Vector(c) + Vector((d.x * rad[0], d.y * rad[1], d.z * rad[2])) * k, d


def shell(name, profile, a0=0.0, a1=360.0, th=0.02, m="white", segs=14, c=(0, 0, 0), sc=(1, 1),
          fn=None, inner=True):
    """Thick (closed) partial lathe: capes, tunics, bibs, mantles, vests.
    profile = [(r, z), ...] from bottom to top. Angles in degrees, 0 = front
    (-Y), 90 = +X, 180 = back. fn(t, k, r, z) -> (r, z) can reshape row k at
    angle fraction t (zig-zag hems, diagonal necklines)."""
    full = abs((a1 - a0) - 360) < 1e-3
    n = segs if full else segs + 1
    bm = bmesh.new()
    O = []
    I = []
    for i in range(n):
        t = i / segs
        a = math.radians(a0 + (a1 - a0) * t)
        dx, dy = math.sin(a) * sc[0], -math.cos(a) * sc[1]
        co = []
        ci = []
        for k, (r, z) in enumerate(profile):
            if fn:
                r, z = fn(t, k, r, z)
            co.append(bm.verts.new((c[0] + dx * r, c[1] + dy * r, c[2] + z)))
            ri = max(r - th, 0.002)
            ci.append(bm.verts.new((c[0] + dx * ri, c[1] + dy * ri, c[2] + z)))
        O.append(co)
        I.append(ci)
    K = len(profile)
    for i in range(segs):
        j = (i + 1) % n
        for k in range(K - 1):
            bm.faces.new((O[i][k], O[j][k], O[j][k + 1], O[i][k + 1]))
            if inner:
                bm.faces.new((I[i][k], I[i][k + 1], I[j][k + 1], I[j][k]))
        bm.faces.new((O[i][0], I[i][0], I[j][0], O[j][0]))
        bm.faces.new((O[i][-1], O[j][-1], I[j][-1], I[i][-1]))
    if not full:
        for k in range(K - 1):
            bm.faces.new((O[0][k], O[0][k + 1], I[0][k + 1], I[0][k]))
            bm.faces.new((O[-1][k], I[-1][k], I[-1][k + 1], O[-1][k + 1]))
    return _mk(name, bm, m, True, 50)


def plate(name, outline, th=0.03, m="white", bev=0.0):
    """Extrude a polygon given in the XZ plane along Y (fins, leaves)."""
    bm = bmesh.new()
    f = [bm.verts.new((x, -th / 2, z)) for (x, z) in outline]
    b = [bm.verts.new((x, th / 2, z)) for (x, z) in outline]
    n = len(outline)
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], b[i], b[j], f[j]))
    ob = _mk(name, bm, m, False, recalc=True)
    if bev > 0:
        bevel(ob, bev, 1)
    return ob


def spline(pts, n):
    """Catmull-Rom resample of a polyline into n+1 points."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    segs = len(P) - 3
    out = []
    for i in range(n + 1):
        t = i / n * segs
        k = min(int(t), segs - 1)
        f = t - k
        p0, p1, p2, p3 = P[k:k + 4]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
    return out


def resample(vals, n):
    out = []
    for i in range(n + 1):
        t = i / n * (len(vals) - 1)
        k = min(int(t), len(vals) - 2)
        f = t - k
        out.append(vals[k] + (vals[k + 1] - vals[k]) * f)
    return out


def striped_tube(name, pts, radii, mats, segs=10, pattern=None):
    """Tube whose rings cycle through several materials (striped tails)."""
    ob = tube(name, pts, radii, mats[0], segs)
    for mm in mats[1:]:
        ob.data.materials.append(mm)
    nseg = len(pts) - 1
    for p in ob.data.polygons:
        s = p.index // segs
        if s < nseg:
            p.material_index = pattern[s] if pattern else s % len(mats)
        else:
            p.material_index = pattern[-1] if pattern else (nseg - 1) % len(mats)
    return ob


def eyeball(name, loc, r, look=(0, -1, 0), pupil=0.6, wm=None, pm=None, glint=True):
    """Big friendly eye: white ball, dark pupil, small highlight. Returns a list."""
    look = Vector(look).normalized()
    loc = Vector(loc)
    w = sphere(name, r, loc, m=wm or EYE_W(), segs=10, rings=6)
    pc = loc + look * r * 0.56
    p = sphere(name + "_p", r * pupil, pc, m=pm or EYE_D(), segs=8, rings=4)
    out = [w, p]
    if glint:
        g = (look * 0.8 + Vector((-0.38, 0, 0.5))).normalized()
        out.append(ico(name + "_g", r * 0.17, pc + g * r * pupil * 0.93, m=M("#ffffff", 0.2, emit=0.4), sub=1))
    return out


def smile(name, c, rad, half=13.0, el=-27.0, dip=6.0, r=0.009, m=None, k=1.0, n=5):
    """A little smiling mouth following an ellipsoid surface."""
    pts = []
    for i in range(n):
        az = -half + 2 * half * i / (n - 1)
        e = el - dip * (1 - (az / half) ** 2)
        pts.append(on(c, rad, az, e, k)[0])
    return tube(name, pts, r, m or M("#5a2a22"), segs=5)


def feather(name, L, w, m, base=(0, 0, 0), rot=(0, 0, 0), flat=0.28):
    """Flat leaf-shaped feather growing along +Z from `base`, then rotated."""
    prof = [(0, 0), (w * 0.35, L * 0.12), (w, L * 0.5), (w * 0.75, L * 0.82), (0, L)]
    ob = lathe(name, prof, m=m, segs=6, scale=(1, flat, 1))
    return xform(ob, base, rot)


# -------------------------------------------------------------------- rig --
class Rig:
    """Collects the meshes of each named part, then assembles the biped."""

    def __init__(self, ident):
        self.id = ident
        self.p = defaultdict(list)
        self.heroes = []
        self.j = {}

    def add(self, part, *obs):
        for o in obs:
            if isinstance(o, (list, tuple)):
                self.add(part, *o)
            elif o is not None:
                self.p[part].append(o)

    def both(self, part, *obs):
        """Add meshes to the left limb and mirrored copies to the right one
        (part = 'arm' or 'leg'; meshes are modelled on +X)."""
        flat = []

        def walk(x):
            for o in x:
                if isinstance(o, (list, tuple)):
                    walk(o)
                elif o is not None:
                    flat.append(o)
        walk(obs)
        for o in flat:
            self.p[part + "L"].append(o)
            self.p[part + "R"].append(mirror(o))

    def hero(self, name, obs, to="head"):
        flat = []

        def walk(x):
            for o in x:
                if isinstance(o, (list, tuple)):
                    walk(o)
                elif o is not None:
                    flat.append(o)
        walk(obs if isinstance(obs, (list, tuple)) else [obs])
        self.heroes.append((name, flat, to))

    def finish(self, height):
        j = {k: Vector(v) for k, v in self.j.items()}
        std = [o for k in ("body", "head", "armL", "armR", "legL", "legR") for o in self.p[k]]
        zmax = max(v.co.z for o in std for v in o.data.vertices)
        zmin = min(v.co.z for o in std for v in o.data.vertices)
        s = height / (zmax - zmin)
        every = [o for k in self.p for o in self.p[k]] + [o for (_, obs, _) in self.heroes for o in obs]
        for o in every:
            o.data.transform(Matrix.Translation((0, 0, -zmin * s)) @ Matrix.Diagonal((s, s, s, 1)))
            o.data.update()
        j = {k: (v - Vector((0, 0, zmin))) * s for k, v in j.items()}

        body = join(self.p["body"], "body")
        pivot(body, j["hip"])
        head = join(self.p["head"], "head")
        pivot(head, j["neck"])
        armL = join(self.p["armL"], "armL")
        pivot(armL, j["shL"])
        armR = join(self.p["armR"], "armR")
        pivot(armR, Vector((-j["shL"].x, j["shL"].y, j["shL"].z)))
        legL = join(self.p["legL"], "legL")
        pivot(legL, j["hipL"])
        legR = join(self.p["legR"], "legR")
        pivot(legR, Vector((-j["hipL"].x, j["hipL"].y, j["hipL"].z)))
        handR = empty("handR", j["hand"])
        carry = empty("carry", j["carry"])
        parent(head, body)
        parent(armL, body)
        parent(armR, body)
        parent(handR, armR)
        parent(carry, body)
        if self.p["tail"]:
            tail = join(self.p["tail"], "tail")
            pivot(tail, j["tail"])
            parent(tail, body)
        for name, obs, to in self.heroes:
            h = join(obs, name)
            pivot_center(h)
            parent(h, head if to == "head" else body)
        return model(self.id, [body, legL, legR])


# ------------------------------------------------------ shared humanoid --
TORSO = [(0.0, 0.235), (0.09, 0.24), (0.145, 0.27), (0.158, 0.33), (0.156, 0.42), (0.160, 0.50),
         (0.150, 0.575), (0.105, 0.625), (0.05, 0.652), (0.0, 0.657)]


class Dims:
    pass


def humanoid(R, skin, top, pants, shoes, sleeve="long", hands=None, legm=None, wx=1.0, sy=0.82,
             waist=0.365, hair=None, hair_off=(0, 0.036, 0.03), hair_k=1.035, head=True, brow=None,
             arm_r=1.0, leg_r=1.0, eye_r=0.05, mouth=True, carry=(0, 0.21, 0.6), sole=None, hand_k=1.0):
    """Common chunky human build (authored 1 unit tall, head ~1/3 of it).
    Fills R with torso, arms, legs and (optionally) a head with the shared
    friendly face; returns the key dimensions for dressing the character."""
    d = Dims()
    T = d.T = Torso(TORSO, wx, sy)
    R.add("body", lathe("torso", TORSO, m=top, segs=12, scale=(wx, sy, 1)))
    hips = [(r + 0.005 if r > 0 else 0, z) for (r, z) in TORSO if z < waist]
    hips += [(T.r(waist) + 0.005, waist), (0.0, waist)]
    R.add("body", lathe("hips", hips, m=pants, segs=12, scale=(wx, sy, 1)))

    # arms (modelled on +X, mirrored)
    sx = d.sx = 0.158 * wx + 0.054
    ar = d.ar = 0.058 * arm_r
    d.sh = Vector((sx, 0, 0.565))
    hand_c = d.hand_c = Vector((sx, 0, 0.30))
    arm = []
    if sleeve == "long":
        arm.append(capsule("arm", d.sh, (sx, 0, 0.335), ar, ar * 0.94, top))
    else:
        arm.append(capsule("arm", d.sh, (sx, 0, 0.335), ar * 0.97, ar * 0.9, skin))
        if sleeve == "short":
            arm.append(capsule("slv", d.sh, (sx, 0, 0.50), ar * 1.13, ar * 1.12, top, n=2))
        elif sleeve == "rolled":
            arm.append(capsule("slv", d.sh, (sx, 0, 0.47), ar * 1.13, ar * 1.1, top, n=2))
            arm.append(torus("roll", ar * 1.06, 0.021, (sx, 0, 0.452), top, segs=10, rsegs=5))
    arm.append(sphere("hand", 1, hand_c, (0.06 * hand_k, 0.064 * hand_k, 0.064 * hand_k), hands or skin, segs=8, rings=6))
    R.both("arm", arm)

    # legs
    hx = d.hx = 0.087 * (0.5 + 0.5 * wx)
    lr = d.lr = 0.078 * leg_r
    d.hipL = Vector((hx, 0, 0.30))
    leg = [capsule("leg", d.hipL, (hx, 0, 0.10), lr, lr * 0.92, legm or pants)]
    leg.append(clampz(sphere("shoe", 1, (hx, -0.032, 0.04), (0.08, 0.128, 0.062), shoes, segs=10, rings=6)))
    if sole is not None:
        so = clampz(sphere("sole", 1, (hx, -0.032, 0.012), (0.087, 0.136, 0.03), sole, segs=10, rings=4))
        for v in so.data.vertices:
            v.co.z = min(v.co.z, 0.03)
        leg.append(so)
    R.both("leg", leg)

    # head
    hc = d.hc = Vector((0, -0.012, 0.79))
    hr = d.hr = (0.178, 0.168, 0.162)
    if head:
        H = [sphere("head", 1, hc, hr, skin, segs=16, rings=10)]
        for s in (1, -1):
            H.append(sphere("ear", 1, (s * (hr[0] - 0.004), hc.y + 0.02, hc.z - 0.008), (0.022, 0.038, 0.046), skin,
                            segs=6, rings=5))
            p, n = on(hc, hr, s * 21, 5)
            look = (n + Vector((0, -1.3, 0))).normalized()
            H += eyeball("eye", hc + (p - hc) * 0.87, eye_r, look)
            if brow is not None:
                H.append(capsule("brow", on(hc, hr, s * 9, 27, 1.0)[0], on(hc, hr, s * 33, 25, 1.0)[0],
                                 0.014, 0.012, brow, segs=5, n=1))
        H.append(sphere("nose", 0.024, on(hc, hr, 0, -8, 1.0)[0], m=skin, segs=6, rings=5))
        if mouth:
            H.append(smile("mouth", hc, hr, k=1.004))
        if hair is not None:
            hcen = d.hcen = hc + Vector(hair_off)
            d.hrad = [x * hair_k for x in hr]
            H.append(sphere("hair", 1, hcen, d.hrad, hair, segs=14, rings=8))
        R.add("head", H)

    R.j = dict(hip=(0, 0, 0.30), neck=(0, 0, 0.645), shL=d.sh, hipL=d.hipL,
               hand=(-sx, -0.015, 0.295), carry=carry)
    return d


def torso_strap(T, x, z0, r, m, ztop=0.63, off=0.004, segs=6, zback=None):
    """A strap running from the front waist over the shoulder to the back."""
    zs = [z0 + (ztop - z0) * i / 4 for i in range(5)]
    zb = zback if zback is not None else z0
    zs2 = [ztop + (zb - ztop) * i / 4 for i in range(5)]
    pts = [T.at_x(x, z, True, off) for z in zs]
    pts.append(Vector((pts[-1].x, 0, ztop + 0.02)))
    pts += [T.at_x(x, z, False, off) for z in zs2]
    return tube("strap", pts, r, m, segs=segs)


def wide_hat(z0, brim_r, crown_r, crown_h, m, band_m, c=(0, 0), brim_th=0.022, curl=0.03, segs=14):
    cx, cy = c
    brim = lathe("brim", [(0, z0), (brim_r * 0.7, z0), (brim_r * 0.96, z0 + curl * 0.5), (brim_r, z0 + curl + brim_th * 0.5),
                          (brim_r * 0.95, z0 + curl + brim_th), (brim_r * 0.7, z0 + brim_th), (0, z0 + brim_th)],
                 (cx, cy, 0), m, segs=segs)
    crown = lathe("crown", [(crown_r, z0), (crown_r * 0.98, z0 + crown_h * 0.6), (crown_r * 0.82, z0 + crown_h * 0.95),
                            (crown_r * 0.4, z0 + crown_h), (0, z0 + crown_h * 0.92)], (cx, cy, 0), m, segs=segs)
    band = shell("band", [(crown_r * 1.03, z0 + brim_th * 0.8), (crown_r * 1.02, z0 + brim_th * 0.8 + crown_h * 0.24)],
                 0, 360, 0.02, band_m, segs=segs, c=(cx, cy, 0), inner=False)
    return [brim, crown, band]


# ================================================================ SPECIES ==
def s1():
    """Scurrier: tiny proto-primate, huge ears and eyes, bushy striped tail."""
    R = Rig("char_s1")
    fur = M("fur_tan")
    cream = M("#f9ecd2")
    dark = M("#8a5630")
    pink = M("#f6a6ac")
    bp = [(0, 0.13), (0.10, 0.14), (0.185, 0.21), (0.205, 0.31), (0.175, 0.43), (0.11, 0.52), (0, 0.545)]
    T = Torso(bp, 1.0, 0.92)
    R.add("body", lathe("b", bp, m=fur, segs=12, scale=(1, 0.92, 1)))
    R.add("body", sphere("belly", 1, (0, -0.092, 0.30), (0.135, 0.118, 0.16), cream, segs=10, rings=7))

    # hind legs: round haunch + long foot
    leg = [sphere("haunch", 1, (0.118, 0.0, 0.185), (0.085, 0.105, 0.105), fur, segs=10, rings=6),
           clampz(sphere("foot", 1, (0.125, -0.085, 0.04), (0.06, 0.15, 0.052), cream, segs=10, rings=6))]
    R.both("leg", leg)
    # little arms
    arm = [capsule("arm", (0.188, -0.035, 0.43), (0.196, -0.035, 0.30), 0.046, 0.04, fur, segs=8, n=2),
           sphere("hand", 0.043, (0.196, -0.04, 0.27), m=pink, segs=8, rings=5)]
    R.both("arm", arm)

    # head
    hc = Vector((0, -0.03, 0.67))
    hr = (0.225, 0.205, 0.19)
    H = [sphere("head", 1, hc, hr, fur, segs=16, rings=10)]
    H.append(capsule("snout", (0, -0.17, 0.625), (0, -0.35, 0.612), 0.098, 0.032, cream, segs=10, n=3))
    H.append(sphere("nose", 0.042, (0, -0.375, 0.618), m=M("#f07a90", 0.4), segs=8, rings=5))
    for s in (1, -1):
        p, n = on(hc, hr, s * 34, 13)
        look = (n * 0.7 + Vector((0, -1.0, 0.05))).normalized()
        H += eyeball("eye", hc + (p - hc) * 0.87, 0.083, look, pupil=0.66)
        ec = Vector((s * 0.262, 0.03, 0.865))
        H.append(sphere("ear", 1, ec, (0.16, 0.045, 0.175), fur, rot=(0, s * 26, 0), segs=12, rings=7))
        H.append(sphere("earin", 1, ec + Vector((s * 0.004, -0.03, 0.004)), (0.115, 0.03, 0.13), pink,
                        rot=(0, s * 26, 0), segs=10, rings=5))
    R.add("head", H)

    # bushy striped tail
    path = [(0, 0.15, 0.24), (0, 0.30, 0.20), (0, 0.46, 0.28), (0, 0.54, 0.46), (0, 0.50, 0.66),
            (0, 0.42, 0.82), (0, 0.44, 0.97)]
    rad = [0.05, 0.085, 0.12, 0.14, 0.135, 0.11, 0.04]
    n = 14
    pts = spline(path, n)
    rr = resample(rad, n)
    pattern = [(0 if (i // 2) % 2 == 0 else 1) for i in range(n)]
    pattern[-1] = pattern[-2] = 2
    tail = striped_tube("tail", pts, rr, [fur, dark, cream], segs=10, pattern=pattern)
    tip = sphere("tip", 0.04, pts[-1], m=cream, segs=8, rings=5)
    R.add("tail", tail, tip)

    R.j = dict(hip=(0, 0, 0.20), neck=(0, -0.01, 0.52), shL=(0.188, -0.035, 0.43), hipL=(0.118, 0, 0.20),
               hand=(-0.196, -0.05, 0.265), carry=(0, -0.02, 1.08), tail=(0, 0.15, 0.24))

    # hero: acorn-cap helmet + leaf cape
    z0 = 0.80
    acorn = [lathe("acorn", [(0, z0 - 0.01), (0.178, z0 - 0.01), (0.19, z0 + 0.02), (0.165, z0 + 0.075),
                             (0.10, z0 + 0.12), (0, z0 + 0.135)], (0, -0.03, 0), M("#a8743c"), segs=12),
             torus("rim", 0.185, 0.024, (0, -0.03, z0), M("#7a5028"), segs=12, rsegs=5),
             capsule("stem", (0, -0.03, z0 + 0.12), (0.035, -0.01, z0 + 0.215), 0.026, 0.02, M("#6a4424"), segs=6, n=1)]
    R.hero("hero_helmet", acorn, "head")

    def cape_fn(t, k, r, z):
        K = 3
        zb = 0.31 - 0.08 * (1 - abs(2 * t - 1)) ** 0.8
        zt = 0.50
        zz = zb + (zt - zb) * k / K
        rr = T.r(zz) + 0.035 + 0.11 * (zt - zz)
        return rr, zz
    cape = [shell("cape", [(0, 0)] * 4, 100, 260, 0.018, M("leaf"), segs=8, sc=(1.0, 0.95), fn=cape_fn),
            tube("vein", [Vector((0, (T.r(z) + 0.04 + 0.11 * (0.5 - z)) * 0.95, z)) for z in (0.5, 0.42, 0.34, 0.25)],
                 0.012, M("leaf_light"), segs=4),
            torus("tie", 0.128, 0.02, (0, 0, 0.505), M("leaf_dark"), segs=12, rsegs=4, scale=(1, 0.95, 1))]
    R.hero("hero_cape", cape, "body")
    return R.finish(0.32)


def s2():
    """Monkey: small brown monkey with a pale face, round ears, curled tail."""
    R = Rig("char_s2")
    fur = M("fur_brown")
    pale = M("#f2d3a4")
    dark = M("#6e4526")
    bp = [(0, 0.125), (0.06, 0.13), (0.097, 0.165), (0.104, 0.225), (0.088, 0.30), (0.058, 0.35), (0, 0.362)]
    R.add("body", lathe("b", bp, m=fur, segs=12, scale=(1, 0.9, 1)))
    R.add("body", sphere("belly", 1, (0, -0.042, 0.222), (0.07, 0.064, 0.088), pale, segs=10, rings=7))

    leg = [capsule("leg", (0.052, 0, 0.16), (0.056, 0, 0.05), 0.043, 0.038, fur, segs=10, n=2),
           clampz(sphere("foot", 1, (0.058, -0.028, 0.02), (0.04, 0.068, 0.03), pale, segs=10, rings=6))]
    R.both("leg", leg)
    arm = [capsule("arm", (0.108, 0, 0.315), (0.112, 0, 0.135), 0.031, 0.028, fur, segs=8, n=2),
           sphere("hand", 1, (0.112, -0.003, 0.108), (0.034, 0.036, 0.036), pale, segs=8, rings=5)]
    R.both("arm", arm)

    hc = Vector((0, -0.012, 0.462))
    hr = (0.15, 0.14, 0.135)
    H = [sphere("head", 1, hc, hr, fur, segs=16, rings=10)]
    # heart-shaped pale face mask (two lobes + muzzle)
    for s in (1, -1):
        H.append(sphere("mask", 1, hc + Vector((s * 0.046, -0.024, 0.012)), (0.082, 0.132, 0.082), pale,
                        segs=12, rings=8))
    mc = Vector((0, -0.118, 0.418))
    mr = (0.078, 0.062, 0.055)
    H.append(sphere("muzzle", 1, mc, mr, pale, segs=10, rings=7))
    H.append(sphere("nose", 1, (0, -0.178, 0.432), (0.017, 0.012, 0.012), dark, segs=6, rings=4))
    H.append(smile("mouth", mc, mr, half=38, el=-22, dip=14, r=0.005, k=1.01, n=7))
    for s in (1, -1):
        H += eyeball("eye", (s * 0.053, -0.142, 0.482), 0.04, (s * 0.12, -1, 0.05), pupil=0.62)
        H.append(sphere("ear", 1, (s * 0.152, 0.005, 0.472), (0.03, 0.06, 0.062), fur, segs=10, rings=6))
        H.append(sphere("earin", 1, (s * 0.158, -0.014, 0.472), (0.02, 0.05, 0.044), pale, segs=8, rings=5))
    # tuft of hair
    for (x, y, tx, ty, h) in ((0, -0.02, 0, -0.03, 0.05), (0.03, 0.0, 0.03, 0.0, 0.035), (-0.03, 0.0, -0.03, 0.01, 0.035)):
        base = Vector((x, y - 0.012, hc.z + hr[2] - 0.02))
        H.append(spike("tuft", base, base + Vector((tx, ty, h)), 0.028, fur))
    R.add("head", H)

    # long tail curling into a spiral
    path = [Vector((0, 0.075, 0.17)), Vector((0, 0.15, 0.135)), Vector((0, 0.235, 0.15)), Vector((0, 0.29, 0.22))]
    C = Vector((0, 0.215, 0.345))
    for i in range(1, 12):
        t = i / 11
        a = -0.45 + t * 5.6
        rad = 0.105 * (1 - 0.62 * t)
        path.append(C + Vector((0, math.cos(a) * rad, math.sin(a) * rad)))
    pts = spline(path, 24)
    rr = resample([0.03, 0.028, 0.026, 0.024, 0.022, 0.021, 0.02, 0.02], 24)
    R.add("tail", tube("tail", pts, rr, fur, segs=8), bead("tip", 0.021, pts[-1], fur))

    R.j = dict(hip=(0, 0, 0.16), neck=(0, 0, 0.355), shL=(0.108, 0, 0.315), hipL=(0.052, 0, 0.16),
               hand=(-0.112, -0.012, 0.106), carry=(0, 0, 0.67), tail=(0, 0.075, 0.17))

    # hero: feather crest
    cols = ["#e83a3a", "#ffb020", "#3a8ae8", "#ffb020", "#e83a3a"]
    crest = [torus("band", 0.118, 0.014, (0, -0.012, 0.545), M("#d8483a"), segs=14, rsegs=4, scale=(1, 0.93, 1))]
    for i, c in enumerate(cols):
        ang = (i - 2) * 26
        L = 0.15 - abs(i - 2) * 0.022
        a = math.radians(ang)
        base = Vector((math.sin(a) * 0.075, 0.0, hc.z + 0.09 + math.cos(a) * 0.03))
        crest.append(feather("f", L, 0.03, M(c), base, rot=(12, ang, 0)))
    R.hero("hero_crest", crest, "head")
    return R.finish(0.62)


def s3():
    """Great Ape: gorilla with massive shoulders and long thick arms."""
    R = Rig("char_s3")
    fur = M("#40434f")
    fur2 = M("#2b2c36")
    silver = M("#bcc4cf")
    skin = M("#6c6672")
    skin2 = M("#918a96")
    tp = [(0, 0.33), (0.19, 0.345), (0.29, 0.44), (0.31, 0.58), (0.33, 0.74), (0.365, 0.90), (0.34, 1.02),
          (0.23, 1.10), (0.10, 1.135), (0, 1.14)]
    T = Torso(tp, 1.0, 0.78)
    R.add("body", lathe("torso", tp, m=fur, segs=14, scale=(1, 0.78, 1)))
    fy = T.r(0.87) * 0.78
    R.add("body", sphere("chest", 1, (0, -(fy - 0.085), 0.865), (0.27, 0.11, 0.16), skin, segs=12, rings=7))
    by = T.r(0.74) * 0.78
    R.add("body", sphere("silver", 1, (0, by - 0.09, 0.75), (0.275, 0.12, 0.27), silver, segs=12, rings=7))

    leg = [capsule("leg", (0.17, 0.01, 0.42), (0.205, 0.01, 0.13), 0.135, 0.115, fur, segs=10, n=2),
           clampz(sphere("foot", 1, (0.215, -0.065, 0.05), (0.125, 0.195, 0.09), skin, segs=10, rings=6))]
    R.both("leg", leg)
    arm = [sphere("shoulder", 1, (0.42, 0, 0.965), (0.18, 0.18, 0.175), fur, segs=12, rings=7),
           capsule("arm", (0.43, 0, 0.95), (0.43, 0, 0.44), 0.135, 0.158, fur, segs=12, n=2),
           sphere("fist", 1, (0.43, -0.012, 0.335), (0.165, 0.175, 0.15), skin, segs=12, rings=7)]
    R.both("arm", arm)

    hc = Vector((0, -0.10, 1.12))
    hr = (0.235, 0.235, 0.22)
    H = [sphere("head", 1, hc, hr, fur, segs=16, rings=10)]
    H.append(sphere("crest", 1, (0, -0.05, 1.27), (0.15, 0.20, 0.125), fur2, segs=10, rings=7))
    H.append(sphere("face", 1, hc + Vector((0, -0.075, -0.012)), (0.185, 0.19, 0.165), skin, segs=14, rings=9))
    mc = Vector((0, -0.31, 1.04))
    mr = (0.135, 0.10, 0.095)
    H.append(sphere("muzzle", 1, mc, mr, skin2, segs=12, rings=7))
    H.append(smile("mouth", mc, mr, half=42, el=-12, dip=12, r=0.01, m=M("#2a2228"), k=1.01, n=7))
    for s in (1, -1):
        H.append(bead("nostril", 0.022, (s * 0.04, -0.398, 1.07), M("#2a2228")))
        H += eyeball("eye", (s * 0.095, -0.318, 1.14), 0.064, (s * 0.1, -1, 0.0), pupil=0.6)
        H.append(sphere("ear", 1, (s * 0.235, -0.08, 1.13), (0.03, 0.045, 0.058), skin, segs=6, rings=5))
    H.append(capsule("brow", (-0.155, -0.30, 1.226), (0.155, -0.30, 1.226), 0.048, 0.048, fur2, segs=8, n=2))
    R.add("head", H)

    R.j = dict(hip=(0, 0, 0.42), neck=(0, -0.03, 1.03), shL=(0.42, 0, 0.965), hipL=(0.17, 0.01, 0.42),
               hand=(-0.43, -0.03, 0.31), carry=(0, 0.34, 1.06))

    # hero: bone crown
    bone = M("bone")
    cc = Vector((0, -0.10, 1.245))
    crown = [torus("band", 0.20, 0.032, cc, M("#9a6a3a"), segs=14, rsegs=5)]
    for i in range(7):
        a = math.radians(i * 360 / 7)
        dx, dy = math.sin(a), -math.cos(a)
        L = 0.24 if i == 0 else 0.17
        p0 = cc + Vector((dx * 0.205, dy * 0.205, 0.0))
        crown.append(spike("tusk", p0, p0 + Vector((dx * 0.07, dy * 0.07, L)), 0.044, bone, segs=6))
    R.hero("hero_crown", crown, "head")
    return R.finish(1.35)


def s4():
    """Cavefolk: stocky human, wild dark hair, one-shoulder fur tunic."""
    R = Rig("char_s4")
    skin = M("#d49a68")
    hairm = M("#3a2a26")
    furm = M("#c9772e")
    fur2 = M("#8a4a1e")
    bone = M("bone")
    d = humanoid(R, skin, skin, furm, skin, sleeve="none", legm=skin, wx=1.1, hair=hairm, brow=hairm,
                 hair_off=(0, 0.04, 0.035), hair_k=1.06, arm_r=1.08, leg_r=1.06)
    T, hc, hr = d.T, d.hc, d.hr
    for i in range(3):   # toes
        R.both("leg", bead("toe", 0.024, (d.hx - 0.045 + i * 0.045, -0.15 + abs(i - 1) * 0.012, 0.022), skin))

    # tunic with a diagonal neckline over the left shoulder and a ragged hem
    SEG = 18

    def tunic_fn(t, k, r, z):
        a = t * 360.0
        i = int(round(t * SEG))
        zb = 0.215 + (0.035 if i % 2 else 0.0)
        zt = 0.475 + 0.165 * max(0.0, math.cos(math.radians(a - 78))) ** 1.4
        zz = zb + (zt - zb) * k / 3
        rr = T.r(zz) + 0.014 + (0.03 if k == 0 else 0.0)
        return rr, zz
    R.add("body", shell("tunic", [(0, 0)] * 4, 0, 360, 0.03, furm, segs=SEG, sc=(T.wx, T.sy), fn=tunic_fn, inner=False))
    for (az, z) in ((-35, 0.36), (20, 0.30), (60, 0.44), (150, 0.33), (205, 0.42), (-100, 0.33)):
        R.add("body", bead("spot", 0.032, T.surf(az, z, 0.006), fur2, (1, 1, 0.9)))
    # bone necklace
    for i in range(7):
        az = (i - 3) * 22
        z = 0.565 - 0.03 * math.cos(math.radians(az * 1.2))
        p = T.surf(az, z, 0.012)
        if i == 3:
            R.add("body", spike("fang", p + Vector((0, 0, 0.012)), p + Vector((0, -0.012, -0.065)), 0.024, bone))
        else:
            R.add("body", bead("bead", 0.023, p, bone))
    # wild hair: spiky tufts and a top-knot with a bone through it
    hcen, hrad = d.hcen, d.hrad
    tufts = [(0, 62), (42, 48), (-42, 48), (82, 22), (-82, 22), (128, 30), (-128, 30), (180, 38), (150, -8),
             (-150, -8), (20, 30), (-20, 30)]
    for (az, el) in tufts:
        p, n = on(hcen, hrad, az, el, 0.9)
        L = 0.11 if abs(az) > 30 else 0.075
        R.add("head", spike("tuft", p, p + n * L + Vector((0, 0, 0.02)), 0.062, hairm))
    top = hcen + Vector((0, 0, hrad[2]))
    R.add("head", sphere("knot", 0.062, top + Vector((0, 0, 0.03)), m=hairm, segs=8, rings=5))
    b0 = top + Vector((-0.11, 0, 0.012))
    b1 = top + Vector((0.11, 0, 0.012))
    R.add("head", capsule("bone", b0, b1, 0.018, 0.018, bone, segs=5, n=1))
    for b in (b0, b1):
        R.add("head", bead("knob", 0.03, b, bone, (0.8, 0.8, 1.15)))

    # hero: antler headdress + fur cape
    ant = [torus("band", hrad[0] * 0.93, 0.022, hcen + Vector((0, 0, 0.065)), M("cloth_red"), segs=12, rsegs=4,
                 scale=(1, hrad[1] / hrad[0], 1))]
    for s in (1, -1):
        b = hcen + Vector((s * 0.13, 0.0, 0.10))
        beam = [b, b + Vector((s * 0.09, 0, 0.09)), b + Vector((s * 0.15, -0.01, 0.20)), b + Vector((s * 0.13, -0.02, 0.32))]
        ant.append(tube("beam", spline(beam, 5), resample([0.036, 0.032, 0.026, 0.012], 5), bone, segs=5))
        ant.append(spike("tine", beam[1], beam[1] + Vector((s * 0.12, -0.02, 0.05)), 0.026, bone, segs=4))
        ant.append(spike("tine", beam[2], beam[2] + Vector((s * 0.11, -0.02, 0.07)), 0.024, bone, segs=4))
        ant.append(spike("tine", beam[1], beam[1] + Vector((-s * 0.02, -0.03, 0.11)), 0.024, bone, segs=4))
    R.hero("hero_headdress", ant, "head")

    def cape_fn(t, k, r, z):
        zb, zt = 0.17, 0.615
        zz = zb + (zt - zb) * k / 3
        rr = T.r(min(zz, 0.6)) + 0.03 + 0.20 * (zt - zz) ** 1.2
        if k == 3:
            rr = T.r(0.6) + 0.02
        return rr, zz
    cape = [shell("cape", [(0, 0)] * 4, 108, 252, 0.02, M("#7a3a26"), segs=8, sc=(T.wx, 0.95), fn=cape_fn)]
    for i in range(6):
        az = 95 + i * 170 / 5
        cape.append(bead("ruff", 0.058, T.surf(az, 0.60, 0.03), M("#f0e2c4")))
    R.hero("hero_cape", cape, "body")
    return R.finish(1.55)


def s5():
    """Pioneer: wide-brim hat, shirt and suspenders, boots, neckerchief."""
    R = Rig("char_s5")
    skin = M("#f2c49a")
    hairm = M("#8a5a30")
    shirt = M("#f4ecd8")
    pants = M("#8a6238")
    boot = M("#5a3a26")
    red = M("#d8483a")
    hatm = M("#c9a060")
    d = humanoid(R, skin, shirt, pants, boot, sleeve="long", hair=hairm, brow=hairm)
    T, hc, hr = d.T, d.hc, d.hr
    # boots with cuffs
    R.both("leg", shell("shaft", [(d.lr * 1.02, 0.06), (d.lr * 1.14, 0.165)], 0, 360, 0.03, boot, segs=10,
                        c=(d.hx, 0, 0), inner=False))
    # shirt cuffs
    R.both("arm", torus("cuff", d.ar * 0.98, 0.014, (d.sx, 0, 0.352), M("#d8ccb0"), segs=10, rsegs=4))
    # suspenders and buttons
    for s in (1, -1):
        R.add("body", torso_strap(T, s * 0.082, 0.37, 0.019, red, segs=5))
        R.add("body", bead("btn", 0.019, T.at_x(s * 0.082, 0.385, True, 0.012), M("brass")))
    # neckerchief
    R.add("body", torus("kerchief", 0.118, 0.034, (0, -0.005, 0.628), red, segs=12, rsegs=5, scale=(1, 0.95, 0.8)))
    tri = cone("tri", 0.085, 0.13, (0, -0.118, 0.635), red, rot=(180 + 14, 0, 0), segs=8)
    rot_about(tri, (0, -0.118, 0.6), scale=(1, 0.42, 1))
    R.add("body", tri)
    # hat, pushed back so the face stays visible from above
    z0 = hc.z + 0.088
    hat = wide_hat(z0, 0.295, 0.168, 0.135, hatm, M("#6e4a2c"), c=(0, hc.y + 0.008))
    for o in hat:
        rot_about(o, hc, (-13, 0, 0))
    R.add("head", hat)

    # hero: feathered officer hat (fits over the everyday hat) + sash
    navy = M("#2c4488")
    gold = M("gold", 0.5, metal=0.3)
    hh = wide_hat(z0 + 0.012, 0.325, 0.183, 0.16, navy, gold, c=(0, hc.y + 0.008), curl=0.045)
    hh.append(bead("cockade", 0.036, (0.0, hc.y - 0.185, z0 + 0.075), gold))
    plume = [Vector((0.15, hc.y - 0.02, z0 + 0.05)), Vector((0.21, hc.y + 0.05, z0 + 0.20)),
             Vector((0.20, hc.y + 0.17, z0 + 0.30)), Vector((0.14, hc.y + 0.30, z0 + 0.29))]
    hh.append(tube("plume", spline(plume, 5), resample([0.025, 0.055, 0.06, 0.02], 5), M("#f4f4f0"), segs=6))
    hh.append(tube("plume2", spline([p + Vector((0.035, 0.015, -0.04)) for p in plume], 4),
                   resample([0.02, 0.04, 0.045, 0.015], 4), M("#e03a3a"), segs=5))
    for o in hh:
        rot_about(o, hc, (-13, 0, 0))
    R.hero("hero_hat", hh, "head")

    def sash_fn(t, k, r, z):
        a = t * 360.0
        zc = 0.475 + 0.13 * math.cos(math.radians(a + 80))
        zz = zc + (k - 0.5) * 0.075
        return T.r(zz) + 0.017, zz
    sash = [shell("sash", [(0, 0)] * 2, 0, 360, 0.03, navy, segs=16, sc=(T.wx, T.sy), fn=sash_fn, inner=False)]
    sash.append(bead("medal", 0.038, T.surf(60, 0.385, 0.022), gold))
    R.hero("hero_sash", sash, "body")
    return R.finish(1.65)


def s6():
    """Machinist: flat cap, goggles, overalls with brass buttons, gloves."""
    R = Rig("char_s6")
    skin = M("#f0bf98")
    hairm = M("#b5562a")
    shirt = M("#f2ead8")
    denim = M("#4a6e9c")
    denim2 = M("#3c5a82")
    boot = M("#3e3a40")
    glove = M("#d8a850")
    brass = M("brass", 0.4, metal=0.4)
    capm = M("#727c8a")
    d = humanoid(R, skin, shirt, denim, boot, sleeve="rolled", hands=glove, hair=hairm, brow=hairm, waist=0.44,
                 mouth=False, hand_k=1.14)
    T, hc, hr = d.T, d.hc, d.hr
    # glove cuffs
    R.both("arm", shell("gcuff", [(0.062, 0.325), (0.07, 0.365)], 0, 360, 0.03, M("#b98a3a"), segs=8,
                        c=(d.sx, 0, 0), inner=False))
    # overalls: bib, straps, back panel, brass buttons, trouser cuffs
    def bib_fn(t, k, r, z):
        zz = 0.43 + 0.125 * k / 2
        return T.r(zz) + 0.013, zz
    R.add("body", shell("bib", [(0, 0)] * 3, -36, 36, 0.03, denim, segs=5, sc=(T.wx, T.sy), fn=bib_fn, inner=False))
    R.add("body", shell("pocket", [(T.r(0.47) + 0.022, 0.455), (T.r(0.52) + 0.022, 0.515)], -16, 16, 0.02, denim2,
                        segs=3, sc=(T.wx, T.sy), inner=False))
    R.add("body", shell("backbib", [(T.r(0.44) + 0.013, 0.43), (T.r(0.52) + 0.013, 0.525)], 150, 210, 0.03, denim,
                        segs=4, sc=(T.wx, T.sy), inner=False))
    for s in (1, -1):
        R.add("body", torso_strap(T, s * 0.08, 0.52, 0.021, denim, segs=5, zback=0.50))
        R.add("body", bead("btn", 0.024, T.at_x(s * 0.08, 0.53, True, 0.024), brass))
        R.add("body", bead("btn2", 0.018, T.surf(s * 62, 0.42, 0.01), brass))
    R.both("leg", torus("turnup", d.lr * 0.98, 0.016, (d.hx, 0, 0.105), denim2, segs=10, rsegs=4))
    # moustache
    for s in (1, -1):
        p = on(hc, hr, s * 10, -19, 1.0)[0]
        R.add("head", sphere("stache", 1, p, (0.052, 0.03, 0.026), hairm, rot=(0, s * 14, 0), segs=8, rings=5))
    # flat cap with goggles strapped on
    capc = hc + Vector((0, -0.02, 0.125))
    caprad = (0.19, 0.205, 0.068)
    cap = [sphere("cap", 1, capc, caprad, capm, segs=14, rings=8),
           sphere("bill", 1, (0, hc.y - 0.185, hc.z + 0.098), (0.125, 0.078, 0.017), M("#5a6472"), segs=10, rings=5),
           bead("capbtn", 0.022, capc + Vector((0, 0, 0.066)), M("#5a6472"))]
    lens = M("#9aeaff", 0.15, emit=0.35)
    for s in (1, -1):
        p, n = on(capc, caprad, s * 22, 40)
        n = (n + Vector((0, 0, 0.35))).normalized()
        cap.append(cyl_dir("goggle", p - n * 0.02, p + n * 0.03, 0.047, 0.044, brass, segs=8))
        cap.append(cyl_dir("lens", p + n * 0.03, p + n * 0.038, 0.034, 0.03, lens, segs=8))
    cap.append(torus("gstrap", 0.158, 0.013, capc + Vector((0, 0.012, 0.04)), M("#4a3626"), segs=12, rsegs=4,
                     scale=(1, 1.07, 1)))
    for o in cap:
        rot_about(o, hc, (5, 0, 0))
    R.add("head", cap)

    # hero: top hat (swallows the flat cap) + epaulettes
    black = M("#2a2830", 0.5)
    zb = hc.z + 0.098
    cy_ = capc.y
    hat = [lathe("brim", [(0, zb), (0.262, zb), (0.27, zb + 0.014), (0.262, zb + 0.028), (0, zb + 0.028)], (0, cy_, 0), black, segs=14),
           lathe("crown", [(0.218, zb + 0.02), (0.212, zb + 0.16), (0.232, zb + 0.30), (0, zb + 0.30)], (0, cy_, 0), black, segs=14),
           shell("band", [(0.222, zb + 0.03), (0.219, zb + 0.085)], 0, 360, 0.02, M("cloth_red"), segs=14, c=(0, cy_, 0), inner=False)]
    hat.append(box("buckle", (0.07, 0.02, 0.06), (0, cy_ - 0.222, zb + 0.058), brass))
    for o in hat:
        rot_about(o, hc, (5, 0, 0))
    R.hero("hero_tophat", hat, "head")
    gold = M("gold", 0.45, metal=0.4)
    ep = []
    for s in (1, -1):
        x = s * (d.sx + 0.008)
        ep.append(lathe("ep", [(0, 0.624), (0.085, 0.624), (0.08, 0.645), (0, 0.655)], (x, 0, 0), gold, segs=10))
        ep.append(shell("fringe", [(0.088, 0.578), (0.084, 0.626)], 0, 360, 0.02, M("#d8a030", 0.5), segs=10, c=(x, 0, 0), inner=False))
    R.hero("hero_epaulettes", ep, "body")
    return R.finish(1.65)


def s7():
    """Modern: hoodie, jeans, sneakers, short hair, headphones round the neck."""
    R = Rig("char_s7")
    skin = M("#a06a44")
    hairm = M("#2a2228")
    hood = M("#2fb6a6")
    hood2 = M("#218f86")
    jeans = M("#3d62b0")
    white = M("#f6f6f6")
    red = M("#e8503a")
    d = humanoid(R, skin, hood, jeans, white, sleeve="long", hair=hairm, brow=hairm, hair_off=(0, 0.03, 0.038),
                 hair_k=1.04, sole=red)
    T, hc, hr = d.T, d.hc, d.hr
    # hoodie hem, cuffs, pouch pocket, hood on the back, drawstrings
    R.add("body", torus("hem", T.r(0.37) + 0.004, 0.022, (0, 0, 0.368), hood2, segs=12, rsegs=4, scale=(T.wx, T.sy, 1)))
    R.both("arm", torus("cuff", d.ar * 0.96, 0.017, (d.sx, 0, 0.352), hood2, segs=10, rsegs=4))
    R.add("body", shell("pouch", [(T.r(0.40) + 0.014, 0.392), (T.r(0.47) + 0.014, 0.475)], -40, 40, 0.03, hood2,
                        segs=5, sc=(T.wx, T.sy), inner=False))
    R.add("body", sphere("hoodback", 1, (0, 0.118, 0.60), (0.14, 0.078, 0.088), hood, segs=10, rings=6))
    for s in (1, -1):
        a = T.at_x(s * 0.04, 0.60, True, 0.008)
        b = T.at_x(s * 0.045, 0.50, True, 0.01)
        R.add("body", capsule("string", a, b, 0.009, 0.009, white, segs=4, n=1), bead("aglet", 0.015, b, white))
    # jeans turn-ups and sneaker toe caps
    R.both("leg", torus("turnup", d.lr * 0.95, 0.015, (d.hx, 0, 0.10), M("#6f8fd0"), segs=10, rsegs=4),
           sphere("toe", 1, (d.hx, -0.118, 0.04), (0.058, 0.045, 0.04), red, segs=8, rings=5))
    # headphones resting round the neck
    hp = M("#ffcf3a")
    hpd = M("#3a3a44")
    for s in (1, -1):
        p = Vector((s * 0.108, -0.092, 0.612))
        n = Vector((s * 0.3, -0.8, 0.5)).normalized()
        R.add("body", cyl_dir("cup", p, p + n * 0.045, 0.06, 0.054, hp, segs=8),
              cyl_dir("pad", p + n * 0.045, p + n * 0.06, 0.044, 0.038, hpd, segs=8))
    band = [(0.108, -0.085, 0.62), (0.165, -0.01, 0.635), (0.135, 0.10, 0.648), (0, 0.15, 0.652),
            (-0.135, 0.10, 0.648), (-0.165, -0.01, 0.635), (-0.108, -0.085, 0.62)]
    R.add("body", tube("hpband", spline(band, 10), 0.018, hp, segs=5))
    # short hair with a flat-top quiff
    R.add("head", sphere("quiff", 1, hc + Vector((0, -0.045, 0.152)), (0.135, 0.115, 0.055), hairm, segs=10, rings=6))

    # hero: beret + medal vest
    ber = M("#b02a3c")
    bc = hc + Vector((0.02, -0.005, 0.168))
    beret = [sphere("beret", 1, bc, (0.215, 0.205, 0.07), ber, segs=14, rings=7),
             torus("bband", 0.165, 0.02, bc + Vector((-0.012, 0, -0.045)), M("#2a2228"), segs=12, rsegs=4),
             spike("stalk", bc + Vector((0, 0, 0.06)), bc + Vector((0.01, 0, 0.105)), 0.014, ber, segs=4),
             bead("badge", 0.032, bc + Vector((-0.1, -0.165, -0.012)), M("gold", 0.4, metal=0.4))]
    for o in beret:
        rot_about(o, hc, (0, 9, 0))
    R.hero("hero_beret", beret, "head")
    navy = M("#2c3e70")

    def vest_fn(t, k, r, z):
        zz = 0.385 + (0.61 - 0.385) * k / 3
        return T.r(zz) + 0.018, zz
    vest = [shell("vest", [(0, 0)] * 4, 9, 351, 0.03, navy, segs=14, sc=(T.wx, T.sy), fn=vest_fn, inner=False)]
    rib = ["#e03a3a", "#f6c83a", "#3a8ae8"]
    for i in range(3):
        az = 22 + i * 17
        vest.append(box("ribbon", (0.034, 0.016, 0.04), T.surf(az, 0.555, 0.024), M(rib[i]), rot=(0, 0, az)))
        vest.append(bead("medal", 0.022, T.surf(az, 0.515, 0.03), M("gold", 0.4, metal=0.4)))
    R.hero("hero_vest", vest, "body")
    return R.finish(1.70)


def s8():
    """Starborn: white space suit, glowing cyan visor, backpack unit."""
    R = Rig("char_s8")
    white = M("hull", 0.4)
    grey = M("hull_dark", 0.5)
    dgrey = M("#5a6676", 0.5)
    orange = M("#ff8a2a", 0.5)
    cy = M("neon_cyan", 0.3, emit=2.2)
    visor = M("#25c4ee", 0.15, emit=1.2)
    d = humanoid(R, white, white, white, grey, sleeve="long", hands=orange, head=False, wx=1.05, arm_r=1.12,
                 leg_r=1.1, sole=dgrey, hand_k=1.1, carry=(0, 0.25, 0.66))
    T, hc, hr = d.T, d.hc, d.hr
    # suit panels
    R.add("body", shell("chest", [(T.r(0.47) + 0.014, 0.465), (T.r(0.53) + 0.014, 0.53), (T.r(0.585) + 0.014, 0.588)],
                        -30, 30, 0.03, orange, segs=5, sc=(T.wx, T.sy), inner=False))
    R.add("body", box("light", (0.07, 0.02, 0.028), T.surf(0, 0.53, 0.02), cy))
    R.add("body", shell("belt", [(T.r(0.36) + 0.012, 0.35), (T.r(0.39) + 0.012, 0.392)], 0, 360, 0.03, grey, segs=12,
                        sc=(T.wx, T.sy), inner=False))
    R.add("body", box("buckle", (0.06, 0.02, 0.045), T.surf(0, 0.371, 0.016), cy))
    R.add("body", torus("collar", 0.125, 0.03, (0, 0, 0.642), grey, segs=12, rsegs=5, scale=(1, 0.95, 1)))
    # backpack unit
    by = T.r(0.5) * T.sy
    R.add("body", box("pack", (0.25, 0.115, 0.27), (0, by + 0.04, 0.50), grey, bev=0.03, bev_segs=1))
    R.add("body", box("packtop", (0.17, 0.08, 0.05), (0, by + 0.04, 0.645), white, bev=0.015, bev_segs=1))
    for s in (1, -1):
        R.add("body", box("vent", (0.05, 0.02, 0.13), (s * 0.06, by + 0.098, 0.49), cy))
    R.add("body", capsule("antenna", (0.095, by + 0.05, 0.62), (0.095, by + 0.05, 0.80), 0.008, 0.008, dgrey, segs=4, n=1),
          bead("anttip", 0.02, (0.095, by + 0.05, 0.81), M("#ff8a2a", 0.4, emit=1.5)))
    # arms: shoulder pads, wrist rings
    R.both("arm", sphere("pad", 1, (d.sx + 0.006, 0, 0.585), (0.078, 0.08, 0.058), orange, segs=10, rings=5),
           torus("wrist", d.ar * 0.97, 0.018, (d.sx, 0, 0.352), grey, segs=10, rsegs=4))
    # legs: knee pads, boot cuffs
    R.both("leg", sphere("knee", 1, (d.hx, -d.lr * 0.72, 0.21), (0.052, 0.04, 0.05), orange, segs=8, rings=5),
           torus("bootcuff", d.lr * 0.97, 0.02, (d.hx, 0, 0.105), orange, segs=10, rsegs=4))
    # helmet
    hrad = (0.205, 0.20, 0.192)
    H = [sphere("helmet", 1, hc, hrad, white, segs=16, rings=10)]
    vc = hc + Vector((0, -0.04, 0.004))
    vr = (0.176, 0.19, 0.124)
    H.append(sphere("visor", 1, vc, vr, visor, segs=14, rings=8))
    for s in (1, -1):
        p, n = on(vc, vr, s * 23, 6)
        look = (n + Vector((0, -1.3, 0))).normalized()
        H += eyeball("eye", vc + (p - vc) * 0.93, 0.045, look, wm=M("#ffffff", 0.3, emit=0.6))
        H.append(cyl_dir("earcap", (s * 0.19, hc.y + 0.01, hc.z), (s * 0.228, hc.y + 0.01, hc.z), 0.062, 0.05, grey, segs=8))
        H.append(bead("earlight", 0.024, (s * 0.23, hc.y + 0.01, hc.z), orange))
    H.append(capsule("ridge", hc + Vector((0, -0.10, 0.165)), hc + Vector((0, 0.13, 0.14)), 0.03, 0.03, orange, segs=6, n=1))
    R.add("head", H)

    # hero: golden shoulder fins
    gold = M("gold", 0.35, metal=0.5)
    fins = []
    for s in (1, -1):
        out = [(0.0, 0.0), (0.10, -0.035), (0.25, 0.20), (0.205, 0.235), (0.035, 0.105)]
        f = plate("fin", [(s * x, z) for (x, z) in out], 0.035, gold, bev=0.008)
        xform(f, (s * (d.sx - 0.035), 0.015, 0.625))
        rot_about(f, (s * d.sx, 0.015, 0.625), (0, 0, s * 22))
        fins.append(f)
        f2 = plate("fin2", [(s * x * 0.6, z * 0.6) for (x, z) in out], 0.03, M("#ffe9a0", 0.3, emit=0.8), bev=0.0)
        xform(f2, (s * (d.sx - 0.03), 0.075, 0.615))
        rot_about(f2, (s * d.sx, 0.075, 0.615), (0, 0, s * 38))
        fins.append(f2)
    R.hero("hero_fins", fins, "body")
    return R.finish(1.80)


def s9():
    """Synthetic: slender dark digital alien with a floating screen head."""
    R = Rig("char_s9")
    dark = M("synth", 0.45)
    dark2 = M("synth_light", 0.45)
    cy = M("neon_cyan", 0.3, emit=2.5)
    pk = M("neon_pink", 0.3, emit=2.5)
    tp = [(0, 0.355), (0.07, 0.36), (0.09, 0.41), (0.076, 0.50), (0.10, 0.60), (0.13, 0.68), (0.117, 0.735),
          (0.055, 0.762), (0, 0.767)]
    T = Torso(tp, 1.0, 0.72)
    B = [lathe("torso", tp, m=dark, segs=12, scale=(1, 0.72, 1)),
         sphere("pelvis", 1, (0, 0, 0.385), (0.10, 0.078, 0.06), dark2, segs=10, rings=6)]
    # glowing circuit lines
    B.append(sphere("core", 1, T.surf(0, 0.66, -0.012), (0.04, 0.022, 0.04), cy, segs=8, rings=5))
    B.append(tube("line", [T.surf(0, z, 0.003) for z in (0.61, 0.55, 0.48, 0.41)], 0.009, cy, segs=4))
    for s in (1, -1):
        B.append(tube("line", [T.surf(s * 22, 0.675, 0.003), T.surf(s * 50, 0.705, 0.003), T.surf(s * 80, 0.725, 0.003)],
                      0.009, cy, segs=4))
        B.append(tube("line", [T.surf(s * 30, 0.50, 0.003), T.surf(s * 55, 0.56, 0.003), T.surf(s * 60, 0.63, 0.003)],
                      0.008, pk, segs=4))
    B.append(tube("spine", [T.surf(180, z, 0.003) for z in (0.73, 0.64, 0.55, 0.46, 0.40)], 0.01, cy, segs=4))
    for z in (0.66, 0.56, 0.46):
        B.append(bead("node", 0.022, T.surf(180, z, 0.006), pk))
    B.append(torus("waist", T.r(0.50) + 0.004, 0.009, (0, 0, 0.50), cy, segs=12, rsegs=4, scale=(1, 0.72, 1)))
    B.append(torus("neckring", 0.05, 0.013, (0, 0, 0.775), pk, segs=10, rsegs=4))
    R.add("body", B)
    # slim arms
    sx = 0.168
    sh = Vector((sx, 0, 0.695))
    arm = [sphere("shoulder", 0.048, sh, m=dark2, segs=8, rings=5),
           capsule("arm", sh, (sx, 0, 0.40), 0.034, 0.027, dark, segs=8, n=2),
           torus("elbow", 0.032, 0.009, (sx, 0, 0.545), cy, segs=8, rsegs=4),
           torus("wristring", 0.029, 0.008, (sx, 0, 0.41), pk, segs=8, rsegs=4),
           box("armline", (0.012, 0.012, 0.10), (sx + 0.03, 0, 0.475), cy),
           sphere("hand", 1, (sx, 0, 0.365), (0.038, 0.042, 0.046), dark2, segs=8, rings=5)]
    R.both("arm", arm)
    # slim legs
    hx = 0.057
    hip = Vector((hx, 0, 0.385))
    leg = [capsule("leg", hip, (hx, 0, 0.07), 0.047, 0.031, dark, segs=8, n=2),
           torus("knee", 0.038, 0.01, (hx, 0, 0.22), cy, segs=8, rsegs=4),
           box("legline", (0.012, 0.012, 0.11), (hx + 0.036, 0, 0.14), cy),
           clampz(sphere("foot", 1, (hx, -0.03, 0.032), (0.044, 0.088, 0.046), dark2, segs=8, rings=6))]
    so = clampz(sphere("sole", 1, (hx, -0.03, 0.008), (0.05, 0.094, 0.02), cy, segs=8, rings=4))
    for v in so.data.vertices:
        v.co.z = min(v.co.z, 0.018)
    leg.append(so)
    R.both("leg", leg)
    # floating screen head
    hc = Vector((0, -0.005, 0.945))
    H = [box("case", (0.37, 0.15, 0.28), hc, dark, bev=0.05, bev_segs=2),
         box("screen", (0.30, 0.03, 0.21), hc + Vector((0, -0.066, 0)), M("#0d4250", 0.25, emit=0.7), bev=0.012, bev_segs=1)]
    glow = M("#dffcff", 0.3, emit=3.0)
    for s in (1, -1):
        H.append(sphere("eye", 1, hc + Vector((s * 0.075, -0.082, 0.018)), (0.05, 0.014, 0.062), glow, segs=10, rings=5))
        H.append(sphere("pupil", 1, hc + Vector((s * 0.068, -0.094, 0.012)), (0.024, 0.008, 0.032), M("#0a1a24", 0.2), segs=8, rings=4))
        H.append(sphere("earnode", 1, hc + Vector((s * 0.188, 0, 0)), (0.02, 0.045, 0.045), pk, segs=8, rings=5))
        a0 = hc + Vector((s * 0.10, 0, 0.13))
        H.append(capsule("prong", a0, a0 + Vector((s * 0.035, 0, 0.065)), 0.012, 0.009, dark2, segs=4, n=1))
        H.append(bead("prongtip", 0.02, a0 + Vector((s * 0.038, 0, 0.075)), cy))
    H.append(tube("smile", [hc + Vector((x, -0.084, -0.058 - 0.022 * (1 - (x / 0.05) ** 2))) for x in (-0.05, -0.025, 0, 0.025, 0.05)],
                  0.009, glow, segs=4))
    H.append(box("backline", (0.22, 0.012, 0.014), hc + Vector((0, 0.076, 0.05)), cy))
    H.append(box("backline2", (0.14, 0.012, 0.014), hc + Vector((0, 0.076, 0.0)), pk))
    H.append(box("backline3", (0.22, 0.012, 0.014), hc + Vector((0, 0.076, -0.05)), cy))
    R.add("head", H)
    R.j = dict(hip=(0, 0, 0.385), neck=(0, 0, 0.80), shL=sh, hipL=hip, hand=(-sx, -0.012, 0.36), carry=(0, 0.17, 0.70))

    # hero: orbiting crown ring
    gold = M("#ffd84a", 0.3, emit=2.0)
    cc = hc + Vector((0, 0, 0.215))
    crown = [torus("ring", 0.215, 0.014, cc, gold, segs=16, rsegs=4)]
    for i in range(6):
        a = math.radians(i * 60)
        p = cc + Vector((math.sin(a) * 0.215, -math.cos(a) * 0.215, 0.035))
        crown.append(bead("gem", 0.03, p, pk if i % 2 else cy, (0.8, 0.8, 1.9)))
    for o in crown:
        rot_about(o, cc, (10, 7, 0))
    R.hero("hero_crown", crown, "head")
    return R.finish(1.85)


def s10():
    """Lyra Kin: luminous robed being with a hood and glowing violet eyes."""
    R = Rig("char_s10")
    white = M("lyra_white", 0.7)
    cream = M("#efe2c6", 0.7)
    gold = M("lyra_gold", 0.45, metal=0.3)
    vio = M("lyra_violet", 0.3, emit=2.5)
    face = M("#2c2452", 0.6)
    # legs: two robe-covered columns
    hx = 0.09
    leg = [lathe("leg", [(0, 0), (0.104, 0), (0.107, 0.035), (0.092, 0.13), (0.082, 0.30), (0.07, 0.39), (0, 0.41)],
                 (hx, 0, 0), white, segs=10),
           shell("hem", [(0.111, 0.0), (0.112, 0.04)], 0, 360, 0.03, gold, segs=10, c=(hx, 0, 0), inner=False)]
    R.both("leg", leg)
    # robe body
    bp = [(0, 0.29), (0.16, 0.29), (0.186, 0.31), (0.17, 0.40), (0.152, 0.50), (0.155, 0.60), (0.158, 0.67),
          (0.10, 0.735), (0.04, 0.757), (0, 0.76)]
    T = Torso(bp, 1.0, 0.86)
    B = [lathe("robe", bp, m=white, segs=14, scale=(1, 0.86, 1))]
    B.append(torus("robehem", 0.183, 0.017, (0, 0, 0.308), gold, segs=14, rsegs=4, scale=(1, 0.86, 1)))

    def stole_fn(t, k, r, z):
        zz = 0.30 + (0.70 - 0.30) * k / 4
        return T.r(zz) + 0.01, zz
    B.append(shell("stole", [(0, 0)] * 5, -14, 14, 0.03, gold, segs=2, sc=(1, 0.86), fn=stole_fn, inner=False))
    B.append(torus("belt", T.r(0.50) + 0.004, 0.018, (0, 0, 0.50), cream, segs=14, rsegs=4, scale=(1, 0.86, 1)))
    B.append(sphere("gem", 1, T.surf(0, 0.61, 0.012), (0.032, 0.02, 0.04), vio, segs=8, rings=5))
    B.append(sphere("cowl", 1, (0, 0.015, 0.738), (0.155, 0.15, 0.05), cream, segs=12, rings=5))
    R.add("body", B)
    # arms in wide sleeves
    sx = 0.212
    sh = Vector((sx, 0, 0.675))
    arm = [lathe("sleeve", [(0, 0.728), (0.05, 0.712), (0.063, 0.66), (0.068, 0.52), (0.086, 0.375), (0.07, 0.385),
                            (0, 0.395)], (sx, 0, 0), white, segs=10),
           torus("cuff", 0.082, 0.013, (sx, 0, 0.378), gold, segs=10, rsegs=4),
           sphere("hand", 1, (sx, 0, 0.352), (0.042, 0.044, 0.048), M("#f3ebff", 0.4, emit=0.5), segs=8, rings=5)]
    R.both("arm", arm)
    # hooded head
    hc = Vector((0, -0.012, 0.885))
    fr = 0.15
    H = [sphere("face", fr, hc, m=face, segs=14, rings=9)]
    o = Vector((0, 0.05, -0.008))
    hr2 = 0.177
    H.append(sphere("hood", hr2, hc + o, m=white, segs=16, rings=10))
    dd = o.length
    xpl = (dd * dd + fr * fr - hr2 * hr2) / (2 * dd)
    rc = math.sqrt(fr * fr - xpl * xpl)
    oh = o.normalized()
    rimc = hc + oh * xpl
    ang = math.degrees(math.atan2(oh.y, -oh.z))
    H.append(torus("rim", rc + 0.004, 0.018, rimc, gold, rot=(ang, 0, 0), segs=16, rsegs=5))
    H.append(capsule("hoodtip", hc + Vector((0, 0.12, 0.10)), hc + Vector((0, 0.30, 0.03)), 0.09, 0.014, white, segs=8, n=2))
    for s in (1, -1):
        p, n = on(hc, (fr, fr, fr), s * 25, 6)
        look = (n + Vector((0, -1.3, 0))).normalized()
        H += eyeball("eye", hc + (p - hc) * 0.86, 0.052, look, pupil=0.55, wm=M("#e6d9ff", 0.3, emit=2.2),
                     pm=M("#6a3fe0", 0.3, emit=0.6))
    H.append(bead("mark", 0.018, on(hc, (fr, fr, fr), 0, 38, 1.0)[0], M("lyra_gold", 0.3, emit=1.5), (1, 0.6, 1.5)))
    R.add("head", H)
    R.j = dict(hip=(0, 0, 0.38), neck=(0, 0, 0.75), shL=sh, hipL=(hx, 0, 0.38), hand=(-sx, -0.012, 0.345),
               carry=(0, 0.22, 0.74))

    # hero: floating halo + shoulder mantle
    halo = [torus("halo", 0.165, 0.02, hc + Vector((0, 0.03, 0.27)), M("lyra_gold", 0.3, emit=2.5), rot=(-10, 0, 0),
                  segs=18, rsegs=5)]
    R.hero("hero_halo", halo, "head")
    SEG = 16

    def mantle_fn(t, k, r, z):
        i = int(round(t * SEG))
        if k == 0:
            return (0.305, 0.60) if i % 2 == 0 else (0.275, 0.655)
        return (r, z)
    mantle = [shell("mantle", [(0.3, 0.6), (0.235, 0.728), (0.10, 0.78)], 0, 360, 0.03, gold, segs=SEG, sc=(1, 0.84),
                    fn=mantle_fn, inner=False),
              torus("mcollar", 0.105, 0.022, (0, 0, 0.778), white, segs=12, rsegs=4, scale=(1, 0.86, 1))]
    for i in range(0, SEG, 2):
        a = math.radians(i * 360 / SEG)
        mantle.append(bead("mgem", 0.022, (math.sin(a) * 0.30, -math.cos(a) * 0.30 * 0.84, 0.612), vio))
    R.hero("hero_mantle", mantle, "body")
    return R.finish(1.95)


def build_all():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


# ----------------------------------------------------------- validation --
def _base(n):
    """Blender suffixes duplicate object names with .001, .002 ..."""
    return re.sub(r"\.\d{3}$", "", n)


def _walk(o):
    yield o
    for c in o.children:
        yield from _walk(c)


def _wpos(o):
    w = Vector((0, 0, 0))
    while o is not None:
        w += Vector(o.location)
        o = o.parent
    return w


def check(verbose=False):
    """Verify the biped contract and print the size table (standing size is
    measured without the tail and the hero accessories)."""
    ok = True
    print("[chars] %-9s %6s %6s %6s %6s  %s" % ("id", "height", "width", "depth", "tris", "extra nodes"))
    for r in models():
        kids = {_base(c.name): c for c in r.children}
        body = kids.get("body")
        errs = []
        if sorted(kids) != ["body", "legL", "legR"]:
            errs.append("root children %s" % sorted(kids))
        bk = {_base(c.name): c for c in body.children} if body else {}
        for n in ("head", "armL", "armR", "carry"):
            if n not in bk:
                errs.append("missing body/" + n)
        for n, c in bk.items():
            if n not in ("head", "armL", "armR", "carry", "tail") and not n.startswith("hero_"):
                errs.append("unexpected body/" + n)
        hk = {_base(c.name): c for c in bk["head"].children} if "head" in bk else {}
        ak = {_base(c.name): c for c in bk["armR"].children} if "armR" in bk else {}
        if list(ak) != ["handR"] or ak["handR"].type != "EMPTY":
            errs.append("handR")
        if bk.get("carry") is None or bk["carry"].type != "EMPTY":
            errs.append("carry")
        heroes = sorted([n for n in bk if n.startswith("hero_")] + [n for n in hk if n.startswith("hero_")])
        if not heroes:
            errs.append("no hero_*")
        for o in _walk(r):
            if tuple(o.rotation_euler) != (0, 0, 0) or tuple(o.scale) != (1, 1, 1):
                errs.append("transform on " + o.name)
        if body and "armL" in bk and not (_wpos(bk["armL"]).x > 0 > _wpos(bk["armR"]).x):
            errs.append("armL must be on +X")
        lo = Vector((1e9, 1e9, 1e9))
        hi = -lo
        for o in _walk(r):
            nm = _base(o.name)
            if o.type != "MESH" or nm == "tail" or nm.startswith("hero_"):
                continue
            w = _wpos(o)
            for v in o.data.vertices:
                q = v.co + w
                lo = Vector((min(lo.x, q.x), min(lo.y, q.y), min(lo.z, q.z)))
                hi = Vector((max(hi.x, q.x), max(hi.y, q.y), max(hi.z, q.z)))
        nt = model_tris(r)
        if abs(lo.z) > 1e-3:
            errs.append("feet at z=%.3f" % lo.z)
        if nt > 3500:
            errs.append("tris %d > 3500" % nt)
        extra = (["tail"] if "tail" in bk else []) + heroes
        print("[chars] %-9s %6.3f %6.2f %6.2f %6d  %s%s" % (
            r.name, hi.z - lo.z, hi.x - lo.x, hi.y - lo.y, nt, ",".join(extra),
            ("   !! " + "; ".join(errs)) if errs else ""))
        if verbose or nt > 3500:
            print("[chars]    " + "  ".join("%s=%d" % (_base(o.name), tris(o)) for o in _walk(r) if o.type == "MESH"))
        ok = ok and not errs
    return ok


def set_heroes(visible):
    for o in bpy.data.objects:
        if _base(o.name).startswith("hero_"):
            o.hide_render = not visible


if __name__ == "__main__":
    out = sys.argv[-1]
    build_all()
    check(verbose=bool(os.environ.get("WO_VERBOSE")))
    if len(sys.argv) > 1 and os.path.isdir(out):
        ids = [r.name for r in models()]
        A, B = ids[:5], ids[5:]
        RES = (2000, 760)
        close = os.environ.get("WO_CLOSE")
        if close:
            # optional close-ups while iterating: WO_CLOSE="1,2,3" [WO_SPIN=..] [WO_HERO=0]
            grp = ["char_s" + x for x in close.split(",")]
            set_heroes(os.environ.get("WO_HERO", "1") != "0")
            preview(os.path.join(out, "close_%s.png" % os.environ.get("WO_TAG", close.replace(",", "_"))), grp,
                    cols=len(grp), res=(780 * len(grp), 1270) if len(grp) < 3 else (1560, 900), spin=float(os.environ.get("WO_SPIN", -35)),
                    angle=float(os.environ.get("WO_ANGLE", 32)))
            set_heroes(True)
        else:
            for tag, grp in (("a", A), ("b", B)):
                set_heroes(False)
                preview(os.path.join(out, "chars_%s_base.png" % tag), grp, cols=5, res=RES)
            set_heroes(True)
            for tag, grp in (("a", A), ("b", B)):
                preview(os.path.join(out, "chars_%s_hero.png" % tag), grp, cols=5, res=RES)
                preview(os.path.join(out, "chars_%s_back.png" % tag), grp, cols=5, res=RES, spin=145)
    dst = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models", "chars.glb"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    export_pack(dst)
