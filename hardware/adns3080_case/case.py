# Case for the ADNS-3080 board (ADNS-3080_pcb.3mf) on the back of an M5Stack Core2,
# with a C-CS adapter ring (5 mm knurled collar, 4 mm male stub) glued on the front
# as the CS lens mount. Run with FreeCADCmd (see build.sh).
#
# Coordinates are the old case's (ADNS3080_1.3mf), which the PCB model shares:
# the Core2's back at z = -7, the lens looking along +z, the lens axis through the
# PCB's 6.3 mm hole.
#
# Optics: the sensor sits flush on the back of the PCB looking through that hole,
# so its die is level with the PCB's back face (the package rests on its shoulder,
# 0.99 mm below its top, and the die is under the lid about as deep: ADNS-3080
# datasheet, Fig. 2). A CS lens wants its flange 12.53 mm from the die; it seats on
# the collar's top, so the collar's bottom belongs 12.53 - 5 = 7.53 mm in front of
# the die.
#
# That estimate was too far. The first print had its front face 0.4 mm below it,
# and measured 5.75 mm from the front face to the PCB (5.63 designed), which puts
# the lens flange 12.25 mm from the die with no shim. Both lenses still wanted to
# be closer: at their infinity stop the image was still sharpening. Lenses made for
# a camera expect a cover glass and IR filter in front of the sensor, and this
# sensor has neither. So the front face is now 1.6 mm below the estimate: about
# 11.05 mm with no shim, and shims of 0.2, 0.4 and 0.8 mm under the collar step it
# back out in 0.2 mm steps to 12.45. The lens's focus ring covers what lies between.
#
# Printed without supports, all three parts:
#   case       front face down. Everything grows from the front plate; the screw
#              tubes' countersinks narrow upward at 45 degrees.
#   clamp      flat. Holds the PCB's right-hand corners: its right-hand holes are
#              under the adapter's stub, so they can't take screws.
#   shims      flat.
import os, pickle, re, zipfile
import FreeCAD as App, Part, Mesh, MeshPart

HERE = os.path.dirname(os.path.abspath(__file__))
PCB_SRC = os.path.join(HERE, "..", "ADNS-3080_pcb.3mf")
OUT = os.path.join(HERE, "stl")
BUILD = os.path.join(HERE, "build")
V = App.Vector

# --- The PCB (from its model) ---------------------------------------------------
AX, AY = 21.667, 21.996            # lens axis: centre of the PCB's 6.3 mm hole
PCB_X0, PCB_X1 = -1.183, 31.817
PCB_Y0, PCB_Y1 = 9.296, 34.696
PCB_BACK, PCB_FRONT = 13.45, 14.95  # 1.5 mm board
LEFT_HOLES = [(4.117, 11.596), (4.117, 32.396)]
FRONT_CLEAR = 2.0                  # room in front of the PCB: the sensor's soldered leads

# --- The lens ------------------------------------------------------------------
CS_FLANGE = 12.53
COLLAR_H, STUB_H = 5.0, 4.0        # C-CS adapter: knurled collar, male 1"-32 stub
COLLAR_D, STUB_D = 31.0, 25.4
SHIMS = (0.2, 0.4, 0.8)
DIE = PCB_BACK
COLLAR_SEAT = DIE + CS_FLANGE - COLLAR_H      # 20.98: where the estimate puts the collar
FRONT = COLLAR_SEAT - 1.6                     # 19.38: the case's front face (print 1: 20.58)
BORE_D = 25.9                                 # stub's sliding fit, room for glue

# --- The case ------------------------------------------------------------------
BOX0, BOX1, BASE = -5.0, 49.0, -7.0           # the Core2's 54 x 54 footprint
WALL = 2.0
PLATE_IN = PCB_FRONT + FRONT_CLEAR            # 16.95: inner face of the front plate
CORE2_HOLES = [(0, 0), (0, 44), (44, 0), (44, 44)]   # as the old case: 44 mm square
LEDGE = 2.0                                   # the countersunk screws' ledge, as the old case
TUBE_D = 6.4                                  # screwdriver and head clearance
INSERT_D = 4.1                                # M3 x 4.2 mm heat-set inserts
RIGHT_POSTS = [(36.0, 10.0), (36.0, 34.0)]
POST_TOP = PCB_BACK + 0.2                     # posts 0.2 mm short of the PCB's back: the clamp bears on the PCB
CLAMP_T = 2.4


def cyl(r, z0, z1, x=AX, y=AY):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0))


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def load_3mf(path):
    t = zipfile.ZipFile(path).read("3D/3dmodel.model").decode()
    vs = [(float(a), float(b), float(c)) for a, b, c in
          re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', t)]
    tris = [(vs[int(a)], vs[int(b)], vs[int(c)]) for a, b, c in
            re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', t)]
    s = Part.Shape()
    s.makeShapeFromMesh(Mesh.Mesh(tris).Topology, 0.01)
    return Part.makeSolid(s).removeSplitter()


# Outer shell, its vertical edges rounded
shell = box(BOX0, BOX1, BOX0, BOX1, BASE, FRONT)
shell = shell.makeFillet(3.0, [e for e in shell.Edges
                               if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1])
case = shell.cut(box(BOX0 + WALL, BOX1 - WALL, BOX0 + WALL, BOX1 - WALL, BASE - 1, PLATE_IN))

# Corner columns round the Core2 screws, each a tube from the front face down to a
# 2 mm countersunk ledge at the Core2
for hx, hy in CORE2_HOLES:
    x0, x1 = (BOX0, hx + 4.0) if hx < 22 else (hx - 4.0, BOX1)
    y0, y1 = (BOX0, hy + 4.0) if hy < 22 else (hy - 4.0, BOX1)
    case = case.fuse(box(x0, x1, y0, y1, BASE, PLATE_IN + 0.01).common(shell))
for hx, hy in CORE2_HOLES:
    sink_top = BASE + LEDGE + (TUBE_D - 6.0) / 2   # 6.4 at -4.8 narrowing to 3.2 at -6.4
    case = case.cut(cyl(TUBE_D / 2, sink_top, FRONT + 1, hx, hy))
    case = case.cut(Part.makeCone(1.6, TUBE_D / 2, sink_top - (BASE + 0.6), V(hx, hy, BASE + 0.6)))
    case = case.cut(cyl(1.65, BASE - 1, sink_top, hx, hy))

# Left PCB mounts: bosses with M3x3 inserts, screwed from the back
for hx, hy in LEFT_HOLES:
    case = case.fuse(cyl(4.0, PCB_FRONT, PLATE_IN + 0.01, hx, hy))
for hx, hy in LEFT_HOLES:
    case = case.cut(cyl(INSERT_D / 2, PCB_FRONT - 1, PCB_FRONT + 3.6, hx, hy))

# Right-hand corners: pads the PCB rests on, joined to the clamp's posts (M3x4 inserts)
for (px, py), (y0, y1) in zip(RIGHT_POSTS, [(8.6, 11.2), (32.8, 35.4)]):
    case = case.fuse(box(29.8, px, y0, y1, PCB_FRONT, PLATE_IN + 0.01))
    case = case.fuse(cyl(3.6, POST_TOP, PLATE_IN + 0.01, px, py))
for px, py in RIGHT_POSTS:
    case = case.cut(cyl(INSERT_D / 2, POST_TOP - 1, POST_TOP + 4.6, px, py))

# The lens bore for the adapter's stub, with a lead-in chamfer
case = case.cut(cyl(BORE_D / 2, PCB_FRONT - 0.5, FRONT + 1))
case = case.cut(Part.makeCone(BORE_D / 2, BORE_D / 2 + 0.5, 0.5, V(AX, AY, FRONT - 0.5)))
case = case.cut(cyl(13.2, PCB_FRONT - 0.5, PLATE_IN))   # pads clear of the stub
case = case.removeSplitter()

# Clamp: bears on the PCB's two right-hand corners, screwed into the posts
clamp = box(30.4, 39.6, 7.0, 37.0, POST_TOP - CLAMP_T, POST_TOP)
clamp = clamp.cut(box(30.0, 32.8, 11.9, 32.1, POST_TOP - 5, POST_TOP + 1))
for px, py in RIGHT_POSTS:
    clamp = clamp.cut(cyl(1.7, POST_TOP - 5, POST_TOP + 1, px, py))
clamp.translate(V(0, 0, PCB_BACK - POST_TOP))        # as fitted: on the PCB
clamp = clamp.removeSplitter()

shims = [cyl(COLLAR_D / 2, 0, h, 0, 0).cut(cyl(13.2, -1, h + 1, 0, 0)) for h in SHIMS]

# --- Reference parts, for the checks and the pictures ------------------------
pcb = load_3mf(PCB_SRC)
def adapter_at(seat):
    a = cyl(COLLAR_D / 2, seat, seat + COLLAR_H).cut(cyl(STUB_D / 2, seat - 1, seat + 9))
    return a.fuse(cyl(STUB_D / 2, seat - STUB_H, seat).cut(cyl(11.5, seat - 5, seat + 1)))


adapter = adapter_at(FRONT + SHIMS[0])           # as drawn: on the 0.2 mm shim
adapter_low = adapter_at(FRONT)                  # the lowest it goes: no shim
shim_in = cyl(COLLAR_D / 2, FRONT, FRONT + SHIMS[0]).cut(cyl(13.2, FRONT - 1, FRONT + 1))

print("case valid=%s volume=%.0f  clamp valid=%s" % (case.isValid(), case.Volume, clamp.isValid()))
for a, b, na, nb in [(case, pcb, "case", "pcb"), (case, adapter, "case", "adapter"),
                     (adapter_low, pcb, "adapter (no shim)", "pcb"), (case, adapter_low, "case", "adapter (no shim)"),
                     (clamp, pcb, "clamp", "pcb"),
                     (clamp, case, "clamp", "case"), (shim_in, adapter, "shim", "adapter")]:
    print("collision %s/%s: %.3f mm3" % (na, nb, a.common(b).Volume))
flange = FRONT + COLLAR_H - DIE
print("front face z=%.2f: lens flange to die (model) %s; stub end %.2f mm in front of the PCB with no shim"
      % (FRONT, ", ".join("%.2f" % (flange + sum(c)) for c in
                          [(), (0.2,), (0.4,), (0.2, 0.4), (0.8,), (0.2, 0.8), (0.4, 0.8), (0.2, 0.4, 0.8)]),
         FRONT - STUB_H - PCB_FRONT))
print("front plate %.2f mm; box %.1f mm deep; Core2 face to PCB back %.2f mm"
      % (FRONT - PLATE_IN, FRONT - BASE, PCB_BACK - BASE))


def mesh(shape):
    return MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.01, AngularDeflection=0.1)


# --- Print-ready STLs ------------------------------------------------------------
os.makedirs(OUT, exist_ok=True)
case_p = case.copy(); case_p.rotate(V(0, 0, 0), V(1, 0, 0), 180); case_p.translate(V(0, 0, FRONT))
clamp_p = clamp.copy(); clamp_p.translate(V(0, 0, -(PCB_BACK - CLAMP_T)))   # flat on the bed
shims_p = Part.makeCompound([s.translated(V(i * 35, 0, 0)) for i, s in enumerate(shims)])
for shape, name in ((case_p, "case"), (clamp_p, "clamp"), (shims_p, "shims_0.2_0.4_0.8")):
    m = mesh(shape); m.write(os.path.join(OUT, name + ".stl"))
    print("wrote stl/%s.stl (%d facets)" % (name, m.CountFacets))

os.makedirs(BUILD, exist_ok=True)
meshes = {}
for name, shape in (("case", case), ("clamp", clamp), ("pcb", pcb), ("adapter", adapter), ("shim", shim_in)):
    m = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.3)
    pts, tris = m.Topology
    meshes[name] = ([(p.x, p.y, p.z) for p in pts], tris)
pickle.dump(meshes, open(os.path.join(BUILD, "meshes.pkl"), "wb"))
print("done")
