"""Scrubz's PEDAL / HIDDEN page as a stomp3d scene (0.2.0): the artwork, the hardware, in the flat page's own positions.
The narrow ivory pedal and its wide graphite hidden-options panel lie side by side on the desk. make_skin.py --scene
exports it, tools/stomp3d/bake.py bakes it into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
K = stomp3d.K

FACE = (16, 6, 470, 616)
HID = (512, 6, 758, 616)
COLS = (96, 251, 406)
HCOLS = (641, 891, 1141)
KNOB, HKNOB = 59, 45
K1Y, K2Y = 58, 196
NAME_DY = 46
WIN1_DY, WIN2_DY = 85.5, 69               # row 1 leaves room for "(RAMP)" above its windows
WIN_W, WIN_H = 98, 23
TOG_Y, TOG_NAME_DY = 307, 33
WORD_BASE, WORD_XH = 464, 98
LED_Y, FS_CAP_Y, FS_Y, FS = 496, 523, 573, 68
PRE_Y = 545
JACK_L, JACK_R = (282, 400), (182, 282, 400)
# hidden panel: four rows, each "under ..." caption, knob, name, value window (the third: toggle, choices, name)
HROW = (50, 167, 284, 387)               # the captions
HKN_DY, HNAME_DY, HWIN_DY = 37, 69.5, 91.5
HTOG_DY, HLEG_DY, HTNAME_DY = 31, 62, 83.5
HWIN_W, HWIN_H = 100, 22
SAVE_Y, SAVE = 554, 66

IVORY, IVORY_LO = (226, 220, 206), (212, 205, 190)
INK = (38, 36, 34)
GREEN, BLUE, RED = (12, 92, 40), (4, 80, 124), (198, 66, 50)
W_GREEN, W_RED, W_BLUE = (36, 134, 62), (188, 62, 48), (14, 111, 157)    # the wordmark's three inks
OVER = (26, 24, 24)
CREAM = (240, 236, 226)
DIM = (198, 194, 184)
SOFT = (216, 212, 202)
OURS = (236, 226, 150)
HID_C, HID_LO = (56, 59, 62), (36, 38, 41)

WORD = "scrubz"
WORD_COLS = (W_GREEN, W_RED, W_BLUE, W_GREEN, W_RED, W_BLUE)
WORD_SQUEEZE, WORD_OVERLAP = .40, .13    # the heavy face squeezed tall and narrow; how far each letter covers the last


def wordmark():
    """"scrubz", huge, condensed and heavy, each letter overprinting the last: where two inks meet they print near black.
    Returns (RGBA picture at K x, alpha, [(left, right) of each letter in flat px])."""
    f = ImageFont.truetype(ARCHIVO, 900)
    glyphs = {}
    for ch in set(WORD):
        m = Image.new("L", (1300, 1300), 0)
        ImageDraw.Draw(m).text((150, 1000), ch, font=f, fill=255, anchor="ls")
        b = m.getbbox()
        glyphs[ch] = m.crop(b), 1000 - b[3]
    sv = WORD_XH * K / glyphs["u"][0].height
    items, x = [], 0.0
    for ch in WORD:
        g, below = glyphs[ch]
        w, h = int(round(g.width * sv * WORD_SQUEEZE)), int(round(g.height * sv))
        g = g.resize((w, h), Image.LANCZOS).filter(ImageFilter.MaxFilter(5))
        if ch == "b":                                                    # the ascender: like the real logo's tall l
            t = h - int(WORD_XH * K)
            top = g.crop((0, 0, w, t)).resize((w, int(WORD_XH * K * .19)), Image.LANCZOS)
            nb = Image.new("L", (w, top.height + h - t), 0)
            nb.paste(top, (0, 0))
            nb.paste(g.crop((0, t, w, h)), (0, top.height))
            g = nb
        items.append((g, int(x), int(round(below * sv))))
        x += w * (1 - WORD_OVERLAP)
    cw, tall = items[-1][1] + items[-1][0].width, max(g.height for g, _, _ in items)
    al = []
    for g, gx, below in items:
        cv = Image.new("L", (cw, tall + 12), 0)
        cv.paste(g, (gx, tall - below - g.height))
        al.append(np.asarray(cv, np.float32) / 255)
    tot = np.sum(al, axis=0)
    col = sum(a[..., None] * np.array(c, np.float32) for a, c in zip(al, WORD_COLS)) / np.maximum(tot, 1e-4)[..., None]
    shade = 1.07 - .16 * np.linspace(0, 1, col.shape[0])[:, None, None]  # a full inking at the top, a little drier below
    ov = np.clip(sum(a * b for a, b in zip(al, al[1:])) * 1.6, 0, 1)[..., None]
    rgb = col * shade * (1 - ov) + np.array(OVER, np.float32) * ov
    a = np.clip(tot, 0, 1) * 255
    im = Image.fromarray(np.dstack([rgb.clip(0, 255), a]).astype(np.uint8), "RGBA")
    return im, im.getchannel("A"), [(gx / K, (gx + g.width) / K) for g, gx, _ in items]


def bubble(pr, x, y, r, record=False):
    """A soap bubble: a clear film with rainbow bands drifting round it, brighter towards the rim, two window glints. The
    biggest one is a record being washed: grooves and a red label."""
    s = 2 * K                                                            # drawn at twice the print's own scale
    n = int((2 * r + 4) * s)
    v = np.mgrid[0:n, 0:n].astype(np.float32)
    dy, dx = (v[0] - n / 2) / (r * s), (v[1] - n / 2) / (r * s)
    q, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    band = a * 1.0 + q * 5.0 + .9 * np.sin(2 * a + q * 3)
    film = np.dstack([.5 + .5 * np.cos(band + p) for p in (0.0, 2.2, 4.3)]) * 120 + np.array([92, 122, 135])
    rim = np.clip((q - .62) / .38, 0, 1) ** 2.2
    alpha = (.20 + .62 * rim) * np.clip((1 - q) * r * s / 1.5, 0, 1)
    if record:
        g = (.5 + .5 * np.cos((q - .34) / .115 * math.tau)) ** 3 * ((q > .36) & (q < .88))
        film = film * (1 - .62 * g[..., None]) + np.array([24, 74, 104]) * .62 * g[..., None]
        alpha = np.maximum(alpha, .74 * g)
        for rr, c in ((.31, RED), (.07, (240, 234, 222))):
            m = np.clip((rr - q) * r * s + .5, 0, 1)[..., None]
            film = film * (1 - m) + np.array(c) * m
            alpha = np.maximum(alpha, m[..., 0])
    line = np.exp(-((q - .965) / (.9 / r)) ** 2)[..., None] * .8
    film = film * (1 - line) + np.array([44, 104, 138]) * line
    alpha = np.maximum(alpha, line[..., 0] * np.clip((1.03 - q) * r * s, 0, 1))
    for a0, w, rr, k in ((-2.30, .42, .76, 1.0), (.72, .26, .78, .75)):  # the window, and its reflection on the far side
        d = np.angle(np.exp(1j * (a - a0)))
        m = (np.clip(1.5 - np.abs(d) / w * 1.5, 0, 1) * np.exp(-((q - rr) / .085) ** 2) * k)[..., None]
        film = film * (1 - m) + 255 * m
        alpha = np.maximum(alpha, m[..., 0])
    im = Image.fromarray(np.dstack([film.clip(0, 255), alpha.clip(0, 1) * 255]).astype(np.uint8), "RGBA")
    im = im.resize((n // 2, n // 2), Image.LANCZOS)
    pr.paste(im, x - n / s / 2, y - n / s / 2)


def arrow_arc(pr, x, y, r, a0, a1, c, w):
    d = pr.d
    d.arc([x - r - w / 2, y - r - w / 2, x + r + w / 2, y + r + w / 2], a0, a1 - 3, fill=c, width=w)
    t = math.radians(a1)
    p = (x + r * math.cos(t), y + r * math.sin(t))
    u = (-math.sin(t - .12), math.cos(t - .12))
    d.polygon([(p[0] + u[0] * 3, p[1] + u[1] * 3), (p[0] - u[0] * 7 - u[1] * 4.4, p[1] - u[1] * 7 + u[0] * 4.4),
               (p[0] - u[0] * 7 + u[1] * 4.4, p[1] - u[1] * 7 - u[0] * 4.4)], fill=c)
    q = (p[0] - u[0] * 3, p[1] - u[1] * 3)
    pr.note("arrow head", (q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3))


def pinch(pr, x, y, c, w=2.2):
    """The squeeze mark: two curves pinching towards each other."""
    for s in (-1, 1):
        pr.d.line([(x - 7 + 14 * i / 24, y + s * (6 - 4.6 * math.sin(math.pi * i / 24))) for i in range(25)], fill=c, width=w)
    pr.note("squeeze mark", (x - 7.5, y - 7, x + 7.5, y + 7))


def sag(pr, x, y, c, w=2.2):
    """The sag mark: the gain drooping."""
    pr.d.line([(x - 8, y - 5), (x - 4, y - 5)] + [(x - 4 * math.cos(math.pi * i / 24), y - 5 + 10 * math.sin(math.pi * i / 24)) for i in range(25)] +
              [(x + 4, y - 5), (x + 8, y - 5)], fill=c, width=w)
    pr.note("sag mark", (x - 8.5, y - 6, x + 8.5, y + 6))


def build(widgets, hid_cols):
    """widgets = make_skin.face_widgets(): every live control in flat positions; hid_cols = make_skin.HID_COLS (words)."""
    def anodised(c, cap, h):
        return dict(shape="spun", height=h, skirt=c, cap_color=cap, metal=.42, rough=.30, flutes=60)
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=26, color=IVORY, color2=IVORY_LO, finish="gloss", bevel=.085,
                    jacks=[[-1, y] for y in JACK_L] + [[1, y] for y in JACK_R], dips=[[89, 249], [253, 413]]),
               dict(id="hidden", rect=list(HID), height=.42, radius=22, color=HID_C, color2=HID_LO, finish="powder", bevel=.07)],
        styles={"green": anodised((40, 156, 76), (52, 172, 88), .23), "blue": anodised((14, 128, 176), (24, 146, 194), .23),
                "green_low": anodised((44, 164, 82), (58, 180, 94), .17), "blue_low": anodised((16, 134, 184), (28, 152, 202), .17)})
    pr = sc.print
    d = pr.d
    # ---- the pedal: names in the ink of their knobs
    for c, (a, b, ink) in enumerate((("DYNAMICS", "ATTACK", GREEN), ("SENSITIVITY", "EQ", GREEN), ("WET", "DRY", BLUE))):
        pr.text((COLS[c], K1Y + NAME_DY), a, MONT, 17.8, ink, track=.5, variation="Bold")
        pr.text((COLS[c], K2Y + NAME_DY), b, MONT, 17.8, ink, track=.5, variation="Bold")
        pr.text((COLS[c], TOG_Y + TOG_NAME_DY), ("RELEASE", "MODE", "PHYSICS")[c], MONT, 17.5, INK, track=.7, variation="Bold")
    pr.text((COLS[1], K1Y + NAME_DY + 16.5), "(RAMP)", MONT, 17.5, GREEN, track=.5, variation="Bold")
    arrow_arc(pr, COLS[0], K1Y, 43, 146, 244, GREEN, 2.2)                                # more squeeze, then sag
    arrow_arc(pr, COLS[0], K1Y, 43, 296, 394, GREEN, 2.2)
    pinch(pr, COLS[0] - 54, K1Y + 24, GREEN)
    sag(pr, COLS[0] + 56, K1Y + 25, GREEN)
    for c in (0, 1):                                                                     # ATTACK - RELEASE, EQ - MODE
        d.line([(COLS[c], K2Y + WIN2_DY + WIN_H / 2 + 3), (COLS[c], TOG_Y - 18)], fill=GREEN, width=2.6, caps=False)
    # the wordmark, its shadow of ink, and the bubbles rising off the z
    im, al, ends = wordmark()
    wx, wy = COLS[1] - im.width / K / 2, WORD_BASE - (im.height - 12) / K
    mask = Image.new("L", pr.im.size, 0)
    mask.paste(al, (int(round(wx * K)), int(round(wy * K))))
    with pr.layer(opacity=.20, blur=2.2) as s:
        s.im.paste(Image.new("RGBA", al.size, (60, 46, 30, 255)), (int(round((wx + 1.6) * K)), int(round((wy + 2.6) * K))), al)
    pr.paste(im, wx, wy)
    pr.raise_mask(mask, 46, 1.6)
    top = WORD_BASE - WORD_XH
    pr.note("scrubz wordmark", (wx, top, wx + im.width / K, WORD_BASE))
    zx = wx + sum(ends[-1]) / 2
    bubble(pr, zx + 21, top + 1, 17.5, record=True)
    for dx, dy, r in ((-5, -9, 6.6), (9, -18, 4.2), (46, -10, 5), (28, -20, 3)):
        bubble(pr, zx + dx, top + dy, r)
    pr.text((COLS[0], FS_CAP_Y), "AUX", MONT, 17.5, INK, track=1.1, variation="Bold")
    pr.text((COLS[2], FS_CAP_Y), "BYPASS", MONT, 17.5, INK, track=1.1, variation="Bold")
    pr.mark(gc_mark, COLS[1], 591, 74, INK)
    hidden(pr, hid_cols)
    # ---- hardware from the live table
    on_face = lambda w: w["cx"] < 500  # noqa: E731
    skin.scene(sc, widgets, SEMI, window=lambda w: (38, 38, 36) if on_face(w) else (17, 18, 19),
               rim=lambda w: (150, 142, 124) if on_face(w) else (104, 106, 106), key=(34, 36, 38))
    return sc


def hidden(pr, cols):
    """The graphite panel: three columns that mirror the pedal's three, what each control is under, and ours."""
    d = pr.d
    cx = HID[0] + HID[2] / 2
    d.rounded_rectangle([HID[0] + 9, HID[1] + 9, HID[0] + HID[2] - 9, HID[1] + HID[3] - 9], radius=15, outline=(150, 150, 146), width=1.2)
    pr.text((cx, 29), "HIDDEN OPTIONS", MONT, 18.5, CREAM, track=5, variation="Bold")
    for c, spec in enumerate(cols):
        x = HCOLS[c]
        for r, y in enumerate(HROW):
            name, _, cap, words = spec["items"][r]
            ours = cap == "ours"
            pr.text((x, y), "OURS" if ours else cap, SEMI, 17.5, OURS if ours else DIM, track=1)
            if words:
                pr.text((x, y + HNAME_DY), name, MONT, 17.5, CREAM, track=.6, variation="Bold")
                for s, t, an in ((-1, words[0], "rm"), (1, words[1], "lm")):
                    pr.text((x + s * (HKNOB / 2 + 5), y + HKN_DY + 11), t, SEMI, 17.5, SOFT, track=.4, anchor=an)
            else:
                pr.text((x, y + HTNAME_DY), name, MONT, 17.5, CREAM, track=.6, variation="Bold")
    dot = (140, 141, 138)
    for x in ((HCOLS[0] + HCOLS[1]) / 2 + 8, (HCOLS[1] + HCOLS[2]) / 2 - 5):
        for y in range(48, 490, 9):
            d.ellipse([x - 1.1, y, x + 1.1, y + 2.2], fill=dot)
    for x in range(HID[0] + 27, HID[0] + HID[2] - 24, 9):
        d.ellipse([x, 497, x + 2.2, 499.2], fill=dot)
    for x, t in zip(HCOLS, ("LEFT SLOT", "BYPASS HELD", "RIGHT SLOT")):
        pr.text((x, 510), t, SEMI, 17.5, SOFT, track=1.4)
    pr.text((cx, 598.5), "LEVEL, RAMP and SC BUS are ours, not on the pedal. SC BUS listens to a DualBank SC Send bus.", SEMI, 17.5, DIM, track=.3)
