# GB sensor module

An M5Stack **Module Type A** board (50×50 mm, stacks under the Core2 on the
M-Bus) that connects the image sensor of a Game Boy Camera, the Mitsubishi
M64282FP, to the Core2. It also brings out the Core2's battery line.

**Status: design only, not yet manufactured or tested.** It passes KiCad's
design rule check, but nobody has built one yet. Read *Before ordering*.

| Top (faces the Core2) | Bottom (parts) |
|---|---|
| ![Top](render_top.png) | ![Bottom](render_bottom.png) |

## Circuit

The sensor runs at 5 V; the ESP32 at 3.3 V.

| Sensor signal | Path | Core2 pin |
|---|---|---|
| XCK | U1 74HCT245 (3.3 V in, 5 V out) | G27 |
| RESET | U1 | G19 |
| LOAD | U1 | G25 |
| SIN | U1 | G26 |
| START | U1 | G13 |
| READ | 10k/20k divider (5 V → 3.3 V) | G36 |
| VOUT (analog) | 100 Ω, BAT54 clamp to 3V3 | G35 (ADC1) |
| +5V / GND | M-Bus 5V | |

- **Pin choice:** VOUT and READ use input-only pins, and VOUT is on ADC1, which still works while Wi-Fi is on.
- **Coexisting with the ADNS-3080:** the SPI bus, G32 and G33 are left free, so it can stay connected too.

**Battery:** M-Bus pin 30 (BAT) and GND go to J2, a JST PH 2-pin LiPo plug, and to J3, a 2.54 mm pin pair. Use a single-cell LiPo only. It's wired in parallel with the Core2's own battery, so only plug it in when both are at a similar charge.

## Sensor connector (J1)

JST ZH, 1.5 mm pitch, in the order of the Game Boy Camera's own ribbon:

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| 5V | START | SIN | LOAD | RESET | XCK | READ | VOUT | GND |

The silkscreen marks the 5V and GND ends. Boichot's Dashboy notes say both ends of the extension cable must have the same orientation. Before the first power-up, check with a multimeter that the sensor board's ground reaches J1's GND pin.

## Mechanics

- **Source:** the outline, holes and M-Bus position come from M5Stack's official Module Type A files ([M5_Hardware](https://github.com/m5stack/M5_Hardware), `Common/Module_Type_A`). The pin numbering comes from their Altium footprint.
- **M-Bus header:** pin 1 (GND) is at the end next to the notch, in the column nearer the edge.
- **Header footprint:** through-hole at the actual pin positions, so a standard **2×15 long-pin stacking header** fits. Its body sits on the bottom side, with the pins coming through the top into the Core2. M5Stack's own modules use dual-sided SMD headers instead.
- **Parts are on the bottom side.** The stacking header's body leaves about 8 mm of space below the board, and there are only a few mm above it.

## Before ordering

1. **Check the M-Bus orientation against real hardware.** Hold the top render against an M5Stack board whose pins you know, such as the A002 Proto Board's printed labels, and confirm pin 1 = GND sits by the notch on the side facing the Core2. A mirrored header would put 5V and BAT onto signal pins.
2. **Check the sensor connector** matches your cable (see above).
3. **5V on battery:** when the Core2 runs from its battery, the firmware has to switch the M-Bus 5V output on with `M5.Power.setExtOutput(true)`.

## Files

| | |
|---|---|
| `generate.py` | Builds the board: outline, header, parts, nets, silkscreen |
| `route.py` | Routes it: a small two-layer A* router on a 0.1 mm grid, then GND pours and stitching vias |
| `build.sh` | Runs both, then KiCad's DRC and all exports |
| `gb_module.kicad_pcb` | The board, which opens in KiCad |
| `bom.csv` | Parts list |
| `fab/` | Gerbers and drill files (`gb_module-gerbers.zip`, ready for JLCPCB or PCBWay), bottom-side placement, PDF plots |

To rebuild after changing something, run `./build.sh` (needs the KiCad flatpak, 10.x). There is no schematic file; `generate.py` is the netlist.

Board: 2 layers, 1.6 mm, 0.25 mm signal tracks, 0.2 mm clearance, 0.6/0.3 mm vias. Every pad on the bottom side is hand-solderable: SOIC, SOT-23, 0805.
