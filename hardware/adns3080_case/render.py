"""Preview images of the case, from the meshes case.py leaves in build/.

A small z-buffer renderer (numpy and Pillow, both in the FreeCAD flatpak):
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
COLORS = {"case": (70, 70, 75), "clamp": (230, 160, 40), "pcb": (30, 110, 60),
          "adapter": (25, 25, 28), "shim": (200, 60, 50)}
FONT = "/usr/share/fonts/dejavu/DejaVuSans.ttf"
AXIS = np.array([21.667, 21.996, 0.0])


def render(names, azim, elev, offsets=None, cut=None, size=(1200, 900), title=""):
    """azim/elev in degrees; z is up (the lens looks up). cut: keep y >= cut."""
    offsets = offsets or {}
    a, e = math.radians(azim), math.radians(elev)
    f = -np.array([math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)])
    up = np.array([0.0, 0.0, 1.0])
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    light = -(0.6 * f + 0.5 * u - 0.4 * r); light /= np.linalg.norm(light)
    tris, cols = [], []
    for n in names:
        p, t = meshes[n]
        tr = (p + np.array(offsets.get(n, (0, 0, 0))))[t]
        if cut is not None:
            tr = tr[tr[:, :, 1].min(axis=1) >= cut - 1e-6]
        tris.append(tr); cols.append(np.repeat([COLORS[n]], len(tr), axis=0))
    tris = np.concatenate(tris); cols = np.concatenate(cols).astype(float)
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(nrm, axis=1); keep = ln > 1e-12
    tris, cols, nrm = tris[keep], cols[keep], nrm[keep] / ln[keep, None]
    nrm[(nrm @ f) > 0] *= -1
    shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
    rgb = np.clip(cols * shade[:, None] + 25, 0, 255)
    X, Y, Z = tris @ r, tris @ u, tris @ f
    W, H = size
    ss = 2
    xmin, xmax, ymin, ymax = X.min(), X.max(), Y.min(), Y.max()
    scale = 0.88 * min(W / (xmax - xmin), H / (ymax - ymin)) * ss
    px = (X - (xmin + xmax) / 2) * scale + W * ss / 2
    py = H * ss / 2 - (Y - (ymin + ymax) / 2) * scale + 20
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
    dz = np.zeros_like(zbuf)
    zf = np.where(np.isinf(zbuf), 1e6, zbuf)
    dz[:, 1:] = np.maximum(dz[:, 1:], abs(np.diff(zf, axis=1)))
    dz[1:, :] = np.maximum(dz[1:, :], abs(np.diff(zf, axis=0)))
    img[dz > 1.5] *= 0.35
    im = Image.fromarray(img.astype(np.uint8)).resize((W, H), Image.LANCZOS)
    if title:
        ImageDraw.Draw(im).text((20, 16), title, fill=(30, 30, 30), font=ImageFont.truetype(FONT, 24))
    return im


ALL = ["case", "clamp", "pcb", "adapter", "shim"]
views = {
    "render_front.png": render(ALL, 30, 30, title="Front: the C-CS adapter glued on, on the 0.2 mm shim"),
    "render_back.png": render(["case", "clamp", "pcb"], 200, -65, title="Core2 side: PCB on two inserts, clamp on its right-hand corners"),
    "render_section.png": render(ALL, 0, 8, cut=AXIS[1], title="Section through the lens axis"),
    "render_exploded.png": render(ALL, 30, 25, {"pcb": (0, 0, -20), "clamp": (0, 0, -40),
                                               "shim": (0, 0, 15), "adapter": (0, 0, 30)},
                                  size=(1200, 1100), title="Exploded"),
}
for name, im in views.items():
    im.save(os.path.join(HERE, name))
    print("saved", name, flush=True)
