"""Pack `extra`: landmarks, vehicles and the buildings of ages 5 and 7.

    python3 build_extra.py [preview_dir]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wo import *  # noqa: F401,F403
import wo
import bmesh  # noqa: E402  (needs bpy loaded by wo)

HERE = os.path.dirname(os.path.abspath(__file__))
rnd = random.Random(7)


def Bx(size, loc, m, rot=(0, 0, 0), bev=0.04):
    return box("b", size, loc, m, rot, bev)


def Cy(r, h, loc, m, r2=None, segs=12, rot=(0, 0, 0)):
    return cyl("c", r, h, loc, m, rot, segs, r2)


def Rd(p0, p1, r, m, r1=None):
    return limb("r", p0, p1, r, r1 if r1 is not None else r, m, 6)


def Rk(r, loc, m="stone", scale=(1, 1, 1), seed=0, rot=(0, 0, 0)):
    return blob("k", r, loc, scale, m, seed, 0.2, 1.4, 1, False, rot)


def Lf(r, loc, m="leaf", scale=(1, 1, 1), seed=0):
    return blob("l", r, loc, scale, m, seed, 0.2, 1.3, 2, True)


def glow(color, e=2.5):
    return mat(color, 0.5, e)


def part(name, objs):
    o = join([x for x in objs if x is not None], name)
    pivot_base(o)
    return o


def single(name, objs, extra=()):
    o = join(objs, "main")
    pivot(o, (0, 0, 0))
    return model(name, [o] + list(extra))


def polar(r, deg, z=0.0):
    a = math.radians(deg)
    return (math.cos(a) * r, math.sin(a) * r, z)


def fixn(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def solid(verts, faces, m, smooth=False):
    return fixn(poly("s", verts, faces, m, smooth))


def sheet(verts, faces, m):
    """Two-sided thin surface."""
    return join([poly("s", verts, faces, m), poly("s", verts, [tuple(reversed(f)) for f in faces], m)])


def gable(w, d, h, loc, m, along="y", over=0.15, end=None):
    """Gable roof. along="y": w spans x, ridge of length d along y.
    along="x": w spans y, ridge of length d along x. `end` colours the gable ends."""
    rot = (0, 0, 0) if along == "y" else (0, 0, 90)
    out = [prism("roof", w, d, h, loc, m, rot, over)]
    if end:
        W = w / 2 + over
        wi = W - 0.3
        hi = h * wi / W
        for s in (-1, 1):
            y = s * (d / 2 + over + 0.012)
            vs = [(-wi * s, y, 0), (wi * s, y, 0), (0, y, hi)]
            if along == "x":
                vs = [(-vy, vx, vz) for vx, vy, vz in vs]
            out.append(poly("gab", [(vx + loc[0], vy + loc[1], vz + loc[2]) for vx, vy, vz in vs], [(2, 1, 0)], end))
    return join(out)


def win(x, y, z, w=0.5, h=0.6, face="y", m="glass"):
    if face == "y":
        return [box("w", (w + 0.14, 0.08, h + 0.14), (x, y, z), "white", bev=0.02), box("w", (w, 0.08, h), (x, y + (-0.03 if y < 0 else 0.03), z), m),
                box("w", (0.04, 0.09, h), (x, y + (-0.035 if y < 0 else 0.035), z), "white")]
    return [box("w", (0.08, w + 0.14, h + 0.14), (x, y, z), "white", bev=0.02), box("w", (0.08, w, h), (x + (0.03 if x > 0 else -0.03), y, z), m),
            box("w", (0.09, 0.04, h), (x + (0.035 if x > 0 else -0.035), y, z), "white")]


def door(x, y, w=0.7, h=1.3, m="wood_dark"):
    return [box("d", (w + 0.16, 0.1, h + 0.08), (x, y, h / 2 + 0.04), "wood_light", bev=0.02), box("d", (w, 0.12, h), (x, y - 0.02, h / 2), m, bev=0.02),
            ico("knob", 0.05, (x + w * 0.3, y - 0.09, h * 0.5), m="brass", sub=1)]


def flag(x, y, z0, z1, m="cloth_red", w=0.8):
    return [Rd((x, y, z0), (x, y, z1), 0.04, "wood_dark"), sheet([(x, y, z1), (x + w, y, z1 - 0.18), (x, y, z1 - 0.42)], [(0, 1, 2)], m)]


def wheel(name, x, y, z, r=0.35, w=0.14, m="wood_dark", hub="brass"):
    o = join([cyl("t", r, w, (x - w / 2, y, z), m, (0, 90, 0), 12), cyl("h", r * 0.35, w + 0.06, (x - w / 2 - 0.03, y, z), hub, (0, 90, 0), 8)], name)
    pivot(o, (x, y, z))
    return o


def bldg(name, parts, door_at=None, **empties):
    objs = list(parts)
    if door_at:
        objs.append(empty("door", door_at))
    for k, v in empties.items():
        objs.append(empty(k, v))
    return model(name, objs)


# ------------------------------------------------------------- landmarks --
def landmarks():
    # anthill
    single("anthill", [cone("c", 0.34, 0.32, (0, 0, 0), "dirt", segs=9), cyl("h", 0.07, 0.03, (0, 0, 0.3), "mud", segs=7),
                       *[ico("g", 0.035, polar(0.3 + (i % 3) * 0.06, i * 47, 0.03), m="mud", sub=1) for i in range(8)]])
    # termite mound
    single("termite_mound", [lathe("m", [(0.7, 0), (0.6, 0.5), (0.42, 1.1), (0.22, 1.7), (0, 1.9)], m="clay", segs=9),
                             lathe("m", [(0.35, 0), (0.25, 0.6), (0, 1.0)], (0.45, 0.2, 0), "#b55c38", segs=7),
                             *[ico("h", 0.07, polar(0.5 - z * 0.16, a, z), m="mud", sub=1) for a, z in ((20, 0.5), (140, 0.8), (250, 0.6), (300, 1.2), (80, 1.3))]])
    # nest with eggs
    single("nest_eggs", [torus("n", 0.26, 0.1, (0, 0, 0.1), "bark", segs=12, rsegs=5), cyl("b", 0.24, 0.06, (0, 0, 0.02), "bark_dark", segs=10),
                         *[Rd(polar(0.3, a, 0.1), polar(0.36, a + 60, 0.16), 0.02, "bark_light") for a in range(0, 360, 45)],
                         *[ico("e", 0.09, polar(0.09, a, 0.17), (0.85, 0.85, 1.15), "#f4efe0", sub=2) for a in (0, 120, 240)]])
    # beehive on a stump
    single("beehive", [Cy(0.16, 0.9, (0, 0, 0), "bark", 0.12, 8), Rd((0, 0, 0.85), (0.42, 0, 1.25), 0.06, "bark", 0.04), Rd((0.42, 0, 1.25), (0.42, 0, 1.12), 0.02, "rope"),
                       *[sphere("h", r, (0.42, 0, z), (1, 1, 0.55), "honey", segs=12, rings=6) for r, z in ((0.14, 1.08), (0.2, 0.98), (0.23, 0.86), (0.2, 0.74), (0.13, 0.64))],
                       ico("hole", 0.05, (0.42, -0.2, 0.84), m="oil", sub=1), ico("drip", 0.04, (0.42, 0, 0.55), (1, 1, 1.6), "fruit", sub=1),
                       Lf(0.14, (0.2, 0, 1.2), "leaf", (1, 1, 0.6), 2)])
    # fishing spot: ripples and two fish
    fish = lambda x, y, r: [ico("f", 0.11, (x, y, 0.16), (2.0, 0.6, 0.9), "#8fd0ff", (0, r, 30), sub=2), cone("t", 0.08, 0.14, (x - 0.2, y - 0.1, 0.14), "#5aa8e8", (0, 90 + r, 30), 4)]
    single("fish_spot", [torus("r", 0.7, 0.03, (0, 0, 0.01), "white", segs=18, rsegs=4), torus("r", 0.42, 0.025, (0.05, 0, 0.01), "white", segs=14, rsegs=4),
                         torus("r", 0.18, 0.02, (0.05, 0.05, 0.01), "white", segs=10, rsegs=4), *fish(0.15, 0.1, -25), *fish(-0.2, -0.2, 20)])
    # hollow log
    log = [cyl("o", 0.48, 2.6, (-1.3, 0, 0.46), "bark", (0, 90, 0), 10, caps=False), cyl("i", 0.4, 2.62, (-1.31, 0, 0.46), "bark_dark", (0, 90, 0), 10, caps=False),
           torus("e", 0.44, 0.045, (1.3, 0, 0.46), "bark_light", (0, 90, 0), 10, 4), torus("e", 0.44, 0.045, (-1.3, 0, 0.46), "bark_light", (0, 90, 0), 10, 4),
           cyl("dark", 0.39, 2.0, (-1.0, 0, 0.46), "black", (0, 90, 0), 10),
           Lf(0.5, (-0.3, 0.05, 0.86), "leaf_dark", (1.6, 0.9, 0.28), 3), Lf(0.3, (0.7, -0.1, 0.9), "leaf", (1.3, 0.8, 0.3), 5),
           Rd((0.3, -0.3, 0.7), (0.6, -0.6, 1.0), 0.07, "bark", 0.03)]
    for x, y in ((-0.9, -0.5), (-0.7, -0.56), (0.9, 0.5)):
        log += [Cy(0.03, 0.16, (x, y, 0), "white", segs=6), sphere("cap", 0.09, (x, y, 0.16), (1, 1, 0.6), "mushroom", segs=8, rings=5)]
    single("log_hollow", log)
    # cave mouth
    cave = [Rk(1.9, (-2.0, 0.4, 1.3), "stone", (1, 1.1, 1.5), 1), Rk(1.9, (2.0, 0.4, 1.3), "stone_dark", (1, 1.1, 1.5), 2), Rk(2.2, (0, 0.6, 3.3), "stone", (1.7, 1.2, 0.8), 3),
            Rk(1.6, (0, 1.6, 1.6), "stone_dark", (2.2, 1, 1.6), 4), box("hole", (2.3, 1.2, 2.7), (0, -0.2, 1.3), "black", bev=0.5),
            Rk(0.5, (-2.6, -1.0, 0.25), "stone_light", (1, 1, 0.7), 5), Rk(0.4, (2.7, -0.9, 0.2), "stone_light", (1, 1, 0.7), 6),
            Lf(0.6, (-1.2, 0.2, 4.0), "leaf_dark", (1.5, 1, 0.4), 7), Lf(0.5, (1.5, 0.3, 3.9), "leaf", (1.4, 1, 0.4), 8)]
    cave += [cone("st", 0.12, 0.5, (x, -0.75, 2.62), "stone_light", (180, 0, 0), 5) for x in (-0.7, -0.2, 0.35, 0.8)]
    single("cave_mouth", cave)
    # hot spring
    hs = [disc("w", 1.55, (0, 0, 0.12), mat("#9fe8e0", 0.3, 0.4), segs=18), cyl("bed", 1.7, 0.1, (0, 0, 0), "stone_light", segs=18)]
    hs += [Rk(0.34 + (i % 3) * 0.06, polar(1.7, i * 30, 0.14), ["stone", "stone_light", "#b8a890"][i % 3], (1, 1, 0.7), i) for i in range(12)]
    single("hot_spring", hs, [empty("smoke", (0, 0, 0.3))])
    # geyser
    single("geyser", [lathe("g", [(1.0, 0), (0.8, 0.18), (0.5, 0.45), (0.3, 0.7), (0.22, 0.8), (0.14, 0.74), (0, 0.6)], m="#e8dcc0", segs=12),
                      torus("ring", 0.85, 0.07, (0, 0, 0.1), "#d8b890", segs=14, rsegs=4), disc("w", 0.16, (0, 0, 0.72), mat("#9fe8e0", 0.3, 0.5), segs=8)], [empty("smoke", (0, 0, 0.85))])
    # ruins: pillars
    col = lambda x, y, h, tilt=0: [cyl("c", 0.36, h, (x, y, 0.3), "stone_light", (tilt, 0, 0), 10, 0.31), cyl("b", 0.46, 0.18, (x, y, 0.3), "stone", segs=10),
                                   *[torus("r", 0.345, 0.03, (x, y, 0.3 + z), "stone", segs=10, rsegs=4) for z in (h * 0.3, h * 0.62) if tilt == 0]]
    rp = [box("dais", (4.6, 3.4, 0.3), (0, 0, 0.15), "stone", bev=0.06), box("step", (5.0, 3.8, 0.12), (0, 0, 0.06), "stone_dark", bev=0.04)]
    rp += col(-1.5, 0.6, 3.9) + [box("cap", (1.0, 1.0, 0.22), (-1.5, 0.6, 4.3), "stone", bev=0.04)] + col(0.2, 0.8, 2.6) + col(1.6, 0.2, 1.3)
    rp += [cyl("fallen", 0.33, 1.9, (0.4, -1.0, 0.62), "stone_light", (0, 90, 25), 10), Rk(0.3, (1.9, -1.2, 0.4), "stone_light", (1, 1, 0.7), 2), Lf(0.35, (-1.9, -1.2, 0.35), "leaf_dark", (1.3, 1, 0.5), 3),
           Lf(0.3, (0.2, 0.8, 2.95), "leaf", (1.3, 1.3, 0.4), 4)]
    single("ruins_pillars", rp)
    # ruins: arch
    ra = [box("l", (1.0, 1.0, 3.4), (-1.6, 0, 1.7), "stone_light", bev=0.06), box("r", (1.0, 1.0, 3.4), (1.6, 0, 1.7), "stone_light", bev=0.06),
          box("lb", (1.3, 1.3, 0.4), (-1.6, 0, 0.2), "stone", bev=0.05), box("rb", (1.3, 1.3, 0.4), (1.6, 0, 0.2), "stone", bev=0.05),
          box("top", (4.8, 1.1, 0.8), (0, 0, 3.8), "stone", bev=0.07), box("cap", (3.6, 0.9, 0.5), (0, 0, 4.45), "stone_light", (0, 4, 0), 0.06),
          torus("arc", 1.1, 0.16, (0, 0, 3.3), "stone_dark", (90, 0, 0), 14, 5)]
    ra += [box("carv", (0.5, 0.06, 0.5), (x, -0.52, z), "stone_dark", (0, 45, 0), 0.02) for x, z in ((-1.6, 2.4), (1.6, 2.4), (0, 3.8))]
    ra += [Lf(0.4, (-1.9, -0.2, 3.5), "leaf_dark", (1, 1, 1.6), 1), Lf(0.3, (-2.0, -0.3, 2.6), "leaf", (0.8, 0.8, 1.7), 2), Lf(0.45, (1.3, 0.2, 4.6), "leaf", (1.5, 1, 0.5), 3),
           Rk(0.4, (2.5, -0.8, 0.25), "stone_light", (1, 1, 0.7), 5)]
    single("ruins_arch", ra)
    # stone circle
    sc = []
    for i in range(8):
        a = i * 45 + 10
        x, y, _ = polar(3.0, a)
        if i == 5:
            sc.append(box("s", (0.8, 0.55, 2.8), (x * 0.9, y * 0.9, 0.3), "stone_dark", (80, 0, a), 0.1))
        else:
            h = 2.6 + (i % 3) * 0.6
            sc.append(box("s", (0.9, 0.6, h), (x, y, h / 2), ["stone", "stone_light", "stone_dark"][i % 3], (3 * (i % 2), 0, a + 90), 0.12))
    sc += [box("lintel", (2.9, 0.6, 0.5), (*polar(2.78, 32.5)[:2], 3.5), "stone_light", (0, 0, 122), 0.1), cyl("altar", 0.8, 0.5, (0, 0, 0), "stone", segs=8),
           box("rune", (0.5, 0.5, 0.04), (0, 0, 0.52), glow("#8fe8ff", 1.5), (0, 0, 45))]
    single("stone_circle", sc)
    # statue head
    sh = [Rk(1.5, (0, 0.2, 1.8), "stone", (0.95, 1, 1.45), 4, (0, 8, 0)), box("brow", (2.1, 0.5, 0.4), (0.1, -1.1, 2.9), "stone_dark", (0, 8, 0), 0.12),
          box("nose", (0.5, 0.7, 1.3), (0.15, -1.35, 2.2), "stone_light", (12, 8, 0), 0.14), box("eyeL", (0.55, 0.2, 0.3), (-0.45, -1.2, 2.6), "black", (0, 8, 0), 0.08),
          box("eyeR", (0.55, 0.2, 0.3), (0.75, -1.2, 2.5), "black", (0, 8, 0), 0.08), box("mouth", (1.1, 0.2, 0.2), (0.2, -1.2, 1.3), "stone_dark", (0, 8, 0), 0.06),
          box("chin", (1.5, 0.6, 0.6), (0.2, -0.95, 0.8), "stone", (0, 8, 0), 0.16), Lf(0.5, (-0.9, -0.3, 3.9), "leaf_dark", (1.5, 1.2, 0.4), 2), Lf(0.4, (1.1, 0.2, 3.5), "leaf", (1.2, 1.2, 0.5), 5),
          Rk(0.5, (-1.7, -0.9, 0.3), "stone_light", (1, 1, 0.7), 7)]
    single("statue_head", sh)
    # monolith
    mono = box("main", (1.5, 0.5, 6.0), (0, 0, 3.0), mat("#16161c", 0.25, 0, 0.3), bev=0.03)
    lines = [box("g", (0.06, 0.02, 4.6), (x, -0.26, 3.0), glow("neon_cyan", 3)) for x in (-0.45, 0.45)] + [box("g", (0.96, 0.02, 0.06), (0, -0.26, z), glow("neon_cyan", 3)) for z in (0.9, 3.0, 5.1)]
    lines.append(box("g", (0.3, 0.02, 0.3), (0, -0.26, 4.1), glow("neon_cyan", 3), (0, 45, 0)))
    base = box("base", (2.0, 1.0, 0.2), (0, 0, 0.1), "stone_dark", bev=0.05)
    m0 = join([mono, base], "main"); pivot(m0, (0, 0, 0))
    g0 = join(lines, "glow"); pivot(g0, (0, 0, 0))
    model("monolith", [m0, g0])
    # meteor
    met = [torus("rim", 1.5, 0.35, (0, 0, 0.05), "mud", segs=14, rsegs=5, scale=(1, 1, 0.7)), disc("pit", 1.5, (0, 0, 0.06), "#3a2c24", segs=14),
           Rk(0.85, (0, 0, 0.55), "#2c2830", (1, 1, 0.9), 3)]
    met += [Rk(0.3, polar(1.7, a, 0.2), "mud", (1, 1, 0.7), i) for i, a in enumerate((10, 95, 170, 260, 320))]
    cracks = [Rd(polar(0.2, a, 1.05), polar(0.78, a + 20, 0.5), 0.05, glow("neon_orange", 3)) for a in (0, 70, 150, 220, 290)] + [ico("core", 0.2, (0, 0, 1.2), m=glow("fire_core", 3), sub=1)]
    m0 = join(met, "main"); pivot(m0, (0, 0, 0))
    g0 = join(cracks, "glow"); pivot(g0, (0, 0, 0))
    model("meteor", [m0, g0])
    # crashed probe
    pr = [Rk(1.0, (0.3, 0.2, 0.1), "mud", (1.8, 1.5, 0.4), 2), cyl("body", 0.7, 1.7, (0, 0, 0.2), "hull", (0, 35, 20), 10), cyl("band", 0.72, 0.3, (0.25, 0.09, 0.56), "gold", (0, 35, 20), 10),
          cone("dish", 1.0, 0.4, (1.2, 0.5, 1.75), "hull", (0, 150, 20), 14), Rd((0.9, 0.35, 1.5), (1.3, 0.55, 2.0), 0.04, "steel"),
          box("panel", (1.6, 0.05, 0.7), (-0.9, -0.4, 0.75), "paint_blue", (20, 30, 10), 0.01), box("panel2", (1.5, 0.05, 0.7), (-0.2, 1.1, 0.3), "paint_blue", (80, 0, 30), 0.01),
          Rd((0, 0, 0.9), (-0.9, -0.4, 0.75), 0.04, "steel"), Rd((0.5, 0.2, 1.5), (0.4, -0.3, 2.4), 0.025, "steel")]
    m0 = join(pr, "main"); pivot(m0, (0, 0, 0))
    g0 = ico("glow", 0.09, (0.4, -0.3, 2.44), m=glow("paint_red", 4), sub=1)
    model("crashed_probe", [m0, g0])
    # shipwreck
    sw = []
    for i in range(7):
        x = -3.6 + i * 1.2
        w = 1.9 - abs(i - 3) * 0.35
        sw.append(torus("rib", w, 0.09, (x, 0, 0.5), "wood_dark", (90, 0, 90), 10, 4, (1, 1.15, 1)))
    sw += [box("keel", (8.4, 0.3, 0.3), (0, 0.6, 0.35), "wood_dark", (0, 0, 0), 0.05), box("pl", (7.6, 0.12, 1.3), (0, 1.5, 1.1), "wood", (-35, 0, 0), 0.03),
           box("pl2", (5.4, 0.12, 1.0), (-0.4, 1.95, 2.0), "wood_light", (-58, 0, 0), 0.03), box("pl3", (3.0, 0.12, 0.9), (1.9, -0.7, 0.5), "wood", (60, 0, 8), 0.03),
           Rd((0.5, 0.6, 0.5), (2.9, -1.4, 4.2), 0.13, "wood_dark", 0.08), Rd((2.2, -0.9, 3.2), (3.4, 0.2, 3.0), 0.05, "wood"),
           sheet([(2.2, -0.9, 3.2), (3.4, 0.2, 3.0), (3.0, 0.3, 1.6), (2.0, -0.5, 1.9)], [(0, 1, 2, 3)], "cloth"),
           Rk(0.5, (-3.9, -0.9, 0.25), "stone", (1, 1, 0.7), 2), cyl("barrel", 0.3, 0.6, (-2.2, -1.5, 0.3), "wood", (90, 0, 30), 10),
           torus("ring", 0.3, 0.03, (-2.05, -1.25, 0.3), "iron", (90, 0, 30), 10, 4)]
    single("shipwreck", sw)
    # burning stump
    bs = [Cy(0.5, 0.9, (0, 0, 0), "#2a2420", 0.38, 9), Cy(0.3, 0.5, (0.02, 0, 0.9), "#1c1816", 0.12, 7), Rd((0.2, 0.1, 0.5), (0.7, 0.3, 0.9), 0.09, "#2a2420", 0.04),
          *[Rd(polar(0.42, a, 0.05), polar(0.75, a, 0), 0.09, "#2a2420", 0.04) for a in (20, 140, 260)]]
    em = [ico("e", 0.07, polar(0.4, a, z), m=glow("neon_orange", 3), sub=1) for a, z in ((30, 0.5), (160, 0.75), (250, 0.3), (310, 0.85))] + [disc("top", 0.13, (0.02, 0, 1.41), glow("fire_core", 3), segs=7)]
    m0 = join(bs, "main"); pivot(m0, (0, 0, 0))
    g0 = join(em, "glow"); pivot(g0, (0, 0, 0))
    model("burning_stump", [m0, g0, empty("fire", (0.02, 0, 1.35))])
    # bones pile
    skull = lambda x, y, z, s, r=0: [ico("sk", 0.3 * s, (x, y, z), (1, 1.25, 0.95), "bone", (0, 0, r), 2), box("jaw", (0.3 * s, 0.34 * s, 0.14 * s), (x, y - 0.24 * s, z - 0.16 * s), "bone", (0, 0, r), 0.03),
                                     ico("e", 0.07 * s, (x - 0.1 * s, y - 0.27 * s, z + 0.04 * s), m="black", sub=1), ico("e", 0.07 * s, (x + 0.1 * s, y - 0.27 * s, z + 0.04 * s), m="black", sub=1)]
    bp = [torus("rib", 0.4 - abs(i - 2) * 0.04, 0.04, (-0.5 + i * 0.26, 0.1, 0.05), "bone", (90, 0, 90), 10, 4, (1, 1.5, 1)) for i in range(5)]
    bp += [Rd((-0.8, 0.1, 0.5), (0.8, 0.1, 0.6), 0.06, "bone"), *skull(0.75, -0.5, 0.26, 1.0, 25), Rd((-0.7, -0.6, 0.06), (0.1, -0.75, 0.06), 0.05, "bone"),
           ico("k", 0.08, (-0.72, -0.6, 0.07), m="bone", sub=1), ico("k", 0.08, (0.12, -0.75, 0.07), m="bone", sub=1)]
    single("bones_pile", bp)
    # giant skeleton
    gs = [torus("rib", 1.5 - abs(i - 3) * 0.18, 0.12, (-3.0 + i * 0.85, 0, 0.0), "bone", (90, 0, 90), 12, 5, (1, 1.55, 1)) for i in range(7)]
    gs += [Rd((-3.6, 0, 2.2), (3.2, 0, 2.5), 0.2, "bone", 0.12), *[ico("v", 0.24, (-3.3 + i * 0.6, 0, 2.25 + i * 0.03), m="bone", sub=1) for i in range(11)],
           ico("skull", 0.8, (3.9, 0, 1.4), (1.5, 0.9, 0.85), "bone", sub=2), box("jaw", (1.3, 0.8, 0.2), (4.2, 0, 0.7), "bone", (0, 12, 0), 0.06),
           ico("e", 0.2, (3.9, -0.62, 1.6), m="black", sub=1), ico("e", 0.2, (3.9, 0.62, 1.6), m="black", sub=1), Rd((-3.6, 0, 2.2), (-4.0, 0.3, 0.3), 0.12, "bone", 0.05)]
    single("giant_skeleton", gs)
    # tar pit with sinking skull
    tb = [disc("tar", 1.5, (0, 0, 0.04), mat("oil", 0.15), segs=16, scale=(1, 0.85, 1)), torus("edge", 1.5, 0.12, (0, 0, 0.02), "mud", segs=16, rsegs=4, scale=(1, 0.85, 0.5)),
          ico("skull", 0.5, (0.2, 0.1, 0.3), (1.2, 1, 0.9), "bone", (15, 0, 30), 2), Rd((0.5, -0.2, 0.3), (1.1, -0.8, 0.9), 0.1, "bone", 0.03), Rd((-0.1, -0.3, 0.3), (-0.5, -1.0, 0.8), 0.1, "bone", 0.03),
          ico("e", 0.12, (0.42, -0.28, 0.42), m="black", sub=1), ico("bub", 0.1, (-0.7, 0.3, 0.06), (1, 1, 0.5), mat("oil", 0.1), sub=1), ico("bub", 0.07, (-0.4, 0.6, 0.06), (1, 1, 0.5), mat("oil", 0.1), sub=1)]
    single("tar_bones", tb)
    # ice spire
    ice = mat("ice", 0.15, 0.25)
    single("ice_spire", [cone("s", 0.55, 4.0, (0, 0, 0), ice, (4, 3, 0), 5), cone("s", 0.4, 2.6, (0.6, 0.2, 0), ice, (-8, 12, 0), 5), cone("s", 0.35, 2.0, (-0.55, -0.2, 0), mat("#dff4ff", 0.15, 0.25), (6, -14, 0), 5),
                         cone("s", 0.3, 1.3, (0.1, -0.6, 0), ice, (18, 0, 0), 4), Rk(0.5, (0, 0, 0.1), "snow", (1.8, 1.6, 0.4), 3)])
    # lava rock
    lr = [Rk(0.95, (0, 0, 0.6), "#28242a", (1.2, 1, 0.85), 5), Rk(0.5, (0.9, 0.4, 0.3), "#1e1c22", (1, 1, 0.8), 6), Rk(0.4, (-0.9, -0.3, 0.25), "#28242a", (1, 1, 0.8), 7)]
    cr = [Rd((-0.2, -0.82, 0.9), (0.3, -0.9, 0.4), 0.05, glow("neon_orange", 3)), Rd((0.3, -0.9, 0.4), (0.7, -0.5, 0.15), 0.05, glow("neon_orange", 3)), Rd((-0.6, 0.2, 1.2), (0.2, 0.3, 1.38), 0.05, glow("fire_core", 3)),
          Rd((0.5, 0.75, 0.9), (0.9, 0.7, 0.4), 0.045, glow("neon_orange", 3)), disc("pool", 0.3, (-0.9, 0.7, 0.03), glow("neon_orange", 2.5), segs=8)]
    m0 = join(lr, "main"); pivot(m0, (0, 0, 0))
    g0 = join(cr, "glow"); pivot(g0, (0, 0, 0))
    model("lava_rock", [m0, g0])
    # waterfall rock
    wf = [Rk(1.9, (0, 0.6, 2.2), "stone", (1.0, 0.7, 1.35), 2), Rk(1.2, (-1.5, 0.4, 1.0), "stone_dark", (1, 0.8, 1.2), 3), Rk(1.1, (1.5, 0.5, 0.9), "stone_dark", (1, 0.8, 1.1), 4),
          box("water", (1.2, 0.12, 4.2), (0, -0.62, 2.3), mat("#7fd8ff", 0.2, 0.3), (-6, 0, 0), 0.05), disc("pool", 1.3, (0, -1.1, 0.05), mat("#7fd8ff", 0.2, 0.3), segs=14, scale=(1, 0.7, 1)),
          *[ico("foam", 0.22, (x, -0.95, 0.12), (1, 1, 0.5), "white", sub=1) for x in (-0.4, 0, 0.4)], Lf(0.5, (-1.0, 0.3, 4.5), "leaf", (1.4, 1, 0.5), 5), Lf(0.4, (1.2, 0.4, 4.1), "leaf_dark", (1.3, 1, 0.5), 6)]
    single("waterfall_rock", wf)
    # coral
    co = []
    for i, (a, r, h, m) in enumerate(((0, 0, 0.9, "#ff7a9a"), (60, 0.45, 0.6, "#ffa05a"), (170, 0.4, 0.7, "#ff7ad9"), (260, 0.5, 0.5, "#ffa05a"), (320, 0.3, 0.75, "#ff7a9a"))):
        x, y, _ = polar(r, a)
        co += [Rd((x, y, 0), (x + 0.05, y, h), 0.07, m, 0.05), Rd((x, y, h * 0.5), (x + 0.22, y + 0.1, h * 0.95), 0.05, m, 0.04), Rd((x, y, h * 0.4), (x - 0.2, y - 0.12, h * 0.8), 0.05, m, 0.04)]
    co.append(Rk(0.3, (0.1, 0.1, 0.05), "sand", (1.8, 1.6, 0.4), 2))
    single("coral", co)
    # driftwood
    single("driftwood", [Rd((-0.85, 0, 0.12), (0.8, 0.1, 0.16), 0.11, "#c8b8a0", 0.07), Rd((0.1, 0.05, 0.16), (0.55, 0.5, 0.34), 0.06, "#c8b8a0", 0.03), Rd((-0.3, 0, 0.14), (-0.6, -0.4, 0.3), 0.05, "#b8a890", 0.025),
                         ico("knot", 0.08, (-0.5, 0.02, 0.2), m="#a89880", sub=1)])


# -------------------------------------------------------------- vehicles --
def vehicles():
    def veh(name, hull, moving=(), **empties):
        h = join(hull, "hull"); pivot(h, (0, 0, 0))
        model(name, [h] + list(moving) + [empty(k, v) for k, v in empties.items()])

    def hull_shape(L, W, H, m, z0=-0.3, bow=0.35, rise=None, inset=0.6, bk=0.6):
        """Boat hull pointing -Y, deck at z0+H."""
        R = H * 0.35 if rise is None else rise
        n = 9
        verts, faces = [], []
        for i in range(n):
            t = i / (n - 1)
            y = -L / 2 + t * L
            k = math.sin(min(1, t / bow) * math.pi / 2) if t < bow else 1 - 0.12 * ((t - bow) / (1 - bow)) ** 2
            w = W / 2 * max(0.04, k)
            rise = (1 - min(1, t / bow)) ** 2 * R
            verts += [(-w, y, z0 + H + rise), (-w * inset, y, z0 + rise * bk), (w * inset, y, z0 + rise * bk), (w, y, z0 + H + rise)]
        for i in range(n - 1):
            a = i * 4
            faces += [(a, a + 4, a + 5, a + 1), (a + 1, a + 5, a + 6, a + 2), (a + 2, a + 6, a + 7, a + 3), (a + 3, a + 7, a + 4, a)]
        faces += [(0, 1, 2, 3), ((n - 1) * 4 + 3, (n - 1) * 4 + 2, (n - 1) * 4 + 1, (n - 1) * 4)]
        return solid(verts, faces, m, True)

    # raft
    raft = [cyl("log", 0.14, 2.5, (-0.6 + i * 0.3, 1.25, 0.02), ["wood", "wood_light", "wood_dark"][i % 3], (90, 0, 0), 8) for i in range(5)]
    raft += [Rd((-0.75, -0.8, 0.17), (0.75, -0.8, 0.17), 0.05, "rope"), Rd((-0.75, 0.8, 0.17), (0.75, 0.8, 0.17), 0.05, "rope"), Rd((0, 0.1, 0.1), (0, 0.1, 1.4), 0.04, "wood_dark"),
             Rd((-0.5, 0.1, 1.3), (0.5, 0.1, 1.3), 0.03, "wood_dark"), sheet([(-0.5, 0.08, 1.3), (0.5, 0.08, 1.3), (0.42, 0.0, 0.5), (-0.42, 0.0, 0.5)], [(0, 1, 2, 3)], "hide")]
    veh("veh_raft", raft, seat=(0, 0.5, 0.2))
    # sailing ship
    ss = [hull_shape(7.0, 2.4, 1.5, "wood"), hull_shape(7.06, 2.5, 0.24, "paint_blue", 1.0, rise=0.525, inset=0.98, bk=1), hull_shape(6.8, 2.2, 0.06, "wood_light", 1.2, rise=0.525, inset=1, bk=1),
          box("cabin", (1.7, 1.5, 0.9), (0, 2.5, 1.65), "wood_dark", bev=0.05), box("croof", (1.9, 1.7, 0.1), (0, 2.5, 2.13), "paint_blue", bev=0.03)]
    for y, h in ((-0.9, 6.9), (1.4, 5.6)):
        ss += [Rd((0, y, 1.2), (0, y, h + 0.3), 0.09, "wood_dark", 0.05), Rd((-1.5, y, h - 0.4), (1.5, y, h - 0.4), 0.05, "wood_dark"), Rd((-1.3, y, h - 2.9), (1.3, y, h - 2.9), 0.05, "wood_dark"),
               sheet([(-1.45, y - 0.05, h - 0.45), (1.45, y - 0.05, h - 0.45), (1.25, y - 0.5, h - 1.7), (1.25, y - 0.05, h - 2.85), (-1.25, y - 0.05, h - 2.85), (-1.25, y - 0.5, h - 1.7)],
                     [(0, 1, 2, 5), (5, 2, 3, 4)], "cloth")]
    ss += [Rd((0, -3.2, 1.9), (0, -4.3, 2.3), 0.05, "wood_dark"), sheet([(0, -0.9, 7.2), (0, -0.2, 7.05), (0, -0.9, 6.85)], [(0, 1, 2)], "cloth_red")]
    veh("veh_sailship", ss, seat=(0, 0, 1.4))
    # steamship
    st = [hull_shape(10.0, 3.0, 2.0, "#3c4654"), hull_shape(10.06, 3.1, 0.3, "paint_red", 1.45, rise=0.7, inset=0.98, bk=1), hull_shape(9.8, 2.8, 0.06, "wood_light", 1.72, rise=0.7, inset=1, bk=1),
          box("house", (2.0, 3.2, 1.3), (0, 0.8, 2.4), "plaster", bev=0.06), box("roof", (2.2, 3.5, 0.14), (0, 0.8, 3.1), "wood_dark", bev=0.03),
          cyl("funnel", 0.42, 2.4, (0, 1.6, 3.1), "black", segs=12), cyl("band", 0.44, 0.35, (0, 1.6, 4.9), "paint_red", segs=12),
          box("bridge", (1.5, 1.0, 0.9), (0, -0.5, 3.6), "plaster", bev=0.05), box("glass", (1.3, 0.06, 0.4), (0, -1.02, 3.7), "glass"),
          Rd((0, -3.4, 1.7), (0, -3.4, 4.2), 0.05, "wood_dark"), box("crate", (0.7, 0.7, 0.6), (0.6, -2.4, 2.1), "wood", bev=0.03), box("crate", (0.6, 0.6, 0.5), (-0.5, -2.7, 2.05), "wood_dark", bev=0.03)]
    st += [w for y in (0.2, 1.4) for x in (-1.03, 1.03) for w in win(x, y, 2.5, 0.5, 0.45, "x")]
    pw = []
    for sx in (-1, 1):
        o = join([cyl("w", 1.15, 0.5, (sx * 1.75 - 0.25, 2.6, 0.9), "paint_red", (0, 90, 0), 12), *[box("pd", (0.52, 0.12, 2.4), (sx * 1.75, 2.6, 0.9), "wood", (i * 45, 0, 0)) for i in range(4)]], "roll_paddle" + ("L" if sx < 0 else "R"))
        pivot(o, (sx * 1.75, 2.6, 0.9)); pw.append(o)
    veh("veh_steamship", st, pw, smoke=(0, 1.6, 5.6), seat=(0, -2, 1.8))
    # cargo ship
    cs = [hull_shape(14.0, 3.8, 2.4, "#2f4f7a", bow=0.25), hull_shape(14.06, 3.9, 0.3, "white", 1.85, 0.25, rise=0.84, inset=0.98, bk=1), hull_shape(13.8, 3.6, 0.06, "concrete", 2.12, 0.25, rise=0.84, inset=1, bk=1),
          box("tower", (3.0, 2.0, 3.2), (0, 5.6, 3.8), "white", bev=0.08), box("bridge", (3.6, 1.4, 0.9), (0, 5.4, 5.8), "white", bev=0.06), box("glass", (3.3, 0.06, 0.45), (0, 4.68, 5.9), "glass"),
          cyl("funnel", 0.5, 1.2, (0, 6.2, 6.2), "paint_red", segs=10), Rd((0, 5.0, 6.2), (0, 5.0, 7.3), 0.04, "steel")]
    cols = ["paint_red", "paint_blue", "paint_yellow", "paint_green", "#e8843a", "white"]
    k = 0
    for yi in range(4):
        for xi in range(2):
            for zi in range(2 if (yi + xi) % 3 else 3):
                cs.append(box("cont", (1.5, 2.3, 0.95), (-0.8 + xi * 1.6, -4.4 + yi * 2.45, 2.7 + zi * 0.97), cols[k % 6], bev=0.03)); k += 1
    veh("veh_cargoship", cs, smoke=(0, 6.2, 7.5), seat=(0, 0, 2.3))
    # rocket
    rk = [lathe("body", [(0, 1.4), (0.9, 1.4), (1.05, 2.4), (1.0, 8.6), (0.7, 10.2), (0.3, 11.4), (0, 12.0)], m="white", segs=14), cyl("band", 1.07, 0.7, (0, 0, 7.6), "paint_red", segs=14),
          cyl("band2", 1.07, 0.4, (0, 0, 3.0), "paint_red", segs=14), cyl("nozzle", 0.55, 0.9, (0, 0, 0.55), "steel", segs=12, r2=0.75), torus("win", 0.34, 0.07, (0, -1.03, 9.0), "steel", (90, 0, 0), 12, 5),
          disc("glass", 0.32, (0, -1.06, 9.0), "glass", (90, 0, 0), 12)]
    for a in (45, 135, 225, 315):
        x, y, _ = polar(1.0, a)
        rk.append(solid([(x * 0.9 - y * 0.06, y * 0.9 + x * 0.06, 4.4), (x * 2.2 - y * 0.03, y * 2.2 + x * 0.03, 0.2), (x * 2.2 - y * 0.03, y * 2.2 + x * 0.03, 1.6), (x * 0.9 - y * 0.06, y * 0.9 + x * 0.06, 1.5),
                         (x * 0.9 + y * 0.06, y * 0.9 - x * 0.06, 4.4), (x * 2.2 + y * 0.03, y * 2.2 - x * 0.03, 0.2), (x * 2.2 + y * 0.03, y * 2.2 - x * 0.03, 1.6), (x * 0.9 + y * 0.06, y * 0.9 - x * 0.06, 1.5)],
                        [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "paint_red"))
        rk.append(Rd((x * 2.1, y * 2.1, 0.9), (x * 2.1, y * 2.1, 0.0), 0.09, "steel"))
    veh("veh_rocket", rk, fire=(0, 0, 0.5), seat=(0, 0, 8.6))
    # saucer
    sa = [lathe("disc", [(0, 0.5), (1.4, 0.55), (2.7, 0.95), (3.0, 1.15), (2.7, 1.4), (1.5, 1.75), (0, 1.8)], m=mat("synth", 0.3, 0, 0.5), segs=20), sphere("dome", 1.1, (0, 0, 1.7), (1, 1, 0.7), mat("#3af0ff", 0.1, 0.6), segs=14, rings=8),
          *[Rd(polar(1.5, a, 0.6), polar(2.1, a, 0.0), 0.07, "synth_light") for a in (30, 150, 270)], *[ico("pad", 0.16, polar(2.1, a, 0.06), (1, 1, 0.4), "synth_light", sub=1) for a in (30, 150, 270)]]
    ring = join([torus("ring", 3.0, 0.1, (0, 0, 1.15), glow("neon_cyan", 3), segs=24, rsegs=5), *[ico("l", 0.12, polar(3.0, a, 1.15), m=glow("neon_pink", 3), sub=1) for a in range(0, 360, 45)]], "spin_ring")
    pivot(ring, (0, 0, 1.15))
    veh("veh_saucer", sa, [ring], seat=(0, 0, 1.6))
    # lightship
    ls = [hull_shape(8.0, 2.2, 1.0, "lyra_white", z0=0.3, bow=0.5), box("keel", (0.3, 6.6, 0.25), (0, 0.4, 0.42), "lyra_gold", bev=0.08), torus("arc", 1.35, 0.08, (0, 1.2, 1.55), "lyra_gold", (90, 0, 0), 20, 5),
          ico("gem", 0.3, (0, -3.6, 1.6), (1, 1, 1.5), glow("lyra_violet", 3), sub=1), Rd((0, 0.6, 1.3), (0, 0.9, 4.0), 0.06, "lyra_gold", 0.03)]
    sails = [sheet([(0, 0.9, 4.0), (0, 3.4, 1.5), (0, 0.7, 1.5)], [(0, 1, 2)], mat("lyra_violet", 0.3, 1.2)), sheet([(0, 0.5, 3.6), (0, -2.2, 1.5), (0, 0.4, 1.5)], [(0, 1, 2)], mat("#c8b0ff", 0.3, 1.2)),
             sheet([(-1.0, 0.5, 1.2), (-3.0, 2.4, 1.6), (-1.0, 2.6, 1.2)], [(0, 1, 2)], mat("lyra_violet", 0.3, 1.2)), sheet([(1.0, 0.5, 1.2), (3.0, 2.4, 1.6), (1.0, 2.6, 1.2)], [(0, 1, 2)], mat("lyra_violet", 0.3, 1.2))]
    veh("veh_lightship", ls + sails, seat=(0, 0, 1.4))
    # wagon with ox
    wg = [box("bed", (1.3, 2.0, 0.3), (0, 0.9, 0.75), "wood", bev=0.04), *[torus("hoop", 0.66, 0.04, (0, 0.1 + i * 0.55, 0.9), "wood_dark", (90, 0, 0), 12, 4) for i in range(4)],
          cyl("cover", 0.68, 1.9, (0, 1.85, 0.95), "cloth", (90, 0, 0), 12), Rd((0, -0.1, 0.7), (0, -1.0, 0.6), 0.04, "wood_dark"),
          ico("ox", 0.42, (0, -1.5, 0.72), (0.85, 1.5, 0.9), "fur_brown", sub=2), ico("head", 0.24, (0, -2.25, 0.85), (0.9, 1.1, 0.9), "fur_brown", sub=2), ico("nose", 0.12, (0, -2.45, 0.78), m="fur_tan", sub=1),
          Rd((-0.15, -2.2, 1.0), (-0.38, -2.3, 1.2), 0.04, "bone", 0.01), Rd((0.15, -2.2, 1.0), (0.38, -2.3, 1.2), 0.04, "bone", 0.01),
          *[Rd((x, y, 0.55), (x, y, 0.0), 0.08, "fur_dark") for x in (-0.22, 0.22) for y in (-1.95, -1.1)]]
    wh = [wheel("roll_w%d" % i, x, y, 0.42, 0.42, 0.1) for i, (x, y) in enumerate(((-0.75, 0.3), (0.75, 0.3), (-0.75, 1.5), (0.75, 1.5)))]
    veh("veh_wagon", wg, wh, seat=(0, 0.9, 0.9))
    # steam train
    tr = [box("frame", (1.5, 6.2, 0.3), (0, 0, 0.75), "black", bev=0.04), cyl("boiler", 0.72, 3.7, (0, 0.9, 1.6), "paint_red", (90, 0, 0), 14), cyl("front", 0.74, 0.3, (0, -2.75, 1.6), "black", (90, 0, 0), 14),
          cyl("stack", 0.22, 0.9, (0, -2.2, 2.25), "black", segs=10, r2=0.32), cyl("dome", 0.3, 0.4, (0, -1.0, 2.25), "brass", segs=10), box("cab", (1.6, 1.7, 1.9), (0, 1.7, 1.85), "paint_red", bev=0.06),
          box("roof", (1.9, 2.0, 0.14), (0, 1.7, 2.85), "black", bev=0.04), *win(-0.82, 1.7, 2.1, 0.8, 0.6, "x"), *win(0.82, 1.7, 2.1, 0.8, 0.6, "x"), box("cow", (1.5, 0.5, 0.5), (0, -3.2, 0.5), "black", (25, 0, 0), 0.03),
          box("tender", (1.5, 1.2, 1.0), (0, 2.75, 1.4), "black", bev=0.05), ico("coal", 0.5, (0, 2.75, 1.85), (1.2, 1, 0.5), "coal", sub=1), ico("lamp", 0.16, (0, -2.95, 2.0), m=glow("fire_core", 2), sub=1)]
    wh = [wheel("roll_w%d" % i, x, y, 0.5, 0.5, 0.14, "black", "paint_red") for i, (x, y) in enumerate(((-0.8, -2.0), (0.8, -2.0), (-0.8, -0.6), (0.8, -0.6), (-0.8, 0.9), (0.8, 0.9), (-0.8, 2.4), (0.8, 2.4)))]
    veh("veh_train", tr, wh, smoke=(0, -2.2, 3.2), seat=(0, 1.7, 1.2))
    # truck
    tk = [box("chassis", (1.7, 5.2, 0.25), (0, 0, 0.6), "asphalt", bev=0.03), box("cab", (1.8, 1.5, 1.5), (0, -1.8, 1.45), "paint_blue", bev=0.12), box("hood", (1.7, 0.8, 0.8), (0, -2.45, 1.05), "paint_blue", bev=0.1),
          box("glass", (1.6, 0.06, 0.6), (0, -2.56, 1.75), "glass", (-10, 0, 0)), *win(-0.92, -1.75, 1.75, 0.8, 0.5, "x"), *win(0.92, -1.75, 1.75, 0.8, 0.5, "x"),
          box("back", (1.9, 3.4, 1.7), (0, 0.9, 1.6), "cloth", bev=0.14), box("bedw", (1.95, 3.45, 0.5), (0, 0.9, 0.95), "wood", bev=0.03), box("bumper", (1.8, 0.14, 0.2), (0, -2.9, 0.6), "steel", bev=0.03),
          ico("l", 0.11, (-0.6, -2.88, 1.0), m=glow("fire_core", 1.5), sub=1), ico("l", 0.11, (0.6, -2.88, 1.0), m=glow("fire_core", 1.5), sub=1)]
    wh = [wheel("roll_w%d" % i, x, y, 0.42, 0.42, 0.3, "black", "steel") for i, (x, y) in enumerate(((-0.85, -1.9), (0.85, -1.9), (-0.85, 0.6), (0.85, 0.6), (-0.85, 1.7), (0.85, 1.7)))]
    veh("veh_truck", tk, wh, seat=(0, 0.9, 1.2))
    # hover hauler
    hv = [box("body", (2.2, 5.0, 0.9), (0, 0, 1.0), "hull", bev=0.3), box("cab", (1.8, 1.6, 0.7), (0, -1.4, 1.65), mat("#3af0ff", 0.1, 0.5), bev=0.25), box("cargo", (1.9, 2.6, 0.8), (0, 0.9, 1.75), "hull_dark", bev=0.1),
          box("stripe", (2.24, 5.0, 0.12), (0, 0, 1.0), "paint_blue", bev=0.02), box("fin", (0.1, 1.0, 0.7), (0, 2.2, 2.3), "hull", (20, 0, 0), 0.03)]
    hv += [cyl("pad", 0.5, 0.14, (x, y, 0.42), glow("neon_cyan", 3), segs=12) for x in (-0.8, 0.8) for y in (-1.6, 1.6)] + [cyl("padh", 0.56, 0.18, (x, y, 0.54), "hull_dark", segs=12) for x in (-0.8, 0.8) for y in (-1.6, 1.6)]
    veh("veh_hover", hv, seat=(0, 0.9, 1.5))


# ------------------------------------------------------------- buildings --
def timber_frame(w, d, h, z0):
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            out.append(box("post", (0.16, 0.16, h), (sx * w / 2, sy * d / 2, z0 + h / 2), "wood_dark", bev=0.02))
    return out


def age5():
    # town hall
    p = [part("p00_base", [Bx((8.6, 6.6, 0.5), (0, 0, 0.25), "stone", bev=0.06), Bx((3.4, 1.2, 0.3), (0, -3.6, 0.15), "stone_light"), Bx((2.8, 0.7, 0.16), (0, -4.2, 0.08), "stone_light")]),
         part("p01_ground", [Bx((7.8, 5.8, 2.6), (0, 0, 1.8), "plaster", bev=0.05), *timber_frame(7.8, 5.8, 2.6, 0.5), *door(0, -2.93, 1.1, 1.8), *[w for x in (-2.6, -1.4, 1.4, 2.6) for w in win(x, -2.92, 1.95, 0.6, 0.9)]]),
         part("p02_upper", [Bx((8.1, 6.1, 0.22), (0, 0, 3.2), "wood_dark", bev=0.03), Bx((7.8, 5.8, 2.0), (0, 0, 4.3), "plaster", bev=0.05), *timber_frame(7.8, 5.8, 2.0, 3.3),
                            *[w for x in (-2.6, -1.3, 0, 1.3, 2.6) for w in win(x, -2.92, 4.4, 0.6, 0.8)], *[Bx((0.12, 0.1, 2.0), (x, -2.93, 4.3), "wood_dark", (0, 20 * s, 0), 0.01) for x, s in ((-3.3, 1), (3.3, -1))]]),
         part("p03_roof", [gable(6.4, 8.4, 2.0, (0, 0, 5.3), "roof_red", "x", 0.25, "plaster")]),
         part("p04_porch", [Bx((3.6, 1.3, 0.14), (0, -3.5, 3.0), "roof_red", (8, 0, 0), 0.03), *[Cy(0.1, 2.5, (x, -4.0, 0.5), "wood_light", segs=8) for x in (-1.5, 1.5)]]),
         part("p05_tower", [Bx((1.9, 1.9, 2.4), (0, -0.6, 7.2), "plaster", bev=0.05), Bx((0.8, 0.08, 1.0), (0, -1.56, 7.3), "black", bev=0.02), ico("bell", 0.3, (0, -1.5, 7.4), (1, 1, 1.2), "brass", sub=2),
                            pyramid("cap", 2.4, 2.4, 1.5, (0, -0.6, 8.4), "roof_red")]),
         part("p06_flag", flag(0, -0.6, 9.8, 11.2, "cloth_blue", 1.1))]
    bldg("bld_townhall", p, (0, -4.8, 0))
    # cabin
    logs = [cyl("log", 0.17, 3.9, (-1.95, -1.6 if j == 0 else 1.6, 0.25 + i * 0.32), ["wood", "wood_light"][i % 2], (0, 90, 0), 8) for i in range(6) for j in range(2)]
    logs += [cyl("log", 0.17, 3.5, (-1.8 if j == 0 else 1.8, 1.75, 0.41 + i * 0.32), ["wood_light", "wood"][i % 2], (90, 0, 0), 8) for i in range(5) for j in range(2)]
    p = [part("p00_floor", [Bx((4.2, 3.6, 0.2), (0, 0, 0.1), "stone", bev=0.05)]),
         part("p01_walls", logs + [Bx((3.5, 3.1, 1.9), (0, 0, 1.1), "wood_dark", bev=0.02), *door(0, -1.77, 0.7, 1.3), *win(-1.1, -1.77, 1.2, 0.5, 0.5), *win(1.1, -1.77, 1.2, 0.5, 0.5)]),
         part("p02_roof", [gable(4.6, 4.0, 1.5, (0, 0, 2.1), "roof_blue", "y", 0.2, "wood"), Bx((4.3, 0.1, 0.1), (0, -2.0, 2.1), "wood_dark")]),
         part("p03_chimney", [Bx((0.7, 0.7, 2.9), (1.3, 1.0, 2.0), "stone", bev=0.06), Bx((0.85, 0.85, 0.2), (1.3, 1.0, 3.5), "stone_dark", bev=0.04)]),
         part("p04_decor", [Bx((0.5, 0.5, 0.4), (-1.6, -2.1, 0.2), "wood", bev=0.03), cyl("bar", 0.25, 0.6, (1.5, -2.1, 0), "wood_light", segs=10), Rk(0.2, (2.3, -1.4, 0.1), "stone_light", (1, 1, 0.7), 2)])]
    bldg("bld_cabin", p, (0, -2.5, 0), smoke=(1.3, 1.0, 3.7))
    # barn
    p = [part("p00_base", [Bx((5.6, 4.6, 0.3), (0, 0, 0.15), "stone", bev=0.05)]),
         part("p01_walls", [Bx((5.2, 4.2, 2.9), (0, 0, 1.75), "paint_red", bev=0.04), *[Bx((0.14, 0.1, 2.9), (x, -2.12, 1.75), "white", bev=0.01) for x in (-2.55, 2.55)], Bx((5.2, 0.1, 0.14), (0, -2.12, 3.15), "white"),
                            Bx((2.0, 0.1, 2.1), (0, -2.12, 1.35), "wood_dark", bev=0.02), Bx((2.2, 0.08, 0.14), (0, -2.15, 2.45), "white"), *[Bx((0.14, 0.08, 2.1), (x, -2.15, 1.35), "white") for x in (-1.05, 0, 1.05)],
                            Bx((2.6, 0.06, 0.12), (-0.02, -2.16, 1.35), "white", (0, 38, 0)), Bx((2.6, 0.06, 0.12), (0.02, -2.16, 1.35), "white", (0, -38, 0))]),
         part("p02_roof", [solid([(-2.8, -2.4, 3.2), (-1.7, -2.4, 4.6), (0, -2.4, 5.2), (1.7, -2.4, 4.6), (2.8, -2.4, 3.2), (-2.8, 2.4, 3.2), (-1.7, 2.4, 4.6), (0, 2.4, 5.2), (1.7, 2.4, 4.6), (2.8, 2.4, 3.2)],
                                [(0, 5, 6, 1), (1, 6, 7, 2), (2, 7, 8, 3), (3, 8, 9, 4), (0, 1, 2, 3, 4), (9, 8, 7, 6, 5), (0, 4, 9, 5)], "slate")]),
         part("p03_loft", [Bx((0.9, 0.1, 0.8), (0, -2.42, 3.9), "wood_dark", bev=0.02), Bx((1.1, 0.08, 0.1), (0, -2.44, 3.45), "white"), Rd((0, -2.4, 4.6), (0, -3.0, 4.6), 0.05, "wood_dark"),
                           ico("hay", 0.4, (0, -2.3, 3.75), (1.1, 0.5, 0.7), "thatch", sub=1)]),
         part("p04_decor", [cyl("hay", 0.45, 0.8, (2.2, -2.9, 0.45), "thatch", (90, 0, 20), 10), cyl("hay", 0.45, 0.8, (-2.6, -2.6, 0), "thatch", segs=10), Rd((-1.9, -2.3, 0), (-1.7, -2.25, 1.6), 0.03, "wood")])]
    bldg("bld_barn", p, (0, -2.9, 0))
    # bakery
    p = [part("p00_base", [Bx((4.5, 3.8, 0.25), (0, 0, 0.12), "stone_light", bev=0.05)]),
         part("p01_walls", [Bx((4.1, 3.4, 2.2), (0, 0, 1.3), "plaster", bev=0.06), *timber_frame(4.1, 3.4, 2.2, 0.2), *door(-0.9, -1.72, 0.7, 1.35), *win(0.8, -1.72, 1.35, 1.1, 0.8), Bx((1.5, 0.4, 0.08), (0.8, -1.9, 0.92), "wood")]),
         part("p02_roof", [gable(3.8, 4.7, 1.5, (0, 0, 2.4), "roof_red", "x", 0.25, "plaster")]),
         part("p03_oven", [Bx((1.3, 1.2, 4.3), (1.2, 1.2, 2.2), "brick", bev=0.06), Bx((1.5, 1.4, 0.22), (1.2, 1.2, 4.4), "stone_dark", bev=0.04), Bx((0.6, 0.1, 0.45), (1.2, 0.58, 0.9), "black", bev=0.03)]),
         part("p04_sign", [Rd((-1.6, -1.75, 2.3), (-1.6, -2.5, 2.3), 0.035, "iron"), ico("bread", 0.3, (-1.6, -2.4, 1.95), (1.5, 0.5, 0.8), "#d8a050", sub=2), Bx((1.2, 0.5, 0.1), (0.8, -2.2, 2.0), "cloth_red", (25, 0, 0), 0.02),
                           *[ico("loaf", 0.12, (0.4 + i * 0.4, -1.95, 1.02), (1.3, 0.8, 0.7), "#d8a050", sub=1) for i in range(3)]])]
    bldg("bld_bakery", p, (-0.9, -2.5, 0), smoke=(1.2, 1.2, 4.7))
    # smithy
    p = [part("p00_floor", [Bx((5.0, 4.2, 0.2), (0, 0, 0.1), "stone_dark", bev=0.05)]),
         part("p01_frame", [*[Bx((0.22, 0.22, 2.5), (x, y, 1.45), "wood_dark", bev=0.02) for x in (-2.2, 2.2) for y in (-1.8, 1.8)], Bx((4.8, 0.2, 0.2), (0, -1.8, 2.7), "wood_dark"), Bx((4.8, 0.2, 0.2), (0, 1.8, 2.7), "wood_dark"),
                            Bx((4.6, 0.25, 2.4), (0, 1.8, 1.4), "stone", bev=0.05)]),
         part("p02_forge", [Bx((1.6, 1.2, 1.0), (1.2, 1.0, 0.7), "stone", bev=0.08), Bx((1.1, 0.8, 0.12), (1.2, 1.0, 1.22), glow("neon_orange", 2.5)), Bx((1.0, 1.0, 3.0), (1.2, 1.3, 2.8), "stone_dark", bev=0.06),
                            Bx((1.2, 1.2, 0.2), (1.2, 1.3, 4.3), "stone", bev=0.04)]),
         part("p03_roof", [gable(4.6, 5.4, 1.3, (0, 0, 2.8), "slate", "x", 0.25, "wood")]),
         part("p04_tools", [Bx((0.7, 0.35, 0.3), (-0.6, -0.3, 0.95), "iron", bev=0.05), Bx((0.3, 0.25, 0.3), (-0.6, -0.3, 0.65), "iron", bev=0.03), cyl("stump", 0.32, 0.4, (-0.6, -0.3, 0.2), "wood", segs=10),
                            ico("bellows", 0.35, (0.1, 1.0, 0.75), (1.4, 0.8, 0.5), "hide", sub=1), cyl("tub", 0.4, 0.5, (-1.6, 0.8, 0.2), "wood_light", segs=10), disc("water", 0.35, (-1.6, 0.8, 0.68), "water", segs=10),
                            Rd((-1.9, -1.6, 0.2), (-1.8, -1.7, 1.5), 0.03, "iron"), Rd((-1.6, -1.6, 0.2), (-1.65, -1.7, 1.4), 0.03, "wood")])]
    bldg("bld_smithy", p, (0, -2.6, 0), smoke=(1.2, 1.3, 4.5), fire=(1.2, 1.0, 1.3))
    # school
    p = [part("p00_base", [Bx((5.0, 4.4, 0.3), (0, 0, 0.15), "stone", bev=0.05), Bx((1.6, 0.8, 0.18), (0, -2.5, 0.09), "stone_light")]),
         part("p01_walls", [Bx((4.6, 4.0, 2.6), (0, 0, 1.6), "paint_red", bev=0.05), *[Bx((0.14, 0.12, 2.6), (x, -2.02, 1.6), "white") for x in (-2.25, 2.25)], *door(0, -2.02, 0.8, 1.5, "white"),
                            *[w for x in (-1.4, 1.4) for w in win(x, -2.02, 1.7, 0.6, 1.0)], *[w for y in (-0.8, 0.8) for x in (-2.32, 2.32) for w in win(x, y, 1.7, 0.6, 1.0, "x")]]),
         part("p02_roof", [gable(5.0, 4.6, 1.5, (0, 0, 2.9), "slate", "y", 0.2, "paint_red")]),
         part("p03_cupola", [Bx((0.9, 0.9, 0.9), (0, -1.2, 4.6), "white", bev=0.04), Bx((0.5, 0.06, 0.5), (0, -1.66, 4.6), "black", bev=0.02), ico("bell", 0.18, (0, -1.6, 4.6), (1, 1, 1.2), "brass", sub=1),
                             pyramid("cap", 1.2, 1.2, 0.8, (0, -1.2, 5.05), "slate")]),
         part("p04_decor", flag(1.9, -2.6, 0, 3.4, "cloth_blue", 0.9) + [Bx((0.9, 0.06, 0.5), (-1.4, -2.3, 0.6), "wood_dark", (-12, 0, 0), 0.02)])]
    bldg("bld_school", p, (0, -3.0, 0))
    # bandstand
    oct_floor = [cyl("f", 2.1, 0.5, (0, 0, 0), "wood_light", segs=8), cyl("f2", 2.2, 0.12, (0, 0, 0.5), "wood", segs=8), Bx((1.0, 0.7, 0.25), (0, -2.2, 0.12), "wood_light"), Bx((1.0, 0.5, 0.42), (0, -2.0, 0.21), "wood_light")]
    posts = [Cy(0.08, 2.2, polar(1.9, a + 22.5, 0.6), "white", segs=8) for a in range(0, 360, 45)]
    rails = [Rd(polar(1.9, a + 22.5, 1.2), polar(1.9, a + 67.5, 1.2), 0.04, "white") for a in range(0, 360, 45) if a != 225]
    roof = [cone("roof", 2.6, 1.3, (0, 0, 2.8), "paint_red", segs=8), *[poly("stripe", [(0, 0, 4.12), polar(2.62, a + 22.5, 2.79), polar(2.62, a + 67.5, 2.79)], [(0, 1, 2)], "white") for a in range(0, 360, 90)],
            ico("ball", 0.16, (0, 0, 4.2), m="brass", sub=1)]
    bunting = [sheet([polar(1.95, a, 2.75), polar(1.95, a + 9, 2.75), polar(1.95, a + 4.5, 2.5)], [(0, 1, 2)], ["cloth_red", "cloth_yellow", "cloth_blue", "cloth_green"][i % 4]) for i, a in enumerate(range(0, 360, 12))]
    p = [part("p00_floor", oct_floor), part("p01_posts", posts + rails), part("p02_roof", roof), part("p03_bunting", bunting)]
    bldg("bld_bandstand", p, (0, -2.8, 0))
    # stone tower
    p = [part("p00_base", [Cy(1.7, 0.5, (0, 0, 0), "stone_dark", 1.55, 12)]),
         part("p01_shaft", [Cy(1.45, 5.6, (0, 0, 0.5), "stone", 1.3, 12), *door(0, -1.44, 0.6, 1.2), *[Bx((0.16, 0.2, 0.6), (*polar(1.36, a)[:2], z), "black") for a, z in ((270, 3.2), (0, 4.2), (180, 4.6), (90, 3.0))],
                            *[torus("band", 1.42 - z * 0.02, 0.06, (0, 0, z), "stone_light", segs=12, rsegs=4) for z in (2.2, 4.4)]]),
         part("p02_top", [Cy(1.6, 0.9, (0, 0, 6.1), "stone_light", 1.6, 12), *[Bx((0.6, 0.35, 0.55), (*polar(1.45, a)[:2], 7.25), "stone", (0, 0, a + 90), 0.04) for a in range(0, 360, 45)]]),
         part("p03_flag", flag(0, 0, 7.0, 8.6, "cloth_red", 0.9))]
    bldg("bld_stonetower", p, (0, -2.0, 0), muzzle=(0, 0, 7.4))
    # stone wall
    p = [part("p00_wall", [Bx((4.0, 0.9, 2.2), (0, 0, 1.1), "stone", bev=0.06), Bx((4.1, 1.05, 0.3), (0, 0, 0.15), "stone_dark", bev=0.04),
                           *[Bx((0.5, 0.06, 0.25), (-1.5 + (i % 4) * 1.0 + (0.3 if (i // 4) % 2 else 0), s * 0.46, 0.6 + (i // 4) * 0.5), "stone_light", bev=0.02) for i in range(12) for s in (-1, 1)]]),
         part("p01_crenel", [Bx((0.7, 0.9, 0.6), (-1.65 + i * 1.1, 0, 2.5), "stone_light", bev=0.05) for i in range(4)])]
    bldg("bld_stonewall", p)
    # barracks
    p = [part("p00_base", [Bx((6.2, 4.0, 0.25), (0, 0, 0.12), "stone", bev=0.05)]),
         part("p01_walls", [Bx((5.8, 3.6, 2.4), (0, 0, 1.45), "wood", bev=0.04), *timber_frame(5.8, 3.6, 2.4, 0.25), *door(0, -1.82, 0.9, 1.6), *[w for x in (-2.0, 2.0) for w in win(x, -1.82, 1.6, 0.6, 0.6)]]),
         part("p02_roof", [gable(4.2, 6.4, 1.6, (0, 0, 2.65), "roof_red", "x", 0.25, "wood")]),
         part("p03_shields", [cyl("sh", 0.32, 0.08, (x, -1.86, 1.3 if abs(x) > 1.5 else 2.3), m, (90, 0, 0), 10) for x, m in ((-1.2, "paint_red"), (1.2, "paint_blue"), (-2.75, "paint_yellow"), (2.75, "paint_green"))]),
         part("p04_yard", [Cy(0.06, 1.3, (-2.4, -2.8, 0), "wood_dark", segs=6), cyl("tgt", 0.42, 0.1, (-2.4, -2.75, 1.25), "thatch", (90, 0, 0), 12), cyl("tgt2", 0.24, 0.02, (-2.4, -2.86, 1.25), "paint_red", (90, 0, 0), 10),
                           Cy(0.1, 1.5, (2.4, -2.8, 0), "wood", segs=6), ico("dummy", 0.25, (2.4, -2.8, 1.6), m="thatch", sub=1), Rd((2.0, -2.8, 1.2), (2.8, -2.8, 1.2), 0.06, "wood"),
                           *flag(2.9, -1.4, 2.6, 4.6, "cloth_red", 0.9)])]
    bldg("bld_barracks", p, (0, -2.6, 0))
    # harbor
    piles = [Cy(0.16, 1.6, (x, y, -0.7), "wood_dark", segs=8) for x in (-1.6, 1.6) for y in (-4.0, -2.4, -0.8)]
    p = [part("p00_quay", [Bx((8.4, 4.2, 1.5), (0, 2.2, 0.05), "stone", bev=0.08), Bx((8.6, 0.4, 0.2), (0, 0.2, 0.75), "stone_light", bev=0.04)]),
         part("p01_pier", piles + [Bx((3.6, 4.6, 0.16), (0, -2.2, 0.8), "wood_light", bev=0.02), *[Bx((3.6, 0.04, 0.17), (0, -4.3 + i * 0.5, 0.8), "wood_dark") for i in range(9)]]),
         part("p02_office", [Bx((2.6, 2.2, 1.9), (-2.4, 2.8, 1.75), "plaster", bev=0.05), gable(2.6, 3.0, 1.0, (-2.4, 2.8, 2.7), "roof_blue", "x", 0.2, "plaster"), *door(-2.4, 1.68, 0.6, 1.2), *win(-1.6, 1.68, 1.95, 0.4, 0.5)]),
         part("p03_crane", [Cy(0.16, 3.6, (2.2, 0.9, 0.8), "wood_dark", segs=8), Rd((2.2, 0.9, 4.2), (2.2, -2.2, 5.2), 0.1, "wood", 0.07), Rd((2.2, 0.9, 2.2), (2.2, -0.6, 4.6), 0.05, "wood_dark"),
                            Rd((2.2, -2.2, 5.2), (2.2, -2.2, 3.4), 0.02, "rope"), Bx((0.6, 0.6, 0.5), (2.2, -2.2, 3.1), "wood", bev=0.03)]),
         part("p04_goods", [Bx((0.8, 0.8, 0.7), (0.4, 2.4, 1.15), "wood", bev=0.03), Bx((0.6, 0.6, 0.5), (0.5, 2.5, 1.75), "wood_light", bev=0.03), cyl("bar", 0.3, 0.7, (1.4, 3.0, 0.8), "wood_dark", segs=10),
                            cyl("bar", 0.3, 0.7, (3.4, 2.4, 0.8), "wood", segs=10), Cy(0.07, 2.6, (-0.6, 0.6, 0.8), "iron", segs=6)]),
         part("p05_lamp", [ico("lamp", 0.2, (-0.6, 0.6, 3.5), m=glow("fire_core", 2.5), sub=1), Bx((0.36, 0.36, 0.08), (-0.6, 0.6, 3.75), "iron")])]
    bldg("bld_harbor", p, (0, 0.6, 0.8))
    # farm
    fence = [Cy(0.07, 0.8, (x, y, 0), "wood", segs=6) for x in (-3.4, -1.7, 0, 1.7, 3.4) for y in (-2.6, 2.6)] + [Cy(0.07, 0.8, (x, y, 0), "wood", segs=6) for x in (-3.4, 3.4) for y in (-1.3, 0, 1.3)]
    fence += [Rd((-3.4, y, z), (3.4, y, z), 0.04, "wood_light") for y in (-2.6, 2.6) for z in (0.35, 0.65)] + [Rd((x, -2.6, z), (x, 2.6, z), 0.04, "wood_light") for x in (-3.4, 3.4) for z in (0.35, 0.65)]
    rows = [Bx((4.4, 0.5, 0.16), (-0.8, -2.0 + i * 0.75, 0.08), "mud", bev=0.05) for i in range(6)]
    crops = []
    for i in range(6):
        for k in range(9):
            x, y = -2.8 + k * 0.5, -2.0 + i * 0.75
            if i < 4:
                crops.append(cone("wheat", 0.1, 0.75, (x, y, 0.12), "thatch" if (i + k) % 3 else "gold", segs=5))
            else:
                crops.append(ico("crop", 0.2, (x, y, 0.3), (1, 1, 0.8), "leaf" if k % 2 else "leaf_light", sub=1))
    shed = [Bx((1.5, 1.5, 1.4), (2.5, 1.7, 0.7), "wood", bev=0.04), gable(1.7, 1.7, 0.7, (2.5, 1.7, 1.4), "roof_red", "y", 0.12, "wood"), Bx((0.6, 0.06, 1.0), (2.5, 0.93, 0.5), "wood_dark")]
    scare = [Rd((2.4, -1.4, 0), (2.4, -1.4, 1.8), 0.05, "wood_dark"), Rd((1.7, -1.4, 1.35), (3.1, -1.4, 1.35), 0.04, "wood_dark"), ico("head", 0.24, (2.4, -1.4, 1.95), m="thatch", sub=1),
             cone("hat", 0.34, 0.4, (2.4, -1.4, 2.1), "wood_dark", segs=8), Bx((0.6, 0.2, 0.7), (2.4, -1.4, 1.15), "cloth_blue", bev=0.06)]
    p = [part("p00_soil", [Bx((7.0, 5.4, 0.08), (0, 0, 0.04), "dirt", bev=0.02)] + rows), part("p01_fence", fence), part("p02_crops", crops), part("p03_shed", shed), part("p04_scarecrow", scare)]
    bldg("bld_farm", p, (0, -3.0, 0))
    # wagon depot
    p = [part("p00_floor", [Bx((6.6, 4.6, 0.16), (0, 0, 0.08), "dirt", bev=0.04)]),
         part("p01_frame", [*[Bx((0.22, 0.22, 2.8), (x, y, 1.5), "wood_dark", bev=0.02) for x in (-3.0, 0, 3.0) for y in (-1.9, 1.9)], Bx((6.4, 0.2, 2.6), (0, 2.0, 1.5), "wood", bev=0.03),
                            Bx((0.2, 4.0, 2.6), (-3.1, 0, 1.5), "wood", bev=0.03), Bx((6.4, 0.22, 0.22), (0, -1.9, 3.0), "wood_dark")]),
         part("p02_roof", [Bx((7.0, 5.0, 0.18), (0, 0, 3.3), "roof_red", (-9, 0, 0), 0.04)]),
         part("p03_goods", [cyl("hay", 0.5, 0.9, (-2.2, 1.0, 0.6), "thatch", (90, 0, 0), 10), cyl("hay", 0.5, 0.9, (-2.2, -0.2, 0.1), "thatch", segs=10), Bx((1.6, 0.5, 0.4), (1.4, 1.3, 0.3), "wood_light", bev=0.04),
                            Bx((1.4, 0.34, 0.1), (1.4, 1.3, 0.46), "water"), wheel("wh", 2.6, 0.9, 0.5, 0.45, 0.1)]),
         part("p04_sign", [Cy(0.07, 2.2, (3.0, -2.6, 0), "wood_dark", segs=6), Bx((1.0, 0.08, 0.3), (2.6, -2.6, 2.0), "wood_light", bev=0.02), Bx((1.0, 0.08, 0.3), (3.4, -2.6, 1.6), "wood_light", bev=0.02)])]
    bldg("bld_wagondepot", p, (0, -2.6, 0))


def age7():
    conc, glass_m = "concrete", mat("glass", 0.15, 0.15)
    # civic tower
    floors = [Bx((5.6, 5.6, 1.6), (0, 0, 2.0 + i * 1.7), glass_m, bev=0.05) for i in range(8)] + [Bx((5.9, 5.9, 0.12), (0, 0, 2.85 + i * 1.7), "white", bev=0.02) for i in range(8)]
    p = [part("p00_plaza", [Bx((11.0, 11.0, 0.3), (0, 0, 0.15), conc, bev=0.05), Bx((4.0, 1.4, 0.16), (0, -5.0, 0.08), "stone_light")]),
         part("p01_podium", [Bx((8.4, 7.0, 1.0), (0, 0.4, 0.8), "white", bev=0.08), Bx((3.0, 0.1, 0.8), (0, -3.12, 0.75), glass_m), Bx((8.6, 7.2, 0.14), (0, 0.4, 1.3), "hull_dark")]),
         part("p02_tower", floors),
         part("p03_crown", [Bx((4.6, 4.6, 1.2), (0, 0, 16.2), "white", bev=0.1), Bx((2.0, 2.0, 0.8), (0, 0, 17.2), "hull_dark", bev=0.06)]),
         part("p04_screen", [Bx((3.4, 0.2, 2.0), (-3.2, -3.6, 1.9), "black", bev=0.04), Bx((3.1, 0.06, 1.7), (-3.2, -3.72, 1.9), glow("neon_cyan", 1.5)), Cy(0.1, 0.9, (-4.4, -3.6, 0.3), "steel", segs=6), Cy(0.1, 0.9, (-2.0, -3.6, 0.3), "steel", segs=6)]),
         part("p05_trees", [o for x, y in ((3.6, -4.2), (4.6, -2.0), (-4.6, 3.6)) for o in (Bx((1.0, 1.0, 0.5), (x, y, 0.55), "stone_light", bev=0.05), Cy(0.1, 1.0, (x, y, 0.8), "bark", segs=6), Lf(0.7, (x, y, 2.2), "leaf", (1, 1, 1.1), int(x * 3)))]),
         part("p06_antenna", [Rd((0, 0, 17.6), (0, 0, 20.0), 0.08, "steel", 0.03), ico("tip", 0.14, (0, 0, 20.0), m=glow("paint_red", 3), sub=1)])]
    bldg("bld_civic", p, (0, -5.8, 0), beam=(0, 0, 20.0))
    # apartments
    balc = [o for i in range(5) for sx in (-1, 1) for o in (Bx((1.8, 0.7, 0.1), (sx * 1.4, -2.5, 2.2 + i * 1.9), "white"), Bx((1.8, 0.06, 0.6), (sx * 1.4, -2.84, 2.5 + i * 1.9), ["paint_red", "paint_yellow", "paint_blue", "paint_green", "#e8843a"][(i + (sx > 0)) % 5]))]
    wins = [o for i in range(5) for x in (-1.4, 1.4) for o in win(x, -2.2, 3.0 + i * 1.9, 1.2, 1.0)]
    p = [part("p00_base", [Bx((6.0, 4.6, 0.3), (0, 0, 0.15), conc, bev=0.04)]),
         part("p01_block", [Bx((5.6, 4.2, 10.4), (0, 0, 5.5), "plaster", bev=0.06), *door(0, -2.12, 1.0, 1.6, "hull_dark"), Bx((1.8, 0.8, 0.12), (0, -2.4, 2.0), "hull_dark")]),
         part("p02_windows", wins), part("p03_balconies", balc),
         part("p04_roof", [Bx((5.9, 4.5, 0.3), (0, 0, 10.85), "hull_dark", bev=0.04), Bx((1.4, 1.4, 1.0), (1.6, 1.0, 11.5), "white", bev=0.05), Lf(0.6, (-1.6, -0.6, 11.5), "leaf", (1.3, 1.2, 0.8), 3), Lf(0.5, (-0.4, 0.9, 11.4), "leaf_light", (1.2, 1.1, 0.8), 5),
                           Bx((2.6, 2.2, 0.25), (-1.2, 0, 11.1), "wood")])]
    bldg("bld_apartment", p, (0, -3.0, 0))
    # depot
    bands = [cyl("band", 3.42, 0.14, (0, y, 1.8), "#8fa0b0", (90, 0, 0), 18) for y in (-1.6, 0.07, 1.74)]
    p = [part("p00_slab", [Bx((7.0, 6.4, 0.22), (0, 0, 0.11), conc, bev=0.03)]),
         part("p01_shed", [Bx((6.7, 5.5, 1.6), (0, 0, 1.0), "#a8b8c8", bev=0.03)]),
         part("p02_roof", [cyl("roof", 3.35, 5.6, (0, 2.8, 1.8), "#a8b8c8", (90, 0, 0), 18)] + bands),
         part("p03_doors", [Bx((1.7, 0.1, 2.4), (x, -2.82, 1.42), "paint_blue", bev=0.02) for x in (-1.9, 0, 1.9)] + [Bx((1.7, 0.12, 0.05), (x, -2.84, 0.6 + k * 0.4), "hull_dark") for x in (-1.9, 0, 1.9) for k in range(5)]
              + [Bx((1.2, 0.08, 0.5), (0, -2.83, 3.9), "paint_yellow", bev=0.03)]),
         part("p04_pallets", [Bx((0.9, 0.9, 0.12), (2.6, -3.0, 0.3), "wood"), Bx((0.8, 0.8, 0.6), (2.6, -3.0, 0.66), "wood_light", bev=0.03), Bx((0.8, 0.8, 0.5), (2.6, -3.0, 1.22), "paint_yellow", bev=0.03), Bx((0.9, 0.9, 0.12), (-2.9, -3.1, 0.3), "wood"),
                              Bx((0.8, 0.8, 0.7), (-2.9, -3.1, 0.7), "paint_red", bev=0.03)])]
    bldg("bld_depot", p, (0, -3.5, 0))
    # lab
    dish = join([cone("dish", 1.3, 0.5, (2.4, 1.6, 6.4), "white", (160, 0, 0), 14), Rd((2.4, 1.6, 5.0), (2.4, 1.6, 6.0), 0.12, "steel"), Rd((2.4, 1.4, 6.0), (2.4, 0.9, 6.9), 0.03, "steel")], "p04_spin_dish")
    pivot(dish, (2.4, 1.6, 5.0))
    p = [part("p00_slab", [Bx((8.2, 6.8, 0.25), (0, 0, 0.12), conc, bev=0.04)]),
         part("p01_wing", [Bx((7.6, 3.4, 3.2), (0, 1.4, 1.85), "white", bev=0.1), *[w for x in (-2.8, -1.4, 0, 1.4, 2.8) for w in win(x, -0.32, 2.2, 0.8, 1.0)], Bx((7.8, 3.6, 0.2), (0, 1.4, 3.5), "hull_dark", bev=0.04)]),
         part("p02_atrium", [Bx((3.6, 2.8, 2.6), (-1.6, -1.6, 1.55), glass_m, bev=0.06), cyl("dome", 1.8, 2.8, (-1.6, -0.2, 2.85), glass_m, (90, 0, 0), 14), *door(-1.6, -3.02, 1.0, 1.7, "hull_dark")]),
         part("p03_upper", [Bx((3.4, 3.0, 1.5), (2.0, 1.6, 4.3), "white", bev=0.1), Bx((2.6, 0.06, 0.6), (2.0, 0.08, 4.4), glass_m)]),
         dish,
         part("p05_details", [Bx((0.8, 0.8, 0.6), (-3.0, 2.2, 3.9), "hull_dark", bev=0.05), Cy(0.2, 1.0, (-2.0, 2.2, 3.6), "steel", segs=8), Bx((1.8, 0.1, 0.5), (1.4, -1.0, 0.6), "paint_blue", bev=0.02)])]
    bldg("bld_lab", p, (-1.6, -3.8, 0))
    # fab plant
    arm = join([Cy(0.3, 0.5, (-2.6, -2.6, 0.3), "paint_yellow", segs=10), Rd((-2.6, -2.6, 0.8), (-2.6, -2.6, 2.2), 0.16, "paint_yellow"), Rd((-2.6, -2.6, 2.2), (-1.5, -2.6, 2.9), 0.13, "paint_yellow"), Rd((-1.5, -2.6, 2.9), (-1.0, -2.6, 2.2), 0.09, "steel"),
                ico("j", 0.2, (-2.6, -2.6, 2.2), m="hull_dark", sub=1), Bx((0.3, 0.1, 0.3), (-1.0, -2.6, 2.05), "steel")], "p03_spin_arm")
    pivot(arm, (-2.6, -2.6, 0.3))
    saw = [solid([(-4.4 + i * 2.2, -2.2, 4.2), (-4.4 + i * 2.2, 3.4, 4.2), (-4.4 + i * 2.2, 3.4, 5.4), (-4.4 + i * 2.2, -2.2, 5.4), (-2.2 + i * 2.2, -2.2, 4.2), (-2.2 + i * 2.2, 3.4, 4.2)],
                [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)], "hull_dark" if i % 2 else "#8fa0b0") for i in range(4)]
    p = [part("p00_slab", [Bx((9.2, 7.6, 0.25), (0, 0, 0.12), conc, bev=0.04)]),
         part("p01_hall", [Bx((8.8, 5.6, 4.0), (0, 0.6, 2.2), "white", bev=0.08), Bx((8.9, 5.7, 0.5), (0, 0.6, 0.6), "paint_blue", bev=0.04), Bx((2.6, 0.1, 2.6), (-2.6, -2.22, 1.6), "black", bev=0.05),
                           *[w for x in (0.6, 2.0, 3.4) for w in win(x, -2.22, 2.6, 0.9, 0.9)], *door(2.0, -2.22, 0.9, 1.5, "hull_dark")]),
         part("p02_roof", saw), arm,
         part("p04_cooling", [o for x in (-3.0, -1.6) for o in (Bx((1.1, 1.1, 0.9), (x, 4.0, 0.7), "hull_dark", bev=0.06), cyl("fan", 0.4, 0.08, (x, 4.0, 1.16), "steel", segs=10))]),
         part("p05_stack", [Cy(0.45, 7.6, (3.4, 2.6, 0.25), "white", 0.36, 12), cyl("band", 0.4, 0.5, (3.4, 2.6, 6.6), "paint_red", segs=12)])]
    bldg("bld_plant", p, (2.0, -3.6, 0), smoke=(3.4, 2.6, 8.0))
    # greenhouse
    rows = [o for x in (-1.2, 0, 1.2) for o in (Bx((0.8, 6.0, 0.3), (x, 0, 0.35), "wood"), *[ico("pl", 0.3, (x, -2.6 + k * 0.75, 0.75), (1, 1, 0.9), "leaf" if k % 2 else "leaf_light", sub=1) for k in range(8)],
                                                *[ico("fr", 0.08, (x + 0.12, -2.6 + k * 1.5, 0.95), m="berry", sub=1) for k in range(4)])]
    frame = [Bx((0.08, 0.08, 2.0), (x, y, 1.2), "white") for x in (-2.0, 2.0) for y in (-3.4, -1.7, 0, 1.7, 3.4)] + [Bx((0.08, 6.9, 0.08), (x, 0, 2.2), "white") for x in (-2.0, 2.0)] + [Bx((0.08, 6.9, 0.08), (0, 0, 3.4), "white")]
    frame += [Rd((sx * 2.0, y, 2.2), (0, y, 3.4), 0.035, "white") for sx in (-1, 1) for y in (-3.4, -1.7, 0, 1.7, 3.4)]
    gl = mat("glass", 0.1, 0.1)
    panes = [Bx((0.04, 6.8, 1.9), (x, 0, 1.2), gl) for x in (-2.0, 2.0)] + [Bx((4.0, 0.04, 1.9), (0, 3.4, 1.2), gl), sheet([(-2.0, -3.4, 2.2), (0, -3.4, 3.4), (0, 3.4, 3.4), (-2.0, 3.4, 2.2)], [(0, 1, 2, 3)], gl),
                                                                             sheet([(2.0, -3.4, 2.2), (2.0, 3.4, 2.2), (0, 3.4, 3.4), (0, -3.4, 3.4)], [(0, 1, 2, 3)], gl)]
    p = [part("p00_base", [Bx((4.4, 7.2, 0.2), (0, 0, 0.1), conc, bev=0.03)]), part("p01_beds", rows), part("p02_frame", frame), part("p03_glass", panes)]
    bldg("bld_greenhouse", p, (0, -4.0, 0))
    # food hall
    awn = [sheet([(-3.0 + i * 0.75, -2.3, 2.6), (-2.25 + i * 0.75, -2.3, 2.6), (-2.25 + i * 0.75, -3.4, 2.0), (-3.0 + i * 0.75, -3.4, 2.0)], [(0, 1, 2, 3)], "paint_red" if i % 2 else "white") for i in range(8)]
    p = [part("p00_slab", [Bx((6.4, 5.0, 0.22), (0, 0, 0.11), conc, bev=0.04)]),
         part("p01_walls", [Bx((6.0, 4.4, 2.8), (0, 0, 1.6), "plaster", bev=0.1), Bx((6.1, 4.5, 0.6), (0, 0, 0.5), "paint_red", bev=0.05), Bx((4.6, 0.08, 1.3), (-0.4, -2.22, 1.8), glass_m), *door(2.3, -2.22, 0.8, 1.6, "hull_dark")]),
         part("p02_roof", [Bx((6.4, 4.8, 0.3), (0, 0, 3.15), "white", bev=0.08), Bx((1.2, 1.0, 0.6), (-1.8, 0.8, 3.6), "hull_dark", bev=0.05)]),
         part("p03_awning", awn),
         part("p04_sign", [Cy(0.1, 1.6, (1.8, 0.4, 3.3), "steel", segs=6), cyl("disc", 1.0, 0.2, (1.8, 0.5, 5.4), "paint_yellow", (90, 0, 0), 16), ico("bun", 0.5, (1.8, 0.3, 5.5), (1.2, 0.5, 0.8), "#d8a050", sub=2),
                           Bx((1.1, 0.14, 0.14), (1.8, 0.28, 5.25), "paint_red", bev=0.05), Bx((1.0, 0.12, 0.1), (1.8, 0.28, 5.12), "leaf")]),
         part("p05_tables", [o for x in (-2.0, -0.4) for o in (cyl("t", 0.4, 0.06, (x, -3.2, 0.7), "white", segs=10), Cy(0.05, 0.7, (x, -3.2, 0), "steel", segs=6))])]
    bldg("bld_foodhall", p, (2.3, -3.2, 0), smoke=(-1.8, 0.8, 4.0))
    # studio
    mast = [Rd((2.2, 1.4, 3.0 + i * 0.85), (2.2, 1.4, 3.85 + i * 0.85), 0.1, "paint_red" if i % 2 else "white") for i in range(4)] + [Rd((2.2 + sx * 0.5, 1.4, 3.0), (2.2, 1.4, 5.6), 0.03, "steel") for sx in (-1, 1)]
    p = [part("p00_slab", [Bx((7.0, 5.6, 0.22), (0, 0, 0.11), conc, bev=0.04)]),
         part("p01_block", [Bx((6.4, 4.8, 2.8), (0, 0, 1.6), "hull", bev=0.1), Bx((2.8, 0.08, 1.6), (-1.4, -2.42, 1.7), glass_m), *door(1.6, -2.42, 0.9, 1.6, "hull_dark"), Bx((6.5, 4.9, 0.16), (0, 0, 3.0), "paint_blue", bev=0.03)]),
         part("p02_marquee", [Bx((3.6, 1.0, 0.5), (0, -2.9, 2.6), "black", bev=0.08), Bx((3.3, 0.06, 0.3), (0, -3.42, 2.6), glow("neon_pink", 2)), *[ico("b", 0.07, (-1.6 + i * 0.4, -3.42, 2.9), m=glow("fire_core", 3), sub=1) for i in range(9)]]),
         part("p03_dish", [cone("dish", 0.9, 0.35, (-2.0, 1.2, 4.0), "white", (150, 0, 20), 12), Rd((-2.0, 1.2, 3.0), (-2.0, 1.2, 3.8), 0.08, "steel")]),
         part("p04_mast", mast + [ico("tip", 0.14, (2.2, 1.4, 6.5), m=glow("paint_red", 3), sub=1)])]
    bldg("bld_studio", p, (1.6, -3.6, 0), beam=(2.2, 1.4, 6.5))
    # turret
    gun = join([Cy(0.9, 0.7, (0, 0, 3.4), "hull_dark", 0.75, 10), Bx((1.3, 1.5, 0.8), (0, -0.1, 4.2), "#5a6a58", bev=0.12), *[cyl("barrel", 0.11, 1.9, (x, -2.6, 4.3), "black", (-90, 0, 0), 8) for x in (-0.3, 0.3)],
                Bx((0.4, 0.3, 0.3), (0.5, 0.4, 4.75), "black", bev=0.05), ico("l", 0.07, (0.5, 0.24, 4.78), m=glow("paint_red", 3), sub=1)], "p02_spin_gun")
    pivot(gun, (0, 0, 3.4))
    p = [part("p00_base", [Cy(1.9, 0.5, (0, 0, 0), conc, 1.75, 8)]),
         part("p01_bunker", [Cy(1.6, 2.9, (0, 0, 0.5), conc, 1.3, 8), *[Bx((0.7, 0.12, 0.22), (*polar(1.42, a)[:2], 2.2), "black", (0, 0, a + 90)) for a in (0, 90, 180, 270)], *door(0, -1.5, 0.6, 1.2, "hull_dark"),
                             *[Bx((0.9, 0.06, 0.2), (*polar(1.63, a)[:2], 0.9), "paint_yellow", (0, 0, a + 90)) for a in (45, 135, 225, 315)]]),
         gun]
    bldg("bld_turret", p, (0, -2.2, 0), muzzle=(0, -1.6, 4.3))
    # barrier
    p = [part("p00_wall", [solid([(-2.0, -0.5, 0), (2.0, -0.5, 0), (2.0, -0.2, 1.7), (-2.0, -0.2, 1.7), (-2.0, 0.5, 0), (2.0, 0.5, 0), (2.0, 0.2, 1.7), (-2.0, 0.2, 1.7)],
                                [(0, 1, 2, 3), (5, 4, 7, 6), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2), (4, 5, 1, 0)], conc),
                           *[Bx((0.5, 0.04, 0.26), (-1.75 + i * 0.5, -0.42, 0.5), "paint_yellow" if i % 2 else "black", (17, 0, 0)) for i in range(8)]]),
         part("p01_wire", [*[Rd((x, 0, 1.7), (x, 0, 2.25), 0.03, "steel") for x in (-1.9, -0.6, 0.6, 1.9)], *[Rd((-1.9, 0, z), (1.9, 0, z), 0.015, "steel") for z in (1.9, 2.05, 2.2)]])]
    bldg("bld_barrier", p)
    # container port
    cols = ["paint_red", "paint_blue", "paint_yellow", "paint_green", "#e8843a", "white"]
    cont = [Bx((2.3, 1.0, 1.0), (x, y, 1.75 + z * 1.02), cols[(i * 5 + z * 2) % 6], bev=0.03) for i, (x, y, n) in enumerate(((-3.4, 3.6, 3), (-3.4, 2.4, 2), (-0.8, 3.6, 2), (-0.8, 2.4, 3), (1.8, 3.6, 1), (-3.4, 1.2, 1))) for z in range(n)]
    legs = [Bx((0.3, 0.3, 7.6), (x, y, 5.0), "paint_yellow", bev=0.04) for x in (1.2, 4.2) for y in (-0.6, 1.8)]
    crane = legs + [Bx((3.4, 0.3, 0.3), (2.7, y, 8.7), "paint_yellow") for y in (-0.6, 1.8)] + [Bx((0.5, 9.0, 0.5), (2.7, -1.6, 9.1), "paint_yellow", bev=0.05), Bx((1.0, 1.0, 0.8), (2.7, 1.2, 8.3), "white", bev=0.08),
                                                                                                 Rd((2.7, -4.4, 9.0), (2.7, -4.4, 5.0), 0.03, "steel"), Bx((2.3, 1.0, 1.0), (2.7, -4.4, 4.5), "paint_blue", bev=0.03),
                                                                                                 Rd((2.7, 1.8, 9.4), (2.7, 1.8, 11.2), 0.12, "paint_yellow"), Rd((2.7, 1.8, 11.2), (2.7, -5.8, 9.4), 0.04, "steel")]
    p = [part("p00_quay", [Bx((11.0, 6.0, 2.2), (0, 2.4, 0.1), conc, bev=0.08), Bx((11.2, 0.5, 0.25), (0, -0.4, 1.12), "paint_yellow", bev=0.04)]),
         part("p01_pier", [Bx((5.0, 5.4, 0.3), (2.7, -3.0, 1.1), conc, bev=0.04), *[Cy(0.3, 2.4, (x, y, -1.2), conc, segs=8) for x in (0.8, 4.6) for y in (-5.2, -3.2, -1.2)]]),
         part("p02_containers", cont), part("p03_crane", crane),
         part("p04_mast", [Cy(0.12, 8.0, (-4.8, 0.2, 1.2), "steel", segs=6), Bx((1.4, 0.3, 0.4), (-4.8, 0.2, 9.3), "hull_dark", bev=0.04), *[ico("l", 0.16, (-5.3 + i * 0.5, 0.0, 9.3), m=glow("fire_core", 3), sub=1) for i in range(3)]])]
    bldg("bld_containerport", p, (0, 0.6, 1.2))
    # oil derrick
    lat = []
    for i in range(4):
        z0, z1, w0, w1 = 0.3 + i * 2.1, 0.3 + (i + 1) * 2.1, 1.5 - i * 0.3, 1.5 - (i + 1) * 0.3
        for sx in (-1, 1):
            for sy in (-1, 1):
                lat.append(Rd((sx * w0, sy * w0, z0), (sx * w1, sy * w1, z1), 0.07, "steel"))
            lat += [Rd((sx * w0, -w0, z0), (sx * w1, w1, z1), 0.035, "hull_dark"), Rd((-w0, sx * w0, z0), (w1, sx * w1, z1), 0.035, "hull_dark")]
        lat += [Rd((-w1, -w1, z1), (w1, -w1, z1), 0.04, "steel"), Rd((-w1, w1, z1), (w1, w1, z1), 0.04, "steel"), Rd((-w1, -w1, z1), (-w1, w1, z1), 0.04, "steel"), Rd((w1, -w1, z1), (w1, w1, z1), 0.04, "steel")]
    pump = join([cyl("wheel", 0.7, 0.2, (2.6, 0.1, 1.3), "paint_red", (90, 0, 0), 14), cyl("hub", 0.16, 0.3, (2.6, 0.15, 1.3), "steel", (90, 0, 0), 8), Bx((0.5, 0.26, 0.5), (2.6, 0, 1.75), "black", bev=0.06)], "p03_roll_pump")
    pivot(pump, (2.6, 0, 1.3))
    p = [part("p00_pad", [Bx((5.0, 5.0, 0.3), (0.6, 0, 0.15), conc, bev=0.04)]),
         part("p01_tower", lat + [Bx((0.9, 0.9, 0.5), (0, 0, 8.9), "hull_dark", bev=0.05), Rd((0, 0, 8.6), (0, 0, 0.4), 0.06, "black")]),
         part("p02_frame", [Rd((2.6, 0.35, 0.3), (2.6, 0.35, 1.4), 0.12, "steel"), Bx((0.8, 1.0, 0.8), (2.6, 1.3, 0.7), "paint_blue", bev=0.06), Rd((2.6, -0.2, 1.3), (0.4, -0.2, 2.6), 0.05, "steel"),
                            Rd((0.4, -0.2, 2.6), (0.4, -0.2, 0.4), 0.04, "black")]),
         pump,
         part("p04_tank", [cyl("tank", 0.9, 1.8, (-1.4, 1.6, 0.3), "white", segs=12), cyl("lid", 0.94, 0.12, (-1.4, 1.6, 2.1), "hull_dark", segs=12), Rd((-0.5, 1.6, 0.6), (0, 0.2, 0.5), 0.06, "paint_red"),
                           cyl("drum", 0.3, 0.7, (-1.2, -1.9, 0.3), "paint_blue", segs=10), cyl("drum", 0.3, 0.7, (-0.5, -2.0, 0.3), "paint_red", segs=10)])]
    bldg("bld_derrick", p, (0.6, -2.8, 0))
    # truck depot
    p = [part("p00_slab", [Bx((8.4, 6.0, 0.2), (0, 0, 0.1), "asphalt", bev=0.03), *[Bx((0.1, 1.6, 0.02), (x, -2.0, 0.21), "white") for x in (-2.6, 0, 2.6)]]),
         part("p01_garage", [Bx((8.0, 3.6, 3.2), (0, 1.0, 1.8), "plaster", bev=0.06), Bx((8.1, 3.7, 0.5), (0, 1.0, 3.2), "paint_blue", bev=0.04), *[Bx((2.1, 0.1, 2.3), (x, -0.82, 1.35), "hull_dark", bev=0.03) for x in (-2.6, 0, 2.6)],
                             *[Bx((2.1, 0.12, 0.05), (x, -0.84, 0.6 + k * 0.4), "steel") for x in (-2.6, 0, 2.6) for k in range(5)]]),
         part("p02_roof", [Bx((8.4, 4.0, 0.2), (0, 1.0, 3.55), "hull_dark", bev=0.04), Bx((2.0, 0.1, 0.6), (0, -0.9, 3.9), "paint_yellow", bev=0.03)]),
         part("p03_pump", [Bx((0.5, 0.4, 1.2), (3.6, -2.2, 0.8), "paint_red", bev=0.08), Bx((0.36, 0.06, 0.3), (3.6, -2.42, 1.1), "white"), Rd((3.85, -2.2, 1.0), (3.95, -2.2, 0.5), 0.03, "black"), Bx((1.0, 0.9, 0.12), (3.6, -2.2, 0.2), conc)]),
         part("p04_forklift", [Bx((0.8, 1.2, 0.6), (-3.2, -2.2, 0.6), "paint_yellow", bev=0.1), Bx((0.7, 0.6, 0.8), (-3.2, -1.9, 1.2), "hull_dark", bev=0.05), Bx((0.08, 0.08, 1.6), (-3.5, -2.85, 1.0), "steel"), Bx((0.08, 0.08, 1.6), (-2.9, -2.85, 1.0), "steel"),
                               Bx((0.1, 0.7, 0.05), (-3.5, -3.2, 0.35), "steel"), Bx((0.1, 0.7, 0.05), (-2.9, -3.2, 0.35), "steel"), *[cyl("w", 0.22, 0.16, (x - 0.08, y, 0.42), "black", (0, 90, 0), 8) for x in (-3.65, -2.75) for y in (-2.6, -1.8)]])]
    bldg("bld_truckdepot", p, (0, -3.4, 0))
    # boot camp
    tyres = [torus("ty", 0.34, 0.12, (-1.6 + (i % 2) * 0.7, -2.4 + i * 0.55, 0.14), "black", segs=12, rsegs=5) for i in range(5)]
    p = [part("p00_yard", [Bx((7.4, 6.0, 0.12), (0, 0, 0.06), "sand", bev=0.03)]),
         part("p01_hut", [Bx((2.8, 2.2, 2.0), (2.0, 1.6, 1.1), "#6a7a58", bev=0.06), cyl("roof", 1.45, 2.4, (2.0, 2.8, 2.0), "#4a5a40", (90, 0, 0), 12), *door(2.0, 0.48, 0.7, 1.4, "hull_dark"), *win(1.0, 0.48, 1.3, 0.4, 0.4)]),
         part("p02_wall", [Bx((2.4, 0.3, 3.4), (-2.2, 1.8, 1.8), "wood", bev=0.04), *[ico("hold", 0.08, (-3.0 + (i * 37 % 16) * 0.1, 1.62, 0.6 + i * 0.4), m=["paint_red", "paint_yellow", "paint_blue"][i % 3], sub=1) for i in range(7)],
                           Rd((-1.5, 1.6, 3.5), (-1.5, 1.4, 0.2), 0.03, "rope")]),
         part("p03_course", tyres + [Rd((0.2, -2.6, 0), (0.2, -2.6, 1.0), 0.06, "wood"), Rd((1.6, -2.6, 0), (1.6, -2.6, 1.0), 0.06, "wood"), Rd((0.2, -2.6, 1.0), (1.6, -2.6, 1.0), 0.06, "wood_light"),
                                     Bx((1.6, 1.0, 0.5), (2.6, -1.6, 0.3), "#6a7a58", bev=0.2), Bx((0.9, 0.9, 0.6), (-0.4, -0.2, 0.36), "wood", bev=0.03)]),
         part("p04_flag", flag(3.3, -2.6, 0, 4.6, "cloth_green", 1.0))]
    bldg("bld_bootcamp", p, (0, -3.4, 0))


def main():
    out = sys.argv[-1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[-1]) else None
    only = os.environ.get("WO_ONLY")
    reset()
    groups = {"landmarks": landmarks, "vehicles": vehicles, "age5": age5, "age7": age7}
    for k, fn in groups.items():
        if only and k not in only.split(","):
            continue
        fn()
    for r in models():
        lo, hi = bounds(r)
        print("[extra] %-18s tris=%5d size=(%.1f, %.1f, %.1f) z0=%.2f" % (r.name, model_tris(r), hi.x - lo.x, hi.y - lo.y, hi.z - lo.z, lo.z))
    if out:
        names = [r.name for r in models()]
        for i in range(0, len(names), 12):
            preview(os.path.join(out, "extra_%d.png" % (i // 12)), names=names[i:i + 12], cols=4, res=(2000, 1300))
    if not only:
        export_pack(os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models", "extra.glb")))


main()
