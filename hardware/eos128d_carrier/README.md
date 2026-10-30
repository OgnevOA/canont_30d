# Canon't EOS 128D carrier

The sensor board of the Canon't EOS 128D, the next camera: a Seeed XIAO
RP2040 reads a Game Boy Camera sensor (Mitsubishi M64282FP) and streams the
frames over UART to the Waveshare ESP32-S3-ePaper-3.97, which runs the screen
and everything else. This is draft v0.1 of the carrier from the 128D design
doc.

**Status: design only, not yet manufactured or tested.** It passes KiCad's
design rule check, but nobody has built one yet. Read *Before ordering*.

| Top (all parts) | Bottom |
|---|---|
| ![Top](render_top.png) | ![Bottom](render_bottom.png) |

52 × 47 mm, 2 layers, 4 × M3 holes 3.5 mm in from the corners, for screws
into heat-set inserts in the [body](../eos128d_body). The XIAO sits flat on
its castellated pads with the USB-C at the left edge, so it can be flashed
inside the body.

## Circuit

| Block | Parts | |
|---|---|---|
| 5 V supply | U1 TPS60150, C1 C2 C3 | Charge pump from the e-paper board's 3.3V pad, always on (ENA tied to VIN). 140 mA available, about 35 mA used |
| Sensor supply | FB1, C4 C5 | 0R to start; a ferrite bead if the sensor picks up charge-pump noise |
| XIAO supply | D1 | +5V into the XIAO's 5V pin through a Schottky, so the XIAO's USB can't power the carrier |
| Sensor control | R1–R5 33R | XCK, SIN, LOAD, START, XRST straight from the XIAO's 3.3 V pins (the sensor's VIH minimum is 2.2 V) |
| READ | R8 10k / R9 15k | 5 V down to 3.0 V |
| VOUT | R10 100R, D2 BAT54S, R12 0R | To the ADC on D0, clamped to the XIAO's 3V3 and GND |
| VOUT options | U2 TLV9061, C7, R13, R11, C6 | Not fitted. Buffer: fit U2, C7 and R13, remove R12. Divider: fit R11 (and resize R10) if the sensor's V and O registers can't keep VOUT under 3.3 V. C6: filter |
| Link | R6 R7 1k | UART to the e-paper board, limiting current into a board that is off |
| Buttons | R14–R17, C8 | One ADC pin (A3) reads HALF, FULL and PLAY through a resistor ladder. The body has no PLAY button (PLAY is a long press of the e-paper board's thumbwheel), so the PLAY input is spare |
| Shutter touch | R18 10k, R19 1M, D3 (not fitted), R20 0R | The shutter is a metal pushbutton (12 mm, LED, one NO contact). Its body is a touch electrode on D10: touch = half press, push = FULL. D10 times the body's charge through R19; R18 and D3 (fit if static resets the XIAO) take the hits from a finger. R20 feeds its LED (which has its own resistor) from +5V, or dims it |

### XIAO pins

| D0/A0 | D1 | D2 | D3/A3 | D4 | D5 | D6 (TX) | D7 (RX) | D8 | D9 | D10 |
|---|---|---|---|---|---|---|---|---|---|---|
| VOUT_ADC | XCK | SIN | BTN_ADC | START | XRST | to ESP RX | from ESP TX | READ_IN | LOAD | TOUCH (shutter body, J3 pin 1) |

### Button ladder

10k pull-up from 3V3 to BTN_ADC; 47k to HALF, 10k to FULL, 22k to PLAY.
Each button shorts its pin to GND. With the metal shutter, the half press
is the touch on D10 and HALF stays open:

| none | PLAY | full | full + PLAY |
|---|---|---|---|
| 3.30 V | 2.27 V | 1.65 V | 1.34 V |

HALF still works for a two-stage switch instead, whose full press keeps the
half contact closed: half 2.72 V, half + PLAY 1.98 V, full 1.49 V,
full + PLAY 1.19 V.

## Connectors

**J1, sensor** (JST ZH 1.5 mm, vertical), and **J1B**, the same signals on
2.54 mm pads, for soldering the cable directly. J1B's pads are also the
test points for the sensor side. Pin 1 is on the right:

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| 5V | START | SIN | LOAD | XRST | XCK | READ | VOUT | GND |

**J2, link** (JST SH 4-pin), to the e-paper board's Pin Out pads, named the
board's way:

| 1 | 2 | 3 | 4 |
|---|---|---|---|
| 3.3V | TX (GPIO 43) | RX (GPIO 44) | GND |

**J3, buttons** (JST SH 6-pin):

| 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| TOUCH (shutter body) | GND | HALF | FULL | PLAY (spare) | LED (+5V through R20) |

Shutter wiring: its body (a ring terminal under the nut, or a wire soldered
to it) to TOUCH, its two NO terminals to FULL and GND, its LED + to LED and
− to GND.

Both SH connectors are turned to face the top edge, so their pin 1 is on the
right; the silkscreen names the pins in board order.

**Test points:** TX, RX, 3V3X (the XIAO's 3.3 V), 3V3H (the e-paper
board's), 5V, BTN and GND in a labelled row; ADC and a second GND next to the
analog parts, for a scope on the ADC input.

## Changes from the v0.1 draft

- **J1 pin order:** the draft left it TBD. This uses the Game Boy Camera
  ribbon's order as Boichot documents it. The draft also says to check it with
  a meter first.
- **Test points on the sensor signals:** J1B's pads take their place rather
  than nine more pads.
- **Clamp position:** D2 clamps VOUT before the R12/R13 selector, so it
  protects the optional buffer's input as well as the ADC.
- **Charge pump capacitors** (TI datasheet, SLVS888D): 4.7 µF in and out,
  1 µF flying. TI's minimums are 2.2 µF on the output and 1 µF flying at
  140 mA, and its own example uses 2.2 µF in and out.
- **U1's exposed pad** has two vias down to the bottom ground pour,
  0.3 mm, the smallest drill of a standard 2-layer order. The ENA–VIN tie
  closes the pad in on top, and the vias also let it be soldered from below
  with an iron.
- **0603 passives** throughout, for hand soldering.

## Before ordering

1. **Map the eyeball cable** with a meter: the pin order, and whether its plug
   really is JST ZH. A mirrored cable puts 5 V on VOUT. HerrZatacke's
   [replacement sensor board](https://github.com/HerrZatacke/M64283FP-Camera-PCB)
   has the same order on its 9-pin, 1.5 mm side-entry JST, so the sensor end
   matches; what's left is which way round the cable is.
2. **Shutter switch pinout:** which legs are common, half and full.
3. **The 3.3V pad's spare current:** about 70–80 mA worst case for the
   charge pump.
4. **The XIAO RP2040's 5V pin path** in Seeed's schematic, to be sure feeding
   it from D1 is safe with USB plugged in.
5. **VOUT range:** after bring-up, decide whether the buffer or divider
   options are needed.

## Layout notes

- **XIAO footprint:** from Seeed's `XIAO-RP2040-SMD` (OPL_Kicad_Library).
  Its six underside pads are on the board as copper with no paste, so nothing
  runs under them.
- **Analog ground:** the bottom layer under the VOUT parts is kept as solid
  ground: `route.py` lets only the analog nets and GND into it.
- **No vias in pads:** `route.py` keeps every via 0.2 mm clear of its own
  net's SMD pads, so no solder wicks down an open hole. U1's two
  exposed-pad vias are the exception, on purpose.
- **References and values:** neither is on the silkscreen, which has no room
  for them. They're in `fab/eos128d_carrier-assembly.pdf` and the BOM.

## Files

| | |
|---|---|
| `generate.py` | Builds the board: outline, XIAO footprint, parts, nets, silkscreen |
| `route.py` | Routes it: a two-layer A* router derived from the GB module's, with tracks only horizontal, vertical or at 45° (bends cost extra, so corners come out chamfered), and the analog keep-out; then GND pours and stitching vias |
| `build.sh` | Runs both, then KiCad's DRC and all exports |
| `eos128d_carrier.kicad_pcb` | The board, which opens in KiCad |
| `bom.csv` | Parts list, with LCSC numbers where the draft had them |
| `fab/` | Gerbers and drill files (`eos128d_carrier-gerbers.zip`, ready for JLCPCB or PCBWay), top-side placement, assembly drawing, PDF plots |

To rebuild after changing something, run `./build.sh` (needs the KiCad
flatpak, 10.x). There is no schematic file; `generate.py` is the netlist.

Board: 2 layers, 1.6 mm, 0.25 mm signal and 0.3 mm power tracks, 0.2 mm
clearance, 0.6/0.3 mm vias.
