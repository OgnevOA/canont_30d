"""Generate the Canon't GB sensor module: an M5Stack Module Type A board that
connects a Game Boy Camera sensor (Mitsubishi M64282FP) to the Core2.

Run with KiCad's Python, e.g.:
    flatpak run --command=python3 org.kicad.KiCad generate.py

Geometry comes from M5Stack's official Module Type A files
(github.com/m5stack/M5_Hardware, Common/Module_Type_A): the outline and holes
from Module_Type_A.dxf, the M-Bus pin numbering from Module_Type_A.PcbDoc.

Coordinates below are in mm, relative to the centre of the four mounting
holes, viewed from the top (the side facing the Core2), y pointing up. The
M-Bus header sits on the right with pin 1 at the top, next to the notch.
"""
import heapq
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "gb_module.kicad_pcb")
LIB = "/app/extensions/Library/footprints"

ORIGIN = (100.0, 100.0)     # where the module centre lands on the KiCad sheet


def P(x, y):
    """Module coordinates (y up) to a KiCad point (y down)."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0] + x), pcbnew.FromMM(ORIGIN[1] - y))


def mm(v):
    return pcbnew.ToMM(v)


def to_module(pt):
    return mm(pt.x) - ORIGIN[0], ORIGIN[1] - mm(pt.y)


# ============== Mechanics (Module Type A) ==============

OUTLINE = [(-23, -24.949), (-25, -22.949), (-25, 23.051), (-23, 25.051), (11.449, 25.051),
           (12, 24.5), (12, 22.5), (16, 22.5), (16, 24.5), (16.551, 25.051), (23, 25.051),
           (25, 23.051), (25, -22.949), (23, -24.949)]
HOLES = [(x, y, 3.1) for x in (-22, 22) for y in (-22, 22)] + \
        [(x, y, 2.0) for x in (-18, 18) for y in (-22, 22)]

# M-Bus: odd pins in the outer column, even pins in the inner one, 2.54 mm
# pitch, pin 1 at the top. These are the pin positions of a through-hole
# 2x15 stacking header; M5Stack's own SMD pads are offset outwards from them.
MBUS_X_ODD, MBUS_X_EVEN, MBUS_Y1 = 20.32, 17.78, 17.78

# Core2 M-Bus signals (docs.m5stack.com/en/core/core2)
MBUS = {1: "GND", 2: "G35", 3: "GND", 4: "G36", 5: "GND", 6: "EN", 7: "G23", 8: "G25",
        9: "G38", 10: "G26", 11: "G18", 12: "+3V3", 13: "G3", 14: "G1", 15: "G13",
        16: "G14", 17: "G21", 18: "G22", 19: "G32", 20: "G33", 21: "G27", 22: "G19",
        23: "G2", 24: "G0", 25: "NC25", 26: "G34", 27: "NC27", 28: "+5V", 29: "NC29",
        30: "VBAT"}


def mbus_xy(pin):
    row = (pin - 1) // 2
    return (MBUS_X_ODD if pin % 2 else MBUS_X_EVEN), MBUS_Y1 - 2.54 * row


# ============== Circuit ==============
#
# Sensor connector J1 (JST ZH 1.5 mm, order of the Game Boy Camera ribbon):
#   1 +5V  2 START  3 SIN  4 LOAD  5 RESET  6 XCK  7 READ  8 VOUT  9 GND
#
# U1 74HCT245 at 5 V shifts the five control lines up; HCT inputs take 3.3 V.
# READ comes back through a 10k/20k divider, VOUT through 100R with a BAT54
# clamp to 3V3, since the ESP32 ADC must not see more than 3.6 V.

SIGNALS = {
    # net: (M-Bus pin, U1 A pin, U1 B pin, J1 pin)
    "XCK":   (21, 2, 18, 6),
    "RESET": (22, 3, 17, 5),
    "LOAD":  (8, 4, 16, 4),
    "SIN":   (10, 5, 15, 3),
    "START": (15, 6, 14, 2),
}


def footprint(lib, name, ref, value, x, y, rot=0, bottom=True):
    fp = pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name)
    if fp is None:
        sys.exit(f"missing footprint {lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    # Flip() needs the board: on a free-standing footprint it crashes.
    board.Add(fp)
    if bottom:
        fp.Flip(P(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    return fp


def pad(fp, number):
    for p in fp.Pads():
        if p.GetNumber() == str(number):
            return p
    sys.exit(f"{fp.GetReference()} has no pad {number}")


nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def connect(name, *pads):
    for p in pads:
        p.SetNet(net(name))


# NewBoard() rather than BOARD(): a board without a project crashes on save.
board = pcbnew.NewBoard(OUT)
board.SetCopperLayerCount(2)

# Outline
for (x0, y0), (x1, y1) in zip(OUTLINE, OUTLINE[1:] + OUTLINE[:1]):
    seg = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetStart(P(x0, y0))
    seg.SetEnd(P(x1, y1))
    seg.SetWidth(pcbnew.FromMM(0.05))
    board.Add(seg)

# Mounting holes and M-Bus header, as one footprint so they stay registered.
mech = pcbnew.FOOTPRINT(board)
mech.SetReference("J4")
mech.SetValue("M-Bus 2x15 stacking header")
mech.SetPosition(P(0, 0))
mech.Reference().SetVisible(False)
mech.Value().SetVisible(False)
board.Add(mech)
for i, (x, y, d) in enumerate(HOLES):
    h = pcbnew.PAD(mech)
    h.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    h.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    h.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(d), pcbnew.FromMM(d)))
    h.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(d), pcbnew.FromMM(d)))
    h.SetLayerSet(h.UnplatedHoleMask())
    h.SetPosition(P(x, y))
    mech.Add(h)
mbus = {}
for pin in range(1, 31):
    x, y = mbus_xy(pin)
    p = pcbnew.PAD(mech)
    p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    p.SetShape(pcbnew.PAD_SHAPE_RECT if pin == 1 else pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.6), pcbnew.FromMM(1.6)))
    p.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
    p.SetLayerSet(p.PTHMask())
    p.SetNumber(str(pin))
    p.SetPosition(P(x, y))
    mech.Add(p)
    mbus[pin] = p
    connect(MBUS[pin], p)

# Parts, all on the bottom side (away from the Core2).
U1 = footprint("Package_SO", "SOIC-20W_7.5x12.8mm_P1.27mm", "U1", "74HCT245", 1.0, 1.0, rot=180)
J1 = footprint("Connector_JST", "JST_ZH_S9B-ZR-SM4A-TF_1x09-1MP_P1.50mm_Horizontal",
               "J1", "GB sensor (JST ZH 9P)", -20.2, 1.0, rot=90)
J2 = footprint("Connector_JST", "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
               "J2", "Battery (JST PH 2P)", -4.0, -18.2, rot=0)
J3 = footprint("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical",
               "J3", "Battery pins", -12.5, -20.0, rot=90)
R1 = footprint("Resistor_SMD", "R_0805_2012Metric", "R1", "100R", 11.5, 16.0, rot=90)
D1 = footprint("Package_TO_SOT_SMD", "SOT-23", "D1", "BAT54", 7.0, 16.5, rot=0)
R2 = footprint("Resistor_SMD", "R_0805_2012Metric", "R2", "10k", 11.5, 10.5, rot=90)
R3 = footprint("Resistor_SMD", "R_0805_2012Metric", "R3", "20k", 7.5, 10.5, rot=90)
C1 = footprint("Capacitor_SMD", "C_0805_2012Metric", "C1", "100n", 1.0, -10.5, rot=0)
C2 = footprint("Capacitor_SMD", "C_0805_2012Metric", "C2", "10u", 9.0, -14.0, rot=0)

for name, (mpin, a, b, j) in SIGNALS.items():
    connect(name + "_3V3", mbus[mpin], pad(U1, a))
    connect(name, pad(U1, b), pad(J1, j))
connect("GND", pad(U1, 10), pad(U1, 19), pad(U1, 7), pad(U1, 8), pad(U1, 9),
        pad(J1, 9), pad(C1, 2), pad(C2, 2), pad(R3, 2), pad(J2, 2), pad(J3, 2))
for p in J1.Pads():
    if p.GetNumber() == "MP":
        p.SetNet(net("GND"))
connect("+5V", pad(U1, 20), pad(U1, 1), pad(J1, 1), pad(C1, 1), pad(C2, 1))
connect("READ", pad(J1, 7), pad(R2, 2))
connect("G36", pad(R2, 1), pad(R3, 1))
connect("VOUT", pad(J1, 8), pad(R1, 2))
connect("G35", pad(R1, 1), pad(D1, 1))
connect("+3V3", pad(D1, 3))
connect("VBAT", pad(J2, 1), pad(J3, 1))

# ============== Silkscreen ==============


def label(text, x, y, size=1.0, bottom=True, rot=0, justify=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(P(x, y))
    t.SetLayer(pcbnew.B_SilkS if bottom else pcbnew.F_SilkS)
    t.SetMirrored(bottom)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(0.15 * size))
    t.SetTextAngleDegrees(rot)
    if justify == "left":
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT if bottom else pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(t)


def pad_xy(fp, number):
    return to_module(pad(fp, number).GetPosition())


# The connectors carry their own labels below, so their references would
# only collide with them on the silkscreen.
for fp in (J1, J2, J3):
    fp.Reference().SetVisible(False)

# Sensor socket: which end is which, so the ribbon can be checked before power.
for number, text in ((1, "5V"), (9, "GND")):
    x, y = pad_xy(J1, number)
    label(text, x + 3.0, y, 0.9)
label("GB SENSOR", -12.8, 1.0, 1.0, rot=90)

# Battery: polarity on both connectors.
for fp in (J2, J3):
    for number, text in ((1, "+"), (2, "-")):
        x, y = pad_xy(fp, number)
        label(text, x, y + 2.3, 1.2)
label("BAT", -8.2, -15.0, 1.0)

# M-Bus pin 1 and the key signals, at the header.
x, y = mbus_xy(1)
label("1", x + 2.3, y, 1.0)
label("M-BUS", 13.6, -2.0, 1.0, rot=90)

# Bottom title block and the top-side note.
label("Canon't EOS", -10.0, 19.6, 1.4)
label("GB sensor module v1", -10.0, 17.4, 0.9)
label("Canon't EOS GB sensor module v1", 0, 6.0, 1.2, bottom=False)
label("Parts on the bottom - this side faces the Core2", 0, 3.5, 0.8, bottom=False)
label("M64282FP -> M5Stack Core2 M-Bus", 0, 1.5, 0.8, bottom=False)

pcbnew.SaveBoard(OUT, board)
print("saved", OUT, flush=True)
# KiCad's Python teardown crashes after a save; skip it.
os._exit(0)
