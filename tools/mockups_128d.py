"""Mockups of the Canon't EOS 128D's e-paper UI, at the panel's own 800x480.

Everything is drawn the way the panel can show it: the interface in pure
black and white, photos in 1-bit (live view) or 4 grays (review and
playback), text without anti-aliasing. The sample photos are made up here,
at the sensor's 128x120.

    python3 tools/mockups_128d.py      # writes docs/mockups_128d/
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs", "mockups_128d")
W, H = 800, 480
WIN = 512                       # live window: 128x120 at 4x
SX = WIN + 2                    # sidebar starts after a 2 px rule
PAD = 18
L, R = SX + PAD, W - PAD        # sidebar content
INK, PAPER = 0, 255
PAPER_RGB, INK_RGB = (232, 229, 221), (28, 28, 30)

NOTO = "/usr/share/fonts/google-noto/"
def font(name, size):
    return ImageFont.truetype(NOTO + name, size)
F_HUGE = font("NotoSans-CondensedBold.ttf", 96)
F_BIG = font("NotoSans-CondensedBold.ttf", 52)
F_MED = font("NotoSans-CondensedBold.ttf", 34)
F_TXT = font("NotoSans-SemiBold.ttf", 24)
F_LBL = font("NotoSans-Bold.ttf", 18)
F_MENU = font("NotoSans-SemiBold.ttf", 30)
F_SERIF = ImageFont.truetype("/usr/share/fonts/google-noto/NotoSerif-Bold.ttf", 58)

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32


# ============== Sample photos (128 x 120, 0..1) ==============

def finish(im, seed, noise=0.025, gamma=1.0):
    im = im.filter(ImageFilter.GaussianBlur(2.2)).resize((128, 120), Image.BOX)
    a = np.asarray(im, float) / 255
    a = a ** gamma + np.random.default_rng(seed).normal(0, noise, a.shape)
    return np.clip(a, 0, 1)


def grad(d, top, bottom, h=480):
    for y in range(h):
        v = top + (bottom - top) * y / (h - 1)
        d.line([(0, y), (511, y)], fill=int(v))


def scene_tree(seed=1, dx=0, dark=1.0):
    im = Image.new("L", (512, 480)); d = ImageDraw.Draw(im)
    grad(d, 225 * dark, 160 * dark)
    d.ellipse([360 + dx, 50, 440 + dx, 130], fill=255)
    d.polygon([(0, 300), (90, 250), (200, 285), (330, 230), (512, 290), (512, 480), (0, 480)], fill=int(125 * dark))
    d.ellipse([-200, 330, 700, 760], fill=int(80 * dark))
    d.rectangle([168 + dx, 230, 186 + dx, 380], fill=25)
    for cx, cy, r in [(178, 190, 70), (130, 220, 50), (225, 215, 55), (178, 140, 50)]:
        d.ellipse([cx - r + dx, cy - r, cx + r + dx, cy + r], fill=int(45 * dark))
    for x in range(260, 512, 46):
        d.rectangle([x + dx, 360 - (x - 260) // 10, x + 8 + dx, 420], fill=int(40 * dark))
    d.line([(250 + dx, 380), (512, 352)], fill=int(40 * dark), width=5)
    return finish(im, seed)


def scene_city(seed=2, night=False):
    im = Image.new("L", (512, 480)); d = ImageDraw.Draw(im)
    grad(d, 40 if night else 235, 70 if night else 190)
    rng = random.Random(seed)
    x = -10
    while x < 512:
        w = rng.randint(50, 100); h = rng.randint(140, 330)
        d.rectangle([x, 420 - h, x + w, 480], fill=20 if night else rng.randint(50, 100))
        for wy in range(430 - h, 400, 28):
            for wx in range(x + 10, x + w - 14, 22):
                if rng.random() < (0.45 if night else 0.8):
                    d.rectangle([wx, wy, wx + 10, wy + 14], fill=230 if night else 150)
        x += w + rng.randint(2, 12)
    d.rectangle([0, 420, 512, 480], fill=30 if night else 60)
    return finish(im, seed)


def scene_window(seed=3, dx=0):
    im = Image.new("L", (512, 480)); d = ImageDraw.Draw(im)
    im.paste(45, [0, 0, 512, 480])
    d.rectangle([150 + dx, 50, 430 + dx, 330], fill=240)
    d.rectangle([284 + dx, 50, 296 + dx, 330], fill=60)
    d.rectangle([150 + dx, 184, 430 + dx, 196], fill=60)
    d.polygon([(0, 360), (512, 340), (512, 480), (0, 480)], fill=95)
    d.polygon([(210 + dx, 360), (290 + dx, 360), (280 + dx, 420), (220 + dx, 420)], fill=30)
    for a in range(-70, 75, 22):
        r = math.radians(a - 90)
        x1, y1 = 250 + dx + 150 * math.cos(r), 360 + 150 * math.sin(r)
        d.line([(250 + dx, 360), (x1, y1)], fill=20, width=7)
        d.ellipse([x1 - 26, y1 - 14, x1 + 26, y1 + 14], fill=20)
    return finish(im, seed)


def scene_portrait(seed=4):
    im = Image.new("L", (512, 480)); d = ImageDraw.Draw(im)
    grad(d, 215, 175)
    d.ellipse([60, 340, 452, 700], fill=55)
    d.rectangle([215, 280, 297, 380], fill=135)
    d.ellipse([160, 90, 352, 330], fill=150)
    d.ellipse([160, 90, 256, 330], fill=180)
    d.chord([150, 60, 362, 260], 180, 360, fill=40)
    d.ellipse([200, 190, 236, 208], fill=60); d.ellipse([276, 190, 312, 208], fill=70)
    d.line([(256, 205), (250, 250), (262, 252)], fill=110, width=5)
    d.arc([220, 255, 292, 290], 20, 160, fill=80, width=6)
    return finish(im, seed)


def scene_road(seed=5):
    im = Image.new("L", (512, 480)); d = ImageDraw.Draw(im)
    grad(d, 230, 200, 230)
    d.rectangle([0, 230, 512, 480], fill=110)
    d.polygon([(236, 230), (276, 230), (500, 480), (12, 480)], fill=60)
    for i in range(6):
        y0 = 240 + i * i * 9; y1 = y0 + 8 + i * 5
        w0, w1 = 2 + i * 1.5, 4 + i * 2.5
        d.polygon([(256 - w0, y0), (256 + w0, y0), (256 + w1, y1), (256 - w1, y1)], fill=235)
    for x, h in [(60, 150), (430, 170), (20, 120), (480, 110)]:
        d.rectangle([x, 230 - h, x + 8, 240], fill=30)
        d.ellipse([x - 30, 230 - h - 40, x + 38, 230 - h + 30], fill=35)
    return finish(im, seed)


def scene_chart(seed=6):
    im = Image.new("L", (512, 480), 225); d = ImageDraw.Draw(im)
    for i in range(16):
        d.rectangle([16 + i * 30, 30, 44 + i * 30, 120], fill=int(i * 17))
    for i, w in enumerate([24, 16, 12, 8]):
        for k in range(5):
            x = 30 + i * 120 + k * 2 * w // 2
            d.rectangle([x, 160, x + w // 2 - 1, 300], fill=20)
    d.ellipse([170, 320, 342, 460], outline=20, width=10)
    d.line([(256, 320), (256, 460)], fill=20, width=8); d.line([(170, 390), (342, 390)], fill=20, width=8)
    return finish(im, seed, noise=0.02)


# ============== Turning photos into panel pixels ==============

def live_1bit(a):
    """Live view: 4x, Bayer-dithered black and white."""
    up = np.kron(a, np.ones((4, 4)))
    thr = np.tile(BAYER, (up.shape[0] // 4, up.shape[1] // 4))
    return np.where(up > thr, 255, 0).astype(np.uint8)


def gray4(a, scale=4):
    """Review and playback: 4 grays, dithered inside each 4x4 block."""
    up = np.kron(a, np.ones((scale, scale))) * 3
    thr = np.tile(BAYER, (up.shape[0] // 4 + 1, up.shape[1] // 4 + 1))[:up.shape[0], :up.shape[1]]
    base = np.floor(up); lv = np.clip(base + (up - base > thr), 0, 3)
    return (lv * 85).astype(np.uint8)


def paste(img, arr, x, y):
    img.paste(Image.fromarray(arr), (x, y))


# ============== Drawing helpers ==============

def new_screen(sidebar=True):
    img = Image.new("L", (W, H), PAPER)
    d = ImageDraw.Draw(img); d.fontmode = "1"
    if sidebar:
        d.rectangle([WIN, 0, WIN + 1, H], fill=INK)
    return img, d


def text(d, xy, s, f, anchor="la", fill=INK):
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


def tw(d, s, f):
    b = d.textbbox((0, 0), s, font=f)
    return b[2] - b[0]


def label(d, x, y, s, anchor="la"):
    """Small caps-style label, letter-spaced."""
    text(d, (x, y), " ".join(s) if False else s, F_LBL, anchor)


def keycap(d, x, y, key, what):
    """A control hint: the control in a black tab, then what it does."""
    w = tw(d, key, F_LBL) + 14
    d.rounded_rectangle([x, y, x + w, y + 26], 4, fill=INK)
    text(d, (x + w / 2, y + 13), key, F_LBL, "mm", PAPER)
    text(d, (x + w + 8, y + 13), what, F_LBL, "lm")
    return x + w + 8 + tw(d, what, F_LBL) + 18


def hints(d, rows, x0=L):
    y0 = H - 36 * len(rows) - 8
    for i, row in enumerate(rows):
        x = x0
        for k, w in row:
            x = keycap(d, x, y0 + i * 36, k, w)


def battery(d, x, y, level=0.87):
    d.rectangle([x, y, x + 40, y + 20], outline=INK, width=3)
    d.rectangle([x + 41, y + 6, x + 45, y + 14], fill=INK)
    for i in range(round(level * 3)):
        d.rectangle([x + 6 + i * 11, y + 6, x + 14 + i * 11, y + 14], fill=INK)


def card(d, x, y):
    d.polygon([(x, y + 6), (x + 6, y), (x + 20, y), (x + 20, y + 26), (x, y + 26)], fill=INK)
    for i in range(3):
        d.rectangle([x + 7 + i * 4, y + 3, x + 8 + i * 4, y + 8], fill=PAPER)


def metering(d, x, y):
    d.rectangle([x, y, x + 34, y + 24], outline=INK, width=3)
    d.ellipse([x + 9, y + 4, x + 25, y + 20], outline=INK, width=2)
    d.ellipse([x + 15, y + 10, x + 19, y + 14], fill=INK)


def drive_single(d, x, y):
    d.rectangle([x, y, x + 20, y + 24], outline=INK, width=3)


def mode_box(d, x, y, s):
    w = tw(d, s, F_MED) + 20
    d.rectangle([x, y, x + w, y + 42], fill=INK)
    text(d, (x + w / 2, y + 21), s, F_MED, "mm", PAPER)
    return x + w


def histogram(d, a, x, y, w=R - L, h=80):
    d.rectangle([x, y, x + w, y + h], outline=INK, width=2)
    n = (w - 8) // 4
    hist, _ = np.histogram(a, bins=n, range=(0, 1))
    hist = hist / hist.max()
    for i, v in enumerate(hist):
        bx = x + 4 + i * 4
        d.rectangle([bx, y + h - 3 - int(v * (h - 8)), bx + 2, y + h - 3], fill=INK)


def ev_scale(d, x0, y, x1, value, label_txt="", marker="needle"):
    span = x1 - x0
    for i in range(-6, 7):
        x = x0 + span * (i + 6) / 12
        big = i % 3 == 0
        d.line([(x, y), (x, y + (16 if big else 8))], fill=INK, width=3 if big else 2)
    for i, s in zip(range(-2, 3), ["-2", "1", "0", "1", "+2"]):
        text(d, (x0 + span * (i + 2) / 4, y + 20), s, F_LBL, "ma")
    xv = x0 + span * (value + 2) / 4
    d.polygon([(xv, y - 4), (xv - 9, y - 18), (xv + 9, y - 18)], fill=INK)


def row_marker(d, y0, y1):
    d.rectangle([SX, y0, SX + 6, y1], fill=INK)


# ============== Screens ==============

PHOTO = scene_tree(1)
SHOTS = [scene_tree(1), scene_city(2), scene_window(3), scene_portrait(4), scene_road(5),
         scene_tree(7, dx=-60, dark=0.75), scene_city(8, night=True), scene_window(9, dx=50), scene_chart(6)]


def shooting_sidebar(d, ae_lock=False):
    x = mode_box(d, L, 14, "Tv")
    text(d, (x + 12, 35), "AUTO ISO", F_LBL, "lm")
    battery(d, R - 46, 25)
    text(d, (R, 168), "1/250", F_HUGE, "rs")
    if ae_lock:
        text(d, (L, 168), "*", F_HUGE, "ls")
    text(d, (L, 238), "ISO", F_LBL, "ls")
    text(d, (L + 40, 240), "400", F_BIG, "ls")
    text(d, (R, 240), "±0", F_BIG, "rs")
    ev_scale(d, L + 14, 286, R - 14, 0.33)
    metering(d, L, 352); drive_single(d, L + 52, 352)
    text(d, (L + 92, 364), "STANDARD", F_LBL, "lm")
    card(d, L, 420)
    text(d, (R, 452), "[312]", F_BIG, "rs")


def live_view():
    img, d = new_screen()
    paste(img, live_1bit(PHOTO), 0, 0)
    shooting_sidebar(d)
    return img


def quick_control():
    img, d = new_screen()
    paste(img, live_1bit(PHOTO), 0, 0)
    text(d, (L, 14), "QUICK CONTROL", F_LBL)
    battery(d, R - 46, 12)
    rows = [("MODE", "Tv"), ("SHUTTER", "1/250"), ("ISO", "AUTO"), ("EXP. COMP.", "±0"),
            ("STYLE", "Standard"), ("METERING", "Evaluative"), ("DRIVE", "Single")]
    y = 48
    for i, (k, v) in enumerate(rows):
        h = 72 if i == 1 else 46
        if i == 1:
            row_marker(d, y, y + h - 6)
            text(d, (L, y + 4), k, F_LBL)
            d.rectangle([L + 34, y + 26, R - 34, y + h - 6], outline=INK, width=3)
            text(d, ((L + R) / 2, y + 26 + (h - 32) / 2), v, F_MED, "mm")
            for s, xa in ((-1, L + 4), (1, R - 4)):
                xm = xa + s * -14
                d.polygon([(xa, y + 26 + (h - 32) / 2), (xm, y + 34), (xm, y + h - 14)], fill=INK)
        else:
            text(d, (L, y + h / 2 - 2), k, F_LBL, "lm")
            text(d, (R, y + h / 2 - 2), v, F_TXT, "rm")
            d.line([(L, y + h - 1), (R, y + h - 1)], fill=INK, width=1)
        y += h
    hints(d, [[("TURN", "value"), ("PUSH", "next")], [("TOUCH", "back to shooting")]])
    return img


def review():
    img, d = new_screen()
    px = live_1bit(PHOTO)
    # Highlight warning: clipped pixels hatched, since e-paper can't blink
    clip = np.kron(PHOTO > 0.95, np.ones((4, 4), bool))
    yy, xx = np.mgrid[0:480, 0:512]
    px[clip] = np.where(((xx + yy) // 3 % 2 == 0)[clip], 0, 255)
    paste(img, px, 0, 0)
    d.ellipse([L, 16, L + 34, 50], fill=INK)
    d.line([(L + 8, 33), (L + 15, 41), (L + 27, 25)], fill=PAPER, width=4)
    text(d, (L + 46, 33), "SAVED", F_MED, "lm")
    text(d, (L, 66), "IMG_0042.PNG", F_TXT)
    histogram(d, PHOTO, L, 110)
    text(d, (L, 232), "1/250", F_BIG, "la")
    text(d, (R, 236), "ISO 400", F_TXT, "ra")
    text(d, (R, 268), "±0", F_TXT, "ra")
    text(d, (L, 310), "STANDARD", F_LBL)
    d.rectangle([L, 342, L + 24, 360], fill=INK)
    d.rectangle([L, 342, L + 24, 360], outline=INK)
    for k in range(0, 40, 6):
        d.line([(L + k, 342), (L + k - 18, 360)], fill=PAPER, width=2)
    text(d, (L + 34, 351), "clipped highlights", F_LBL, "lm")
    hints(d, [[("BOOT", "delete")], [("TOUCH", "back to shooting")]])
    return img


def playback():
    img, d = new_screen()
    paste(img, gray4(SHOTS[0]), 0, 0)
    d.polygon([(L, 16), (L, 50), (L + 28, 33)], fill=INK)
    text(d, (L + 40, 33), "42", F_BIG, "lm")
    text(d, (R, 40), "of 118", F_TXT, "rm")
    text(d, (L, 70), "IMG_0042", F_TXT)
    text(d, (L, 100), "30.10.2026   19:42", F_TXT)
    histogram(d, SHOTS[0], L, 144, h=64)
    text(d, (L, 228), "1/250", F_MED)
    text(d, (R, 236), "ISO 400   ±0", F_TXT, "ra")
    text(d, (L, 284), "Tv   STANDARD   EVALUATIVE", F_LBL)
    hints(d, [[("TURN", "browse")], [("PUSH", "index")], [("BOOT", "delete")], [("TOUCH", "back to shooting")]])
    return img


def trash(d, x, y):
    d.rectangle([x, y + 4, x + 28, y + 9], fill=INK)
    d.rectangle([x + 10, y, x + 18, y + 5], outline=INK, width=2)
    d.polygon([(x + 3, y + 11), (x + 25, y + 11), (x + 23, y + 36), (x + 5, y + 36)], fill=INK)
    for k in (9, 14, 19):
        d.line([(x + k, y + 15), (x + k, y + 31)], fill=PAPER, width=2)


def delete_confirm():
    img, d = new_screen()
    paste(img, gray4(SHOTS[0]), 0, 0)
    trash(d, L, 14)
    text(d, (L + 44, 33), "DELETE?", F_MED, "lm")
    text(d, (L, 76), "IMG_0042", F_TXT)
    text(d, (L, 106), "30.10.2026   19:42", F_TXT)
    text(d, (L, 160), "This can't be undone.", F_TXT)
    hints(d, [[("PUSH", "delete")], [("BOOT", "keep it")]])
    return img


def index():
    img, d = new_screen()
    for i, a in enumerate(SHOTS):
        cx, cy = i % 3, i // 3
        x, y = 32 + cx * 160, 30 + cy * 150
        paste(img, gray4(a, 1), x, y)
        if i == 4:
            d.rectangle([x - 10, y - 10, x + 128 + 9, y + 120 + 9], outline=INK, width=5)
    for k in range(3):
        for j in range(3):
            d.rectangle([L + k * 12, 18 + j * 12, L + k * 12 + 8, 18 + j * 12 + 8], fill=INK)
    text(d, (L + 48, 33), "37–45", F_MED, "lm")
    text(d, (R, 40), "of 118", F_TXT, "rm")
    text(d, (L, 84), "IMG_0041", F_TXT)
    text(d, (L, 114), "30.10.2026   19:31", F_TXT)
    text(d, (L, 160), "1/60", F_MED)
    text(d, (R, 168), "ISO 800   +⅓", F_TXT, "ra")
    hints(d, [[("TURN", "move"), ("PUSH", "open")], [("BOOT", "delete")], [("TOUCH", "back to shooting")]])
    return img


def menu():
    img, d = new_screen(sidebar=False)
    tabs = ["SHOOT", "LIVE", "PLAY", "SETUP", "MY MENU"]
    x = 0; tw_ = W // len(tabs)
    for i, t in enumerate(tabs):
        if i == 3:
            d.rectangle([i * tw_, 0, (i + 1) * tw_ - 1, 54], fill=INK)
            text(d, (i * tw_ + tw_ / 2, 27), t, F_LBL, "mm", PAPER)
        else:
            text(d, (i * tw_ + tw_ / 2, 27), t, F_LBL, "mm")
    d.rectangle([0, 54, W, 57], fill=INK)
    rows = [("Auto power off", "2 min"), ("Review time", "2 s"), ("Screen clean", "every 10 min"),
            ("Wi-Fi transfer", "›"), ("Format card", "›"), ("Date / time", "30.10.2026"), ("Battery", "87 %")]
    y = 70
    for i, (k, v) in enumerate(rows):
        if i == 3:
            d.rectangle([0, y, 10, y + 48], fill=INK)
            d.rectangle([24, y, W - 24, y + 48], outline=INK, width=3)
        text(d, (48, y + 24), k, F_MENU, "lm")
        text(d, (W - 48, y + 24), v, F_MENU, "rm")
        y += 52
    d.line([(0, 440), (W, 440)], fill=INK, width=2)
    text(d, (24, 460), "SETUP  1 / 2", F_LBL, "lm")
    x = 330
    for k, w in [("TURN", "choose"), ("PUSH", "open"), ("BOOT", "back")]:
        x = keycap(d, x, 447, k, w)
    return img


def wifi():
    img, d = new_screen()
    rng = random.Random(7)
    n, m = 33, 12
    x0, y0 = (WIN - n * m) // 2, (H - n * m) // 2
    grid = [[rng.random() < 0.48 for _ in range(n)] for _ in range(n)]
    for fx, fy in [(0, 0), (n - 7, 0), (0, n - 7)]:
        for yy in range(-1, 8):
            for xx in range(-1, 8):
                if 0 <= fx + xx < n and 0 <= fy + yy < n:
                    ring = max(abs(xx - 3), abs(yy - 3))
                    grid[fy + yy][fx + xx] = ring in (0, 1, 3)
    for i in range(8, n - 8):
        grid[6][i] = grid[i][6] = i % 2 == 0
    for yy in range(n):
        for xx in range(n):
            if grid[yy][xx]:
                d.rectangle([x0 + xx * m, y0 + yy * m, x0 + xx * m + m - 1, y0 + yy * m + m - 1], fill=INK)
    for r in (34, 22, 10):
        d.arc([L + 20 - r, 44 - r, L + 20 + r, 44 + r], 225, 315, fill=INK, width=5)
    d.ellipse([L + 16, 40, L + 24, 48], fill=INK)
    text(d, (L + 60, 30), "WI-FI", F_MED, "lm")
    text(d, (L, 80), "1  JOIN", F_LBL)
    text(d, (L, 104), "CANONT-128D", F_MED)
    text(d, (L, 152), "PASSWORD", F_LBL)
    text(d, (L, 176), "k7Rm2Qx9", F_MED)
    text(d, (L, 236), "2  OPEN", F_LBL)
    text(d, (L, 260), "192.168.4.1", F_MED)
    text(d, (L, 320), "1 phone connected", F_TXT)
    hints(d, [[("PUSH", "page QR")], [("BOOT", "stop")]])
    return img


def off_card():
    img, d = new_screen()
    paste(img, gray4(SHOTS[0]), 0, 0)
    text(d, ((L + R) / 2, 24), "Canon't", F_SERIF, "ma")
    text(d, ((L + R) / 2, 104), "EOS 128D", F_MED, "ma")
    d.line([(L, 160), (R, 160)], fill=INK, width=2)
    text(d, (L, 236), "118", F_BIG, "ls")
    text(d, (L + 96, 236), "pictures", F_TXT, "ls")
    text(d, (L, 306), "312", F_BIG, "ls")
    text(d, (L + 96, 306), "left on card", F_TXT, "ls")
    battery(d, L, 344)
    text(d, (L + 60, 354), "87 %", F_TXT, "lm")
    d.line([(L, 400), (R, 400)], fill=INK, width=2)
    text(d, (L, 420), "Off. PWR to switch on.", F_TXT)
    return img


SCREENS = [
    ("01_live", "Live view", live_view,
     "Picture: fast drive, about 30 fps, nothing drawn over it. Sidebar: changed digits only."),
    ("02_quick", "Quick Control", quick_control,
     "Edits the sidebar in place; live view keeps running. One partial refresh to open."),
    ("03_review", "Review after a shot", review,
     "The last frame stays as it is. Clipped highlights hatched, since nothing can blink."),
    ("04_playback", "Playback", playback,
     "Turning: black and white at once. Stopped for 1 s: settles into 4 grays."),
    ("05_delete", "Delete, from playback or the index", delete_confirm,
     "BOOT asks first. Only the sidebar changes; the picture stays."),
    ("06_index", "Index", index,
     "Moving the frame redraws only the gaps between thumbnails."),
    ("07_menu", "Menu", menu,
     "Pages, no scrolling. Moving the pointer redraws two rows."),
    ("08_wifi", "Wi-Fi transfer", wifi,
     "Pure black and white: one refresh, then the panel sits still."),
    ("09_off", "Switched off", off_card,
     "Drawn at power-off; the panel keeps it with no power at all."),
]


def tint(img):
    a = np.asarray(img, float)[..., None] / 255
    rgb = np.array(INK_RGB) + (np.array(PAPER_RGB) - np.array(INK_RGB)) * a
    return Image.fromarray(rgb.astype(np.uint8))


def main():
    os.makedirs(OUT, exist_ok=True)
    shots = []
    for name, title, fn, note in SCREENS:
        img = fn()
        tint(img).save(os.path.join(OUT, name + ".png"))
        shots.append((title, note, img))
    # Contact sheet
    s, gap, cap = 0.75, 40, 100
    cw, ch = int(W * s), int(H * s)
    sheet = Image.new("RGB", (2 * cw + 3 * gap, (len(shots) + 1) // 2 * (ch + cap) + gap), (250, 250, 248))
    d = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype(NOTO + "NotoSans-Bold.ttf", 24)
    fn_ = ImageFont.truetype(NOTO + "NotoSans-Regular.ttf", 18)
    for i, (title, note, img) in enumerate(shots):
        x = gap + (i % 2) * (cw + gap)
        y = gap // 2 + (i // 2) * (ch + cap)
        d.text((x, y + 6), title, font=ft, fill=(20, 20, 20))
        line, ly = "", y + 38
        for word in note.split():
            if d.textlength(line + " " + word, font=fn_) > cw and line:
                d.text((x, ly), line, font=fn_, fill=(90, 90, 90)); line, ly = word, ly + 24
            else:
                line = (line + " " + word).strip()
        d.text((x, ly), line, font=fn_, fill=(90, 90, 90))
        sheet.paste(tint(img).resize((cw, ch), Image.LANCZOS), (x, y + cap - 6))
        d.rectangle([x - 1, y + cap - 7, x + cw, y + cap - 6 + ch], outline=(150, 150, 150))
    sheet.save(os.path.join(OUT, "00_contact_sheet.png"))
    print("saved", len(shots), "screens to", OUT)


if __name__ == "__main__":
    main()
