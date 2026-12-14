import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wo import *
reset()

def monkey():
    fur = mat("fur_brown"); face = mat("fur_tan")
    body = sphere("body", 0.2, (0,0,0.42), (1,0.9,1.15), fur)
    belly = sphere("belly", 0.15, (0,-0.08,0.40), (1,0.7,1.1), face)
    body = join([body, belly], "body"); pivot(body, (0,0,0.3))
    head = sphere("head", 0.2, (0,-0.02,0.78), (1.05,0.95,0.95), fur)
    muzzle = sphere("mz", 0.12, (0,-0.14,0.73), (1.1,0.8,0.8), face)
    earL = sphere("eL", 0.08, (0.2,0,0.8), (0.5,1,1), face); earR = sphere("eR", 0.08, (-0.2,0,0.8), (0.5,1,1), face)
    e1 = eye("e1", (0.075,-0.17,0.83), 0.05); e2 = eye("e2", (-0.075,-0.17,0.83), 0.05)
    head = join([head, muzzle, earL, earR, e1, e2], "head"); pivot(head, (0,0,0.62))
    armL = limb("armL", (0.2,0,0.56), (0.24,0,0.22), 0.06, 0.07, fur); pivot(armL, (0.2,0,0.56))
    armR = limb("armR", (-0.2,0,0.56), (-0.24,0,0.22), 0.06, 0.07, fur); pivot(armR, (-0.2,0,0.56))
    legL = limb("legL", (0.1,0,0.3), (0.11,-0.02,0.06), 0.075, 0.08, fur); pivot(legL, (0.1,0,0.3))
    legR = limb("legR", (-0.1,0,0.3), (-0.11,-0.02,0.06), 0.075, 0.08, fur); pivot(legR, (-0.1,0,0.3))
    tail = tube("tail", [(0,0.15,0.34),(0,0.32,0.36),(0,0.42,0.5),(0,0.4,0.66),(0,0.3,0.7)], [0.04,0.035,0.03,0.028,0.03], fur); pivot(tail,(0,0.15,0.34))
    handR = empty("handR", (-0.24,0,0.2))
    parent(head, body); parent(armL, body); parent(armR, body); parent(tail, body); parent(handR, armR)
    return model("char_monkey", [body, legL, legR])

def palm():
    trunk = tube("trunk", [(0,0,0),(0.1,0,1.2),(0.3,0,2.4),(0.6,0,3.4)], [0.28,0.22,0.18,0.15], mat("bark"), 10)
    parts=[trunk]
    for i in range(6):
        a = i*math.pi/3
        dx,dy = math.cos(a), math.sin(a)
        fr = tube("canopy%d"%i, [(0.6,0,3.4),(0.6+dx*0.8,dy*0.8,3.7),(0.6+dx*1.6,dy*1.6,3.4),(0.6+dx*2.1,dy*2.1,2.8)], [0.1,0.28,0.24,0.04], mat("leaf" if i%2 else "leaf_dark"), 6)
        xform(fr, scale=(1,1,1)); pivot_center(fr); parts.append(fr)
    c = sphere("canopy6", 0.16, (0.55,0.15,3.3), m=mat("fruit")); pivot_center(c); parts.append(c)
    return model("tree_palm", parts)

def hut():
    base = cyl("p00_floor", 1.5, 0.15, (0,0,0), mat("dirt"), segs=18)
    wall = cyl("p01_wall", 1.3, 1.2, (0,0,0.15), mat("wood_light"), segs=18)
    door = box("d", (0.6,0.2,0.9), (0,-1.25,0.6), mat("wood_dark"), bev=0.05)
    wall = join([wall, door], "p01_wall")
    roof = cyl("p02_roof", 1.7, 1.3, (0,0,1.35), mat("thatch"), segs=18, r2=0.1)
    top = sphere("p03_knob", 0.14, (0,0,2.7), m=mat("cloth_red"))
    for o in (base, wall, roof, top): pivot_base(o)
    return model("bld_hut", [base, wall, roof, top, empty("door", (0,-1.8,0))])

monkey(); palm(); hut()
out = sys.argv[-1]
preview(out + "/sample.png", cols=3, res=(1500,700))
export_pack(out + "/sample.glb")
