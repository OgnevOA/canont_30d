# Canon't EOS 30x30D

**0.0009 megapixels. 6-bit. No regrets.**

A camera built around the image sensor of an optical mouse. The ADNS-3080 is the
chip that used to watch your desk go by. Put a lens on it and it sees a 30×30
pixel, 64-gray-level picture of the world. Hook that up to an M5Stack Core2, give
it a Canon-style interface, and you get the least capable camera ever built,
which still has a light meter, exposure modes and Wi-Fi sharing.

![Live view](docs/screenshots/live.png)

## Features

- **Live view** at 8× scale (240×240) with an AF point, plus a real exposure
  level indicator driven by the brightness of the frame
- **Shutter speeds** from 1/48000 to 1/400 in half-stop steps, or **P mode**:
  automatic exposure that adjusts the shutter as you point the camera around,
  and goes up to a stop darker to keep highlights from blowing out
- **Frame stacking**: average 2–16 frames per shot to cut noise and resolve
  tones between the sensor's 64 levels
- **Auto levels**: stretches the contrast to full black and white
- **Lens correction**: evens out the dark corners, once
  [calibrated](#calibrating-the-lens) for the lens
- **Review** after each shot with a histogram, then save or discard
- **Playback** with swipe navigation, a thumbnail index, shot info and delete
- **Canon-style menus**: Quick Control (Q) and a tabbed MENU
- **Wi-Fi transfer**: the camera starts its own access point and shows a QR
  code to join it. Your phone then opens a page listing every picture to
  download.
- **Color photos**, with patience: three shots through red, green and blue
  filters, [mixed on a computer](#color-photos)
- Pictures are saved as `IMG_0001.BMP`, `IMG_0002.BMP`, … on the SD card

## Hardware

| Part | Notes |
|---|---|
| M5Stack Core2 | ESP32 with PSRAM, 320×240 touch screen, SD card slot, battery |
| ADNS-3080 module | The 3DRobotics breakout with a lens (often sold for ArduPilot optical flow) |
| Case | 3D printable: [`hardware/ADNS3080_1.3mf`](hardware/ADNS3080_1.3mf) |
| Case, CS lens | For a CS lens on a C-CS adapter ring, printed without supports: see [`hardware/adns3080_case`](hardware/adns3080_case) |
| GB sensor module | *Next sensor, not yet built:* an M5Stack-format board for a Game Boy Camera sensor, see [`hardware/gb_module`](hardware/gb_module) |
| 128D carrier | *Next camera, not yet built:* the XIAO RP2040 sensor board of the Canon't EOS 128D (Game Boy Camera sensor, e-paper screen), see [`hardware/eos128d_carrier`](hardware/eos128d_carrier) |
| 128D body | *Not yet printed:* its 3D-printable enclosure, with a metal CS lens holder on the front, made in FreeCAD, see [`hardware/eos128d_body`](hardware/eos128d_body) |

### Wiring

| Core2 (M-Bus) | ADNS-3080 module |
|---|---|
| 3V3 | 3V |
| GND | GND |
| GPIO23 (MOSI) | MOSI |
| GPIO38 (MISO) | MISO |
| GPIO18 (SCK) | SCLK |
| GPIO33 | NCS |
| **GPIO32** | **RST** |

**The RST wire is required.** Grabbing an image puts the sensor into
frame-capture mode, which stops its internal frame clock until the next reset,
and new shutter settings only take effect while that clock runs. Without RST,
the shutter stays at whatever the sensor started with. The camera detects this
and says so on the boot screen.

The SD card shares the SPI bus (CS on GPIO4). GPIO32 is also the data line of
the red Port A connector, so leave Port A unused.

## Building

Arduino IDE 2 or `arduino-cli`:

- **Board package:** `esp32` by Espressif, 3.3.x
- **Board:** M5Core2 (`esp32:esp32:m5stack_core2`), with PSRAM enabled (the default)
- **Libraries:** M5Unified 0.2.x and M5GFX 0.2.x

```sh
arduino-cli compile --fqbn esp32:esp32:m5stack_core2 .
arduino-cli upload  --fqbn esp32:esp32:m5stack_core2 -p /dev/ttyUSB0 .
```

On Linux, uploading needs access to the serial port: add yourself to the
`dialout` group. On Fedora Atomic (Silverblue, Bazzite, …) first copy the
group with `grep -E '^dialout:' /usr/lib/group | sudo tee -a /etc/group`.

## Using it

| Key | |
|---|---|
| **A** | Shutter. From any other screen it goes back to shooting, like half-pressing on a real Canon. |
| **B** | Playback, and back |
| **C** | Quick Control, and back |
| **C** (hold) | MENU |

The touch screen does the rest:

- Tap the picture to take it, Canon touch-shutter style.
- Tap a sidebar tile to open Quick Control on that setting.
- Swipe Quick Control's bottom strip like a dial to change the value.
- Swipe left or right in playback to change images, and up or down in the index to change pages.
- Tap the Wi-Fi icon to share the card.

| | |
|---|---|
| ![Quick Control](docs/screenshots/quick_control.png) | ![Review](docs/screenshots/review.png) |
| Quick Control | Review, with histogram |
| ![Playback](docs/screenshots/playback.png) | ![Index](docs/screenshots/index.png) |
| Playback | Index |
| ![Menu](docs/screenshots/menu_shoot.png) | ![P mode](docs/screenshots/live_auto.png) |
| MENU | P mode: the camera picks the shutter |

Wi-Fi transfer, as designed (the screen shows the camera's own network and
password):

![Wi-Fi transfer](docs/mockups/08_wifi.png)

### Calibrating the lens

A lens throws less light into the corners than the middle: 2.4 stops less, on
the one this was measured with. To have the camera even that out, do this once
per lens:

1. Hold a sheet of white paper flat against the front of the lens, facing a lamp
   or a window.
2. In live view, send `K` from the [development console](#development-console):

```sh
python3 tools/devctl.py /dev/ttyUSB0 shots K
```

The screen says `LENS CALIBRATED`, and the camera remembers it. **Lens
correction** in the MENU turns it off and on.

### Image files

Every picture is a 30×30, 24-bit grayscale BMP, so anything can open it. The
two reserved fields of the BMP header hold the shot info that playback shows:

| Offset | Content |
|---|---|
| 6 | Shutter speed denominator (1500 = 1/1500 s) |
| 8 | `0xC000` marker, bit 6 = P mode, bit 5 = auto levels, bits 0–4 = frames stacked |

Files without the marker, such as the `frame_*.bmp` files from older firmware,
still open, just without shot info.

## Code map

| File | |
|---|---|
| `ADNS3090_Camera.ino` | Startup and main loop |
| `A3080` | ADNS-3080 driver: registers, frame capture, exposure |
| `Camera` | Sensor setup, shutter speeds, stacking, lens correction, auto levels, light meter, P mode |
| `Storage` | SD card, file naming, BMP read/write |
| `Settings` | Preferences in NVS |
| `Ui` | Screen buffer in PSRAM, theme, icons, touch and key input |
| `Screens*` | The screens and how they hand over to each other |
| `FileTransfer` | Wi-Fi access point and download page |
| `Sound`, `Logo.h` | Beeps, and the wordmark bitmap |

Every screen is drawn into a full-screen canvas in PSRAM and pushed when it's
complete. Live view pushes only the 240×240 viewfinder each frame, and the
sidebar only when something on it changes.

## Color photos

![Doc and Marty from LEGO's Back to the Future set](docs/color_test/doc_and_marty.png)

*LEGO's Doc and Marty, in all 900 pixels.*

The sensor only sees gray, so a color photo takes three shots, through a red, a
green and a blue filter. With the camera on USB and everything keeping still:

```sh
tools/color_shot.sh photo.png
```

It asks for each filter in turn, then mixes the shots (needs Python with Pillow).
The sensor needs an IR-cut filter, and its yellow protective tape peeled off.
Keep something white in view: the brightest part of the picture is taken for white.

## Development console

The firmware accepts commands over USB serial (115200 baud), one per line, so the
interface can be driven and checked from a computer:

| Command | |
|---|---|
| `A` `B` `C` `M` | Press shutter, play, Q, or hold Q (menu) |
| `T x y` | Tap |
| `F L` / `F R` / `F U` / `F D` | Swipe |
| `K` | [Calibrate the lens](#calibrating-the-lens) |
| `L` | Send the lens calibration |
| `P` | Save a color picture to the card, 30×30 RGB. Use `devctl.py … P=photo.png` |
| `R speed frames` | Send raw sensor frames at that shutter speed (400 to 48000), without touching the settings |
| `S` | Dump a screenshot |

[`tools/devctl.py`](tools/devctl.py) sends commands and saves screenshots as
PNG (needs Pillow):

```sh
python3 tools/devctl.py /dev/ttyUSB0 shots "T 270 50" S=quick "C" W=500 S=live
```

[`tools/raw.py`](tools/raw.py) uses `R` to save raw frames as JSON, for measuring:

```sh
python3 tools/raw.py red.json 8000:4 2000:4 400:8    # speed:frames
```

The screenshots in `docs/screenshots` were taken with `devctl.py`. The designs in
[`docs/mockups`](docs/mockups) came first and were rendered with the device's
own fonts.

## Things learned the hard way

- **The sensor stays powered across ESP32 resets.** Reflashing or resetting over
  USB doesn't reset it, so a frozen frame-capture state survives reboots.
  That's the other reason the RST wire matters.
- **Don't `pinMode()` an SPI pin on ESP32 Arduino core 3.x.** It takes the
  pin away from the SPI bus. Doing it to MISO (GPIO38) makes every read from
  the sensor and the SD card return `0x00`.
- **M5Unified 0.2.x doesn't open `Serial` unless asked:** set
  `cfg.serial_baudrate` before `M5.begin()`.
- **The ADNS-3080 has no gain control.** Exposure is the shutter only, so "auto
  ISO" is really automatic shutter (P mode).
- **The ADNS-3080 is linear.** Its readings climb in a straight line with the
  light, from about 3 in the dark to 63. That's what makes lens correction a
  single multiplication per pixel. The first column is the odd one out, and
  reads about 3 lower.

## Credits

The ADNS-3080 driver started from [RCmags/ADNS3080](https://github.com/RCmags/ADNS3080).

Canon and EOS are trademarks of Canon Inc. This is a parody and has nothing to
do with them, which they would be the first to confirm.
