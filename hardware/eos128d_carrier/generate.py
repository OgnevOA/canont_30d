"""Generate the Canon't EOS 128D carrier: a XIAO RP2040 that reads a Game Boy
Camera sensor (Mitsubishi M64282FP) and streams frames to the
Waveshare ESP32-S3-ePaper-3.97 over UART. Draft v0.1 of the design doc.

Run with KiCad's Python, e.g.:
    flatpak run --command=python3 org.kicad.KiCad generate.py

Coordinates below are in mm from the bottom-left corner of the board, viewed
from the top, y pointing up. All parts are on the top side. The XIAO's USB-C
sits at the left edge, the sensor connectors along the bottom edge, and the
link and button connectors along the top edge.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "eos128d_carrier.kicad_pcb")
LIB = "/app/extensions/Library/footprints"

ORIGIN = (100.0, 100.0)     # where the board's bottom-left corner lands on the KiCad sheet
W, H = 52.0, 47.0


def P(x, y):
    """Board coordinates (y up) to a KiCad point (y down)."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0] + x), pcbnew.FromMM(ORIGIN[1] - y))


def mm(v):
    return pcbnew.ToMM(v)


def to_board(pt):
    return mm(pt.x) - ORIGIN[0], ORIGIN[1] - mm(pt.y)


# ============== Mechanics ==============

CORNER = 1.0                # chamfer on the outline corners
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]   # M3, into heat-set inserts in the body

# XIAO RP2040, from Seeed's XIAO-RP2040-SMD footprint (OPL_Kicad_Library),
# turned so the USB end points left. The module spans x 0..21 and
# y XIAO_Y..XIAO_Y+17.8; pads 1-7 (D0-D6) run along its bottom edge from the
# USB end, pads 8-14 (D7-D10, 3V3, GND, 5V) along its top edge back towards it.
XIAO_Y = 20.0
XIAO_L, XIAO_W = 21.0, 17.8


def xiao_pads():
    """(number, x, y, w, h, shape) for the 14 castellated pads and the six
    pads on the module's underside (left unconnected, but kept as copper so
    nothing else is routed under them)."""
    out = []
    for k in range(7):
        out.append((k + 1, 2.88 + 2.54 * k, XIAO_Y + 0.835, 2.0, 2.75, "rect"))
        out.append((k + 8, 18.12 - 2.54 * k, XIAO_Y + 17.0, 2.0, 2.75, "rect"))
    for n, u, v in ((15, 2.122, 7.747), (16, 2.122, 10.287), (17, 4.662, 7.747), (18, 4.662, 10.287)):
        out.append((n, u, XIAO_Y + v, 1.7, 1.7, "circle"))
    for n, v in ((19, 7.747), (20, 10.287)):
        out.append((n, 19.14, XIAO_Y + v, 2.5, 1.1, "rect"))
    return out


# ============== Circuit ==============
#
# J1 sensor connector (JST ZH 1.5 mm) and J1B solder pads, in the order of
# the Game Boy Camera's own ribbon (to be checked with a meter):
#   1 +5V  2 START  3 SIN  4 LOAD  5 XRST  6 XCK  7 READ  8 VOUT  9 GND
J1_PINS = {1: "+5V_SENS", 2: "START", 3: "SIN", 4: "LOAD", 5: "XRST", 6: "XCK", 7: "READ",
           8: "VOUT", 9: "GND"}

# XIAO pin map (v0.1): pad number -> net
XIAO = {1: "VOUT_ADC", 2: "XCK_M", 3: "SIN_M", 4: "BTN_ADC", 5: "START_M", 6: "XRST_M",
        7: "XIAO_TX", 8: "XIAO_RX", 9: "READ_IN", 10: "LOAD_M", 11: "TOUCH", 12: "3V3_X",
        13: "GND", 14: "XIAO_5V"}

# 33R series resistors near the XIAO: (ref, XIAO side, cable side, x, y)
SERIES = [("R1", "XCK_M", "XCK", 5.42, 17.6), ("R2", "SIN_M", "SIN", 7.96, 17.6),
          ("R3", "LOAD_M", "LOAD", 13.6, 40.6), ("R4", "START_M", "START", 13.04, 17.6),
          ("R5", "XRST_M", "XRST", 15.58, 17.6)]

# Test points: (net, x, y, label). The sensor-side signals need none of
# their own: every one of them is on a 2.54 mm pad of J1B. One labelled row
# for supplies, link and buttons, and the ADC input with a ground beside it
# at the analog parts.
TP_ROW = [("XIAO_TX", "TX"), ("XIAO_RX", "RX"), ("3V3_X", "3V3X"), ("3V3_HOST", "3V3H"),
          ("+5V", "5V"), ("BTN_ADC", "BTN"), ("GND", "GND")]
TP_ROW_Y = 21.0
TESTPOINTS = [(n, 27.0 + 3.0 * i, TP_ROW_Y, text) for i, (n, text) in enumerate(TP_ROW)] + \
             [("VOUT_ADC", 2.6, 15.4, "ADC"), ("GND", 1.8, 7.6, "GND")]


def footprint(lib, name, ref, value, x, y, rot=0):
    fp = pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name)
    if fp is None:
        sys.exit(f"missing footprint {lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    # References would collide on a board this dense; the assembly drawing
    # (fab/*-assembly.pdf) carries them instead, and the BOM the values.
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    return fp


def resistor(ref, value, x, y, rot=90):
    return footprint("Resistor_SMD", "R_0603_1608Metric", ref, value, x, y, rot)


def capacitor(ref, value, x, y, rot=90):
    return footprint("Capacitor_SMD", "C_0603_1608Metric", ref, value, x, y, rot)


def not_fitted(fp):
    fp.SetDNP(True)
    fp.SetExcludedFromBOM(False)
    fp.SetValue(fp.GetValue() + " (NF)")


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
# Gerbers, drill files and the placement file measure from the board's corner.
board.GetDesignSettings().SetAuxOrigin(P(0, 0))

# Outline: a rectangle with chamfered corners
c = CORNER
outline = [(c, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (c, H), (0, H - c), (0, c)]
for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1]):
    seg = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetStart(P(x0, y0))
    seg.SetEnd(P(x1, y1))
    seg.SetWidth(pcbnew.FromMM(0.05))
    board.Add(seg)

for i, (x, y) in enumerate(HOLES):
    footprint("MountingHole", "MountingHole_3.2mm_M3", f"H{i + 1}", "M3", x, y)

# XIAO RP2040, built here since KiCad's library has no castellated XIAO.
U3 = pcbnew.FOOTPRINT(board)
U3.SetReference("U3")
U3.SetValue("Seeed XIAO RP2040")
U3.SetPosition(P(XIAO_L / 2, XIAO_Y + XIAO_W / 2))
U3.SetAttributes(pcbnew.FP_SMD)
U3.Reference().SetVisible(False)
U3.Value().SetVisible(False)
board.Add(U3)
for number, x, y, w, h, shape in xiao_pads():
    p = pcbnew.PAD(U3)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if shape == "circle" else pcbnew.PAD_SHAPE_RECT)
    p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(w), pcbnew.FromMM(h)))
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.F_Cu)
    layers.AddLayer(pcbnew.F_Mask)
    if number <= 14:
        layers.AddLayer(pcbnew.F_Paste)
    p.SetLayerSet(layers)
    p.SetNumber(str(number))
    p.SetPosition(P(x, y))
    U3.Add(p)
    if number in XIAO:
        connect(XIAO[number], p)


def fp_rect(fp, layer, x0, y0, x1, y1, width):
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                               ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        fp_line(fp, layer, ax, ay, bx, by, width)


def fp_line(fp, layer, x0, y0, x1, y1, width):
    s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetStart(P(x0, y0))
    s.SetEnd(P(x1, y1))
    s.SetWidth(pcbnew.FromMM(width))
    fp.Add(s)


fp_rect(U3, pcbnew.F_Fab, 0, XIAO_Y, XIAO_L, XIAO_Y + XIAO_W, 0.1)
fab_ref = pcbnew.PCB_TEXT(U3)
fab_ref.SetText("${REFERENCE}")
fab_ref.SetLayer(pcbnew.F_Fab)
fab_ref.SetPosition(P(XIAO_L / 2, XIAO_Y + 13.0))
fab_ref.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
U3.Add(fab_ref)
fp_rect(U3, pcbnew.F_CrtYd, 0, XIAO_Y - 0.7, XIAO_L + 0.25, XIAO_Y + XIAO_W + 0.7, 0.05)
# Silkscreen: the far end of the module, clear of the pads
fp_line(U3, pcbnew.F_SilkS, XIAO_L + 0.15, XIAO_Y + 2.0, XIAO_L + 0.15, XIAO_Y + XIAO_W - 2.0, 0.15)

# Sensor connectors, pin 1 at the right
J1 = footprint("Connector_JST", "JST_ZH_B9B-ZR_1x09_P1.50mm_Vertical", "J1",
               "GB sensor (JST ZH 9P)", 28.0, 6.6, rot=180)
J1B = footprint("Connector_PinHeader_2.54mm", "PinHeader_1x09_P2.54mm_Vertical", "J1B",
                "GB sensor solder pads", 36.32, 2.2, rot=270)
# Link to the e-paper board and the buttons, openings facing the top edge
J2 = footprint("Connector_JST", "JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", "J2",
               "Link (JST SH 4P)", 26.0, H - 3.5, rot=180)
J3 = footprint("Connector_JST", "JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal", "J3",
               "Buttons (JST SH 6P)", 40.0, H - 3.5, rot=180)

# 1. Power: TPS60150 charge pump, 3.3 V from the e-paper board to 5 V
U1 = footprint("Package_SON", "WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_ThermalVias", "U1", "TPS60150DRVR",
               34.0, 33.0)
# The exposed pad's vias carry its ground to the bottom pour, since the ENA-VIN
# tie closes it in on top, and let it be soldered from below with an iron.
# Widened from 0.2 to 0.3 mm, the smallest drill of a standard 2-layer order.
for p in U1.Pads():
    if p.GetNumber() == "7" and p.GetDrillSize().x > 0:
        p.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.3), pcbnew.FromMM(0.3)))
        p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.6), pcbnew.FromMM(0.6)))
C1 = capacitor("C1", "4.7u 10V X5R", 31.2, 34.2)
C2 = capacitor("C2", "1u 10V X5R", 36.9, 33.0)
C3 = capacitor("C3", "4.7u 10V X5R", 31.2, 30.6)
FB1 = footprint("Inductor_SMD", "L_0603_1608Metric", "FB1", "0R (or ferrite bead)", 34.0, 28.8, rot=0)
C4 = capacitor("C4", "10u 10V X5R", 32.0, 8.0)
C5 = capacitor("C5", "100n", 34.0, 8.0)
D1 = footprint("Diode_SMD", "D_SOD-123", "D1", "B5819W", 9.6, 40.8, rot=0)

# 3. READ divider and the VOUT path
R8 = resistor("R8", "10k", 21.8, 12.0)
R9 = resistor("R9", "15k", 23.6, 12.0)
# The analog parts stay below y 14.2, leaving a channel on the top layer for
# XCK and SIN on their way to J1; route.py keeps the bottom layer under them
# for ground.
R10 = resistor("R10", "100R", 12.6, 7.4)
R11 = resistor("R11", "divider", 12.6, 10.9)
R12 = resistor("R12", "0R", 4.0, 9.0)
R13 = resistor("R13", "0R", 4.0, 12.4)
C6 = capacitor("C6", "100p", 1.8, 12.4)
D2 = footprint("Package_TO_SOT_SMD", "SOT-23", "D2", "BAT54S", 8.8, 7.4)
U2 = footprint("Package_TO_SOT_SMD", "SOT-23-5", "U2", "TLV9061IDBVR", 8.8, 11.2)
C7 = capacitor("C7", "100n", 12.5, 13.3, rot=0)
for fp in (R11, R13, C6, U2, C7):
    not_fitted(fp)

# 4. Link: 1k in each direction against back-powering
R6 = resistor("R6", "1k", 24.4, 34.5)
R7 = resistor("R7", "1k", 26.4, 34.5)

# 5. Button ladder
R14 = resistor("R14", "10k", 46.0, 32.6)
R15 = resistor("R15", "47k", 42.6, 34.5)
R16 = resistor("R16", "10k", 40.8, 34.5)
R17 = resistor("R17", "22k", 39.0, 34.5)
C8 = capacitor("C8", "10n", 46.0, 29.0)

# 6. Shutter: a metal pushbutton whose body is a touch electrode (touch =
# half press). D10 times the body's charge through a 1M pull-up; the series
# resistor and the TVS (fit if static discharges reset the XIAO) take the
# hits from a finger. Its LED has its own resistor and runs from +5V; R20
# dims it if it's too bright.
R18 = resistor("R18", "10k", 49.6, 29.0, rot=270)
R19 = resistor("R19", "1M", 49.6, 25.4)
D3 = footprint("Diode_SMD", "D_SOD-323", "D3", "TVS 5V, low C", 47.6, 36.6, rot=90)
not_fitted(D3)
R20 = resistor("R20", "0R", 31.2, 27.2, rot=270)

series = {}
for ref, mcu, cable, x, y in SERIES:
    series[ref] = resistor(ref, "33R", x, y)
    connect(mcu, pad(series[ref], 2))
    connect(cable, pad(series[ref], 1))

tps = []
for i, (n, x, y, _) in enumerate(TESTPOINTS):
    tp = footprint("TestPoint", "TestPoint_Pad_D1.0mm", f"TP{i + 1}", n, x, y)
    connect(n, pad(tp, 1))
    tps.append(tp)

for number, name in J1_PINS.items():
    connect(name, pad(J1, number), pad(J1B, number))
# The exposed pad is several pads numbered 7: the pad itself and its vias.
# Solid to the pours, as TI lays out the thermal pad.
for p in U1.Pads():
    if p.GetNumber() == "7":
        connect("GND", p)
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# Solid to the pours: tracks pass this pin too closely for thermal spokes.
pad(J1, 9).SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

connect("3V3_HOST", pad(J2, 1), pad(U1, 2), pad(U1, 6), pad(C1, 1))
connect("ESP_TX", pad(J2, 2), pad(R6, 1))
connect("XIAO_RX", pad(R6, 2))
connect("ESP_RX", pad(J2, 3), pad(R7, 2))
connect("XIAO_TX", pad(R7, 1))
connect("+5V", pad(U1, 3), pad(C3, 1), pad(FB1, 1), pad(D1, 2), pad(R20, 1))
connect("CP_P", pad(U1, 4), pad(C2, 1))
connect("CP_N", pad(U1, 5), pad(C2, 2))
connect("+5V_SENS", pad(FB1, 2), pad(C4, 1), pad(C5, 1))
connect("XIAO_5V", pad(D1, 1))
connect("READ", pad(R8, 1))
connect("READ_IN", pad(R8, 2), pad(R9, 1))
connect("VOUT", pad(R10, 1))
connect("VOUT_F", pad(R10, 2), pad(D2, 3), pad(U2, 3), pad(R11, 1), pad(R12, 1))
connect("VOUT_ADC", pad(R12, 2), pad(R13, 2), pad(C6, 1))
connect("BUF_OUT", pad(U2, 1), pad(U2, 4), pad(R13, 1))
connect("3V3_X", pad(D2, 2), pad(U2, 5), pad(C7, 1), pad(R14, 1), pad(R19, 1))
connect("BTN_ADC", pad(R14, 2), pad(R15, 1), pad(R16, 1), pad(R17, 1), pad(C8, 1))
connect("SW_HALF", pad(R15, 2), pad(J3, 3))
connect("SW_FULL", pad(R16, 2), pad(J3, 4))
connect("SW_PLAY", pad(R17, 2), pad(J3, 5))
connect("TOUCH", pad(R18, 2), pad(R19, 2))
connect("TOUCH_EXT", pad(J3, 1), pad(R18, 1), pad(D3, 1))
connect("LED_5V", pad(J3, 6), pad(R20, 2))
connect("GND", pad(U1, 1), pad(C1, 2), pad(C3, 2), pad(C4, 2), pad(C5, 2),
        pad(C6, 2), pad(C7, 2), pad(C8, 2), pad(D2, 1), pad(U2, 2), pad(R9, 2), pad(R11, 2),
        pad(J2, 4), pad(J3, 2), pad(D3, 2))

# ============== Silkscreen ==============


def label(text, x, y, size=0.8, rot=0, justify=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(P(x, y))
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    # 0.15 mm is the thinnest line board houses print reliably
    t.SetTextThickness(pcbnew.FromMM(max(0.15, 0.15 * size)))
    t.SetTextAngleDegrees(rot)
    if justify == "left":
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    elif justify == "right":
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    board.Add(t)


def pad_xy(fp, number):
    return to_board(pad(fp, number).GetPosition())


# Row labels read upwards from each test point, so they fit the 3 mm pitch.
for n, x, y, text in TESTPOINTS:
    if y == TP_ROW_Y:
        label(text, x, y + 1.0, 0.8, rot=90, justify="left")
label("ADC", 3.9, 15.0, 0.8, justify="left")
label("GND", 1.8, 9.0, 0.8)

# Sensor: which end is which, so the ribbon can be checked before power,
# and the pinout for probing J1B's pads.
x, y = pad_xy(J1, 1)
label("5V", x, y + 3.3, 0.8)
x, y = pad_xy(J1, 9)
label("GND", x, y + 3.3, 0.8)
x, y = pad_xy(J1B, 1)
label("1", x + 2.1, y, 0.8)
label("SENSOR J1 / J1B", 39.5, 14.0, 0.8, justify="left")
for number, text in J1_PINS.items():
    text = {"+5V_SENS": "5V"}.get(text, text)
    col, row = divmod(number - 1, 5)
    label(f"{number} {text}", 39.5 + 6.0 * col, 12.5 - 1.2 * row, 0.8, justify="left")

# Link and buttons: pin names (the link's in the e-paper board's own pad
# names). Both connectors are turned round, so pin 1 is on the right.
label("LINK", 20.6, H - 3.5, 0.8, justify="right")
label("GND RX TX 3V3", 26.0, H - 7.1, 0.8)
label("BUTTONS", 51.4, 38.6, 0.8, justify="right")
label("LED PLAY FULL HALF GND TCH", 41.6, H - 7.1, 0.8)

label("XIAO RP2040", 10.5, 25.0, 1.0)
label("<- USB", 4.5, 33.0, 0.8)

label("Canon't EOS 128D", 31.0, 17.4, 1.0)
label("carrier v0.1", 31.0, 15.8, 0.8)
label("NF: R11 R13 C6 C7 U2 D3", 31.0, 14.4, 0.8)

pcbnew.SaveBoard(OUT, board)
print("saved", OUT, flush=True)
# KiCad's Python teardown crashes after a save; skip it.
os._exit(0)
