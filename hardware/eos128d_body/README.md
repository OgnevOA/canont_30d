# Canon't EOS 128D body

A rangefinder-style box for the Canon't EOS 128D: the Waveshare
ESP32-S3-ePaper-3.97 board behind a window in the back, the
[carrier](../eos128d_carrier), a 103450 LiPo, and on the front a metal CS lens
holder with the Game Boy Camera sensor in its bracket between the holder's legs,
and a grip with a 12 mm metal shutter button whose body is a touch sensor:
touch it to meter (the half press), push to shoot.

**Status: designed, not yet printed.** The parts fit together and around the
boards in CAD (checked against Waveshare's STEP model, the carrier's KiCad
model and the bracket STL), but nobody has printed one yet. Read *Before
printing*.

| Front | Back |
|---|---|
| ![Front](render_front.png) | ![Back](render_back.png) |

![Exploded](render_exploded.png)

About 104 × 66 × 24 mm, plus the 20 mm grip and the 15 mm lens holder on the
front. Made
in FreeCAD, from a script: `body.py` holds every dimension in one block at the
top.

## Printed parts

All for PLA or PETG, without supports, in the orientation the STLs are saved
in. Nothing overhangs more than 45 degrees, apart from the round corners of
the side openings (5 mm² in all). The rest are bridges: short ones over the
tops of the side openings, the flattened tips of the horizontal holes and the
engraved logo, the 6 mm roof of the grip's pocket, and one longer one, 23 mm,
for the floor of the cup behind the sensor on the cover's inside.

| File | | Prints |
|---|---|---|
| `stl/tub.stl` | Back wall with the display window and the four sides | Back face down |
| `stl/cover.stl` | Front plate, with everything inside mounted on it | Front face down |
| `stl/lens_box.stl` | Closes the sides of the lens holder round the sensor | Top wall down. Black filament |
| `stl/grip.stl` | Front grip, with the shutter button in its top, hollow from the back | Back face down |
| `stl/plunger.stl` | Push rod for the board's BOOT and PWR side buttons. Print 2 | Head down |

## Hardware

| Qty | Part | Where |
|---|---|---|
| 1 | CS lens holder, metal, 15 mm (7 mm legs + 8 mm ring), four M2-tapped legs on a 38 mm square | Front of the cover |
| 1 | 12 mm metal pushbutton, momentary, LED (5 V, with its own resistor), M12 × 0.75 thread, 24.5 mm behind the flange, with its plug-on wiring connector | Shutter, in the grip. Its body is the touch electrode |
| 11 | M3 heat-set insert, 4.2 mm OD, up to 5.7 mm long (3.8 mm holes) | 4 in the cover's corner blocks, 4 in the carrier standoffs, 3 in the grip |
| 3 | M3 × 8 | Grip, from inside the cover |
| 2 | Dowel pin, 5 mm: 1.75 mm filament, or 2 mm steel | Locate the grip on the cover |
| 4 | M3 × 8 | Through the side walls into the corner blocks: hold the body together |
| 4 | M3 × 6 | Carrier onto its standoffs |
| 4 | M2 × 6 countersunk | Lens holder, from inside the cover into its legs |
| 2 | M2 × 6 self-tapping, pan head | Sensor bracket's ears onto the cover's front face (1.6 mm pilot holes) |
| 1 | M3 or M4 ring terminal | The touch wire, under the shutter's nut |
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
| 14 – 22 mm | Cup on the cover's inner face, closing off the space behind the eyeball board |
| 22 – 24 mm | Cover. The eyeball board's back reaches through an opening in it, into the cup |
| 23.1 – 28.0 mm | Sensor bracket, its ears in 0.9 mm pockets in the cover's front face. The sensor die at 26.5 mm |
| 23.2 – 29.5 mm | Lens box, round the bracket, between the holder's legs, its walls in a groove in the cover |
| 24 – 39 mm | Lens holder, legs on the cover. Its lens seat is 12.5 mm in front of the die |
| 24 – 44 mm | Grip, at the right (seen from behind), the shutter in its top |

1. Press the inserts in.
2. Grip: push the button through the hole in the grip's top from outside.
   From the open back of the grip, put the touch wire's ring terminal and the
   nut over its thread and tighten the nut by hand (or with pliers), then push
   the blue connector onto the button's back. Lead the wires down the pocket
   and through the hole in the cover. Push the two dowel pins into the grip's
   back (a 5 mm piece of 1.75 mm filament each), set the grip on the cover with
   the pins in their holes, and screw it on with three M3 × 8 from inside,
   before the battery: two of the heads sit under it.
3. Sensor: screw the eyeball board to the bracket, and plug its cable in.
   Black tape over the eyeball board's back stops light through the FR4.
   From the front, feed the cable's free end through the opening and out of
   the cup's side hole, put the bracket's ears in their pockets, and screw
   them down with the two M2 screws. Then the lens box over it, its walls in
   the groove, and the holder: its legs through the box's corners, four
   countersunk M2 from inside. Tape over the cup's cable hole.
4. Carrier: plug the sensor cable into J1, which sits right beside the cup's
   hole (J1 has 10 mm of room for the plug), then screw the carrier to its
   standoffs. Trim J1's pins on the back to about 1.5 mm. Plug the battery
   into the e-paper board before this step if its connector ends up under
   the carrier (see *Wiring room*).
5. Battery between the ribs on the cover, on its four pads. A pad of foam
   behind it.
6. Tub: drop the two plungers into the bottom holes from inside, then slide
   the e-paper board in, glass first. Its thumbwheel runs in the slot in the
   top wall.
7. Wire J2 to the board's Pin Out pads, the battery to the board, and J3:
   pin 1 the shutter's body (touch), 2 GND (one NO terminal and LED −),
   4 FULL (the other NO terminal), 6 the shutter's LED +. Pins 3 (HALF) and
   5 (PLAY) stay free.
8. Put the cover on: its pins find the board's standoffs, its tongue fills
   the wheel slot. Four M3 × 8 through the sides.

## Light

The sensor sees only what comes through the lens:

- **The lens box's walls** stand 0.8 mm deep in a groove in the cover, so
  light from the sides has to turn corners to get under them.
- **A ridge under the box's top wall** comes down to 0.15 mm from the
  bracket's front face, all round its window: the die sits in a closed
  chamber whose only opening is the 11 × 7 mm aperture over it (chamfered,
  widening toward the lens). Light that gets into the box elsewhere can't
  reach it.
- **The cup** behind the sensor closes off the body's inside (lit through the
  USB and SD openings and the wheel slot), so it can't shine through the
  eyeball board or round its edges. Its one hole, for the cable, gets taped.
- **The holder's plate** sits flat on the box's top wall; light would have to
  travel about 10 mm through that seam to reach the aperture. A thin black
  felt or foam gasket there costs nothing.
- **The holder's two radial set-screw holes** open into the lens thread: fit
  the set screws, or tape them.
- Print the cover and the lens box in **black**, matte if you have it.

## Wiring room

`gapmap.py` maps the free depth in front of the e-paper board's back,
everywhere under the carrier and the battery:

| Where | Free depth |
|---|---|
| Under the carrier, over the e-paper board's three small connectors (SPK, RTC, BAT) | 2.9 mm at the tightest, 5.9 typical |
| In front of the Pin Out pads, and from J2 to them along the bottom | 15.6 mm and more |
| Between the carrier and the battery | 7.3 mm and more |
| Channels along the bottom and the top, in front of the board | 4 mm and more |
| Over the e-paper board's USB-C, under the carrier | 2.6 mm |

Positions from Waveshare's photo of the board's back, checked against the
STEP model, seen from behind:

- **Link:** the Pin Out pads are a 2.54 mm row about 2 mm up from the bottom
  edge, running from the left: 5V, GND, 3V3, RX, TX, SDA, SCL, GP0, GP1 (TX at
  X ≈ 16.5, GND at 8.8). J2's plug comes out of the carrier's bottom edge
  about 10 mm to their right, with nothing in front of either: a short, easy
  run. The carrier's J2 pins 1-4 (3V3, TX, RX, GND, named the board's way)
  go to the pads of the same names.
- **Battery:** the BAT connector is the leftmost of the three at the bottom
  (SPK, RTC, BAT from the right), at X ≈ 33, under the carrier's bottom edge.
  Its plug goes in from above and its wires leave toward the middle, so they
  run under the carrier (2.9 – 5.9 mm) and come out between the carrier and
  the battery. Thin wire, and plug it in before the carrier goes on.
- **Sensor cable:** it crosses 1.2 mm from J1's plug to the cup's hole.
  Behind the eyeball board, the cup leaves 9 mm for its plug and the cable's
  turn.
- **Shutter:** its wires come through the cover beside the battery, at the
  right (seen from behind), through a 4.9 × 13.5 mm hole that takes the
  button harness's 2 mm wires two abreast. They are too thick for J3 (JST SH
  takes about 28 AWG) and for the way round the battery's corner, so splice
  them to thin wires in the 5 mm channel between the battery and the right
  wall (or in the grip's pocket), with heat shrink. The thin wires run down
  the channel, round the battery's lower end and left along the bottom to
  J3.

Left side: microSD slot (push the card in with a fingernail), the e-paper
board's USB-C (charging and flashing), and the XIAO's USB-C. Bottom: BOOT
(left, seen from behind) and PWR. Top: thumbwheel (scroll and push) at the
back; a long press on it is PLAY (in the firmware). Shutter: on top of the
grip, at the front.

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
4. **The lens's rear end** must stay within 9.5 mm behind its seat: below
   that is the lens box's top wall (only the aperture is open). The lens
   hangs off a 2 mm plate on four M2 screws, so a heavy zoom would want a
   stiffer cover (PETG, or a thicker `COVER_T`).
5. **The battery** with its protection board: 103450 cells vary from 50 to 54
   mm long. The ribs leave 52 mm.
6. **The shutter:** the grip's pocket is 18 mm wide (`POCKET_R`) and about
   17 mm clear round the button's axis, front to back, for the nut to turn
   (15.8 mm across its corners). The connector (12.5 mm across, 18 mm long)
   is modelled as covering the last 6 mm of the button's body, which puts its
   end about 10 mm above the wire hole in the cover.
7. **Inserts:** the holes are 3.8 mm for 4.2 mm OD inserts. If an insert
   goes in loose or wobbles, try 3.6 mm (`INSERT_D`); `INSERT_L` is the
   longest insert the holes take.
8. **Fit:** print a corner of the tub and the cover's lip first if the
   printer runs tight; the clearances are 0.15 – 0.4 mm.

## Files

| | |
|---|---|
| `body.py` | Builds the parts, checks them, exports. Parameters at the top |
| `render.py` | The preview images (FreeCAD's own viewer needs a display) |
| `gapmap.py` | The wiring-room map, `build/gapmap.png` |
| `build.sh` | Exports the carrier model from KiCad, then runs both |
| `eos128d_body.FCStd` | The parts in place, with the e-paper board, carrier, bracket, battery and lens holder as `ref_*` objects; opens in FreeCAD |
| `eos128d_body.step` | The printed parts in place |
| `stl/` | Print-ready parts |

To change something, edit `body.py` and run `./build.sh` (FreeCAD 1.1 and
KiCad 10 flatpaks). It reports any part that isn't a valid solid, and any
overlap between two parts or a part and a board; "collisions: none" is the
goal. The FCStd is an output, so edits made in FreeCAD are lost on the next
build.
