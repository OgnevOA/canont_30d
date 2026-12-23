"""Mix three raw shots through red, green and blue filters into a colour photo.

usage: color_mix.py red.json green.json blue.json photo.png

The shots come from raw.py, all with the same speeds and with "lens". Something
white should be in view: the brightest part of the picture comes out white.
"""
import json
import sys

from PIL import Image

# How much of each shot goes into red, green and blue. Fitted to a ColorChecker
# under an LED lamp, with an IR-cut filter on the sensor.
MIX = [[0.96, -0.50, -0.02],
       [-0.24, 1.00, -0.16],
       [0.14, -0.80, 0.95]]


def light(path):
    """Light on each of the 900 pixels: how fast it brightens with a longer shutter."""
    shots = json.load(open(path))
    lens = sum(shots.pop("lens")[0], [])
    speeds = []     # longest wait last: time, average code and brightest code per pixel
    for speed in sorted(shots, key=int, reverse=True):
        pixels = list(zip(*(sum(frame, []) for frame in shots[speed])))
        speeds.append((1000 / int(speed), len(pixels[0]), [sum(p) / len(p) for p in pixels],
                       [max(p) for p in pixels]))
    out = []
    for i in range(900):
        # A straight line through the speeds where this pixel did not blow out
        points = [(t, n, mean[i]) for t, n, mean, top in speeds if top[i] < 62]
        if len(points) < 2:     # too bright for that: from the sensor's black, 3
            t, n, code = points[0] if points else (speeds[0][0], 1, 63)
            out.append((code - 3) / t)
            continue
        total = sum(n for t, n, v in points)
        mt = sum(n * t for t, n, v in points) / total
        mv = sum(n * v for t, n, v in points) / total
        out.append(sum(n * (t - mt) * (v - mv) for t, n, v in points)
                   / sum(n * (t - mt) ** 2 for t, n, v in points))
    black = sorted(out)[9]      # stray light: the darkest 1% is black
    return [max(0, v - black) * 255 / k for v, k in zip(out, lens)]


shots = [light(path) for path in sys.argv[1:4]]
photo = [[max(0, sum(m * v for m, v in zip(row, pixel))) for row in MIX] for pixel in zip(*shots)]
# The sensor's first column reads too low to give a colour: repeat the second
for i in range(0, 900, 30):
    photo[i] = photo[i + 1]

# White balance: whatever the lamp, take the brightest 5% of the picture for white
gain = [1 / (sorted(channel)[-45] or 1) for channel in zip(*photo)]


def tone(v):
    # A little more contrast than the usual 1/2.2, which looks flat at 30x30
    return round(255 * min(1, v) ** (1 / 1.7))


image = Image.new("RGB", (30, 30))
image.putdata([tuple(tone(v * g) for v, g in zip(p, gain)) for p in photo])
image.resize((480, 480), Image.NEAREST).save(sys.argv[4])
