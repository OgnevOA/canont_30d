"""Canon't EOS 128D body: a rangefinder-style box for the e-paper board, the
carrier, a 103450 LiPo, the Game Boy Camera sensor bracket and a CS-mount lens.

Run with FreeCAD's command-line Python (build.sh does this):
    flatpak run --command=FreeCADCmd org.freecad.FreeCAD body.py

Coordinates: X to the right and Y up, seen from behind the camera (the e-paper
STEP model's own x and y), Z toward the person holding it. Depths below are
given as d, millimetres forward from the back face, so Z = -d.

Printed parts, all for PLA or PETG without supports:
    tub         back wall with the display window, the four sides and the
                button hump; printed back face down
    cover       front plate, with everything that mounts inside; printed
                front face down
    lens_box    closes the sides of the metal CS lens holder round the sensor
    cap_shutter, cap_play, plunger (x2)
"""
import math
import os
import sys

import FreeCAD as App
import Mesh
import MeshPart
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_HW = os.path.dirname(HERE)
BUILD = os.path.join(HERE, "build")
EPAPER_STEP = os.path.join(REPO_HW, "ESP32-S3-EPAPER-3.97_structure", "ESP32-S3-EPAPER-3_97-20260821.stp")
BRACKET_STL = os.path.join(REPO_HW, "SensorBracket_flat.stl")
CARRIER_STEP = os.path.join(BUILD, "carrier.step")
FONT = "/usr/share/fonts/dejavu/DejaVuSerif-Bold.ttf"

# ============== Parameters (mm) ==============

WALL = 2.0              # side walls
BACK = 1.6              # back wall: the display window's bezel
COVER_T = 2.0           # front plate
R_OUT = 2.0             # outer corner radius, seen from behind
CHAMFER = 0.6           # on the back and front outer edges

# The e-paper board (Waveshare ESP32-S3-ePaper-3.97, from its STEP model)
GLASS_Z = 1.30          # panel glass face in the STEP model; it rests on the back wall
ACTIVE = (9.72, 96.12, 4.19, 56.03)    # visible area, x0 x1 y0 y1
WINDOW_MARGIN = 0.5
STUD_Z = -5.63          # far end of its four M2.5 standoffs
STUDS = [(2.7, 2.7), (96.8, 2.7), (2.7, 57.3), (96.8, 57.3)]
STEP_DZ = -(BACK + GLASS_Z)            # moves the STEP model into place


def d_of(z_step):
    """Depth of a height in the e-paper STEP model."""
    return BACK + GLASS_Z - z_step


STUD_D = d_of(STUD_Z)                  # 8.53

# Cavity: the board plus 0.4 at the sides and top. The bottom has 2 mm for
# the plunger heads under the board's two side buttons.
CAV = (-0.4, 99.9, -2.0, 60.4)
OUT = (CAV[0] - WALL, CAV[1] + WALL, CAV[2] - WALL, CAV[3] + WALL)
D_TUB = 22.0            # tub depth = the cover's inner face = sensor plate
D_FRONT = D_TUB + COVER_T

# Carrier PCB, parts facing the lens, turned over top to bottom so the XIAO's
# USB-C faces the left wall: carrier (x, y) lands at (x, CARRIER_TOP - y).
CARRIER_W, CARRIER_H, CARRIER_T = 52.0, 47.0, 1.6
CARRIER_TOP = 53.5
CARRIER_BACK_D = 10.4   # its trimmed THT pins and screw heads stay clear of the e-paper parts
CARRIER_FRONT_D = CARRIER_BACK_D + CARRIER_T
CARRIER_HOLES = [(3.5, 3.5), (48.5, 3.5), (3.5, 43.5), (48.5, 43.5)]


def carrier_xy(x, y):
    return x, CARRIER_TOP - y


XIAO_USB = carrier_xy(0.0, 28.9)       # centre of the XIAO's USB-C, on the left edge
XIAO_USB_D = CARRIER_FRONT_D + 2.6

# Sensor and lens. The optical axis sits over the carrier's low parts.
AXIS = carrier_xy(38.5, 24.5)          # (38.5, 29.0)

# CS lens holder: a metal board-camera holder, four M2-tapped legs 7 mm long
# on a 38 mm square, the lens seat 15 mm above their feet. It stands on the
# cover's front face, as on a camera PCB, and the image plane is 12.5 mm
# below the seat: 2.5 mm in front of the cover, between the legs. The sensor
# sits there in its bracket, inside a printed lens box that keeps the light out.
HOLDER_H, HOLDER_LEG_H = 15.0, 7.0
HOLDER_PLATE_T = 1.5    # MEASURE: the holder's plate; the lens box fits under it
HOLDER_HOLE = 19.0      # half the 38 mm square
HOLDER_LEG_R = 2.25
CS_FLANGE = 12.5        # lens seat to image plane
IMAGE_D = D_FRONT + HOLDER_H - CS_FLANGE        # 26.5: where the die must be

# Sensor bracket (SensorBracket_flat.stl), ears on the cover's front face
DIE_BEHIND_FRONT = 1.5  # MEASURE: sensor die behind the bracket's front face
BRACKET_FRONT_D = IMAGE_D + DIE_BEHIND_FRONT    # 28.0
BRACKET_DEPTH = 4.93    # ear rear face to front face
EAR_X = 15.0            # ear holes, either side of the axis
EAR_POCKET = D_FRONT - (BRACKET_FRONT_D - BRACKET_DEPTH)   # 0.93: ears sit this deep in the front face
SENSOR_OPENING = (25.4, 23.2)           # the eyeball board's back and cable go through
SENSOR_BACK = 6.6       # sensor board, parts and plug: depth behind the bracket's front face
BRACKET_WINDOW = (18.5, 11.25)
BOARD_SCREWS = [(3.52, 8.75), (-3.48, -8.75)]   # the bracket's sensor-board screws (seen from behind)
# Behind the sensor: a closed cup on the cover's inner face, so light inside
# the body can't reach the eyeball board's back (FR4 lets light through) or
# creep round its edges. It reaches back to just over the carrier's low
# parts, leaving room for the cable to turn at the eyeball board's
# side-entry plug. The cable leaves through a hole in the side facing J1
# (taped over after assembly).
CUP_WALL, CUP_FLOOR = 1.2, 1.0
CUP_D = CARRIER_FRONT_D + 1.5 + CUP_FLOOR     # floor's front face; carrier parts there are under 1 mm
CABLE_HOLE = (26.5, 43.5, 15.5, 21.0)          # x0 x1 d0 d1, in the cup's top wall

# Lens box: closes the sides between the holder's legs
BOX_WALL, BOX_TOP = 1.6, 1.0
BOX_HALF = HOLDER_HOLE + HOLDER_LEG_R + 0.3 + BOX_WALL     # 23.15
BOX_H = HOLDER_LEG_H - HOLDER_PLATE_T                       # up to the holder's plate
BOX_GROOVE = 0.8        # its walls stand in a groove in the cover: a light labyrinth
BOX_APERTURE = (11.0, 7.0)          # light hole in its top wall, widening 45 degrees to the lens
# A ridge under the top wall, round the bracket's window, down to just above
# the bracket's front face: the die sees only the light through the aperture.
COLLAR_W, COLLAR_GAP = 1.0, 0.15
M2_CSK = (1.1, 2.0)     # M2 countersunk from inside: hole and head radius

# Heat-set inserts and screws
INSERT_D, INSERT_L = 4.0, 5.7   # hole for an M3 insert (OD about 4.6)
M3_CLEAR = 1.7          # radius
M2_PILOT = 0.8          # radius, for the bracket's M2 self-tapping screws

# Battery, 103450 LiPo, in ribs on the cover's inner face
BATT = (34.0, 50.0, 10.0)
BATT_BOX = (57.0, 92.0, 4.0, 56.0)     # x0 x1 y0 y1 inside the ribs
RIB_T, RIB_H = 1.2, 5.0

# Corner blocks on the cover: each presses one of the board's standoffs (with
# a pin into its thread) and holds an insert for an M3 screw through the wall.
SIDE_SCREW_D = 18.0
BLOCKS = {   # x0 x1 y0 y1, insert y
    "BL": (CAV[0] + 0.15, 6.0, CAV[2] + 0.15, 6.0, 2.075),
    "BR": (93.5, CAV[1] - 0.15, CAV[2] + 0.15, 6.0, 2.075),
    "TL": (CAV[0] + 0.15, 6.0, 54.0, CAV[3] - 0.15, 57.125),
    "TR": (93.5, CAV[1] - 0.15, 54.0, CAV[3] - 0.15, 57.125),
}

# Lip on the cover that drops inside the tub's rim
LIP_H, LIP_W, LIP_GAP = 1.5, 1.2, 0.15

# Openings in the left wall
SD_SLOT = (8.3, 20.4, d_of(-0.9), d_of(-3.6))          # y0 y1 d0 d1
USB_EP = (30.0, d_of(-2.77))                            # e-paper USB-C: y, d
USB_W, USB_H = 12.5, 7.0                                # room for a cable's overmould

# Thumbwheel (rotary encoder at the top edge, x 72-86, back of the board)
WHEEL_SLOT = (73.5, 84.6, 4.0)          # x0 x1, from d; open to the front for assembly
THUMB_RECESS = (70.0, 85.0, 9.5, 1.2)   # x0 x1, to d, depth below the top

# The board's side buttons (BOOT, PWR), pushed through plungers in the bottom
SIDE_BUTTONS = [73.95, 83.95]
SIDE_BUTTON_D = d_of(-2.3)
PLUNGER_R, PLUNGER_HEAD_R, PLUNGER_HEAD_T = 1.5, 2.5, 0.8
PLUNGER_OUT = 1.0       # stands proud of the bottom when released

# Button hump on top of the tub, at the right. It is hollow and open at the
# front: the caps and then two 6x6 mm tact switches (the shutter a two-stage
# one) slide in from the front and sit on the top wall, and the cover closes
# it. Their wires go down through a hole near the front.
SW_BODY, SW_H, SW_POCKET = 3.5, 5.0, 6.4    # body height, actuator top, locating recess
SW_RECESS = 0.6
CAP_FLANGE_T, CEILING = 1.0, 2.0
HUMP_X0 = 85.0
HUMP_TOP = OUT[3] + SW_H + CAP_FLANGE_T + CEILING
CHAMBER = (86.3, 100.7, 2.8)            # x0 x1, from d (open to the front)
SWITCHES = {   # name: x, d, stem radius, flange radius, stands proud
    "shutter": (95.5, 16.8, 4.0, 5.0, 2.5),
    "play": (90.5, 7.0, 3.0, 4.0, 1.5),
}
WIRE_HOLE = (87.0, 90.0, 17.0, 20.0)    # x0 x1 d0 d1, chamber floor to the cavity
HOLE_CLR = 0.2          # radial, caps and plungers in their bores

# ============== Helpers ==============


def box(x0, x1, y0, y1, d0, d1):
    return Part.makeBox(x1 - x0, y1 - y0, d1 - d0, V(x0, y0, -d1))


def rbox(x0, x1, y0, y1, d0, d1, r):
    """Box with its depth-wise edges rounded (the corners seen from behind)."""
    b = box(x0, x1, y0, y1, d0, d1)
    if r <= 0:
        return b
    edges = [e for e in b.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1e-6]
    return b.makeFillet(r, edges)


def cyl_d(x, y, r, d0, d1):
    return Part.makeCylinder(r, d1 - d0, V(x, y, -d1))


def cone_d(x, y, r0, r1, d0, d1):
    """Cone along the depth: radius r0 at d0, r1 at d1."""
    return Part.makeCone(r1, r0, d1 - d0, V(x, y, -d1))


def teardrop(axis, a, b, r, t0, t1, up):
    """Horizontal hole along X ('x', at y=a, d=b) or Y ('y', at x=a, d=b),
    with a 45-degree roof toward the print's up direction: up=+1 for parts
    printed back face down (up is +d), -1 for the cover (up is -d). The roof
    stops at 1.1 r, a short bridge, rather than running to a point."""
    k = r / math.sqrt(2)
    top = 1.1 * r
    w = r * math.sqrt(2) - top
    # (across, along the print's up direction)
    prof = [(k, k), (w, top), (-w, top), (-k, k)]
    if axis == "x":
        c = Part.makeCylinder(r, t1 - t0, V(t0, a, -b), V(1, 0, 0))
        pts = [V(t0, a + s, -(b + up * h)) for s, h in prof]
        ext = V(t1 - t0, 0, 0)
    else:
        c = Part.makeCylinder(r, t1 - t0, V(a, t0, -b), V(0, 1, 0))
        pts = [V(a + s, t0, -(b + up * h)) for s, h in prof]
        ext = V(0, t1 - t0, 0)
    roof = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(ext)
    return c.fuse(roof)


def outline(x0, x1, y0, y1, d0, d1):
    """The body's outline seen from behind, hump included, over d0..d1."""
    main = rbox(x0, x1, y0, y1, d0, d1, R_OUT)
    hump = box(HUMP_X0, x1, y1 - R_OUT, HUMP_TOP, d0, d1)
    rounds = [e for e in hump.Edges
              if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1e-6
              and abs(e.BoundBox.YMin - HUMP_TOP) < 1e-6]
    hump = hump.makeFillet(3.0, rounds)
    return main.fuse(hump).removeSplitter()


def chamfer_edges_at(shape, z, size):
    """Chamfer the outer edges lying in the plane Z = z (the face's whole
    boundary, since the shape is a plain extruded outline)."""
    faces = [f for f in shape.Faces
             if abs(f.BoundBox.ZMin - z) < 1e-6 and abs(f.BoundBox.ZMax - z) < 1e-6]
    edges = faces[0].OuterWire.Edges if faces else []
    try:
        return shape.makeChamfer(size, edges) if edges else shape
    except Exception as e:
        print("chamfer skipped:", e)
        return shape


def fuse(shapes):
    s = shapes[0]
    if len(shapes) > 1:
        s = s.multiFuse(shapes[1:])
    return s.removeSplitter()


def text_solid(text, height, depth, font=FONT):
    """Text in the XY plane, from the origin, extruded +Z by depth."""
    chars = Part.makeWireString(text, font, height, 0)
    faces = []
    for wires in chars:
        if wires:
            faces.append(Part.makeFace(wires, "Part::FaceMakerBullseye"))
    return Part.makeCompound(faces).extrude(V(0, 0, depth))


# ============== Tub ==============

def make_tub():
    outer = chamfer_edges_at(outline(OUT[0], OUT[1], OUT[2], OUT[3], 0, D_TUB), 0.0, CHAMFER)
    cavity = rbox(CAV[0], CAV[1], CAV[2], CAV[3], BACK, D_TUB + 1, 0.8)
    cuts = [cavity]

    # Display window, chamfered 45 degrees outward
    wx0, wx1 = ACTIVE[0] - WINDOW_MARGIN, ACTIVE[1] + WINDOW_MARGIN
    wy0, wy1 = ACTIVE[2] - WINDOW_MARGIN, ACTIVE[3] + WINDOW_MARGIN
    cuts.append(box(wx0, wx1, wy0, wy1, -1, BACK + 1))
    c = 1.0
    w_out = Part.makePolygon([V(wx0 - c, wy0 - c, 0.01), V(wx1 + c, wy0 - c, 0.01), V(wx1 + c, wy1 + c, 0.01),
                              V(wx0 - c, wy1 + c, 0.01), V(wx0 - c, wy0 - c, 0.01)])
    w_in = Part.makePolygon([V(wx0, wy0, -c), V(wx1, wy0, -c), V(wx1, wy1, -c), V(wx0, wy1, -c), V(wx0, wy0, -c)])
    cuts.append(Part.makeLoft([w_out, w_in], True))

    # Left wall: microSD, e-paper USB-C, XIAO USB-C, two screws
    xw0, xw1 = OUT[0] - 1, CAV[0] + 0.5
    cuts.append(box(xw0, xw1, SD_SLOT[0], SD_SLOT[1], SD_SLOT[2], SD_SLOT[3]))
    for (y, d) in (USB_EP, (XIAO_USB[1], XIAO_USB_D)):
        cuts.append(rbox_x(xw0, xw1, y - USB_W / 2, y + USB_W / 2, d - USB_H / 2, d + USB_H / 2, 1.0))
    # Screws through both side walls into the cover's corner blocks
    for name, (x0, x1, y0, y1, yi) in BLOCKS.items():
        if name[1] == "L":
            cuts.append(teardrop("x", yi, SIDE_SCREW_D, M3_CLEAR, OUT[0] - 1, CAV[0] + 0.5, +1))
        else:
            cuts.append(teardrop("x", yi, SIDE_SCREW_D, M3_CLEAR, CAV[1] - 0.5, OUT[1] + 1, +1))

    # Bottom: plunger holes for the board's side buttons
    for x in SIDE_BUTTONS:
        cuts.append(teardrop("y", x, SIDE_BUTTON_D, PLUNGER_R + HOLE_CLR, OUT[2] - 1, CAV[2] + 0.5, +1))

    # Top: thumbwheel slot, open to the front so the wheel slides in with the
    # board (a tongue on the cover fills it in front of the wheel), and the
    # thumb recess around the wheel
    cuts.append(box(WHEEL_SLOT[0], WHEEL_SLOT[1], CAV[3] - 0.5, OUT[3] + 1, WHEEL_SLOT[2], D_TUB + 1))
    cuts.append(box(THUMB_RECESS[0], THUMB_RECESS[1], OUT[3] - THUMB_RECESS[3], OUT[3] + 1, -1, THUMB_RECESS[2]))

    # Button hump: chamber open to the front, locating recesses for the
    # switches, bores for the cap stems, and the wire hole
    y_ceiling = OUT[3] + SW_H + CAP_FLANGE_T
    cuts.append(box(CHAMBER[0], CHAMBER[1], OUT[3], y_ceiling, CHAMBER[2], D_TUB + 1))
    for name, (x, d, rs, rf, proud) in SWITCHES.items():
        h = SW_POCKET / 2
        cuts.append(box(x - h, x + h, OUT[3] - SW_RECESS, OUT[3] + 0.01, d - h, d + h))
        cuts.append(teardrop("y", x, d, rs + HOLE_CLR, y_ceiling - 0.01, HUMP_TOP + 1, +1))
    cuts.append(box(WIRE_HOLE[0], WIRE_HOLE[1], CAV[3] - 0.5, OUT[3] + 0.01, WIRE_HOLE[2], WIRE_HOLE[3]))

    return outer.cut(fuse(cuts)).removeSplitter()


def rbox_x(x0, x1, y0, y1, d0, d1, r):
    """Box with the edges along X rounded (an opening in a side wall)."""
    b = box(x0, x1, y0, y1, d0, d1)
    edges = [e for e in b.Edges if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) > 1e-6]
    return b.makeFillet(r, edges)


# ============== Cover ==============

def make_cover():
    plate = chamfer_edges_at(outline(OUT[0], OUT[1], OUT[2], OUT[3], D_TUB, D_FRONT), -D_FRONT, CHAMFER)
    # Tongue that fills the wheel slot in the top wall, in front of the wheel
    tongue = box(WHEEL_SLOT[0] + LIP_GAP, WHEEL_SLOT[1] - LIP_GAP, CAV[3] + 0.1, OUT[3],
                 THUMB_RECESS[2], D_TUB + 0.01)

    lip_o = rbox(CAV[0] + LIP_GAP, CAV[1] - LIP_GAP, CAV[2] + LIP_GAP, CAV[3] - LIP_GAP,
                 D_TUB - LIP_H, D_TUB + 0.01, 0.8 - LIP_GAP)
    lip_i = rbox(CAV[0] + LIP_GAP + LIP_W, CAV[1] - LIP_GAP - LIP_W, CAV[2] + LIP_GAP + LIP_W,
                 CAV[3] - LIP_GAP - LIP_W, D_TUB - LIP_H - 1, D_TUB + 1, 0.2)
    inside = [lip_o.cut(lip_i)]

    # Corner blocks, pins into the board's standoffs
    for name, (x0, x1, y0, y1, yi) in BLOCKS.items():
        inside.append(box(x0, x1, y0, y1, STUD_D, D_TUB + 0.01))
    for (x, y) in STUDS:
        inside.append(cyl_d(x, y, 0.85, STUD_D - 1.5, STUD_D + 0.01))

    # Carrier standoffs
    for (x, y) in CARRIER_HOLES:
        cx, cy = carrier_xy(x, y)
        inside.append(cyl_d(cx, cy, 4.0, CARRIER_FRONT_D, D_TUB + 0.01))

    # Bosses behind the bracket's ears, for the M2 screws' length
    ax, ay = AXIS
    ow, oh = SENSOR_OPENING
    w, h = ow / 2 + CUP_WALL, oh / 2 + CUP_WALL
    inside.append(rbox(ax - w, ax + w, ay - h, ay + h, CUP_D - CUP_FLOOR, D_TUB + 0.01, 1.0 + CUP_WALL))
    for s in (-1, 1):
        inside.append(cyl_d(ax + s * EAR_X, ay, 2.5, D_TUB - 3.5, D_TUB + 0.01))

    # Battery ribs
    bx0, bx1, by0, by1 = BATT_BOX
    rd0 = D_TUB - RIB_H
    inside += [box(bx0 - RIB_T, bx0, by0 + 2, by1 - 2, rd0, D_TUB + 0.01),
               box(bx1, bx1 + RIB_T, by0 + 2, by1 - 2, rd0, D_TUB + 0.01),
               box(bx0 + 4, bx1 - 4, by0 - RIB_T, by0, rd0, D_TUB + 0.01),
               box(bx0 + 4, bx1 - 4, by1, by1 + RIB_T, rd0, D_TUB + 0.01)]

    # Everything that goes inside the tub keeps the lip's gap from its walls,
    # round its inner corners too.
    room = rbox(CAV[0] + LIP_GAP, CAV[1] - LIP_GAP, CAV[2] + LIP_GAP, CAV[3] - LIP_GAP,
                BACK, D_TUB + 0.02, 0.8 - LIP_GAP)
    cover = fuse([plate, tongue, fuse(inside).common(room)])

    cuts = []
    # Inserts: side screws (horizontal, from the block's wall face), carrier standoffs
    for name, (x0, x1, y0, y1, yi) in BLOCKS.items():
        if name[1] == "L":
            cuts.append(teardrop("x", yi, SIDE_SCREW_D, INSERT_D / 2, CAV[0] - 1, x1 + 0.01, -1))
        else:
            cuts.append(teardrop("x", yi, SIDE_SCREW_D, INSERT_D / 2, x0 - 0.01, CAV[1] + 1, -1))
    for (x, y) in CARRIER_HOLES:
        cx, cy = carrier_xy(x, y)
        cuts.append(cyl_d(cx, cy, INSERT_D / 2, CARRIER_FRONT_D - 1, CARRIER_FRONT_D + INSERT_L + 1))
    # Sensor: opening for the eyeball board's back, pockets for the bracket's
    # ears, M2 pilots behind them
    ow, oh = SENSOR_OPENING
    cuts.append(rbox(ax - ow / 2, ax + ow / 2, ay - oh / 2, ay + oh / 2, CUP_D, D_FRONT + 1, 1.0))
    hx0, hx1, hd0, hd1 = CABLE_HOLE
    cuts.append(box(hx0, hx1, ay + oh / 2 - 0.5, ay + oh / 2 + CUP_WALL + 0.5, hd0, hd1))
    # Groove for the lens box's walls
    go, gi = BOX_HALF + 0.2, BOX_HALF - BOX_WALL - 0.2
    cuts.append(rbox(ax - go, ax + go, ay - go, ay + go, D_FRONT - BOX_GROOVE, D_FRONT + 1, 2.2)
                .cut(rbox(ax - gi, ax + gi, ay - gi, ay + gi, D_FRONT - BOX_GROOVE - 1, D_FRONT + 2, 0.6)))
    for s in (-1, 1):
        x0, x1 = sorted((ax + s * 11.0, ax + s * 17.4))
        cuts.append(box(x0, x1, ay - 2.3, ay + 2.3, D_FRONT - EAR_POCKET, D_FRONT + 1))
        cuts.append(cyl_d(ax + s * EAR_X, ay, M2_PILOT, D_TUB - 3.0, D_FRONT + 1))
    # Lens holder: countersunk M2 from inside into its legs; the battery rib
    # stands clear of the heads
    hr, cr = M2_CSK
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = ax + sx * HOLDER_HOLE, ay + sy * HOLDER_HOLE
            cuts.append(cyl_d(x, y, hr, D_TUB - 1, D_FRONT + 1))
            cuts.append(cone_d(x, y, cr + 0.1, hr, D_TUB - 0.01, D_TUB + cr - hr + 0.1))
            cuts.append(cyl_d(x, y, cr + 0.5, D_TUB - RIB_H - 1, D_TUB - 0.01))
    # Logo, engraved in the front face; reads correctly from the front. It
    # starts 3 mm in from the body's edge (the left, seen from the front) and
    # shrinks if it would reach the lens box's groove.
    x_start = OUT[1] - 3.0
    x_limit = ax + BOX_HALF + 0.2 + 2.0
    try:
        for (txt, size, y) in (("Canon't", 7.0, 51.0), ("EOS 128D", 3.6, 44.5)):
            w = text_solid(txt, size, 0.6).BoundBox.XLength
            size *= min(1.0, (x_start - x_limit) / w)
            t = text_solid(txt, size, 0.6)
            t.rotate(V(0, 0, 0), V(0, 1, 0), 180)     # mirror into the front view
            t.translate(V(x_start - t.BoundBox.XMax, y, -D_FRONT + 0.59))
            cuts.append(t)
    except Exception as e:     # no font: no logo
        print("logo skipped:", e)

    return cover.cut(fuse(cuts)).removeSplitter()


# ============== Lens box ==============

def make_lens_box():
    """Square box between the cover and the holder's plate, round the sensor:
    the holder's legs through its corners, its walls in the cover's groove,
    a small aperture over the die and a ridge sealing it to the bracket."""
    ax, ay = AXIS
    h = BOX_HALF
    d_top = D_FRONT + BOX_H
    d_ceiling = d_top - BOX_TOP
    outer = rbox(ax - h, ax + h, ay - h, ay + h, D_FRONT - BOX_GROOVE, d_top, 2.0)
    hi = h - BOX_WALL
    box_ = outer.cut(rbox(ax - hi, ax + hi, ay - hi, ay + hi, D_FRONT - BOX_GROOVE - 1, d_ceiling, 0.8))
    # Ridge round the bracket's window
    wx, wy = BRACKET_WINDOW[0] / 2 + 0.2, BRACKET_WINDOW[1] / 2 + 0.2
    d_ridge = BRACKET_FRONT_D + COLLAR_GAP
    if d_ridge < d_ceiling - 0.05:
        c = COLLAR_W
        box_ = box_.fuse(box(ax - wx - c, ax + wx + c, ay - wy - c, ay + wy + c, d_ridge, d_ceiling + 0.01)
                         .cut(box(ax - wx, ax + wx, ay - wy, ay + wy, d_ridge - 1, d_ceiling + 1)))
    else:
        print(f"WARNING: no room for the light ridge (bracket front {BRACKET_FRONT_D:.2f}, box ceiling {d_ceiling:.2f})")
    aw, ah = BOX_APERTURE
    rect = lambda w, h_, d: Part.makePolygon([V(ax - w, ay - h_, -d), V(ax + w, ay - h_, -d), V(ax + w, ay + h_, -d),
                                              V(ax - w, ay + h_, -d), V(ax - w, ay - h_, -d)])
    cuts = [Part.makeLoft([rect(aw / 2, ah / 2, d_ceiling - 0.01),
                           rect(aw / 2 + BOX_TOP + 0.02, ah / 2 + BOX_TOP + 0.02, d_top + 0.01)], True)]
    for (u, v) in BOARD_SCREWS:      # room for the screw tips, blind
        cuts.append(cyl_d(ax + u, ay + v, 1.3, d_ceiling - 1, d_ceiling + 0.6))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cuts.append(cyl_d(ax + sx * HOLDER_HOLE, ay + sy * HOLDER_HOLE, HOLDER_LEG_R + 0.3, D_FRONT - 2, d_top + 1))
    return box_.cut(fuse(cuts)).removeSplitter()


# ============== Small parts ==============

def make_cap(name):
    x, d, rs, rf, proud = SWITCHES[name]
    y0 = OUT[3] + SW_H
    flange = Part.makeCylinder(rf, CAP_FLANGE_T, V(x, y0, -d), V(0, 1, 0))
    top = HUMP_TOP + proud
    stem = Part.makeCylinder(rs, top - y0 - CAP_FLANGE_T, V(x, y0 + CAP_FLANGE_T, -d), V(0, 1, 0))
    cap = flange.fuse(stem).removeSplitter()
    edges = [e for e in cap.Edges if e.Curve.TypeId == "Part::GeomCircle"
             and abs(e.BoundBox.YMin - top) < 1e-6]
    return cap.makeChamfer(0.6, edges)


def make_plunger(x):
    y_head = -0.69 - 0.45          # head top, under the button's actuator
    head = Part.makeCylinder(PLUNGER_HEAD_R, PLUNGER_HEAD_T, V(x, y_head - PLUNGER_HEAD_T, -SIDE_BUTTON_D), V(0, 1, 0))
    y_end = OUT[2] - PLUNGER_OUT
    shaft = Part.makeCylinder(PLUNGER_R, y_head - PLUNGER_HEAD_T - y_end, V(x, y_end, -SIDE_BUTTON_D), V(0, 1, 0))
    return head.fuse(shaft).removeSplitter()


# ============== Reference models ==============

def load_epaper():
    s = Part.read(EPAPER_STEP)
    s.translate(V(0, 0, STEP_DZ))
    return s


def load_carrier():
    """The carrier as built, without J1B's header (only its pads are used),
    plus stand-ins for the XIAO and the J1 plug with its cable."""
    s = Part.read(CARRIER_STEP)
    keep = [so for so in s.Solids
            if not (so.BoundBox.ZMin > 1.0 and so.BoundBox.YMax < 4.5 and so.BoundBox.XMin > 14)]
    keep.append(Part.makeBox(21.0, 17.8, 3.5, V(0, 20.0, CARRIER_T)))            # XIAO RP2040
    keep.append(Part.makeBox(15.0, 7.5, 9.9, V(20.5, 3.0, CARRIER_T)))            # J1, plug and bend
    c = Part.makeCompound(keep)
    c.rotate(V(0, 0, 0), V(1, 0, 0), 180)      # parts toward the front, flipped top to bottom
    c.translate(V(0, CARRIER_TOP, -CARRIER_BACK_D))
    return c


def load_bracket():
    m = Mesh.Mesh(BRACKET_STL)
    sh = Part.Shape()
    sh.makeShapeFromMesh(m.Topology, 0.05)
    so = Part.Solid(Part.Shell(sh.Faces))
    so.translate(V(AXIS[0], AXIS[1], -BRACKET_FRONT_D))
    return so


def holder():
    """The metal CS holder, roughly: legs, plate, threaded ring."""
    ax, ay = AXIS
    d_plate = D_FRONT + HOLDER_LEG_H
    parts = [cyl_d(ax + sx * HOLDER_HOLE, ay + sy * HOLDER_HOLE, HOLDER_LEG_R, D_FRONT, d_plate)
             for sx in (-1, 1) for sy in (-1, 1)]
    w = HOLDER_HOLE + HOLDER_LEG_R
    parts.append(rbox(ax - w, ax + w, ay - w, ay + w, d_plate - HOLDER_PLATE_T, d_plate, 2.0)
                 .cut(cyl_d(ax, ay, 13.0, d_plate - 2, d_plate + 1)))
    parts.append(cyl_d(ax, ay, 16.0, d_plate, D_FRONT + HOLDER_H).cut(cyl_d(ax, ay, 12.7, d_plate - 1, D_FRONT + HOLDER_H + 1)))
    return fuse(parts)


def battery():
    bx0, bx1, by0, by1 = BATT_BOX
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    w, h, t = BATT
    return box(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, D_TUB - t, D_TUB)


# ============== Build, check, export ==============

def check(parts, refs):
    """Volume of every overlap between two different things; contact is fine."""
    items = list(parts.items()) + list(refs.items())
    bad = []
    for i, (na, a) in enumerate(items):
        for nb, b in items[i + 1:]:
            if not a.BoundBox.intersect(b.BoundBox):
                continue
            sa = a.Solids if na == "epaper" else [a]
            vol = 0.0
            for s in sa:
                if s.BoundBox.intersect(b.BoundBox):
                    try:
                        vol += s.common(b).Volume
                    except Exception:
                        pass
            if vol > 0.01:
                bad.append((na, nb, vol))
    return bad


def export_stl(shape, path, rot=None):
    s = shape.copy()
    if rot:
        for axis, ang in rot:
            s.rotate(V(0, 0, 0), axis, ang)
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.1, Relative=False)
    m.write(path)


def main():
    tub = make_tub()
    cover = make_cover()
    if not 0.2 <= EAR_POCKET <= COVER_T - 0.6:
        print(f"WARNING: ear pockets {EAR_POCKET:.2f} mm deep; the cover is {COVER_T} mm", flush=True)
    parts = {"tub": tub, "cover": cover, "lens_box": make_lens_box(),
             "cap_shutter": make_cap("shutter"), "cap_play": make_cap("play"),
             "plunger_1": make_plunger(SIDE_BUTTONS[0]), "plunger_2": make_plunger(SIDE_BUTTONS[1])}
    for n, p in parts.items():
        print(f"{n:12s} valid={p.isValid()} solids={len(p.Solids)} volume={p.Volume / 1000:.1f} cm3", flush=True)

    refs = {"epaper": load_epaper(), "carrier": load_carrier(), "bracket": load_bracket(), "battery": battery(),
            "holder": holder()}
    bad = check(parts, refs)
    print("collisions:", "none" if not bad else "", flush=True)
    for a, b, v in bad:
        print(f"  {a} x {b}: {v:.2f} mm3", flush=True)

    os.makedirs(os.path.join(HERE, "stl"), exist_ok=True)
    X, Y = V(1, 0, 0), V(0, 1, 0)
    export_stl(tub, os.path.join(HERE, "stl", "tub.stl"), [(Y, 180)])              # back face down
    export_stl(cover, os.path.join(HERE, "stl", "cover.stl"))                       # front face down
    export_stl(parts["lens_box"], os.path.join(HERE, "stl", "lens_box.stl"))        # top wall down
    export_stl(parts["cap_shutter"], os.path.join(HERE, "stl", "cap_shutter.stl"), [(X, 90)])
    export_stl(parts["cap_play"], os.path.join(HERE, "stl", "cap_play.stl"), [(X, 90)])
    export_stl(parts["plunger_1"], os.path.join(HERE, "stl", "plunger.stl"), [(X, -90)])

    doc = App.newDocument("eos128d_body")
    for n, p in parts.items():
        doc.addObject("Part::Feature", n).Shape = p
    for n, r in refs.items():
        doc.addObject("Part::Feature", "ref_" + n).Shape = r
    doc.recompute()
    fcstd = os.path.join(HERE, "eos128d_body.FCStd")
    if os.path.exists(fcstd):
        os.remove(fcstd)        # else FreeCAD keeps a .FCBak beside it
    doc.saveAs(fcstd)
    Part.export([doc.getObject(n) for n in parts], os.path.join(HERE, "eos128d_body.step"))

    # For the renderer
    import pickle
    meshes = {}
    for n, s in list(parts.items()) + list(refs.items()):
        pts, tris = s.tessellate(0.08 if n in parts else 0.3)
        meshes[n] = ([(p.x, p.y, p.z) for p in pts], tris)
    with open(os.path.join(BUILD, "meshes.pkl"), "wb") as f:
        pickle.dump(meshes, f)
    print("done", flush=True)


main()
sys.stdout.flush()
os._exit(0)
