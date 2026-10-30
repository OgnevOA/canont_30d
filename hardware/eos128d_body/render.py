"""Preview images of the body, from the meshes body.py leaves in build/.

FreeCAD's own viewer needs a display, so this is a small z-buffer renderer
(numpy and Pillow, both in the FreeCAD flatpak):
    flatpak run --command=python3 org.freecad.FreeCAD render.py
"""
import math
import os
import pickle

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
meshes = pickle.load(open(os.path.join(HERE, "build", "meshes.pkl"), "rb"))
meshes = {k: (np.array(p, dtype=float), np.array(t, dtype=int)) for k, (p, t) in meshes.items()}

COLORS = {
    "tub": (205, 205, 200), "cover": (60, 60, 64), "lens_box": (35, 35, 38), "holder": (20, 20, 22),
    "grip": (60, 60, 64), "button": (200, 200, 205),
    "plunger_1": (90, 90, 95), "plunger_2": (90, 90, 95),
    "epaper": (40, 110, 70), "carrier": (30, 70, 150), "bracket": (230, 160, 40), "battery": (150, 150, 165),
}
FONT = "/usr/share/fonts/dejavu/DejaVuSans.ttf"


def render(names, azim, elev, offsets=None, size=(1400, 1000), title=""):
    offsets = offsets or {}
    a, e = math.radians(azim), math.radians(elev)
    # Viewing direction (from the eye into the scene). azim 0 looks at the
    # front face (from -Z toward +Z), 180 at the back.
    f = np.array([-math.sin(a) * math.cos(e), -math.sin(e), math.cos(a) * math.cos(e)])
    up = np.array([0.0, 1.0, 0.0])
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    light = -(0.6 * f + 0.5 * u - 0.4 * r); light /= np.linalg.norm(light)

    tris, cols = [], []
    for n in names:
        p, t = meshes[n]
        p = p + np.array(offsets.get(n, (0, 0, 0)))
        tris.append(p[t]); cols.append(np.repeat([COLORS[n]], len(t), axis=0))
    tris = np.concatenate(tris); cols = np.concatenate(cols).astype(float)

    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(nrm, axis=1); keep = ln > 1e-12
    tris, cols, nrm = tris[keep], cols[keep], nrm[keep] / ln[keep, None]
    nrm[(nrm @ f) > 0] *= -1                  # face the viewer
    shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
    rgb = np.clip(cols * shade[:, None], 0, 255)

    X, Y, Z = tris @ r, tris @ u, tris @ f
    W, H = size
    ss = 2
    xmin, xmax, ymin, ymax = X.min(), X.max(), Y.min(), Y.max()
    scale = 0.9 * min(W / (xmax - xmin), H / (ymax - ymin)) * ss
    px = (X - (xmin + xmax) / 2) * scale + W * ss / 2
    py = H * ss / 2 - (Y - (ymin + ymax) / 2) * scale
    zbuf = np.full((H * ss, W * ss), np.inf)
    img = np.full((H * ss, W * ss, 3), 255.0)
    for i in range(len(px)):
        x0, x1 = int(max(px[i].min(), 0)), int(min(px[i].max() + 1, W * ss - 1))
        y0, y1 = int(max(py[i].min(), 0)), int(min(py[i].max() + 1, H * ss - 1))
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, bx, cx), (ay, by, cy) = px[i], py[i]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        z = w0 * Z[i, 0] + w1 * Z[i, 1] + w2 * Z[i, 2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        m &= z < sub
        sub[m] = z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = rgb[i]
    # Outline where depth jumps, so edges read
    dz = np.zeros_like(zbuf)
    zf = np.where(np.isinf(zbuf), 1e6, zbuf)
    dz[:, 1:] = np.maximum(dz[:, 1:], abs(np.diff(zf, axis=1)))
    dz[1:, :] = np.maximum(dz[1:, :], abs(np.diff(zf, axis=0)))
    img[dz > 1.5] *= 0.35
    im = Image.fromarray(img.astype(np.uint8)).resize((W, H), Image.LANCZOS)
    if title:
        ImageDraw.Draw(im).text((20, 16), title, fill=(30, 30, 30), font=ImageFont.truetype(FONT, 26))
    return im


PRINTED = ["tub", "cover", "lens_box", "grip", "plunger_1", "plunger_2"]
INSIDE = ["epaper", "carrier", "bracket", "battery"]

views = {
    "render_front.png": render(PRINTED + ["holder", "button"], 35, 22, title="Front: CS lens holder, grip with the shutter button"),
    "render_back.png": render(PRINTED + ["epaper", "button"], 215, 20, title="Back, with the e-paper board"),
}
explode = {"tub": (0, 0, 0), "epaper": (0, 0, -25), "carrier": (0, 0, -55), "battery": (0, 0, -55),
           "cover": (0, 0, -80), "grip": (0, 0, -120), "button": (0, 25, -120), "bracket": (0, 0, -100),
           "lens_box": (0, 0, -120), "holder": (0, 0, -145), "plunger_1": (0, -12, 0), "plunger_2": (0, -12, 0)}
views["render_exploded.png"] = render(PRINTED + INSIDE + ["holder", "button"], 55, 18, explode, size=(1600, 1000),
                                      title="Exploded: tub, e-paper board, carrier + battery, cover, grip + shutter, sensor bracket, lens box, CS holder")
views["render_inside.png"] = render(["cover", "battery", "lens_box", "holder"], 160, 25,
                                    title="Inside the cover, carrier left out: the cup behind the sensor, its cable hole facing J1")
for name, im in views.items():
    im.save(os.path.join(HERE, name))
    print("saved", name, flush=True)
