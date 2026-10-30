# Canon't EOS 128D body

A rangefinder-style box for the Canon't EOS 128D: the Waveshare
ESP32-S3-ePaper-3.97 board behind a window in the back, the
[carrier](../eos128d_carrier), a 103450 LiPo, and on the front a metal CS lens
holder with the Game Boy Camera sensor in its bracket between the holder's legs.

**Status: designed, not yet printed.** The parts fit together and around the
boards in CAD (checked against Waveshare's STEP model, the carrier's KiCad
model and the bracket STL), but nobody has printed one yet. Read *Before
printing*.

| Front | Back |
|---|---|
| ![Front](render_front.png) | ![Back](render_back.png) |

![Exploded](render_exploded.png)

About 104 × 74 × 24 mm with the button hump, plus 15 mm of lens holder. Made
in FreeCAD, from a script: `body.py` holds every dimension in one block at the
top.

## Printed parts

All for PLA or PETG, without supports, in the orientation the STLs are saved
in. Nothing overhangs more than 45 degrees, apart from the round corners of
the side openings (5 mm² in all). The rest are short bridges: the tops of the
side openings, the flattened tips of the horizontal holes, and the engraved
logo.

| File | | Prints |
|---|---|---|
| `stl/tub.stl` | Back wall with the display window, the four sides, and the button hump | Back face down |
| `stl/cover.stl` | Front plate, with everything inside mounted on it | Front face down |
| `stl/lens_box.stl` | Closes the sides of the lens holder round the sensor | Top wall down. Black filament |
| `stl/cap_shutter.stl`, `stl/cap_play.stl` | Button caps | Flange down |
| `stl/plunger.stl` | Push rod for the board's BOOT and PWR side buttons. Print 2 | Head down |

## Hardware

| Qty | Part | Where |
|---|---|---|
| 1 | CS lens holder, metal, 15 mm (7 mm legs + 8 mm ring), four M2-tapped legs on a 38 mm square | Front of the cover |
| 8 | M3 heat-set insert, about 4.6 mm OD, up to 5.7 mm long (4.0 mm holes) | 4 in the cover's corner blocks, 4 in the carrier standoffs |
| 4 | M3 × 8 | Through the side walls into the corner blocks: hold the body together |
| 4 | M3 × 6 | Carrier onto its standoffs |
| 4 | M2 × 6 countersunk | Lens holder, from inside the cover into its legs |
| 2 | M2 × 6 self-tapping, pan head | Sensor bracket's ears onto the cover's front face (1.6 mm pilot holes) |
| 2 | 6 × 6 mm tact switch, 5 mm tall | Shutter (a two-stage one) and PLAY |
| 1 | 103450 LiPo, 34 × 50 × 10 mm | Check its plug fits the e-paper board's battery connector |

The e-paper board takes no screws: the cover's corner blocks press on its four
M2.5 standoffs, with a pin into each, and hold its glass against the back
wall.

## How it goes together

Seen from the back, in depth order:

| Depth from the back face | |
|---|---|
| 0 – 1.6 mm | Back wall, display window |
| 1.6 – 8.5 mm | E-paper board, glass first |
| 10.4 – 12.0 mm | Carrier PCB, parts toward the lens, turned over top to bottom so the XIAO's USB-C faces the left wall. Battery beside it |
| 22 – 24 mm | Cover. The eyeball board's back reaches through an opening in it |
| 23.1 – 28.0 mm | Sensor bracket, its ears in 0.9 mm pockets in the cover's front face. The sensor die at 26.5 mm |
| 24 – 29.5 mm | Lens box, round the bracket, between the holder's legs |
| 24 – 39 mm | Lens holder, legs on the cover. Its lens seat is 12.5 mm in front of the die |

1. Press the inserts in.
2. Sensor: screw the eyeball board to the bracket. From the front, put the
   bracket's ears in their pockets, the board's back through the opening, and
   screw the ears down with the two M2 screws. Then the lens box over it, and
   the holder: its legs through the box's corners, four countersunk M2 from
   inside.
3. Carrier: plug in the sensor cable (J1 has 10 mm of room for the plug; the
   cable reaches the sensor through the opening), then screw the carrier to
   its standoffs. Trim J1's pins on the back to about 1.5 mm.
4. Battery between the ribs on the cover. A pad of foam behind it.
5. Tub: drop the two plungers into the bottom holes from inside, then slide
   the e-paper board in, glass first. Its thumbwheel runs in the slot in the
   top wall.
6. Hump: from the front, slide each cap in under the ceiling and up into its
   hole, then slide its switch under it into the recess in the floor. The
   wires go down through the hole near the front.
7. Wire J2 to the board's Pin Out pads, J3 to the switches, the battery to
   the board.
8. Put the cover on: its pins find the board's standoffs, its tongue fills
   the wheel slot. Four M3 × 8 through the sides.

Left side: microSD slot (push the card in with a fingernail), the e-paper
board's USB-C (charging and flashing), and the XIAO's USB-C. Bottom: BOOT and
PWR. Top: thumbwheel (scroll and push) at the back, PLAY just right of it,
the shutter at the front.

## Before printing

1. **Sensor die depth.** `DIE_BEHIND_FRONT` (1.5 mm) is a guess: how far the
   die sits behind the bracket's front face. It sets how deep the ear pockets
   are, so the die lands 12.5 mm behind the holder's lens seat. If the die
   turns out too far forward, washers under the holder's legs fix it; too far
   back has no fix but a reprint (the lens then can't reach infinity).
2. **The holder:** the four holes on a 38 mm square (the listing only says
   "spacing 38mm"), and its plate's thickness (`HOLDER_PLATE_T`, 1.5 mm), which
   sets the lens box's height. The box must not hold the legs off the cover.
3. **The eyeball board** must fit inside the bracket's 25 × 22.8 mm outline,
   go through the 25.4 × 23.2 mm opening, and stay within 6.6 mm behind the
   bracket's front face, its cable plug included. HerrZatacke's drop-in
   [replacement](https://github.com/HerrZatacke/M64283FP-Camera-PCB) for it
   is 21.9 × 21.5 mm and 1 mm thick, which suggests the original fits.
4. **The lens's rear end** must not reach more than about 2 mm behind the
   holder's plate, where the bracket starts.
5. **The battery** with its protection board: 103450 cells vary from 50 to 54
   mm long. The ribs leave 52 mm.
6. **The switches:** the hump is sized for 6 × 6 mm switches with the
   actuator top 5 mm above their base (`SW_H`).
7. **Inserts:** `INSERT_D` and `INSERT_L` for the ones you have.
8. **Fit:** print a corner of the tub and the cover's lip first if the
   printer runs tight; the clearances are 0.15 – 0.4 mm.

## Files

| | |
|---|---|
| `body.py` | Builds the parts, checks them, exports. Parameters at the top |
| `render.py` | The preview images (FreeCAD's own viewer needs a display) |
| `build.sh` | Exports the carrier model from KiCad, then runs both |
| `eos128d_body.FCStd` | The parts in place, with the e-paper board, carrier, bracket, battery and lens holder as `ref_*` objects; opens in FreeCAD |
| `eos128d_body.step` | The printed parts in place |
| `stl/` | Print-ready parts |

To change something, edit `body.py` and run `./build.sh` (FreeCAD 1.1 and
KiCad 10 flatpaks). It reports any part that isn't a valid solid, and any
overlap between two parts or a part and a board; "collisions: none" is the
goal. The FCStd is an output, so edits made in FreeCAD are lost on the next
build.
