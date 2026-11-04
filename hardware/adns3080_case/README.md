# ADNS-3080 case for a CS lens

The ADNS-3080 board on the back of the M5Stack Core2, with a CS lens. The lens
screws into a C-CS adapter ring (a 5 mm knurled collar with a 4 mm male stub,
Ø31) that is glued into the front. Made in FreeCAD from the board's model
[`../ADNS-3080_pcb.3mf`](../ADNS-3080_pcb.3mf). `./build.sh` builds the STLs,
runs the collision checks and draws the pictures.

![Section](render_section.png)

## Parts

| File | What | Print |
|---|---|---|
| `stl/case.stl` | The case | Front face down, already oriented. No supports. Black filament |
| `stl/clamp.stl` | Holds the PCB's right-hand corners | Flat |
| `stl/shims_0.2_0.4_0.8.stl` | Three shims for the adapter: 0.2, 0.4 and 0.8 mm | Flat, 0.2 mm layers |

Nothing hangs out past 45°: everything rises from the front plate, and the
countersinks in the screw tubes narrow upward at 45°.

## Hardware

| Qty | Part | Where |
|---|---|---|
| 4 | M3 countersunk, the ones the old case used | Into the Core2, through the corner tubes. Same 44 mm square and 2 mm ledge as the old case |
| 2 | M3 × 3 × 4.2 insert | Left PCB bosses |
| 2 | M3 × 4 × 4.2 insert | Clamp posts |
| 2 | M3 × 5 | PCB to the left bosses, from the back |
| 2 | M3 × 6 | Clamp to its posts |

The insert holes are Ø4.1.

## Optics

The sensor sits flush on the back of the PCB and looks through its 6.3 mm hole,
so its die is level with the PCB's back face. The package rests on its shoulder,
0.99 mm below its top, and the die is under the lid about as deep (ADNS-3080
datasheet, Fig. 2). On paper a CS lens wants its flange 12.53 mm from the die.
It sits on the collar's top, and the PCB's front face, resting on the bosses and
pads, is what sets the distance.

In practice the lenses want to sit closer than that. The first print put the
flange 12.25 mm from the die with no shim: it measured 5.75 mm from the front
face to the PCB, against 5.63 designed. With both the 2.1 and the 2.5 mm lens
the image was still getting sharper when the focus ring hit its ∞ stop. A
camera puts a cover glass and an IR filter in front of its sensor, and the
lenses are made to focus through them; this sensor has neither. So the front
face is now 1.2 mm lower, and the shims step the lens back out:

| Under the collar | Lens flange to die |
|---|---|
| nothing | 11.05 mm |
| 0.2 | 11.25 |
| 0.4 | 11.45 |
| 0.2 + 0.4 | 11.65 |
| 0.8 | 11.85 |
| 0.2 + 0.8 | 12.05 |
| 0.4 + 0.8 | 12.25 (as print 1) |
| all three | 12.45 |

**Print 2 works with no shim**: the lens comes sharp partway along its focus
ring, so its flange is about 11.05 mm from the die. If you reprint, keep this
front face.

These figures allow for the 0.12 mm print 1 measured over the design. Turning
the focus ring from ∞ toward N moves the glass away from the sensor. So:

- Start with no shim and sweep the ring from ∞ to N. If the image comes sharp
  somewhere along the way, that's the position: use no shim.
- If it's still getting sharper at the N stop, the lens is too close. Add shims,
  0.2 mm at a time, until it comes sharp partway along the ring's travel.
- If it's sharpest right at the ∞ stop, the lens is too far. Take a shim back
  out.

With no shim the stub ends 0.55 mm in front of the PCB. The sensor's soldered
leads have to sit inside the stub, which is about Ø23 inside, or be shorter than
that.

## Assembly

1. Melt the inserts in: two M3×3 in the left bosses, two M3×4 in the posts.
2. Put the PCB in with the sensor facing the Core2 side and the lens hole over the
   bore. Fit two M3×5 screws on the left, then the clamp over the right-hand
   corners with two M3×6. The clamp's posts stop 0.2 mm short of the PCB, so it
   presses on the board.
3. Wire it to the M-Bus. There's 20.4 mm behind the PCB, the same as the old case.
4. **Focus before you glue.** Screw the lens into the adapter and push the stub
   into the bore without glue or shim, then find the shim stack as above. A
   checkerboard on a monitor works well. Then glue the adapter and its shims in
   with **epoxy**, not superglue: cyanoacrylate fumes fog lens glass.
5. Screw the case to the Core2 through the four corner tubes from the front.

## Assumptions to check

- The adapter sits flat on the front face with no shim. If it rocks, the stub
  is hitting the sensor's leads: file the stub about 1 mm shorter. It only
  centres the adapter in the bore now.
- Nothing on the PCB's front (lens) side is taller than 1.8 mm. The plate
  stands 2 mm clear of it everywhere except the four pads.
- The PCB's back is free of parts at its two right-hand corners, where the
  clamp bears on a 1.4 × 2.6 mm patch next to each mounting hole. Those two holes
  can't take screws: they're under the adapter's stub.
- The PCB is 1.5 mm thick, as in the model.
