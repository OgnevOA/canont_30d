"""Drive the camera's serial console and save screenshots.

usage: devctl.py PORT OUTDIR STEP...
  STEP is a console command sent as a line ("A", "T 260 50", "F L"),
  "S=name" to save a screenshot as OUTDIR/name.png, "P=photo.png" to put a
  picture on the camera's card, or "W=ms" to wait.
Each command is followed by a short settle delay.
"""
import fcntl
import os
import struct
import sys
import termios
import time
import tty
from pathlib import Path

from PIL import Image

port, outdir, steps = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
outdir.mkdir(parents=True, exist_ok=True)

fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
tty.setraw(fd)
attrs = termios.tcgetattr(fd)
attrs[4] = attrs[5] = termios.B115200
termios.tcsetattr(fd, termios.TCSANOW, attrs)
# Opening asserts DTR and RTS together; drop both at once so EN never goes low
# on its own and resets the ESP32.
fcntl.ioctl(fd, 0x5417, struct.pack("I", 0x002 | 0x004))

buf = bytearray()


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            buf.extend(os.read(fd, 65536))
        except BlockingIOError:
            time.sleep(0.005)


def send(line):
    os.write(fd, (line + "\n").encode())


def screenshot(name):
    buf.clear()
    send("S")
    deadline = time.time() + 30
    while time.time() < deadline:
        pump(0.05)
        i = buf.find(b"SHOT ")
        if i < 0:
            continue
        nl = buf.find(b"\n", i)
        if nl < 0:
            continue
        w, h = map(int, buf[i + 5:nl].split())
        total, pos, px, seen = w * h, nl + 1, [], 0
        while seen < total:
            while len(buf) < pos + 4:
                pump(0.05)
                if time.time() > deadline:
                    raise TimeoutError("screenshot stalled")
            run = buf[pos] | (buf[pos + 1] << 8)
            hi, lo = buf[pos + 2], buf[pos + 3]
            px.append((run, (hi << 8) | lo))
            seen += run
            pos += 4
        if seen != total:
            raise ValueError("overran frame")
        img = Image.new("RGB", (w, h))
        data = []
        for run, v in px:
            r = (v >> 11) & 0x1F
            g = (v >> 5) & 0x3F
            b = v & 0x1F
            c = ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))
            data.extend([c] * run)
        img.putdata(data)
        img.save(outdir / f"{name}.png")
        log = bytes(buf[:i]).decode("utf-8", "replace").strip()
        if log:
            print(log)
        print(f"saved {name}.png")
        del buf[:pos]
        return
    raise TimeoutError("no screenshot")


def picture(path):
    # Down to the sensor's 30 pixels across, centred on black if it is less high.
    photo = Image.open(path).convert("RGB")
    photo = photo.resize((30, min(30, round(30 * photo.height / photo.width))), Image.BOX)
    img = Image.new("RGB", (30, 30))
    img.paste(photo, (0, (30 - photo.height) // 2))
    buf.clear()
    send("P")
    deadline = time.time() + 10
    while b"READY" not in buf:
        if time.time() > deadline:
            raise TimeoutError("the camera is not ready for a picture")
        pump(0.02)
    data = img.tobytes()
    while data:
        try:
            data = data[os.write(fd, data):]
        except BlockingIOError:
            time.sleep(0.005)
    pump(2)
    print(bytes(buf).decode("utf-8", "replace").replace("READY", "").strip() or "no answer: is there a card?")
    buf.clear()


for step in steps:
    if step.startswith("S="):
        screenshot(step[2:])
    elif step.startswith("P="):
        picture(step[2:])
    elif step.startswith("W="):
        pump(int(step[2:]) / 1000)
    else:
        send(step)
        pump(0.5)
        text = bytes(buf).decode("utf-8", "replace").strip()
        if text:
            print(text)
        buf.clear()
