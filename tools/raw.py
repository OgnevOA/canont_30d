"""Raw sensor frames at the shutter speeds you ask for, over USB.

usage: raw.py OUT.json SPEED:FRAMES... [lens]      raw.py red.json 8000:4 400:8

Works from any screen and changes no settings. OUT.json holds, for each speed,
a list of frames, each 30 rows of 30 pixels, 0-63. "lens" adds the camera's lens
calibration: one such frame, 255 where the lens lets the most light through.
PORT=/dev/ttyUSB1 to change the port.
"""
import fcntl
import json
import os
import struct
import sys
import termios
import time
import tty

out, plan = sys.argv[1], sys.argv[2:]

fd = os.open(os.environ.get("PORT", "/dev/ttyUSB0"), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
tty.setraw(fd)
attrs = termios.tcgetattr(fd)
attrs[4] = attrs[5] = termios.B115200
termios.tcsetattr(fd, termios.TCSANOW, attrs)
# DTR and RTS off together, or the camera restarts
fcntl.ioctl(fd, 0x5417, struct.pack("I", 0x002 | 0x004))


def receive(command, header, frames, brightest):
    termios.tcflush(fd, termios.TCIFLUSH)
    os.write(fd, f"{command}\n".encode())
    header, buf = f"\n{header}\n".encode(), b""
    deadline = time.time() + 5 + frames * 0.2
    while time.time() < deadline:
        try:
            buf += os.read(fd, 65536)
        except BlockingIOError:
            time.sleep(0.005)
        if b"RAW refused" in buf and header not in buf and buf.endswith(b"\n"):
            sys.exit(buf[buf.find(b"RAW refused"):].decode("utf-8", "replace").splitlines()[0])
        start = buf.find(header) + len(header)
        if header in buf and len(buf) >= start + frames * 900:
            break
    else:
        sys.exit(f"no answer to {command}: is the camera on, with this firmware?")
    data = buf[start:start + frames * 900]
    if max(data) > brightest:
        sys.exit(f"damaged frame from {command}, try again")
    # The sensor sends columns; store rows
    return [[[data[f * 900 + x * 30 + y] for x in range(30)] for y in range(30)] for f in range(frames)]


shots = {}
for step in plan:
    if step == "lens":
        shots["lens"] = receive("L", "LENS", 1, 255)
        continue
    speed, frames = map(int, step.split(":"))
    shots[speed] = receive(f"R {speed} {frames}", f"RAW {speed} {frames}", frames, 63)
    pixels = [v for frame in shots[speed] for row in frame for v in row]
    print(f"1/{speed}: mean {sum(pixels) / len(pixels):.1f}, brightest {max(pixels)}, "
          f"{100 * sum(v == 63 for v in pixels) / len(pixels):.1f}% white")
with open(out, "w") as f:
    json.dump(shots, f)
print("saved", out)
