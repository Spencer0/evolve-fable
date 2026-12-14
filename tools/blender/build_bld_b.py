"""Wild Origins — pack `bld_b`: buildings of ages 6-7.

Age 6 industrial (brick, iron, slate, brass, warm arched windows, smokestacks)
and age 7 modern (concrete, glass, steel, bright accents, antennas).

Run:  python3 tools/blender/build_bld_b.py <preview_dir>
Env:  WO_ONLY=id,id,...  build + preview only those models (no export)
      WO_SPIN=<deg>      preview turntable angle (default -35)
"""
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wo import *  # noqa: E402,F401

reset()

OUT_DIR = sys.argv[-1]
REPO = os.path.dirname(os.path.dirname(HERE))
ONLY = [s for s in os.environ.get("WO_ONLY", "").split(",") if s]
SPIN = float(os.environ.get("WO_SPIN", "-35"))

# ------------------------------------------------------------- materials --
# age 6
BRICK = mat("brick")
BRICK_D = mat("#a2472f")
BRICK_L = mat("#d6714e")
BRICK_O = mat("#b9763f")          # ochre-brown brick for variety
TRIM = mat("#f0e3c6")             # cream sandstone trim
SAND = mat("#ecdbb2")
SAND_D = mat("#cdb788")
PLASTER = mat("plaster")
STONE = mat("stone")
STONE_L = mat("stone_light")
STONE_D = mat("stone_dark")
SETTS = mat("#bdb4a4")
GRAVEL = mat("#8f8678")
SLATE = mat("slate")
SLATE_D = mat("#465060")
SLATE_L = mat("#73808e")
IRON = mat("#4c525c", 0.6)
IRON_D = mat("#30343c", 0.6)
IRON_G = mat("#2f6e5a", 0.6)      # painted iron green
BRASS = mat("brass", 0.4)
GOLD = mat("gold", 0.4)
COPPER_G = mat("#5ec9a4")
COPPER_GD = mat("#3fa888")
POT = mat("#d87a48")
WOOD = mat("wood")
WOOD_D = mat("wood_dark")
WOOD_L = mat("wood_light")
DOOR = mat("#6a4028")
DOOR_G = mat("#2f6e5a")
DOOR_B = mat("#3a5fae")
BLACK = mat("black")
COAL = mat("coal", 0.5)
GLOW_W = mat("#ffc74a", 0.4, emit=1.3)     # warm gas-lit window
GLOW_L = mat("#fff0a8", 0.4, emit=3.0)     # lamp
RED = mat("paint_red")
BLUE = mat("paint_blue")
YELLOW = mat("paint_yellow")
GREEN = mat("paint_green")
LEAF = mat("leaf")
LEAF_D = mat("leaf_dark")
LEAF_L = mat("leaf_light")
BARK = mat("bark")
DIRT = mat("dirt")
MUD = mat("mud")
# age 7
CONC = mat("#c4c9ce")
CONC_D = mat("#969ca6")
CONC_L = mat("#dde1e5")
WHITE = mat("#f6f7f8")
STEEL = mat("steel", 0.5)
STEEL_D = mat("#6a7480", 0.5)
ASPH = mat("asphalt")
GLASS = mat("#8fdcf4", 0.2, emit=0.55)
GLASS_D = mat("#58b4e0", 0.2, emit=0.4)
GLASS_W = mat("#d8f4fb", 0.2, emit=0.7)
ORANGE = mat("#ff8a2a")
TEAL = mat("#22b8a8")
MAGENTA = mat("#e0408a")
OLIVE = mat("#6b7a45")
OLIVE_D = mat("#4f5c34")
TYRE = mat("#26262c", 0.9)
RED_GLOW = mat("#ff3a30", 0.4, emit=3.0)
CARD = mat("#d8b078")


# --------------------------------------------------------------- helpers --
def flat(x):
    out = []

    def rec(v):
        if v is None:
            return
        if isinstance(v, (list, tuple)):
            for i in v:
                rec(i)
        else:
            out.append(v)
    rec(x)
    return out


def tf(objs, M):
    for o in flat(objs):
        o.data.transform(M)
        o.data.update()
    return objs


def mv(objs, x=0.0, y=0.0, z=0.0):
    return tf(objs, Matrix.Translation((x, y, z)))


def rz(objs, deg, about=(0.0, 0.0)):
    T = Matrix.Translation((about[0], about[1], 0))
    return tf(objs, T @ Matrix.Rotation(math.radians(deg), 4, "Z") @ T.inverted())


def place(objs, side, pos, plane):
    """Move wall details modelled in local space (x across the wall, wall
    plane at y=0, outward = -y) onto a wall. side f/b: wall at y=plane,
    pos = x. side r/l: wall at x=plane, pos = y."""
    if side == "f":
        M = Matrix.Translation((pos, plane, 0))
    elif side == "b":
        M = Matrix.Translation((pos, plane, 0)) @ Matrix.Rotation(math.pi, 4, "Z")
    elif side == "r":
        M = Matrix.Translation((plane, pos, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
    else:
        M = Matrix.Translation((plane, pos, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z")
    return tf(objs, M)


def bz(w, d, h, x=0.0, y=0.0, z=0.0, m=None, bev=0.0, segs=2, rot=(0, 0, 0)):
    """Box w(x) * d(y) * h(z) whose base centre sits at (x, y, z)."""
    return box("b", (w, d, h), (x, y, z + h / 2), m, rot=rot, bev=bev, bev_segs=segs)


def tbox(w0, d0, w1, d1, h, x=0.0, y=0.0, z=0.0, m=None):
    """Tapered box: bottom w0*d0, top w1*d1."""
    v = []
    for (w, d, zz) in ((w0, d0, 0), (w1, d1, h)):
        v += [(x - w / 2, y - d / 2, z + zz), (x + w / 2, y - d / 2, z + zz),
              (x + w / 2, y + d / 2, z + zz), (x - w / 2, y + d / 2, z + zz)]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return poly("tb", v, f, m)


def beam(p0, p1, w=0.1, m=None, d=None):
    """Square bar from p0 to p1; w = horizontal width, d = depth."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    v = p1 - p0
    L = v.length
    zc = v.normalized()
    xc = zc.cross(Vector((0, 0, 1)))
    if xc.length < 1e-4:
        xc = Vector((1, 0, 0))
    xc.normalize()
    yc = zc.cross(xc)
    ob = box("beam", (w, d or w, L), (0, 0, 0), m)
    R = Matrix((xc, yc, zc)).transposed().to_4x4()
    ob.data.transform(Matrix.Translation((p0 + p1) / 2) @ R)
    ob.data.update()
    return ob


def extrude(profile, length, m, axis="y", smooth=False):
    """Extrude a polygon [(a, z), ...]. axis 'y': a = x, runs along y;
    axis 'x': a = y, runs along x. Centred on the extrusion axis."""
    n = len(profile)
    v = []
    for s in (-length / 2, length / 2):
        for (a, zz) in profile:
            v.append((a, s, zz) if axis == "y" else (s, a, zz))
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    return poly("ex", v, f, m, smooth)


def archp(w, h, depth, x, y, z, m, segs=5, back=False):
    """Arch-topped slab facing -Y: front face at y, back at y+depth, bottom
    at z, total height h (semicircular top of radius w/2)."""
    r = w / 2
    hs = max(h - r, 0.0)
    prof = [(-r, 0), (r, 0)]
    for i in range(segs + 1):
        a = math.pi * i / segs
        prof.append((r * math.cos(a), hs + r * math.sin(a)))
    n = len(prof)
    v = [(x + px, y, z + pz) for (px, pz) in prof] + [(x + px, y + depth, z + pz) for (px, pz) in prof]
    f = [tuple(range(n))]
    if back:
        f.append(tuple(range(2 * n - 1, n - 1, -1)))
    for i in range(n):
        j = (i + 1) % n
        f.append((j, i, n + i, n + j))
    return poly("arch", v, f, m)


def vault(length, span, rise, x=0.0, y=0.0, z=0.0, m=None, segs=8, axis="y"):
    """Barrel vault (half ellipse) of `span` across, running `length` along axis."""
    prof = [(span / 2 * math.cos(math.pi * i / segs), rise * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
    ob = extrude(prof, length, m, "y", smooth=True)
    if axis == "x":
        rz(ob, 90)
    return mv(ob, x, y, z)


def gable_roof(w, d, h, x=0.0, y=0.0, z=0.0, m=None, over=0.3, th=0.2, axis="y", cap=None):
    """Two chunky slabs + ridge cap. Ridge along `axis`; w = span, d = length."""
    L0 = math.hypot(w / 2, h)
    k = 1 + over / (w / 2)
    a = math.degrees(math.atan2(h, w / 2))
    nx, nz = h / L0, (w / 2) / L0
    o = []
    for s in (1, -1):
        ex, ez = s * (w / 2) * k, h - h * k
        cx, cz = ex / 2 + s * nx * th / 2, (h + ez) / 2 + nz * th / 2
        o.append(box("roof", (L0 * k + 0.02, d + 2 * over, th), (cx, 0, cz), m, rot=(0, s * a, 0)))
    o.append(bz(2 * nx * th + 0.22, d + 2 * over + 0.08, nz * th + 0.1, 0, 0, h - 0.02, cap or m))
    if axis == "x":
        rz(o, 90)
    return mv(o, x, y, z)


def gable_fill(w, d, h, x=0.0, y=0.0, z=0.0, m=None, axis="y"):
    return prism("gf", w, d, h, (x, y, z), m, rot=(0, 0, 90 if axis == "x" else 0))


def steps(w, n, x, y_back, z, rise=0.15, run=0.3, m=None):
    """n steps descending toward -Y from y_back."""
    return [bz(w, run * (n - i), rise, x, y_back - run * (n - i) / 2, z + i * rise, m) for i in range(n)]


def column(x, y, z, h, r=0.25, m=None, segs=8):
    return [bz(r * 2.7, r * 2.7, h * 0.07, x, y, z, m),
            cyl("col", r, h * 0.86, (x, y, z + h * 0.07), m, segs=segs, r2=r * 0.86),
            bz(r * 2.6, r * 2.6, h * 0.07, x, y, z + h * 0.93, m)]


def win(side, pos, z, w, h, plane, glow=None, frame=None, arch=False, bars=None, sill=False, out=0.05):
    """Glowing window on a wall (see place()). z = bottom of the pane."""
    glow = glow or GLOW_W
    frame = frame or TRIM
    fr = 0.09
    o = []
    if bars is None:
        bars = w >= 0.55 and h >= 0.8
    if arch:
        o.append(archp(w + 2 * fr, h + fr, out, 0, -out, z, frame))
        o.append(archp(w, h, out + 0.04, 0, -out - 0.04, z, glow))
    else:
        o.append(bz(w + 2 * fr, out, h + 2 * fr, 0, -out / 2, z - fr, frame))
        o.append(bz(w, out + 0.04, h, 0, -(out + 0.04) / 2, z, glow))
    if bars:
        hb = (h - w / 2) if arch else h * 0.5
        o.append(bz(0.06, 0.03, h - 0.02, 0, -out - 0.05, z, frame))
        o.append(bz(w, 0.03, 0.06, 0, -out - 0.05, z + hb - 0.03, frame))
    if sill:
        o.append(bz(w + 0.3, 0.16, 0.09, 0, -0.08, z - 0.09 - (0 if arch else fr), frame))
    return place(o, side, pos, plane)


def doorp(side, pos, z, w, h, plane, m=None, frame=None, arch=True, split=True, fan=None, out=0.06):
    """Door on a wall. `fan` = glow material for an arched fanlight."""
    m = m or DOOR
    frame = frame or TRIM
    fr = 0.12
    o = []
    if arch:
        o.append(archp(w + 2 * fr, h + fr, out, 0, -out, z, frame))
        o.append(archp(w, h, out + 0.04, 0, -out - 0.04, z, fan or m))
        if fan:
            o.append(bz(w, out + 0.06, h - w / 2 - 0.05, 0, -(out + 0.06) / 2, z, m))
    else:
        o.append(bz(w + 2 * fr, out, h + fr, 0, -out / 2, z, frame))
        o.append(bz(w, out + 0.04, h, 0, -(out + 0.04) / 2, z, m))
    hh = (h - w / 2) if arch else h
    if split:
        o.append(bz(0.05, 0.03, hh, 0, -out - 0.07, z, IRON_D))
        for s in (-1, 1):
            o.append(bz(0.07, 0.05, 0.07, s * 0.12, -out - 0.08, z + hh * 0.5, BRASS))
    return place(o, side, pos, plane)


def clock(r, cz, face=None, rim=None):
    """Clock facing -Y, wall plane at y=0, centre height cz (use place())."""
    o = [cyl("ck", r * 1.14, 0.08, (0, 0, cz), rim or BRASS, rot=(90, 0, 0), segs=14),
         cyl("ck", r, 0.12, (0, 0, cz), face or WHITE, rot=(90, 0, 0), segs=14)]
    for ang, ln, wd in ((-55, 0.5, 0.13), (60, 0.78, 0.09)):
        a = math.radians(ang)
        o.append(box("hand", (r * wd, 0.04, r * ln), (math.sin(a) * r * ln / 2, -0.14, cz + math.cos(a) * r * ln / 2),
                     IRON_D, rot=(0, ang, 0)))
    o.append(cyl("ck", r * 0.1, 0.18, (0, 0, cz), IRON_D, rot=(90, 0, 0), segs=6))
    return o


def flag(x, y, z, h, color, fw=0.9, fh=0.55, pole=None, r=0.045, d=1):
    """Pole from z up h, with a wavy flag flying toward +X (d=1) or -X."""
    o = [cyl("pole", r, h, (x, y, z), pole or STEEL, segs=6),
         sphere("knob", r * 2.0, (x, y, z + h), m=GOLD, segs=6, rings=4)]
    wave = [0.0, 0.07, -0.05, 0.05]
    t = 0.025
    v = []
    for i, wv in enumerate(wave):
        px = x + d * fw * i / 3
        for (dy, zz) in ((-t, 0), (-t, fh), (t, fh), (t, 0)):
            v.append((px, y + wv + dy, z + h - 0.08 - fh + zz))
    f = []
    for i in range(3):
        a, b = i * 4, (i + 1) * 4
        f += [(a, b, b + 1, a + 1), (a + 3, a + 2, b + 2, b + 3), (a + 1, b + 1, b + 2, a + 2), (a, a + 3, b + 3, b)]
    f += [(12, 15, 14, 13)]
    o.append(poly("flag", v, f, color if not isinstance(color, str) else mat(color)))
    return o


def gaslamp(x, y, z, h=2.3, m=None):
    m = m or IRON_D
    return [cyl("lp", 0.14, 0.25, (x, y, z), m, segs=6, r2=0.09),
            cyl("lp", 0.055, h - 0.5, (x, y, z + 0.2), m, segs=6),
            cyl("lp", 0.13, 0.3, (x, y, z + h - 0.38), GLOW_L, segs=4, r2=0.2, rot=(0, 0, 45)),
            cyl("lp", 0.24, 0.14, (x, y, z + h - 0.08), m, segs=4, r2=0.03, rot=(0, 0, 45))]


def crate(x, y, z, s=0.6, m=None, band=None):
    m = m or WOOD_L
    return [bz(s, s, s, x, y, z, m),
            bz(s + 0.04, s + 0.04, s * 0.14, x, y, z + s * 0.12, band or WOOD),
            bz(s + 0.04, s + 0.04, s * 0.14, x, y, z + s * 0.74, band or WOOD)]


def barrel(x, y, z, r=0.26, h=0.62, m=None, hoop=None):
    m = m or WOOD
    return [lathe("brl", [(0, 0), (r * 0.8, 0), (r, h * 0.5), (r * 0.8, h), (0, h)], (x, y, z), m, segs=8),
            cyl("hoop", r * 0.93, h * 0.08, (x, y, z + h * 0.2), hoop or IRON_D, segs=8, caps=False),
            cyl("hoop", r * 0.93, h * 0.08, (x, y, z + h * 0.72), hoop or IRON_D, segs=8, caps=False)]


def tree(x, y, z, s=1.0, seed=1):
    return [cyl("tr", 0.1 * s, 0.9 * s, (x, y, z), BARK, segs=6, r2=0.07 * s),
            blob("lf", 0.62 * s, (x, y, z + 1.25 * s), (1, 1, 0.95), LEAF, seed=seed, amount=0.16),
            blob("lf", 0.36 * s, (x + 0.2 * s, y - 0.2 * s, z + 1.62 * s), 1, LEAF_L, seed=seed + 3, amount=0.16, sub=1)]


def smokestack(x, y, z, h, r0, r1, m=None, band=None, segs=12, rim=None):
    m = m or BRICK
    band = band or TRIM
    o = [cyl("stk", r0, h, (x, y, z), m, segs=segs, r2=r1)]
    for t in (0.72, 0.9):
        rr = r0 + (r1 - r0) * t
        o.append(cyl("bnd", rr + 0.035, h * 0.035, (x, y, z + h * t), band, segs=segs, r2=rr + 0.03))
    o.append(cyl("rim", r1 + 0.07, h * 0.03 + 0.06, (x, y, z + h - 0.02), rim or BRICK_D, segs=segs))
    o.append(cyl("soot", r1 * 0.78, 0.03, (x, y, z + h * 1.03 + 0.02), BLACK, segs=segs))
    return o


def gear(r, n=10, th=0.22, m=None, cz=0.0):
    """Cog facing -Y with its back on the plane y=0, centred at height cz."""
    m = m or BRASS
    o = [cyl("cog", r * 0.84, th, (0, 0, cz), m, rot=(90, 0, 0), segs=16)]
    for i in range(n):
        a = 360.0 / n * i
        ar = math.radians(a)
        o.append(box("tooth", (r * 0.3, th, r * 0.36), (math.sin(ar) * r * 0.86, -th / 2, cz + math.cos(ar) * r * 0.86),
                     m, rot=(0, a, 0)))
    o.append(cyl("cog", r * 0.56, th + 0.03, (0, 0, cz), IRON_D, rot=(90, 0, 0), segs=14))
    for a in (0, 60, 120):
        o.append(box("spoke", (r * 0.16, th + 0.07, r * 1.2), (0, -(th + 0.07) / 2, cz), m, rot=(0, a, 0)))
    o.append(cyl("cog", r * 0.22, th + 0.12, (0, 0, cz), m, rot=(90, 0, 0), segs=8))
    return o


def dish(r, loc, rot=(0, 0, 0), m=None, segs=12):
    """Parabolic dish opening toward +Z before `rot`; vertex at loc."""
    prof = [(0, -0.05 * r), (r * 0.42, 0.0), (r * 0.76, 0.14 * r), (r, 0.36 * r), (r * 0.96, 0.39 * r),
            (r * 0.7, 0.2 * r), (r * 0.36, 0.08 * r), (0, 0.04 * r)]
    return lathe("dish", prof, loc, m or WHITE, rot=rot, segs=segs)


def heap(r, loc, scale, m, seed=0, sub=2, smooth=True, amount=0.2):
    """Lumpy mound with a flat bottom at loc.z."""
    ob = blob("heap", r, loc, scale, m, seed=seed, amount=amount, sub=sub, smooth=smooth)
    for v in ob.data.vertices:
        if v.co.z < loc[2]:
            v.co.z = loc[2]
    ob.data.update()
    return ob


class Bld:
    def __init__(self, id):
        self.id = id
        self.parts = []
        self.extras = []

    def part(self, name, objs, pv=None):
        ob = join(flat(objs), "p%02d_%s" % (len(self.parts), name))
        ob.name = "p%02d_%s" % (len(self.parts), name)
        if pv is None:
            pivot_base(ob)
        else:
            pivot(ob, pv)
        self.parts.append(ob)
        return ob

    def mark(self, name, loc):
        self.extras.append(empty(name, loc))

    def done(self):
        return model(self.id, self.parts + self.extras)


# =================================================================== AGE 6
def cityhall():
    b = Bld("bld_cityhall")
    # plinth, front steps, gas lamps
    o = [bz(10.4, 8.2, 0.5, 0, 0.3, 0, STONE_L, bev=0.06)]
    o += steps(4.8, 3, 0, -3.8, 0, rise=0.167, run=0.45, m=TRIM)
    o += [bz(0.5, 1.4, 0.7, s * 2.7, -4.5, 0, STONE) for s in (-1, 1)]
    o += [gaslamp(s * 2.7, -4.5, 0.7, 2.0) for s in (-1, 1)]
    b.part("plinth", o)
    # brick wings
    o = [bz(9.8, 6.0, 4.4, 0, 1.0, 0.5, BRICK, bev=0.05),
         bz(9.9, 6.1, 0.4, 0, 1.0, 0.5, TRIM),
         bz(9.9, 6.1, 0.16, 0, 1.0, 2.78, TRIM)]
    for x in (-4.05, -2.8, 2.8, 4.05):
        o += win("f", x, 1.25, 0.7, 1.25, -2.0, arch=True)
        o += win("f", x, 3.15, 0.7, 1.3, -2.0, arch=True)
    for y in (-0.6, 1.0, 2.6):
        for sd, pl in (("r", 4.9), ("l", -4.9)):
            o += win(sd, y, 1.25, 0.7, 1.25, pl, arch=True)
            o += win(sd, y, 3.15, 0.7, 1.3, pl, arch=True)
    for x in (-3.6, -1.2, 1.2, 3.6):
        o += win("b", x, 1.3, 0.7, 1.1, 4.0)
        o += win("b", x, 3.2, 0.7, 1.1, 4.0)
    b.part("wings", o)
    # central pavilion
    o = [bz(3.6, 3.2, 6.3, 0, -0.9, 0.5, BRICK, bev=0.05),
         bz(3.8, 3.4, 0.25, 0, -0.9, 6.6, TRIM)]
    o += [bz(0.36, 0.14, 6.05, s * 1.62, -2.52, 0.5, TRIM) for s in (-1, 1)]
    o += doorp("f", 0, 0.5, 1.4, 2.7, -2.5, m=DOOR, fan=GLOW_W)
    o += [cyl("rw", 0.66, 0.07, (0, -2.5, 5.95), TRIM, rot=(90, 0, 0), segs=12),
          cyl("rw", 0.52, 0.11, (0, -2.5, 5.95), GLOW_W, rot=(90, 0, 0), segs=12)]
    b.part("pavilion", o)
    # portico
    o = []
    for x in (-1.95, -0.9, 0.9, 1.95):
        o += column(x, -3.3, 0.5, 3.5, 0.27, TRIM)
    o += [bz(4.7, 1.3, 0.4, 0, -3.05, 4.0, TRIM),
          prism("ped", 4.7, 1.3, 1.1, (0, -3.05, 4.4), TRIM),
          cyl("emb", 0.3, 0.08, (0, -3.7, 4.82), BRASS, rot=(90, 0, 0), segs=10)]
    b.part("portico", o)
    # slate roof with chimneys
    o = [bz(10.2, 6.4, 0.3, 0, 1.0, 4.9, TRIM),
         pyramid("roof", 10.0, 6.2, 1.5, (0, 1.0, 5.2), SLATE, top=0.4),
         bz(4.2, 2.7, 0.12, 0, 1.0, 6.7, SLATE_D)]
    for s in (-1, 1):
        o += [bz(0.7, 0.7, 2.1, s * 3.5, 1.0, 5.3, BRICK_D), bz(0.86, 0.86, 0.14, s * 3.5, 1.0, 7.4, TRIM)]
    b.part("roof", o)
    # clock tower
    o = [bz(2.6, 2.6, 3.1, 0, -0.9, 6.8, BRICK, bev=0.04)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            o.append(bz(0.3, 0.3, 3.1, sx * 1.2, -0.9 + sy * 1.2, 6.8, TRIM))
    o += place(clock(0.82, 8.55), "f", 0, -2.2)
    o += place(clock(0.82, 8.55), "b", 0, 0.4)
    o += place(clock(0.82, 8.55), "r", -0.9, 1.3)
    o += place(clock(0.82, 8.55), "l", -0.9, -1.3)
    o.append(bz(3.0, 3.0, 0.3, 0, -0.9, 9.9, TRIM))
    b.part("tower", o)
    # spire
    o = [pyramid("sp", 2.9, 2.9, 0.5, (0, -0.9, 10.2), SLATE_D, top=0.72),
         pyramid("sp", 2.05, 2.05, 1.35, (0, -0.9, 10.7), SLATE),
         sphere("ball", 0.16, (0, -0.9, 12.05), m=GOLD, segs=8, rings=5)]
    b.part("spire", o)
    b.part("flag", flag(0, -0.9, 12.0, 1.0, RED, fw=1.0, fh=0.6, pole=BRASS))
    b.mark("door", (0, -5.6, 0))
    return b.done()


def tenement():
    b = Bld("bld_tenement")
    houses = [(-1.25, BRICK, DOOR_G), (1.25, BRICK_O, DOOR_B)]
    y0, y1, yc, D = -1.7, 2.1, 0.2, 3.8
    o = [bz(5.2, 4.1, 0.35, 0, yc, 0, STONE, bev=0.04)]
    for hx, _, _ in houses:
        o += steps(0.95, 2, hx - 0.6, y0 - 0.15, 0, rise=0.17, run=0.3, m=STONE_L)
    b.part("base", o)
    FH = 1.75
    for fi, z in enumerate((0.35, 2.1, 3.85)):
        o = []
        for hx, br, dc in houses:
            o.append(bz(2.5, D, FH, hx, yc, z, br, bev=0.03))
            o.append(bz(2.56, D + 0.06, 0.12, hx, yc, z + FH - 0.12, TRIM))
            if fi == 0:
                o += doorp("f", hx - 0.6, z, 0.72, 1.4, y0, m=dc, fan=GLOW_W, split=False)
                o += win("f", hx + 0.55, z + 0.5, 0.72, 0.95, y0, bars=True, sill=True)
            else:
                for wx in (-0.6, 0.55):
                    o += win("f", hx + wx, z + 0.42, 0.64, 1.0, y0, arch=(fi == 2), sill=True)
                    if fi == 1:
                        o += [bz(0.8, 0.2, 0.17, hx + wx, y0 - 0.2, z + 0.2, LEAF_D),
                              bz(0.14, 0.14, 0.12, hx + wx - 0.2, y0 - 0.22, z + 0.35, RED),
                              bz(0.14, 0.14, 0.12, hx + wx + 0.18, y0 - 0.2, z + 0.35, YELLOW)]
            for wx in (-0.6, 0.6):
                o += win("b", hx + wx, z + 0.45, 0.6, 0.9, y1)
        o += win("r", yc, z + 0.45, 0.6, 0.9, 2.5)
        o += win("l", yc, z + 0.45, 0.6, 0.9, -2.5)
        b.part("floor%d" % (fi + 1), o)
    # mansard roof with dormers
    o = [bz(5.2, 4.0, 0.22, 0, yc, 5.6, TRIM),
         pyramid("man", 5.1, 3.9, 1.0, (0, yc, 5.82), SLATE, top=0.78),
         bz(4.1, 3.15, 0.1, 0, yc, 6.82, SLATE_D)]
    for hx, _, _ in houses:
        o += [bz(0.85, 0.6, 0.7, hx, -1.42, 5.85, TRIM),
              prism("dr", 0.95, 0.7, 0.32, (hx, -1.42, 6.55), SLATE_D)]
        o += win("f", hx, 6.0, 0.45, 0.42, -1.72, frame=SLATE_D)
    b.part("roof", o)
    # chimneys with clay pots
    o = [bz(1.05, 0.55, 1.0, 0, 1.0, 6.3, BRICK_D), bz(1.15, 0.65, 0.1, 0, 1.0, 7.3, TRIM)]
    o += [cyl("pot", 0.13, 0.32, (px, 1.0, 7.4), POT, segs=8, r2=0.1) for px in (-0.32, 0, 0.32)]
    for cx, cy in ((-2.1, -0.4), (2.1, 0.9)):
        o += [bz(0.5, 0.5, 1.0, cx, cy, 6.2, BRICK_D), bz(0.6, 0.6, 0.1, cx, cy, 7.2, TRIM),
              cyl("pot", 0.13, 0.3, (cx, cy, 7.3), POT, segs=8, r2=0.1)]
    b.part("chimneys", o)
    b.mark("door", (-0.6, -2.8, 0))
    b.mark("smoke", (0, 1.0, 7.8))
    return b.done()


def warehouse():
    b = Bld("bld_warehouse")
    W, y0, y1, yc, D = 6.2, -2.3, 2.7, 0.2, 5.0
    b.part("base", [bz(6.6, 5.4, 0.25, 0, yc, 0, STONE, bev=0.04),
                    bz(4.6, 0.7, 0.12, 0, y0 - 0.5, 0, STONE_L)])
    o = [bz(W, D, 3.0, 0, yc, 0.25, BRICK, bev=0.04),
         gable_fill(W - 0.04, D - 0.04, 1.6, 0, yc, 3.25, BRICK),
         bz(W + 0.08, D + 0.08, 0.14, 0, yc, 3.13, TRIM)]
    for x in (-2.95, 0, 2.95):
        o.append(bz(0.42, 0.16, 2.9, x, y0 - 0.06, 0.25, BRICK_D))
    for y in (y0 + 0.25, yc, y1 - 0.25):
        for s in (-1, 1):
            o.append(bz(0.16, 0.42, 2.9, s * (W / 2 + 0.06), y, 0.25, BRICK_D))
    for y in (-1.05, 1.45):
        o += win("r", y, 1.7, 0.7, 0.95, W / 2, arch=True)
        o += win("l", y, 1.7, 0.7, 0.95, -W / 2, arch=True)
    o += win("b", 0, 3.4, 0.9, 0.9, y1, arch=True)
    b.part("walls", o)
    o = []
    for x in (-1.48, 1.48):
        o += doorp("f", x, 0.25, 1.9, 2.6, y0, m=DOOR_G)
        o += [bz(1.9, 0.05, 0.1, x, y0 - 0.12, 0.25 + zz, IRON_D) for zz in (0.45, 1.3)]
    o += doorp("f", 0, 3.3, 0.85, 0.95, y0, m=DOOR, arch=False, split=False)
    b.part("doors", o)
    b.part("roof", gable_roof(W, D, 1.6, 0, yc, 3.25, SLATE, over=0.3, th=0.22, cap=SLATE_D))
    # hoist with a crate on the hook
    hy = y0 - 0.95
    o = [beam((0, y0 + 0.5, 4.5), (0, hy - 0.15, 4.5), 0.18, WOOD_D),
         beam((0, y0 - 0.05, 3.9), (0, hy + 0.3, 4.42), 0.1, WOOD_D),
         cyl("pul", 0.14, 0.12, (-0.06, hy, 4.32), IRON_D, rot=(0, 90, 0), segs=8),
         cyl("rope", 0.03, 1.6, (0, hy, 2.7), mat("rope"), segs=5),
         bz(0.16, 0.16, 0.16, 0, hy, 2.6, IRON_D)]
    o += crate(0, hy, 1.95, 0.66)
    b.part("hoist", o)
    o = crate(2.85, -3.0, 0, 0.62) + crate(2.95, -3.0, 0.62, 0.5, WOOD) + barrel(2.2, -3.05, 0)
    o += barrel(-2.9, -2.95, 0) + barrel(-2.35, -3.1, 0, m=WOOD_D) + crate(-2.9, -3.0, 0.62, 0.45)
    b.part("cargo", o)
    b.mark("door", (-1.48, -3.5, 0))
    return b.done()


def fish(x, y, z, L=1.0, body=None, belly=None):
    """Chunky fish, head toward +X, centred at (x, y, z); L = half length."""
    body = body or mat("#3a8ad8")
    belly = belly or mat("#cfeaf8")
    o = [sphere("fish", 1.0, (x, y, z), (L, L * 0.27, L * 0.5), body, segs=10, rings=6),
         sphere("belly", 1.0, (x + L * 0.05, y, z - L * 0.13), (L * 0.86, L * 0.29, L * 0.4), belly, segs=10, rings=6)]
    tv = [(-0.8, 0), (-1.5, 0.52), (-1.3, 0), (-1.5, -0.52)]
    v = [(x + px * L, y - L * 0.06, z + pz * L) for px, pz in tv] + [(x + px * L, y + L * 0.06, z + pz * L) for px, pz in tv]
    o.append(poly("tail", v, [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
                  mat("#2a6ab8")))
    fv = [(-0.25, 0.42), (0.3, 0.44), (-0.4, 0.82)]
    v = [(x + px * L, y - L * 0.04, z + pz * L) for px, pz in fv] + [(x + px * L, y + L * 0.04, z + pz * L) for px, pz in fv]
    o.append(poly("fin", v, [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], mat("#2a6ab8")))
    for s in (-1, 1):
        o.append(sphere("eye", L * 0.13, (x + L * 0.6, y + s * L * 0.2, z + L * 0.12), m=WHITE, segs=6, rings=4))
        o.append(sphere("pup", L * 0.07, (x + L * 0.63, y + s * L * 0.29, z + L * 0.12), m=BLACK, segs=6, rings=4))
    return o


def cannery():
    b = Bld("bld_cannery")
    cx, yc = -0.8, 0.3
    b.part("base", [bz(5.8, 4.3, 0.2, 0, 0.2, 0, STONE, bev=0.04),
                    bz(2.0, 1.3, 0.45, 1.9, -1.1, 0.2, STONE_L, bev=0.03)])
    o = [bz(4.0, 3.6, 2.7, cx, yc, 0.2, BRICK, bev=0.04),
         bz(4.08, 3.68, 0.35, cx, yc, 0.2, BRICK_D),
         bz(1.7, 2.6, 1.9, 2.0, 0.8, 0.2, BRICK_D, bev=0.03),
         beam((1.1, 0.8, 2.25), (2.95, 0.8, 1.95), 2.8, SLATE, d=0.14)]
    o += doorp("f", -2.0, 0.2, 1.0, 1.9, -1.5, m=DOOR_B)
    for x in (-0.65, 0.45):
        o += win("f", x, 1.0, 0.7, 1.25, -1.5, arch=True)
    for y in (-0.5, 1.1):
        o += win("l", y, 1.0, 0.7, 1.25, -2.8, arch=True)
    o += win("b", -1.6, 1.1, 0.7, 1.0, 2.1) + win("b", 0, 1.1, 0.7, 1.0, 2.1)
    o += win("f", 2.0, 0.95, 0.6, 0.6, -0.5)
    # brass steam pipe from the main hall to the stack
    o += [tube("pipe", [(0.9, 1.3, 2.9), (0.9, 1.3, 3.5), (1.5, 1.3, 3.7), (1.9, 1.3, 3.7)], 0.1, BRASS, segs=6)]
    b.part("walls", o)
    o = [bz(4.3, 3.9, 0.2, cx, yc, 2.9, TRIM),
         pyramid("roof", 4.3, 3.9, 0.85, (cx, yc, 3.1), SLATE, top=0.62),
         bz(2.75, 2.5, 0.08, cx, yc, 3.95, SLATE_D)]
    b.part("roof", o)
    o = [bz(1.25, 1.25, 1.0, 2.1, 1.3, 0.2, BRICK, bev=0.03)]
    o += smokestack(2.1, 1.3, 1.2, 4.85, 0.46, 0.3, BRICK, segs=10)
    b.part("stack", o)
    # big fish sign on the roof
    o = [cyl("post", 0.07, 0.75, (cx - 0.6, -0.2, 3.95), IRON_D, segs=6),
         cyl("post", 0.07, 0.75, (cx + 0.5, -0.2, 3.95), IRON_D, segs=6),
         bz(1.9, 0.16, 0.12, cx, -0.2, 4.1, BRASS)]
    o += fish(cx + 0.1, -0.2, 4.95, 1.05)
    b.part("sign", o)
    # dock cargo: barrels and fish crates
    o = barrel(1.4, -1.3, 0.65, m=mat("#4a7ab0")) + barrel(2.0, -1.0, 0.65) + crate(2.5, -1.35, 0.65, 0.5)
    o += [bz(0.42, 0.42, 0.06, 2.5, -1.35, 1.15, mat("#bcd8e8"))]
    o += crate(1.2, -2.0, 0, 0.55) + barrel(2.7, -2.1, 0, m=mat("#4a7ab0"))
    b.part("cargo", o)
    b.mark("door", (-2.0, -2.3, 0))
    b.mark("smoke", (2.1, 1.3, 6.3))
    return b.done()


def factory():
    b = Bld("bld_factory")
    W, y0, y1, yc, D = 8.4, -2.6, 2.4, -0.1, 5.0
    o = [bz(8.8, 5.4, 0.2, 0, yc, 0, STONE, bev=0.04)]
    o += [bz(1.6, 1.6, 0.2, s * 2.7, 3.2, 0, STONE, bev=0.04) for s in (-1, 1)]
    o += [bz(2.4, 0.8, 0.1, 0, y0 - 0.5, 0, STONE_L)]
    b.part("base", o)
    o = [bz(W, D, 3.4, 0, yc, 0.2, BRICK, bev=0.04),
         bz(W + 0.08, D + 0.08, 0.4, 0, yc, 0.2, BRICK_D),
         bz(W + 0.1, D + 0.1, 0.16, 0, yc, 3.44, TRIM)]
    for x in (-3.3, -1.95, 1.95, 3.3):
        o += win("f", x, 1.0, 0.8, 1.9, y0, arch=True)
    for y in (-1.6, -0.1, 1.4):
        o += win("r", y, 1.0, 0.8, 1.9, W / 2, arch=True)
        o += win("l", y, 1.0, 0.8, 1.9, -W / 2, arch=True)
    o += doorp("f", 0, 0.2, 1.9, 2.7, y0, m=DOOR)
    # arched pediment carrying the cog emblem
    o += [archp(3.1, 2.75, 0.45, 0, y0 - 0.1, 3.5, TRIM, segs=8, back=True),
          archp(2.8, 2.6, 0.5, 0, y0 - 0.16, 3.5, BRICK_D, segs=8, back=True)]
    b.part("walls", o)
    # sawtooth roof: three teeth, glazed vertical faces toward +X
    o = []
    for i in range(3):
        x0 = -W / 2 + 2.8 * i
        x1 = x0 + 2.8
        t = mv(extrude([(x0, 0), (x1, 0), (x1, 1.5)], D, BRICK, "y"), 0, yc, 3.6)
        o.append(t)
        o.append(beam((x0 - 0.16, yc, 3.6), (x1 + 0.1, yc, 5.25), D + 0.3, SLATE, d=0.16))
        o.append(bz(0.1, D - 0.5, 1.05, x1 + 0.02, yc, 3.82, GLOW_W))
        o += [bz(0.14, 0.07, 1.05, x1 + 0.02, yc + yy, 3.82, IRON_D) for yy in (-1.2, 0, 1.2)]
    b.part("sawtooth", o)
    for i, (sx, top) in enumerate(((-2.7, 8.2), (2.7, 7.5))):
        o = [bz(1.4, 1.4, 1.3, sx, 3.2, 0.2, BRICK_D, bev=0.04)]
        o += smokestack(sx, 3.2, 1.5, top - 1.5 - 0.12, 0.6, 0.4, BRICK)
        b.part("stack_%s" % "ab"[i], o)
        b.mark("smoke", (sx, 3.2, top + 0.15))
    g = mv(gear(1.0, 10, 0.24, BRASS, cz=4.75), 0, y0 - 0.16, 0)
    b.part("roll_cog", g, pv=(0, y0 - 0.28, 4.75))
    b.mark("door", (0, -3.7, 0))
    return b.done()


def university():
    b = Bld("bld_university")
    yc, D = 0.9, 5.4
    o = [bz(9.0, 7.4, 0.3, 0, 0.3, 0, STONE_L, bev=0.04),
         bz(8.6, 7.0, 0.3, 0, 0.3, 0.3, SAND_D, bev=0.04)]
    o += steps(6.0, 4, 0, -3.4, 0, rise=0.15, run=0.3, m=SAND)
    b.part("steps", o)
    o = [bz(8.0, D, 3.6, 0, yc, 0.6, SAND, bev=0.05),
         bz(8.08, D + 0.08, 0.5, 0, yc, 0.6, SAND_D)]
    for x in (-3.5, 3.5):
        o += win("f", x, 1.5, 0.62, 2.0, -1.8, arch=True, frame=SAND_D)
    for x in (-1.9, 1.9):
        o += win("f", x, 1.5, 0.7, 1.9, -1.8, arch=True, frame=SAND_D)
    o += doorp("f", 0, 0.6, 1.3, 2.7, -1.8, m=DOOR, frame=SAND_D, fan=GLOW_W)
    for y in (-0.6, 0.9, 2.4):
        o += win("r", y, 1.5, 0.7, 2.0, 4.0, arch=True, frame=SAND_D)
        o += win("l", y, 1.5, 0.7, 2.0, -4.0, arch=True, frame=SAND_D)
    for x in (-2.8, -0.95, 0.95, 2.8):
        o += win("b", x, 1.6, 0.7, 1.7, 3.6, frame=SAND_D)
    b.part("walls", o)
    o = []
    for x in (-2.75, -1.65, -0.55, 0.55, 1.65, 2.75):
        o += column(x, -3.0, 0.6, 3.3, 0.25, TRIM)
    o += [bz(6.3, 1.6, 0.4, 0, -2.6, 3.9, TRIM),
          prism("ped", 6.3, 1.6, 1.2, (0, -2.6, 4.3), TRIM),
          prism("ped", 4.9, 0.1, 0.86, (0, -3.42, 4.38), SAND_D)]
    # golden open book emblem
    o += [box("bk", (0.5, 0.06, 0.4), (-0.26, -3.5, 4.72), GOLD, rot=(0, 12, 0)),
          box("bk", (0.5, 0.06, 0.4), (0.26, -3.5, 4.72), GOLD, rot=(0, -12, 0))]
    b.part("portico", o)
    o = [bz(8.3, D + 0.3, 0.3, 0, yc, 4.2, TRIM),
         pyramid("roof", 8.1, D + 0.1, 0.55, (0, yc, 4.5), SLATE_L, top=0.72)]
    b.part("roof", o)
    o = [cyl("drum", 1.85, 1.3, (0, yc, 4.75), SAND, segs=16),
         cyl("ring", 2.02, 0.16, (0, yc, 6.0), TRIM, segs=16)]
    for k in range(8):
        w = win("f", 0, 5.05, 0.42, 0.75, -1.84, arch=True, frame=SAND_D)
        rz(w, k * 45 + 22.5)
        o += mv(w, 0, yc, 0)
    b.part("drum", o)
    dome = lathe("dome", [(1.84, 0), (1.78, 0.42), (1.6, 0.84), (1.3, 1.2), (0.92, 1.46), (0.5, 1.6), (0.3, 1.64)],
                 (0, yc, 6.16), COPPER_G, segs=16)
    o = [dome, cyl("dr", 1.9, 0.12, (0, yc, 6.12), COPPER_GD, segs=16)]
    for k in range(8):
        a = math.radians(k * 45)
        pts = [(1.86, 0), (1.8, 0.42), (1.62, 0.84), (1.32, 1.2), (0.94, 1.46), (0.52, 1.61)]
        o.append(tube("rib", [(math.cos(a) * r, yc + math.sin(a) * r, 6.16 + zz) for r, zz in pts], 0.055, COPPER_GD, segs=4))
    b.part("dome", o)
    o = [cyl("lan", 0.36, 0.42, (0, yc, 7.74), TRIM, segs=8),
         cyl("lan", 0.3, 0.3, (0, yc, 7.8), GLOW_W, segs=8, r2=0.38),
         cone("lan", 0.46, 0.4, (0, yc, 8.14), COPPER_G, segs=8),
         sphere("ball", 0.12, (0, yc, 8.56), m=GOLD, segs=6, rings=4)]
    b.part("lantern", o)
    b.mark("door", (0, -5.0, 0))
    return b.done()


def statue(x, y, z, pose=0):
    mb = mat("#f4f1ea")
    o = [bz(0.6, 0.6, 0.6, x, y, z, STONE, bev=0.03),
         cyl("st", 0.22, 0.62, (x, y, z + 0.6), mb, segs=8, r2=0.14),
         sphere("st", 0.15, (x, y, z + 1.36), m=mb, segs=8, rings=5),
         cyl("st", 0.16, 0.14, (x, y, z + 1.2), mb, segs=8, r2=0.1)]
    if pose == 0:
        o.append(limb("arm", (x + 0.14, y, z + 1.14), (x + 0.36, y - 0.05, z + 1.62), 0.055, 0.05, mb, segs=5))
        o.append(sphere("orb", 0.1, (x + 0.38, y - 0.05, z + 1.74), m=GOLD, segs=6, rings=4))
        o.append(limb("arm", (x - 0.14, y, z + 1.14), (x - 0.22, y - 0.08, z + 0.8), 0.055, 0.05, mb, segs=5))
    else:
        o.append(limb("arm", (x - 0.14, y, z + 1.14), (x - 0.3, y - 0.14, z + 0.92), 0.055, 0.05, mb, segs=5))
        o.append(cyl("lyre", 0.2, 0.06, (x - 0.3, y - 0.18, z + 1.0), GOLD, rot=(90, 0, 0), segs=8))
        o.append(limb("arm", (x + 0.14, y, z + 1.14), (x + 0.2, y - 0.1, z + 0.82), 0.055, 0.05, mb, segs=5))
    return o


def gallery():
    b = Bld("bld_gallery")
    yc, y0 = 0.4, -1.9
    o = [bz(6.7, 5.6, 0.3, 0, 0.2, 0, STONE_L, bev=0.04)]
    o += steps(2.4, 2, 0, -2.6, 0, rise=0.15, run=0.3, m=TRIM)
    b.part("base", o)
    o = [bz(6.0, 4.6, 3.2, 0, yc, 0.3, PLASTER, bev=0.05),
         bz(6.08, 4.68, 0.7, 0, yc, 0.3, BRICK_L)]
    for x in (-2.86, -1.2, 1.2, 2.86):
        o.append(bz(0.3, 0.14, 2.5, x, y0 - 0.04, 1.0, TRIM))
    # hanging exhibition banners
    for x, c in ((-2.03, RED), (2.03, TEAL)):
        o += [bz(1.0, 0.08, 0.1, x, y0 - 0.14, 3.02, BRASS),
              bz(0.8, 0.05, 1.75, x, y0 - 0.12, 1.3, c),
              cyl("dot", 0.2, 0.04, (x, y0 - 0.15, 2.45), GOLD, rot=(90, 0, 0), segs=8),
              bz(0.5, 0.04, 0.1, x, y0 - 0.16, 1.75, GOLD)]
    for y in (-0.9, 0.4, 1.7):
        o += win("r", y, 1.25, 0.75, 1.75, 3.0, arch=True)
        o += win("l", y, 1.25, 0.75, 1.75, -3.0, arch=True)
    for x in (-1.8, 0, 1.8):
        o += win("b", x, 1.3, 0.75, 1.6, 2.7)
    b.part("walls", o)
    o = column(-0.95, -2.3, 0.3, 2.5, 0.2, TRIM) + column(0.95, -2.3, 0.3, 2.5, 0.2, TRIM)
    o += [bz(2.5, 0.75, 0.25, 0, -2.22, 2.8, TRIM),
          prism("ped", 2.5, 0.75, 0.6, (0, -2.22, 3.05), TRIM)]
    o += doorp("f", 0, 0.3, 1.15, 2.3, y0, m=DOOR_G, fan=GLOW_W)
    b.part("entrance", o)
    o = [bz(6.3, 4.9, 0.25, 0, yc, 3.5, TRIM),
         pyramid("roof", 6.2, 4.8, 1.0, (0, yc, 3.75), SLATE, top=0.62)]
    b.part("roof", o)
    # glass roof lantern
    o = [bz(3.4, 2.5, 0.2, 0, yc, 4.72, IRON),
         bz(3.0, 2.1, 0.62, 0, yc, 4.92, GLASS_W),
         prism("gl", 2.1, 3.0, 0.72, (0, yc, 5.54), GLASS_W, rot=(0, 0, 90)),
         bz(3.2, 0.1, 0.1, 0, yc, 6.2, IRON)]
    for x in (-1.5, -0.5, 0.5, 1.5):
        for s in (-1, 1):
            o.append(beam((x, yc + s * 1.07, 5.52), (x, yc, 6.27), 0.08, IRON))
            o.append(bz(0.08, 0.08, 0.66, x, yc + s * 1.05, 4.9, IRON))
    o += [bz(3.14, 2.24, 0.08, 0, yc, 5.5, IRON)]
    b.part("lantern", o)
    o = statue(-1.75, -2.25, 0.3, 0) + statue(1.75, -2.25, 0.3, 1)
    b.part("statues", o)
    b.mark("door", (0, -3.5, 0))
    return b.done()


def star_prism(n, R, r, h, z, m, taper=0.85, rot0=90.0):
    v = []
    for k, zz in ((1.0, z), (taper, z + h)):
        for i in range(2 * n):
            a = math.radians(rot0 + 180.0 / n * i)
            rr = (R if i % 2 == 0 else r) * k
            v.append((rr * math.cos(a), rr * math.sin(a), zz))
    N = 2 * n
    v.append((0, 0, z + h))
    v.append((0, 0, z))
    f = []
    for i in range(N):
        j = (i + 1) % N
        f.append((i, j, N + j, N + i))
        f.append((N + i, N + j, 2 * N))
        f.append((j, i, 2 * N + 1))
    return poly("star", v, f, m)


def bastion():
    b = Bld("bld_bastion")
    b.part("glacis", [star_prism(5, 2.72, 1.66, 0.3, 0, STONE, taper=0.97)])
    o = [star_prism(5, 2.62, 1.55, 1.35, 0.3, BRICK, taper=0.9),
         star_prism(5, 2.46, 1.46, 0.2, 1.65, TRIM, taper=0.98)]
    # sentry turrets on the star points
    for k in range(5):
        a = math.radians(90 + 72 * k)
        px, py = math.cos(a) * 1.98, math.sin(a) * 1.98
        o += [cyl("sen", 0.27, 0.5, (px, py, 1.85), BRICK_D, segs=8),
              cone("sen", 0.36, 0.42, (px, py, 2.35), SLATE, segs=8)]
    # gatehouse in the front notch
    o += [bz(1.25, 0.9, 1.5, 0, -1.6, 0.3, BRICK_D, bev=0.03), bz(1.37, 1.0, 0.16, 0, -1.6, 1.8, TRIM)]
    o += doorp("f", 0, 0.3, 0.8, 1.25, -2.05, m=DOOR, frame=TRIM)
    b.part("star", o)
    o = [cyl("drum", 1.45, 2.45, (0, 0, 1.85), BRICK, segs=14, r2=1.36),
         cyl("band", 1.47, 0.14, (0, 0, 2.75), TRIM, segs=14)]
    for k in range(6):
        w = [bz(0.2, 0.1, 0.7, 0, -1.4, 3.15, BLACK), bz(0.34, 0.07, 0.84, 0, -1.38, 3.08, TRIM)]
        o += rz(w, k * 60 + 30)
    b.part("drum", o)
    o = [cyl("mach", 1.54, 0.25, (0, 0, 4.3), TRIM, segs=14, r2=1.6)]
    for k in range(8):
        o += rz([bz(0.64, 0.36, 0.45, 0, -1.4, 4.55, BRICK_D)], k * 45 + 22.5)
    o.append(cyl("floor", 1.34, 0.06, (0, 0, 4.55), STONE_D, segs=14))
    b.part("parapet", o)
    # rotating cannon (points -Y, raised 16 degrees)
    e = 16.0
    er = math.radians(e)
    br = Vector((0, 0.95, 5.34))
    dr = Vector((0, -math.cos(er), math.sin(er)))
    prof = [(0, -0.3), (0.15, -0.26), (0.17, -0.14), (0.38, -0.1), (0.42, 0.0), (0.39, 0.45), (0.42, 0.5), (0.38, 0.56),
            (0.33, 2.0), (0.31, 2.3), (0.38, 2.33), (0.38, 2.55), (0.22, 2.55), (0.22, 2.4), (0, 2.4)]
    o = [cyl("turn", 1.08, 0.18, (0, 0, 4.62), IRON, segs=14),
         lathe("barrel", prof, br, IRON_D, rot=(90 - e, 0, 0), segs=10),
         cyl("bore", 0.22, 0.04, br + dr * 2.42, BLACK, rot=(90 - e, 0, 0), segs=8),
         cyl("bband", 0.405, 0.14, br + dr * 1.1, BRASS, rot=(90 - e, 0, 0), segs=10),
         cyl("bband", 0.4, 0.1, br + dr * 0.12, BRASS, rot=(90 - e, 0, 0), segs=10),
         cyl("trun", 0.14, 1.3, (-0.65, 0.25, 5.56), BRASS, rot=(0, 90, 0), segs=6)]
    for s in (-1, 1):
        o.append(mv(extrude([(-0.9, 0), (1.0, 0), (1.0, 0.35), (0.3, 0.95), (-0.1, 0.95), (-0.9, 0.3)], 0.16, WOOD_D, "x"),
                    s * 0.52, 0.2, 4.8))
    b.part("spin_cannon", o, pv=(0, 0, 4.62))
    tip = br + dr * 2.6
    b.mark("muzzle", (tip.x, tip.y, tip.z))
    b.mark("door", (0, -2.9, 0))
    return b.done()


def cannon_prop(x, y, z, s=1.0, ang=0.0):
    """Ornamental field cannon pointing -Y."""
    e = 10.0
    prof = [(0, -0.12), (0.1, -0.1), (0.17, 0), (0.15, 0.3), (0.12, 1.1), (0.15, 1.12), (0.15, 1.22), (0.08, 1.22), (0, 1.15)]
    o = [lathe("brl", [(r * s, zz * s) for r, zz in prof], (0, 0.45 * s, 0.52 * s), BRASS, rot=(90 - e, 0, 0), segs=8),
         beam((0, 0.2 * s, 0.42 * s), (0, 1.2 * s, 0.06 * s), 0.22 * s, WOOD_D, d=0.12 * s),
         cyl("axle", 0.05 * s, 0.9 * s, (-0.45 * s, 0.25 * s, 0.36 * s), IRON_D, rot=(0, 90, 0), segs=5)]
    for sd in (-1, 1):
        o.append(cyl("wh", 0.36 * s, 0.09 * s, (sd * 0.42 * s - 0.045 * s, 0.25 * s, 0.36 * s), WOOD, rot=(0, 90, 0), segs=10))
        o.append(cyl("hub", 0.12 * s, 0.13 * s, (sd * 0.42 * s - 0.065 * s, 0.25 * s, 0.36 * s), IRON_D, rot=(0, 90, 0), segs=6))
    rz(o, ang)
    return mv(o, x, y, z)


def academy():
    b = Bld("bld_academy")
    # parade yard
    o = [bz(7.4, 7.0, 0.12, 0, 0, 0, STONE, bev=0.03),
         bz(6.8, 3.7, 0.05, 0, -1.45, 0.12, mat("#e8d29a")),
         bz(5.6, 0.1, 0.02, 0, -2.6, 0.17, WHITE), bz(5.6, 0.1, 0.02, 0, -0.5, 0.17, WHITE)]
    for x in (-3.45, -1.25, 1.25, 3.45):
        o += [bz(0.42, 0.42, 0.95, x, -3.25, 0.12, BRICK, bev=0.02), bz(0.52, 0.52, 0.12, x, -3.25, 1.07, TRIM)]
    for s in (-1, 1):
        o += [bz(1.8, 0.07, 0.07, s * 2.35, -3.25, zz, IRON_D) for zz in (0.5, 0.85)]
        o += [bz(0.42, 0.42, 0.95, s * 3.45, -1.2, 0.12, BRICK, bev=0.02), bz(0.52, 0.52, 0.12, s * 3.45, -1.2, 1.07, TRIM)]
        o += [bz(0.07, 1.65, 0.07, s * 3.45, -2.22, zz, IRON_D) for zz in (0.5, 0.85)]
        o += [bz(0.07, 1.4, 0.07, s * 3.45, -0.3, zz, IRON_D) for zz in (0.5, 0.85)]
    b.part("yard", o)
    o = [bz(7.0, 2.7, 2.8, 0, 1.95, 0.12, BRICK, bev=0.04),
         bz(7.08, 2.78, 0.4, 0, 1.95, 0.12, BRICK_D),
         bz(7.1, 2.8, 0.16, 0, 1.95, 2.76, TRIM)]
    for x in (-2.95, -1.85, 1.85, 2.95):
        o += win("f", x, 1.0, 0.6, 1.25, 0.6, arch=True)
    for sd, pl in (("r", 3.5), ("l", -3.5)):
        o += win(sd, 1.95, 1.0, 0.7, 1.25, pl, arch=True)
    for x in (-2.6, 2.6):
        o += win("b", x, 1.1, 0.7, 1.0, 3.3)
    b.part("walls", o)
    o = [pyramid("roof", 7.2, 2.9, 1.0, (0, 1.95, 2.92), SLATE, top=0.55)]
    for x in (-2.7, 2.7):
        o += [bz(0.5, 0.5, 1.3, x, 2.2, 3.0, BRICK_D), bz(0.6, 0.6, 0.1, x, 2.2, 4.3, TRIM)]
    b.part("roof", o)
    # central gate tower
    o = [bz(2.3, 3.1, 4.3, 0, 1.8, 0.12, BRICK_D, bev=0.04),
         bz(2.5, 3.3, 0.2, 0, 1.8, 4.27, TRIM)]
    for sx in (-1, 0, 1):
        for sy in (-1, 0, 1):
            if sx or sy:
                o.append(bz(0.5, 0.6, 0.42, sx * 0.95, 1.8 + sy * 1.3, 4.47, TRIM))
    o += doorp("f", 0, 0.12, 1.3, 2.2, 0.25, m=DOOR, frame=TRIM)
    # crest: red shield with crossed sabres
    o += [beam((-0.5, 0.14, 2.85), (0.5, 0.14, 3.95), 0.06, STEEL, d=0.08),
          beam((0.5, 0.14, 2.85), (-0.5, 0.14, 3.95), 0.06, STEEL, d=0.08),
          mv(extrude([(-0.36, 0.4), (0, 0), (0.36, 0.4), (0.36, 0.9), (-0.36, 0.9)], 0.1, BRASS, "y"), 0, 0.2, 2.95),
          mv(extrude([(-0.27, 0.42), (0, 0.12), (0.27, 0.42), (0.27, 0.82), (-0.27, 0.82)], 0.1, RED, "y"), 0, 0.16, 2.95)]
    b.part("tower", o)
    o = cannon_prop(2.2, -2.0, 0.17, 1.15, ang=-25)
    for dx, dy, dz in ((0, 0, 0), (0.24, 0, 0), (0.12, 0.2, 0), (0.12, 0.07, 0.19)):
        o.append(sphere("ball", 0.13, (1.1 + dx, -1.1 + dy, 0.3 + dz), m=IRON_D, segs=6, rings=4))
    o += [bz(0.7, 0.6, 0.06, 1.22, -1.02, 0.17, WOOD_D)]
    b.part("cannon", o)
    o = flag(0, 1.8, 4.4, 1.85, RED, fw=1.15, fh=0.7, pole=BRASS, r=0.05)
    o += flag(-2.5, -1.7, 0.12, 4.3, BLUE, fw=1.0, fh=0.62, pole=WHITE, r=0.055)
    o += [cyl("fb", 0.2, 0.18, (-2.5, -1.7, 0.12), STONE_L, segs=8)]
    for x in (-1.25, 1.25):
        o += flag(x, -3.25, 1.19, 1.5, YELLOW, fw=0.55, fh=0.36, pole=IRON_D, r=0.035)
    b.part("flags", o)
    b.mark("door", (0, -3.9, 0))
    return b.done()


def steamharbor():
    b = Bld("bld_steamharbor")
    DZ = 1.0
    # brick quay wall on land, brick piers and iron girders over the water
    o = [bz(10.4, 5.2, 0.8, 0, 2.6, 0, BRICK_D)]
    for x in (-4.5, 0, 4.5):
        for y in (-4.6, -2.3):
            o.append(bz(1.0, 1.0, 0.8, x, y, 0, BRICK, bev=0.03))
    for y in (-4.6, -2.3):
        o.append(bz(10.2, 0.3, 0.26, 0, y, 0.54, IRON))
    for x in (-2.25, 2.25):
        o.append(bz(0.3, 5.2, 0.24, x, -2.6, 0.55, IRON))
    b.part("quay", o)
    # deck: stone setts on land, timber planks over the water
    o = [bz(10.4, 5.2, 0.22, 0, 2.6, 0.78, SETTS),
         bz(10.4, 5.2, 0.22, 0, -2.6, 0.78, mat("#c9a070")),
         bz(10.5, 0.24, 0.34, 0, -5.18, 0.68, WOOD_D),
         bz(10.4, 0.3, 0.03, 0, 0, DZ, STONE_D)]
    for i in range(5):
        o.append(bz(10.4, 0.06, 0.012, 0, -0.85 - i * 0.85, DZ, WOOD))
    for x in (-4.4, -2.2, 0.0):
        o += [cyl("bol", 0.19, 0.4, (x, -4.7, DZ), IRON_D, segs=8), cyl("bol", 0.28, 0.14, (x, -4.7, DZ + 0.36), IRON_D, segs=8)]
    b.part("deck", o)
    # warehouse shed
    sx, sy = -1.9, 3.3
    o = [bz(5.8, 3.2, 2.7, sx, sy, DZ, BRICK, bev=0.04),
         bz(5.88, 3.28, 0.35, sx, sy, DZ, BRICK_D),
         gable_fill(3.16, 5.76, 1.4, sx, sy, DZ + 2.7, BRICK, axis="x")]
    o += doorp("f", sx, DZ, 1.7, 2.3, 1.7, m=DOOR_G)
    for x in (sx - 1.95, sx + 1.95):
        o += win("f", x, DZ + 0.8, 0.8, 1.3, 1.7, arch=True)
    o += win("l", sy, DZ + 2.6, 0.8, 0.9, sx - 2.9, arch=True)
    o += win("r", sy, DZ + 2.6, 0.8, 0.9, sx + 2.9, arch=True)
    b.part("shed", o)
    o = gable_roof(3.2, 5.8, 1.4, sx, sy, DZ + 2.7, SLATE, over=0.25, th=0.2, axis="x", cap=SLATE_D)
    kx, ky = 1.85, 4.3
    o += [bz(1.15, 1.15, 2.0, kx, ky, DZ, BRICK_D, bev=0.03)]
    o += smokestack(kx, ky, DZ + 2.0, 8.2 - DZ - 2.0 - 0.1, 0.44, 0.29, BRICK, segs=10)
    b.part("shedroof", o)
    # steam crane
    cx, cy = 2.7, -2.0
    o = [cyl("cb", 1.35, 0.5, (cx, cy, DZ), BRICK, segs=12, r2=1.22), cyl("cb", 1.12, 0.2, (cx, cy, DZ + 0.5), IRON, segs=12)]
    b.part("cranebase", o)
    z0 = DZ + 0.7
    o = [cyl("pl", 1.22, 0.16, (cx, cy, z0), IRON_D, segs=12),
         bz(1.8, 1.5, 1.7, cx, cy - 0.2, z0 + 0.16, IRON_G, bev=0.06),
         bz(2.05, 1.8, 0.16, cx, cy - 0.2, z0 + 1.86, IRON_D),
         cyl("boil", 0.56, 1.7, (cx, cy + 0.82, z0 + 0.16), IRON_D, segs=10),
         sphere("boil", 0.56, (cx, cy + 0.82, z0 + 1.86), (1, 1, 0.5), IRON_D, segs=10, rings=6),
         cyl("band", 0.58, 0.1, (cx, cy + 0.82, z0 + 0.6), BRASS, segs=10, caps=False),
         cyl("band", 0.58, 0.1, (cx, cy + 0.82, z0 + 1.4), BRASS, segs=10, caps=False),
         cyl("fun", 0.17, 1.0, (cx, cy + 0.82, z0 + 2.05), IRON_D, segs=8, r2=0.22),
         cyl("fun", 0.25, 0.12, (cx, cy + 0.82, z0 + 2.95), BRASS, segs=8)]
    o += win("r", cy - 0.2, z0 + 0.85, 0.7, 0.6, cx + 0.9, frame=IRON_D, bars=False)
    o += win("l", cy - 0.2, z0 + 0.85, 0.7, 0.6, cx - 0.9, frame=IRON_D, bars=False)
    o += win("f", cx, z0 + 0.9, 1.0, 0.55, cy - 0.95, frame=IRON_D, bars=False)
    jy, jz = cy - 0.9, z0 + 0.4
    tipy, tipz = cy - 3.35, 7.0
    for s in (-1, 1):
        o.append(beam((cx + s * 0.55, jy, jz), (cx + s * 0.14, tipy, tipz), 0.14, IRON_G))
    for t in (0.18, 0.36, 0.54, 0.72, 0.9):
        y = jy + (tipy - jy) * t
        z = jz + (tipz - jz) * t
        hw = 0.55 + (0.14 - 0.55) * t
        o.append(bz(hw * 2, 0.1, 0.1, cx, y, z - 0.05, IRON_G))
    o += [cyl("pul", 0.24, 0.4, (cx - 0.2, tipy, tipz), BRASS, rot=(0, 90, 0), segs=8),
          beam((cx, cy + 0.25, z0 + 2.0), (cx, cy + 0.25, z0 + 3.3), 0.14, IRON_G),
          beam((cx, cy + 0.25, z0 + 3.3), (cx, tipy, tipz), 0.06, IRON_D),
          beam((cx, tipy, tipz), (cx, tipy, 3.7), 0.05, IRON_D),
          bz(0.28, 0.22, 0.3, cx, tipy, 3.45, IRON_D)]
    o += [beam((cx, tipy, 3.5), (cx + s * 0.38, tipy, 2.85), 0.04, mat("rope")) for s in (-1, 1)]
    o += crate(cx, tipy, 2.05, 0.8)
    b.part("spin_crane", o, pv=(cx, cy, z0))
    # gas lamps and cargo
    o = gaslamp(-4.85, -4.8, DZ, 2.6) + gaslamp(4.85, -4.8, DZ, 2.6) + gaslamp(4.85, 0.5, DZ, 2.6) + gaslamp(-4.85, 0.5, DZ, 2.6)
    o += crate(3.4, 3.9, DZ, 0.85) + crate(4.3, 3.8, DZ, 0.75, WOOD) + crate(3.7, 3.85, DZ + 0.85, 0.65)
    o += barrel(3.3, 2.5, DZ, 0.32, 0.75) + barrel(4.0, 2.45, DZ, 0.32, 0.75, m=WOOD_D) + barrel(3.65, 1.95, DZ, 0.32, 0.75)
    o += barrel(-4.3, -2.6, DZ, 0.32, 0.75) + barrel(-3.6, -2.75, DZ, 0.32, 0.75, m=WOOD_D) + crate(-4.2, -3.6, DZ, 0.7)
    o += [heap(0.8, (-1.7, -2.9, DZ), (1.2, 1.0, 0.8), COAL, seed=4, amount=0.2, sub=1, smooth=False)]
    # big iron anchor leaning on the shed
    ax, ay = -4.25, 1.15
    o += [beam((ax, ay, DZ + 0.12), (ax, ay + 0.5, DZ + 1.9), 0.13, IRON_D),
          beam((ax - 0.42, ay + 0.42, DZ + 1.62), (ax + 0.42, ay + 0.42, DZ + 1.62), 0.1, IRON_D),
          beam((ax - 0.62, ay + 0.14, DZ + 0.62), (ax, ay, DZ + 0.12), 0.13, IRON_D),
          beam((ax + 0.62, ay + 0.14, DZ + 0.62), (ax, ay, DZ + 0.12), 0.13, IRON_D),
          torus("ring", 0.16, 0.05, (ax, ay + 0.56, DZ + 2.06), IRON_D, rot=(72, 0, 0), segs=8, rsegs=4)]
    b.part("lamps_cargo", o)
    b.mark("door", (sx, 0.9, DZ))
    b.mark("smoke", (kx, ky, 8.35))
    return b.done()


def ore_cart(x, y, z, ore):
    o = [tbox(0.85, 0.55, 1.1, 0.78, 0.5, x, y, z + 0.2, IRON),
         bz(1.14, 0.82, 0.07, x, y, z + 0.66, IRON_D),
         blob("ore", 0.42, (x, y, z + 0.72), (1.1, 0.75, 0.6), ore, seed=int(x * 7) % 9, amount=0.25, sub=1, smooth=False)]
    for sx in (-0.28, 0.28):
        for sy in (-1, 1):
            o.append(cyl("wh", 0.15, 0.07, (x + sx, y + sy * 0.3 + 0.035, z + 0.15), IRON_D, rot=(90, 0, 0), segs=8))
    return o


def mine():
    b = Bld("bld_mine")
    ty = -2.3
    o = [bz(6.8, 6.4, 0.1, 0, 0, 0, mat("#9a8468"), bev=0.03)]
    for i in range(12):
        o.append(bz(0.22, 1.0, 0.08, -3.05 + i * 0.555, ty, 0.1, WOOD_D))
    o += [bz(6.6, 0.07, 0.09, 0, ty + s * 0.3, 0.17, IRON) for s in (-1, 1)]
    o += [bz(0.2, 0.9, 0.5, 3.15, ty, 0.1, WOOD), bz(0.14, 1.0, 0.16, 3.05, ty, 0.42, RED)]
    b.part("ground", o)
    sy = 0.3
    o = [bz(1.9, 1.9, 0.5, 0, sy, 0.1, STONE, bev=0.04), bz(1.3, 1.3, 0.03, 0, sy, 0.585, BLACK)]
    b.part("collar", o)
    # winding engine house
    ex = 2.6
    o = [bz(1.4, 2.0, 1.7, ex, sy, 0.1, BRICK, bev=0.03),
         gable_fill(1.36, 1.96, 0.6, ex, sy, 1.8, BRICK)]
    o += gable_roof(1.4, 2.0, 0.6, ex, sy, 1.8, SLATE, over=0.16, th=0.14)
    o += doorp("f", ex, 0.1, 0.6, 1.2, sy - 1.0, m=DOOR, split=False)
    o += win("r", sy, 0.8, 0.6, 0.65, ex + 0.7, arch=True)
    o += win("b", ex, 0.8, 0.6, 0.65, sy + 1.0, arch=True)
    o += [cyl("pipe", 0.11, 1.0, (ex + 0.3, sy + 0.55, 2.0), IRON_D, segs=6), cyl("pipe", 0.15, 0.1, (ex + 0.3, sy + 0.55, 2.95), IRON_D, segs=6)]
    b.part("enginehouse", o)
    # timber head frame
    B, T, H = 1.2, 0.5, 5.5

    def cn(sx, sy_, z):
        t = (z - 0.1) / (H - 0.1)
        hw = B + (T - B) * t
        return (sx * hw, sy + sy_ * hw, z)
    o = []
    for sx in (-1, 1):
        for sy_ in (-1, 1):
            o.append(beam(cn(sx, sy_, 0.1), cn(sx, sy_, H), 0.2, WOOD))
    lv = [0.1, 1.7, 3.2, 4.5]
    for z in lv[1:]:
        for sy_ in (-1, 1):
            o.append(beam(cn(-1, sy_, z), cn(1, sy_, z), 0.13, WOOD_D))
        for sx in (-1, 1):
            o.append(beam(cn(sx, -1, z), cn(sx, 1, z), 0.13, WOOD_D))
    for i in range(3):
        for sy_ in (-1, 1):
            o.append(beam(cn(-1, sy_, lv[i]), cn(1, sy_, lv[i + 1]), 0.1, IRON))
            o.append(beam(cn(1, sy_, lv[i]), cn(-1, sy_, lv[i + 1]), 0.1, IRON))
    b.part("frame", o)
    # top platform, bearings, back-stays, cable and cage
    o = [bz(1.5, 1.5, 0.18, 0, sy, H, WOOD_D)]
    for s in (-1, 1):
        o.append(tbox(0.55, 0.2, 0.22, 0.2, 0.86, 0, sy + s * 0.48, H + 0.18, IRON))
        o.append(beam((0.45, sy + s * 0.5, H), (3.15, sy + s * 1.5, 0.1), 0.18, WOOD))
    o += [beam((0.72, sy, 7.14), (ex, sy, 2.4), 0.05, IRON_D),
          beam((0, sy, H), (0, sy, 2.9), 0.05, IRON_D),
          bz(0.8, 0.8, 0.9, 0, sy, 2.0, IRON), bz(0.9, 0.9, 0.1, 0, sy, 2.9, IRON_D),
          bz(0.5, 0.86, 0.5, 0, sy, 2.2, GLOW_W)]
    b.part("stays", o)
    wc = (0, sy, 6.42)
    o = [torus("rim", 1.02, 0.09, wc, RED, rot=(90, 0, 0), segs=16, rsegs=6),
         cyl("hub", 0.2, 0.3, (0, sy + 0.15, 6.42), IRON_D, rot=(90, 0, 0), segs=8),
         cyl("axle", 0.08, 1.2, (0, sy + 0.6, 6.42), IRON_D, rot=(90, 0, 0), segs=6)]
    for a in (0, 60, 120):
        o.append(box("spoke", (0.08, 0.08, 2.0), wc, RED, rot=(0, a, 0)))
    b.part("roll_wheel", o, pv=wc)
    o = ore_cart(-1.7, ty, 0.14, COAL) + ore_cart(0.2, ty, 0.14, mat("ore_copper"))
    b.part("carts", o)
    o = [heap(1.1, (-2.2, 1.7, 0.08), (1.1, 1.0, 1.2), mat("#7c6c5e"), seed=2, amount=0.18, sub=2),
         heap(0.7, (-1.45, 2.5, 0.08), (1.1, 1.0, 1.0), mat("#6a5c50"), seed=5, sub=1),
         heap(0.34, (-2.7, 0.55, 0.08), (1, 1, 0.9), COAL, seed=7, amount=0.25, sub=1, smooth=False),
         heap(0.26, (-1.5, 0.9, 0.08), (1, 1, 0.9), mat("ore_copper"), seed=8, amount=0.25, sub=1, smooth=False)]
    b.part("spoil", o)
    b.mark("door", (0, -3.5, 0))
    return b.done()


def station():
    b = Bld("bld_station")
    ty = -3.75
    o = [bz(10.5, 1.8, 0.1, 0, ty, 0, GRAVEL)]
    for i in range(17):
        o.append(bz(0.26, 1.4, 0.08, -4.9 + i * 0.6125, ty, 0.1, WOOD_D))
    o += [bz(10.5, 0.09, 0.1, 0, ty + s * 0.42, 0.18, IRON) for s in (-1, 1)]
    b.part("track", o)
    o = [bz(10.2, 6.2, 0.45, 0, 0.35, 0, STONE_L, bev=0.04),
         bz(10.2, 0.22, 0.02, 0, -2.55, 0.45, mat("#f6e9b8"))]
    b.part("platform", o)
    o = [bz(6.8, 2.9, 2.9, 0, 1.75, 0.45, BRICK, bev=0.04),
         bz(6.88, 2.98, 0.4, 0, 1.75, 0.45, BRICK_D),
         bz(6.9, 3.0, 0.16, 0, 1.75, 3.2, TRIM)]
    for x in (-2.75, -1.65, 1.65, 2.75):
        o += win("f", x, 1.25, 0.62, 1.2, 0.3, arch=True)
    for sd, pl in (("r", 3.4), ("l", -3.4)):
        o += win(sd, 1.75, 1.25, 0.7, 1.2, pl, arch=True)
    for x in (-2.4, 0, 2.4):
        o += win("b", x, 1.3, 0.7, 1.1, 3.2)
    b.part("walls", o)
    o = [pyramid("roof", 7.2, 3.3, 1.1, (0, 1.75, 3.36), SLATE, top=0.5)]
    for x in (-2.6, 2.6):
        o += [bz(0.5, 0.5, 1.3, x, 2.1, 3.5, BRICK_D), bz(0.6, 0.6, 0.1, x, 2.1, 4.8, TRIM)]
    b.part("roof", o)
    # clock gable
    o = [bz(2.1, 1.3, 4.3, 0, 0.75, 0.45, BRICK_L, bev=0.04),
         bz(2.3, 1.5, 0.18, 0, 0.75, 4.6, TRIM),
         pyramid("cr", 2.4, 1.6, 0.75, (0, 0.75, 4.78), SLATE_D),
         cyl("fin", 0.05, 0.4, (0, 0.75, 5.45), BRASS, segs=5, r2=0.01)]
    o += place(clock(0.64, 3.95), "f", 0, 0.1)
    o += doorp("f", 0, 0.45, 1.1, 2.0, 0.1, m=DOOR_G, fan=GLOW_W)
    b.part("clock", o)
    # platform canopy: striped roof on iron columns with a scalloped valance
    o = []
    cols = [IRON_G, TRIM]
    for i in range(8):
        x = -4.375 + i * 1.25
        o.append(beam((x, 0.32, 3.12), (x, -2.8, 2.7), 1.25, cols[i % 2], d=0.1))
    o.append(bz(10.0, 0.08, 0.24, 0, -2.8, 2.46, TRIM))
    for i in range(16):
        o.append(box("sc", (0.3, 0.07, 0.3), (-4.69 + i * 0.625, -2.8, 2.44), IRON_G, rot=(0, 45, 0)))
    for x in (-4.4, -1.6, 1.6, 4.4):
        o += [cyl("cc", 0.08, 2.2, (x, -2.3, 0.45), IRON_G, segs=6), cyl("cc", 0.14, 0.2, (x, -2.3, 0.45), IRON_G, segs=6),
              beam((x - 0.5, -2.3, 2.62), (x, -2.3, 2.2), 0.06, IRON_G), beam((x + 0.5, -2.3, 2.62), (x, -2.3, 2.2), 0.06, IRON_G)]
    o.append(bz(9.4, 0.1, 0.1, 0, -2.3, 2.6, IRON_G))
    b.part("canopy", o)
    # platform props: benches, luggage, sign, lamps
    o = []
    for x in (-2.4, 2.4):
        o += [bz(1.1, 0.35, 0.08, x, -0.45, 0.8, WOOD), bz(1.1, 0.08, 0.4, x, -0.28, 0.88, WOOD),
              bz(0.08, 0.3, 0.35, x - 0.45, -0.45, 0.45, IRON_D), bz(0.08, 0.3, 0.35, x + 0.45, -0.45, 0.45, IRON_D)]
    o += [bz(0.6, 0.4, 0.4, 4.2, -0.8, 0.45, mat("#8a5a3c"), bev=0.03), bz(0.5, 0.36, 0.34, 4.25, -0.8, 0.85, RED, bev=0.03),
          bz(0.4, 0.5, 0.5, 3.6, -0.6, 0.45, mat("#3a6ad0"), bev=0.03)]
    o += [bz(1.5, 0.08, 0.5, -4.2, -0.3, 1.35, BLUE), bz(1.2, 0.1, 0.14, -4.2, -0.32, 1.53, WHITE),
          cyl("sp", 0.05, 0.9, (-4.8, -0.3, 0.45), IRON_D, segs=5), cyl("sp", 0.05, 0.9, (-3.6, -0.3, 0.45), IRON_D, segs=5)]
    o += gaslamp(-4.85, 2.9, 0.45, 2.4) + gaslamp(4.85, 2.9, 0.45, 2.4)
    b.part("props", o)
    b.mark("door", (0, -5.0, 0))
    return b.done()


# =================================================================== AGE 7
AGE7 = []

# ----------------------------------------------------------------- build --
SPEC = {  # id: (footprint, height, tri budget)
    "bld_cityhall": (10.5, 13, 6000), "bld_tenement": (5.2, 7.6, 3500), "bld_warehouse": (6.8, 5.2, 3500),
    "bld_cannery": (5.8, 6.2, 3500), "bld_factory": (9, 8.2, 3500), "bld_university": (9, 8.4, 3500),
    "bld_gallery": (6.8, 6.2, 3500), "bld_bastion": (4.8, 6.6, 3500), "bld_academy": (7.4, 6.2, 3500),
    "bld_steamharbor": (10.5, 8.2, 3500), "bld_mine": (6.8, 7.6, 3500), "bld_station": (10.5, 5.6, 3500),
    "bld_civic": (11.5, 20, 6000), "bld_apartment": (6.2, 12, 3500), "bld_depot": (7, 5, 3500),
    "bld_lab": (8.4, 7.2, 3500), "bld_plant": (9.4, 8.2, 3500), "bld_greenhouse": (7.2, 4.2, 3500),
    "bld_foodhall": (6.4, 5.2, 3500), "bld_studio": (7.2, 6.4, 3500), "bld_turret": (3.8, 5.2, 3500),
    "bld_barrier": (4, 2.3, 3500), "bld_containerport": (11.5, 10, 3500), "bld_derrick": (5.2, 9.2, 3500),
    "bld_truckdepot": (8.4, 5.2, 3500), "bld_bootcamp": (7.4, 5, 3500),
}
AGE6 = [cityhall, tenement, warehouse, cannery, factory, university, gallery, bastion, academy,
        steamharbor, mine, station]


def check(root):
    fp, ht, budget = SPEC[root.name]
    lo, hi = bounds(root)
    sx, sy, sz = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
    n = model_tris(root)
    parts = [c for c in root.children if c.type == "MESH"]
    empt = [c.name.split(".")[0] for c in root.children if c.type == "EMPTY"]
    warn = []
    if abs(max(sx, sy) - fp) > fp * 0.1:
        warn.append("FOOTPRINT")
    if abs(sz - ht) > ht * 0.1:
        warn.append("HEIGHT")
    if n > budget:
        warn.append("TRIS")
    if abs(lo.z) > 0.01:
        warn.append("BASE z=%.2f" % lo.z)
    if not 4 <= len(parts) <= 10:
        warn.append("PARTS")
    if "door" not in empt:
        warn.append("NODOOR")
    print("[chk] %-18s tris=%5d/%d  size=(%.2f, %.2f, %.2f) spec=%sx%s  parts=%d  empties=%s  %s" % (
        root.name, n, budget, sx, sy, sz, fp, ht, len(parts), ",".join(empt), " ".join("!!" + w for w in warn)))
    for p in sorted(parts, key=lambda c: c.name):
        print("[chk]      %-22s tris=%5d origin=(%.2f, %.2f, %.2f)" % (p.name, tris(p), p.location.x, p.location.y, p.location.z))


def main():
    fns = AGE6 + AGE7
    for fn in fns:
        if ONLY and ("bld_" + fn.__name__) not in ONLY:
            continue
        check(fn())
    ids = [r.name for r in models()]
    os.makedirs(OUT_DIR, exist_ok=True)
    if ONLY:
        cols = min(len(ids), 3 if len(ids) > 4 else 2 if len(ids) > 1 else 1)
        rows = math.ceil(len(ids) / cols)
        res = (1500, 1500) if cols == rows else (1800, 1150) if cols > rows else (1100, 1500)
        preview(os.path.join(OUT_DIR, os.environ.get("WO_NAME", "only") + ".png"), names=ids, cols=cols, res=res, spin=SPIN)
        return
    sheets = [ids[0:6], ids[6:12], ids[12:19], ids[19:26]]
    for i, names in enumerate(sheets):
        if names:
            preview(os.path.join(OUT_DIR, "bld_b_%d.png" % (i + 1)), names=names, cols=3 if len(names) <= 6 else 4,
                    res=(1800, 1200), spin=SPIN)
    out = os.path.join(REPO, "assets", "models", "bld_b.glb")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    export_pack(out)


main()
