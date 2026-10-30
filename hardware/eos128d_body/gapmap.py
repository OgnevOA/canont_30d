"""Free depth in front of the e-paper board's back, for routing wires.

For every point (0.5 mm grid) seen from behind: the gap between the
furthest-forward part of the e-paper board and the nearest thing in front of
it (carrier, battery, the cover's standoffs and blocks, the sensor cup).
    flatpak run --command=python3 org.freecad.FreeCAD gapmap.py
"""
import os
import pickle

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
meshes = pickle.load(open(os.path.join(HERE, "build", "meshes.pkl"), "rb"))
G = 0.25
X0, X1, Y0, Y1 = -0.4, 99.9, -2.0, 60.4
NX, NY = int((X1 - X0) / G), int((Y1 - Y0) / G)


def height(names, front):
    """Per cell: max d (front=False: furthest forward) or min d of the meshes."""
    out = np.full((NY, NX), -np.inf if not front else np.inf)
    for n in names:
        p, t = meshes[n]
        tri = np.array(p)[np.array(t)]
        d = -tri[:, :, 2]
        if not front:
            keep = d.max(1) > 4.5          # the board's own PCB and panel are behind this
        else:
            keep = d.min(1) > 8.0          # only what's in front of the board
        for tr, dd in zip(tri[keep], d[keep]):
            i0 = int(max((tr[:, 0].min() - X0) / G, 0)); i1 = int(min((tr[:, 0].max() - X0) / G + 1, NX))
            j0 = int(max((tr[:, 1].min() - Y0) / G, 0)); j1 = int(min((tr[:, 1].max() - Y0) / G + 1, NY))
            if i1 <= i0 or j1 <= j0:
                continue
            gx, gy = np.meshgrid(X0 + (np.arange(i0, i1) + 0.5) * G, Y0 + (np.arange(j0, j1) + 0.5) * G)
            (ax, bx, cx), (ay, by, cy) = tr[:, 0], tr[:, 1]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (1 - w0 - w1 >= -1e-6)
            z = w0 * dd[0] + w1 * dd[1] + (1 - w0 - w1) * dd[2]
            sub = out[j0:j1, i0:i1]
            if front:
                np.minimum(sub, np.where(m, z, np.inf), out=sub)
            else:
                np.maximum(sub, np.where(m, z, -np.inf), out=sub)
    return out


back = height(["epaper"], False)
back = np.where(np.isinf(back), 4.5, back)                  # bare PCB back
front = height(["carrier", "battery", "cover", "bracket"], True)
front = np.where(np.isinf(front), 22.0, front)              # up to the cover's inner face
gap = front - back

# Image: red under 1.5 mm, orange 1.5-3, yellow 3-5, green over 5
S = 8
img = np.zeros((NY, NX, 3), np.uint8)
img[gap >= 5] = (120, 200, 120)
img[(gap >= 3) & (gap < 5)] = (235, 220, 90)
img[(gap >= 1.5) & (gap < 3)] = (240, 150, 60)
img[gap < 1.5] = (210, 50, 50)
im = Image.fromarray(img[::-1]).resize((NX * S // 2, NY * S // 2), Image.NEAREST)
dr = ImageDraw.Draw(im)
f = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSans.ttf", 18)
def px(x, y):
    return ((x - X0) / G * S / 2, (Y1 - y) / G * S / 2)
for (x, y, txt) in [(31, 6, "BAT"), (42.5, 6, "RTC"), (54, 6, "SPK"), (6, 3.5, "5V GND 3V3 RX TX"),
                    (2, 30, "USB"), (8, 14, "SD"),
                    (20, 30, "carrier"), (66, 30, "battery"), (35, 27, "sensor cup"), (72, 57, "wheel")]:
    dr.text(px(x, y), txt, fill=(0, 0, 0), font=f)
legend = Image.new("RGB", (im.width, 40), "white")
ImageDraw.Draw(legend).text((10, 8), "Free depth between the e-paper board's back and the next part in front, seen from behind:"
                            "  red < 1.5 mm, orange 1.5-3, yellow 3-5, green > 5", fill=(0, 0, 0), font=f)
out = Image.new("RGB", (im.width, im.height + 40), "white"); out.paste(legend, (0, 0)); out.paste(im, (0, 40))
out.save(os.path.join(HERE, "build", "gapmap.png"))
for name, (x0, x1, y0, y1) in {"under carrier, connector strip": (29, 52, 7, 14),
                               "connector strip right of carrier": (52, 60, 3, 14),
                               "bottom channel": (6, 93, -2, 3),
                               "carrier-battery gap": (52.5, 55.5, 6, 54),
                               "top channel": (6, 93, 54.5, 60.4),
                               "Pin Out pads TX RX 3V3 GND": (7.5, 18, 0.5, 3.5),
                               "BAT plug, wires toward the middle": (31, 36, 7, 13),
                               "J2 plug to the pads (bottom edge)": (8, 30, -1, 6)}.items():
    sl = (slice(int((y0 - Y0) / G), int((y1 - Y0) / G)), slice(int((x0 - X0) / G), int((x1 - X0) / G)))
    g = gap[sl]
    print(f"{name:34s} gap min {g.min():5.2f}  median {np.median(g):5.2f}  max {g.max():5.2f}")
print("saved build/gapmap.png")
