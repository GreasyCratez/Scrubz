#!/usr/bin/env python3
"""Scrubz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The first screen is split between the pedal (left, upright, about 470 x 612 px) and its HIDDEN OPTIONS (right).

The face follows the real creative compressor (briefs/Scrubz-ref/photo_front.jpg): a warm off-white enamel box with
rounded die-cast corners, six tall knurled aluminium knobs in two rows of three (four green, two cyan-blue, a white line
pointer across each top), the thin green arc with arrowheads round DYNAMICS and its squeeze / sag marks, bold geometric
labels straight on the enamel, three chrome bat mini toggles on hex nuts (RELEASE, MODE, PHYSICS), the big overlapping
multicolour lowercase wordmark (the overlaps print near-black, like overprinted inks), three LEDs in chrome bezels, the
small preset toggle, two round chrome footswitches, black jacks on the sides and the red dip banks peeking over the top
edge. Our spin, one idea: the crate digger's record scrub. Where the real face says "clean" ours says "scrubz", and a
few soap bubbles rise from the wordmark towards the MODE / PHYSICS gap; the biggest carries faint record grooves, as if
a record were being washed. The maker's mark spot between the footswitches holds our crate icon.

Tabs (function keys; PEDAL has two sub-tabs that show the same screen with different Q-Link banks):
  PEDAL   the face. Q-Link banks in columns: A Dynamics / Attack / Release, B Sensitivity / EQ / Mode,
          C Wet / Dry / Physics, D the footswitch strip Aux / Preset / Engage.
  HIDDEN  (second press of PEDAL) E Gate Release / User Release / Env Type / Level, F Gate Thresh / Env Balance /
          Shifty Mode / Ramp, G Swell In / Swell Out / Spread Route / SC Bus.
  DIPS    the back edge as on the pedal: two red 8-way blocks, CUSTOMIZE (blue) and CONTROL (green).
  MIDI    expression, MIDI channel, the preset save buttons and the maker's CC chart.
  BENT    the circuit-bent compressor board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws value labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Scrubz's seafoam mask and scrubbing-brush mascot)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/ (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Dynamics", "Sensitivity", "Wet", "Attack", "EQ", "Dry", "Release", "Mode", "Physics", "Aux", "Preset",
          "Engage", "Sag Max", "Gate Release", "Gate Thresh", "Swell In", "User Release", "Env Balance", "Swell Out",
          "Env Type", "Shifty Mode", "Spread Route", "Ramp", "Expression", "Exp Active", "SC Bus", "Ramp Dynamics",
          "Ramp Attack", "Ramp EQ", "Ramp Dry", "Ramp Wet", "Bounce", "Sweep", "Polarity", "MISO", "Spread", "Latch",
          "Sidechain", "Noise Gate", "Motion", "Swell Aux", "Dusty", "MIDI Ch", "Save Left", "Save Right",
          "Pump", "Bleed", "Ripple", "Upside", "Starve", "Hiss", "Emphasis", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {}          # filled from build/params.json in main(): every parameter that has a list of choices
BOOLS = ["Aux", "Engage", "Sag Max", "Exp Active", "Ramp Dynamics", "Ramp Attack", "Ramp EQ", "Ramp Dry", "Ramp Wet",
         "Bounce", "MISO", "Spread", "Latch", "Sidechain", "Noise Gate", "Motion", "Swell Aux", "Dusty", "Save Left",
         "Save Right", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette, sampled from the photo: warm off-white enamel, green and cyan-blue anodised knobs, red / green / blue ink
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (238, 234, 224)       # enamel, lit (top left)
BODY_LO = (214, 208, 197)       # enamel, in shade (bottom right)
INK = (40, 38, 36)              # near-black print on the enamel
GREEN_INK = (46, 164, 78)       # the labels of the green knobs
BLUE_INK = (14, 140, 192)       # the labels of the blue knobs
RED_INK = (232, 78, 58)
GREEN_BASE, GREEN_LIT = (52, 176, 84), (98, 214, 120)
BLUE_BASE, BLUE_LIT = (14, 150, 196), (70, 196, 232)
CREAM = (236, 232, 222)         # print on the dark panels
CREAM_DIM = (176, 172, 162)
CREAM_SOFT = (200, 196, 186)
DARK = (22, 22, 24)
HID_TOP, HID_BOT = (50, 52, 54), (32, 34, 36)       # the hidden-options panel: graphite
OUT_TOP, OUT_BOT = (44, 46, 48), (28, 30, 32)       # the MIDI page's cards
BG_TOP, BG_BOT = (26, 26, 28), (11, 11, 13)
DIP_RED = (198, 40, 46)
DIP_RED_HI = (222, 70, 72)
DIP_RED_LO = (138, 22, 28)
GREEN_LED = (70, 230, 110)
RED_LED = (255, 64, 56)
AMBER_LED = (255, 180, 60)
W, HT = 1280, 628
SS = 4

# Face geometry: the left of the screen. Columns at the real panel's thirds, rows in the real order.
FACE_X, FACE_Y, FACE_W, FACE_H = 16, 8, 470, 612
COLS = [96, 251, 406]
KNOB = 66
K1Y, K2Y = 56, 184
PDY1, PDY2 = 39, 29           # knob bottom -> top of the value slot, row 1 (room for "(RAMP)") and row 2
NAME_DY1, NAME_DY2 = 46, 44   # knob centre -> printed name centre
PILL_W, VAL_H = 92, 18
CELL_W = 110
TOG_TOP = 276                 # top of the lever cell (disc + printed legend)
LEV, LEV_H = 44, 66           # lever disc size, lever cell height
QHALF = 72                    # half the width of a Q-Link column frame
COL_TOP = 12
COL_BOT = TOG_TOP + LEV_H + 4
WORD_BASE = 468               # wordmark baseline
WORD_XH = 100                 # wordmark x-height
LED_Y, LEDS = 498, 40
FS_LABEL_Y = 527
PRE_Y, PRE = 546, 44
FS_Y, FS = 579, 74
JACK_L = (282, 400)
JACK_R = (182, 282, 400)
# Hidden options: the right part of the screen. Three columns of four items.
HID_X, HID_W = 506, 766
HCOLS = [634, 889, 1144]
HHALF = 92
HKNOB = 58
HID_TY = [56, 164, 272, 372]  # item tops (caption centre): knob, knob, toggle, knob
HID_PDY = 16
HID_FRAME_TOP, HID_FRAME_BOT = 44, 482
SAVE_Y, SAVE = 550, 64



def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def rotated_text(text, fnt, fill, track=1.5, pad=4, ccw=True):
    """Text rotated 90 degrees (ccw: reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90 if ccw else -90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def glaze(im, shape, box_or_pts, fill, width=0):
    """Composite a translucent ellipse / line / polygon over an RGBA image; returns the new image."""
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    if shape == "ellipse":
        od.ellipse(box_or_pts, fill=fill)
    elif shape == "line":
        od.line(box_or_pts, fill=fill, width=width)
    else:
        od.polygon(box_or_pts, fill=fill)
    return Image.alpha_composite(im, ov)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): brightness swings round the angle (the room reflected in it),
    a lit top-left, fine concentric spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))                         # top-left light
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")





# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, base, lit, frames=127, sweep=300.0):
    """The pedal's anodised-aluminium knob from above, lit from the top left: a knurled skirt (a fine diamond knurl with
    bright ticks on the lit side), a bevel, a smooth spun top with a concentric sheen and a white line pointer from the
    centre across the rim. Height map style: every pixel gets a shade from the light, then a colour from the shade."""
    big = size * SS
    c = big / 2
    R = big * 0.455
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    rn = rr / R
    L = np.cos(ang - math.radians(-135))                       # +1 towards the light (top left)
    # skirt
    n_k = 54
    pat = 0.5 * (np.cos(n_k * ang + 24 * rn) + np.cos(n_k * ang - 24 * rn))
    lit_w = np.clip(L * 0.5 + 0.55, 0, 1.2)
    s_sk = 0.78 + 0.26 * L + 0.17 * pat * (0.55 + 0.45 * lit_w)
    s_sk += 0.34 * np.clip(pat - 0.50, 0, 1) * lit_w                       # bright ticks catch the light
    s_sk -= 0.30 * np.clip((rn - 0.93) / 0.07, 0, 1) * (1.15 - 0.6 * lit_w)    # rolled-off outer edge
    # top face
    t = np.clip(rn / 0.80, 0, 1)
    rng = np.random.default_rng(7)
    rings = rng.normal(0, 1, 2048).astype(np.float32)
    ridx = np.clip((rn * 2000).astype(np.int32), 0, 2047)
    s_top = 1.0 + 0.20 * L * t + 0.11 * np.cos(2 * (ang + math.radians(38))) * t ** 2 + 0.018 * rings[ridx]
    s_top += 0.018 * np.cos(rn * 60)
    bevel = np.clip((rn - 0.725) / 0.075, 0, 1)                           # the chamfer between top and skirt
    s_top += bevel * (0.46 * L - 0.04)
    shade = np.where(rn > 0.80, s_sk, s_top)
    shade = np.where(np.abs(rn - 0.80) < 0.012, 0.50, shade)               # the gap line between top and skirt
    base_a = np.array(base, np.float32)
    lit_a = np.array(lit, np.float32)
    dark_a = base_a * 0.18
    sh = shade[..., None]
    col = np.where(sh < 1.0, dark_a + (base_a - dark_a) * np.clip((sh - 0.2) / 0.8, 0, 1),
                   base_a + (lit_a - base_a) * np.clip((sh - 1.0) / 0.45, 0, 1))
    col += np.clip(sh - 1.45, 0, 1) * 160                                  # specular
    a = np.clip((R - rr) * 1.4, 0, 1) * 255
    body = Image.fromarray(np.concatenate([np.clip(col, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([c - R + big * 0.025, c - R + big * 0.06, c + R + big * 0.045, c + R + big * 0.085],
                                   fill=(30, 24, 16, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(big * 0.03))
    ground = Image.alpha_composite(shadow, body)
    d0 = ImageDraw.Draw(ground)
    d0.ellipse([c - R, c - R, c + R, c + R], outline=tuple(int(v * 0.35) for v in base) + (200,), width=max(1, int(SS * 0.8)))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = ground.copy()
        ux, uy = math.cos(an), math.sin(an)
        px, py = -uy, ux
        half = big * 0.036

        def quad(r0, r1, hw, ox=0.0, oy=0.0):
            return [(c + ux * r0 + px * hw + ox, c + uy * r0 + py * hw + oy), (c + ux * r1 + px * hw + ox, c + uy * r1 + py * hw + oy),
                    (c + ux * r1 - px * hw + ox, c + uy * r1 - py * hw + oy), (c + ux * r0 - px * hw + ox, c + uy * r0 - py * hw + oy)]
        dd = ImageDraw.Draw(im)
        dd.polygon(quad(R * 0.02, R * 0.90, half + SS * 0.9, SS * 0.7, SS * 0.9), fill=tuple(int(v * 0.30) for v in base) + (150,))   # slot shade
        dd.polygon(quad(R * 0.02, R * 0.90, half), fill=(252, 252, 250, 255))                                                    # the white pointer
        dd.line([(c + ux * R * 0.04 + px * half * 0.55, c + uy * R * 0.04 + py * half * 0.55),
                 (c + ux * R * 0.88 + px * half * 0.55, c + uy * R * 0.88 + py * half * 0.55)], fill=(255, 255, 255, 255), width=max(1, SS // 2))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def chrome_ring(big, c, r_out, r_in, base=170, amp=60, rot=-40):
    """A flat chrome ring (washer): the metal disc with its middle left for the next part."""
    im = metal(big, c, c, r_out, base=base, amp=amp, lobes=2, rot=rot, spin=False)
    m = Image.new("L", (big, big), 255)
    ImageDraw.Draw(m).ellipse([c - r_in, c - r_in, c + r_in, c + r_in], fill=0)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m))
    return im


def stomp(size, pressed=False):
    """A round chrome footswitch from above, as on the pedal: a washer, a knurled collar, a dark gap, a polished bezel and a
    brushed, slightly domed cap. (The real pedal's collar is a hex nut; the brief asks for round.)"""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.47 + SS * 2, c - big * 0.47 + SS * 5, c + big * 0.47 + SS * 2, c + big * 0.47 + SS * 5],
                               fill=(40, 32, 20, 130))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.485, base=160, amp=54, lobes=2, rot=-40, spin=False))   # washer
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.485, c - big * 0.485, c + big * 0.485, c + big * 0.485], outline=(96, 94, 92, 255), width=SS)
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.43, base=196, amp=60, lobes=3, rot=-30, spin=False))     # collar
    d = ImageDraw.Draw(im)
    for k in range(72):                                                                                              # its knurl
        a = 2 * math.pi * k / 72
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(40 + 90 * max(0.0, lit))) if k % 2 == 0 else (60, 60, 64, int(60 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * big * 0.395, c + math.sin(a) * big * 0.395), (c + math.cos(a) * big * 0.428, c + math.sin(a) * big * 0.428)],
               fill=col, width=max(1, int(SS * 0.7)))
    d.ellipse([c - big * 0.43, c - big * 0.43, c + big * 0.43, c + big * 0.43], outline=(90, 90, 94, 255), width=SS)
    d.ellipse([c - big * 0.375, c - big * 0.375, c + big * 0.375, c + big * 0.375], fill=(44, 44, 48, 255))          # the gap
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.355, base=158, amp=74, lobes=2, rot=140, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.355, c - big * 0.355, c + big * 0.355, c + big * 0.355], outline=(84, 84, 90, 255), width=SS)
    dy = SS * 2 if pressed else 0
    capr = big * (0.285 if not pressed else 0.27)
    d.ellipse([c - capr - SS * 2, c - capr - SS * 2 + dy, c + capr + SS * 2, c + capr + SS * 2 + dy], fill=(80, 80, 86, 255))
    im = Image.alpha_composite(im, metal(big, c, c + dy, capr, base=216, amp=30, lobes=2, rot=-40, spin=True, seed=3))
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([c - capr * 0.62, c - capr * 0.70 + dy, c + capr * 0.05, c - capr * 0.10 + dy], fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, sheen.filter(ImageFilter.GaussianBlur(capr * 0.12)))
    return downsample(im, size, size)


def lever_strip(w, h, positions, disc, deco=None):
    """A toggle cell: the lever disc at the top, the legend below it (printed into the cell, so a Q-Link frame never
    cuts it). deco(draw, bw, bh) draws the legend at SS x scale."""
    bw, bh = w * SS, h * SS
    base = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    if deco:
        deco(ImageDraw.Draw(base), bw, bh)
    strip = Image.new("RGBA", (w, h * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        tg = toggle_disc(disc * SS, disc * SS / 2, pos)
        im.alpha_composite(tg, (int(bw / 2 - disc * SS / 2), 0))
        strip.paste(downsample(im, w, h), (0, fi * h))
    return strip


def small_lever_strip(size, positions):
    big = size * SS
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        strip.paste(downsample(toggle_disc(big, big / 2, pos), size, size), (0, fi * size))
    return strip



def toggle_disc(big, c, pos, cy=None):
    """Mini toggle from above: knurled ring nut, hex nut, bushing, chrome bat (pos -1 / 0 / 1)."""
    cy = c if cy is None else cy
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.44 + SS * 2, cy - big * 0.44 + SS * 4, c + big * 0.44 + SS * 2, cy + big * 0.44 + SS * 4],
                               fill=(30, 24, 16, 110))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    ring_r = big * 0.44
    im = Image.alpha_composite(im, metal(big, c, cy, ring_r, base=150, amp=45, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    for k in range(64):                                   # the knurl
        a = 2 * math.pi * k / 64
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(50 + 70 * max(0.0, lit))) if k % 2 == 0 else (30, 30, 34, int(80 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * ring_r * 0.78, cy + math.sin(a) * ring_r * 0.78),
                (c + math.cos(a) * ring_r * 0.99, cy + math.sin(a) * ring_r * 0.99)], fill=col, width=max(1, int(SS * 0.9)))
    d.ellipse([c - ring_r, cy - ring_r, c + ring_r, cy + ring_r], outline=(40, 40, 44, 220), width=SS)
    hx = hex_points(c, cy, big * 0.34, 0)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, cy, big * 0.34, base=180, amp=55, lobes=1, rot=-135, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(70, 70, 76, 255))
    im = Image.alpha_composite(im, metal(big, c, cy, big * 0.20, base=170, amp=60, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.12, cy - big * 0.12, c + big * 0.12, cy + big * 0.12], fill=(34, 32, 36, 255))
    tip = (c + pos * big * 0.27, cy)
    if pos:
        for k in range(16, 0, -1):
            t = k / 16
            w_ = big * (0.06 + 0.035 * (1 - t))
            px_ = c + (tip[0] - c) * t
            col = mix((252, 252, 252), (120, 120, 128), 0.2 + 0.55 * (1 - t))
            d.ellipse([px_ - w_, cy - w_, px_ + w_, cy + w_], fill=rgba(col))
    ball = metal(big, tip[0], tip[1], big * (0.095 if pos else 0.125), base=200, amp=50, lobes=1, rot=-135, spin=False)
    im = Image.alpha_composite(im, ball)
    return glaze(im, "ellipse", [tip[0] - big * 0.05, tip[1] - big * 0.065, tip[0] + big * 0.0, tip[1] - big * 0.02], (255, 255, 255, 210))



def led_strip(size, colours):
    """LED: chrome bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 150))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([c - big * 0.34, c - big * 0.30, c + big * 0.38, c + big * 0.40], fill=(0, 0, 0, 140))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 2)))
        im = Image.alpha_composite(im, metal(big, c, c, big * 0.34, base=178, amp=62, lobes=2, rot=-40, spin=False))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.22, c - big * 0.22, c + big * 0.22, c + big * 0.22], fill=(30, 30, 34, 255))
        lens = col if col else (112, 116, 112)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        im = glaze(im, "ellipse", [c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], (255, 255, 255, 150))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pill_button(text, on, w, h, colour, text_on=DARK, sub=None, led=None):
    """A touch button. led = the lamp colour of a latching button: a small LED in a chrome bezel at the left end of the
    pill, lit while the button is engaged and dark while it is off, so its state reads at a glance like the footswitch
    LEDs on the face."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(h, 22) * SS / 2,
                        fill=rgba(colour) if on else (0, 0, 0, 80), outline=rgba(colour), width=int(SS * 1.6))
    tc = rgba(text_on) if on else rgba(colour)
    tx = w * SS / 2
    if led:
        ls = int(h * 0.62)                                        # the LED's frame, like the face LEDs but smaller
        lamp = frame(led_strip(ls, [None, led]), 1 if on else 0, 2).resize((ls * SS, ls * SS), Image.LANCZOS)
        fade = Image.new("L", lamp.size, 0)                       # round off the glow: the strip's square frame clips it
        ImageDraw.Draw(fade).ellipse([ls * SS * 0.06] * 2 + [ls * SS * 0.94] * 2, fill=255)
        fade = fade.filter(ImageFilter.GaussianBlur(ls * SS * 0.06))
        lamp.putalpha(Image.fromarray((np.asarray(lamp.getchannel("A"), np.float32) * np.asarray(fade, np.float32) / 255).astype(np.uint8)))
        lx, ly = int(h * SS * 0.50 - ls * SS / 2 + SS * 2), int((h * SS - ls * SS) / 2)
        big.alpha_composite(lamp, (lx, ly))
        tx = (lx + ls * SS + w * SS - SS * 6) / 2                 # the text centred in the room right of the LED
    if sub:
        tracked(d, (tx, h * SS * 0.40), text, mont(int(h * SS * 0.42), "Bold"), tc, track=SS)
        tracked(d, (tx, h * SS * 0.76), sub, font(FONT_SEMI, 15 * SS), tc, track=SS * 1.2)
    else:
        tracked(d, (tx, h * SS / 2), text, font(FONT_SEMI, int(min(h * 0.46, 19) * SS)), tc, track=SS * 1.2)
    return downsample(big, w, h)


def round_button(size, label, on, colour=CREAM, fpx=17):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 130))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else (26, 25, 24, 255),
              outline=rgba(colour), width=int(SS * 2.2))
    tracked(d, (c, c), label, font(FONT_SEMI, int(fpx * SS)), rgba(DARK) if on else rgba(colour), track=SS * 0.6)
    return downsample(im, size, size)



def dip_switch(down, w, h):
    """One slot of a red dip bank, as on the back edge: a dark recess with a white slider (up or down)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(96, 14, 18, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if down else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(50, 6, 8, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(246, 244, 242, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(196, 192, 192, 255), width=SS)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# The wordmark: "scrubz", huge, lowercase, very condensed and heavy (Archivo Black squeezed tall and narrow), letters in
# green, red and blue, each overlapping the next; where two letters overlap the overlap prints near-black, like
# overprinted inks. The 'b' ascender rises like the real logo's tall 'l'.
# ------------------------------------------------------------------------------------------------------------------
WORD = "scrubz"
WORD_COLS = [GREEN_INK, RED_INK, BLUE_INK, GREEN_INK, RED_INK, BLUE_INK]
WORD_SQUEEZE = 0.40          # horizontal squeeze of the heavy face
WORD_OVERLAP = 0.13          # how much of a letter the next one covers
WORD_FATTEN = 1              # px (at 1x) added to every stroke after the squeeze: the stems stay heavy
INK_BLACK = (26, 24, 24)


def wordmark_layout(xh=WORD_XH):
    """Returns (letter masks as float arrays on one canvas, canvas size, positions of the letters' left edges)."""
    K3 = 3
    f = ImageFont.truetype(FONT_ARCHIVO, 600)
    glyphs = {}
    for ch in sorted(set(WORD)):
        m = Image.new("L", (900, 900), 0)
        ImageDraw.Draw(m).text((100, 700), ch, font=f, fill=255, anchor="ls")
        bb_ = m.getbbox()
        glyphs[ch] = (m.crop(bb_), 700 - bb_[3])           # mask, the gap between the baseline and the glyph's bottom
    ref_h = glyphs["u"][0].height
    sv = xh * K3 / ref_h
    items, x = [], 0.0
    tallest = 0
    for ch in WORD:
        g, below = glyphs[ch]
        gw, gh = max(1, int(round(g.width * sv * WORD_SQUEEZE))), max(1, int(round(g.height * sv)))
        gi = g.resize((gw, gh), Image.LANCZOS)
        if WORD_FATTEN:
            gi = gi.filter(ImageFilter.MaxFilter(2 * int(round(WORD_FATTEN * K3 / 2)) + 1))
        if ch == "b":                                       # the ascender rises like the real logo's tall 'l'
            top_h = gi.height - int(xh * K3)
            if top_h > 0:
                top = gi.crop((0, 0, gi.width, top_h)).resize((gi.width, int(xh * K3 * 0.22)), Image.LANCZOS)
                nb = Image.new("L", (gi.width, top.height + gi.height - top_h), 0)
                nb.paste(top, (0, 0))
                nb.paste(gi.crop((0, top_h, gi.width, gi.height)), (0, top.height))
                gi, gh = nb, nb.height
        items.append((gi, x, int(round(below * sv))))
        x += gw * (1 - WORD_OVERLAP)
        tallest = max(tallest, gh)
    total_w = int(x + items[-1][0].width * WORD_OVERLAP) + 8 * K3
    pad = 6 * K3
    cw, ch_ = total_w + 2 * pad, tallest + 2 * pad + 6 * K3
    base_y = pad + tallest                                  # baseline row of the canvas
    masks = []
    for gi, gx, below in items:
        cv = Image.new("L", (cw, ch_), 0)
        cv.paste(gi, (int(gx) + pad, base_y - below - gi.height))
        masks.append(cv)
    return masks, (cw, ch_), K3


def wordmark_image(xh=WORD_XH):
    """The overprinted wordmark as an RGBA image at 1x."""
    masks, (cw, ch_), K3 = wordmark_layout(xh)
    al = [np.asarray(m, np.float32) / 255.0 for m in masks]
    tot = np.sum(al, axis=0)
    col = np.zeros((ch_, cw, 3), np.float32)
    for a_, c_ in zip(al, WORD_COLS):
        col += a_[..., None] * np.array(c_, np.float32)
    col /= np.maximum(tot, 1e-4)[..., None]
    ov = np.zeros_like(tot)
    for i in range(len(al) - 1):
        ov += al[i] * al[i + 1]
    ov = np.clip(ov * 1.6, 0, 1)[..., None]
    rgb = col * (1 - ov) + np.array(INK_BLACK, np.float32) * ov
    a = np.clip(tot, 0, 1) * 255
    big = Image.fromarray(np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    bb_ = big.getbbox()
    big = big.crop(bb_)
    return downsample(big, max(1, big.width // K3), max(1, big.height // K3)), [(m.getbbox()[0] - bb_[0]) // K3 for m in masks], \
        [(m.getbbox()[2] - bb_[0]) // K3 for m in masks]


def enclosure(im, x0, y0, w, h, top, bot, radius=24, grain=True, seed=1, edge=(150, 144, 134, 235), hl=(255, 255, 255, 120),
              shadow=170, noise=1.1):
    """Rounded die-cast box: soft drop shadow, satin enamel (very fine grain), a faint top-left edge light."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 4, y0 + 7, x0 + w + 4, y0 + h + 7], radius=radius, fill=(0, 0, 0, shadow))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    body = np.array(linear(w, h, top, bot, 62), np.float32)
    if grain:
        rng = np.random.default_rng(seed)
        n = rng.normal(0, noise, (h, w)).astype(np.float32)
        body += n[..., None]
    body_im = Image.fromarray(np.clip(body + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body_im, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=edge, width=2)
    hlim = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hlim).rounded_rectangle([x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3], radius=radius - 2, outline=hl, width=2)
    hm = Image.new("L", im.size, 0)
    ImageDraw.Draw(hm).polygon([(x0, y0), (x0 + w * 0.8, y0), (x0, y0 + h * 0.6)], fill=255)
    hlim.putalpha(ImageChops.multiply(hlim.getchannel("A"), hm.filter(ImageFilter.GaussianBlur(40))))
    im.alpha_composite(hlim)
    return m


def side_jack(im, x, y, left, h=46):
    """A jack on the box side, seen edge-on as in the photo: a black rubbery block standing out past the edge, a
    sliver of chrome at the nut."""
    w = 13
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:h * SS, 0:w * SS].astype(np.float32)
    u = xx / (w * SS) if left else 1 - xx / (w * SS)          # 0 at the outer face
    b = 20 + 30 * np.sin(np.clip(u, 0, 1) * math.pi * 0.8) + 16 * np.cos((yy / (h * SS) - 0.2) * math.pi)
    arr = np.clip(np.stack([b, b, b * 1.04], -1), 0, 255)
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=4 * SS, fill=255)
    big = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    big.putalpha(m)
    bd = ImageDraw.Draw(big)
    bd.line([(3 * SS, SS), (w * SS - 3 * SS, SS)] if True else [], fill=(120, 120, 126, 200), width=SS)
    nut = downsample(big, w, h)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    x0 = x - w + 5 if left else x - 5
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 2, y - h // 2 + 4, x0 + w + 2, y + h // 2 + 4], radius=3, fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(nut, (x0, y - h // 2))


def crate_mark(d, cx, cy, s, col, fill=None):
    """Our record crate: an open slatted box seen from the front, a record peeking out."""
    w, h = 26 * s, 17 * s
    d.ellipse([cx - 9 * s, cy - h / 2 - 9 * s, cx + 9 * s, cy - h / 2 + 9 * s], outline=rgba(col), width=max(1, int(1.6 * s)))
    d.ellipse([cx - 2.4 * s, cy - h / 2 - 2.4 * s, cx + 2.4 * s, cy - h / 2 + 2.4 * s], fill=rgba(col))
    d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=rgba(fill or BODY_HI), outline=rgba(col), width=max(1, int(1.8 * s)))
    for k in (-1, 1):
        d.line([(cx + k * w / 6, cy - h / 2), (cx + k * w / 6, cy + h / 2)], fill=rgba(col), width=max(1, int(1.4 * s)))
    d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=rgba(col), width=max(1, int(1.2 * s)))


def arrow_arc(ov, cx, cy, r, a0, a1, col, width, k=SS):
    """A thin arc (screen angles in degrees, y down, increasing = clockwise) with an arrowhead at a1, on a k x overlay."""
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / 60)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / 60)))
           for i in range(61)]
    od = ImageDraw.Draw(ov)
    od.line([(x * k, y * k) for x, y in pts], fill=rgba(col), width=int(width * k), joint="curve")
    ex, ey = pts[-1]
    tx, ty = -math.sin(math.radians(a1)), math.cos(math.radians(a1))          # clockwise tangent
    nx, ny = -ty, tx
    hl, hw = 6.5, 3.3
    od.polygon([((ex + tx * 2.2) * k, (ey + ty * 2.2) * k),
                ((ex - tx * hl + nx * hw) * k, (ey - ty * hl + ny * hw) * k),
                ((ex - tx * hl - nx * hw) * k, (ey - ty * hl - ny * hw) * k)], fill=rgba(col))


def pinch_mark(ov, cx, cy, col, width=1.7, k=SS):
    """The squeeze mark: two curves pinching towards each other (compression)."""
    od = ImageDraw.Draw(ov)
    for sgn in (-1, 1):
        pts = [(cx - 7 + 14 * i / 20, cy + sgn * (6.0 - 5.0 * math.sin(math.pi * i / 20))) for i in range(21)]
        od.line([(x * k, y * k) for x, y in pts], fill=rgba(col), width=int(width * k), joint="curve")


def sag_mark(ov, cx, cy, col, width=1.7, k=SS):
    """The sag mark: a U with a tail (the gain drooping)."""
    od = ImageDraw.Draw(ov)
    pts = [(cx - 8, cy - 5), (cx - 4, cy - 5)] + [(cx - 4 + 8 * (1 - math.cos(math.pi * i / 20)) / 2, cy - 5 + 10 * math.sin(math.pi * i / 20))
                                                  for i in range(21)] + [(cx + 4, cy - 5), (cx + 9, cy - 5)]
    od.line([(x * k, y * k) for x, y in pts], fill=rgba(col), width=int(width * k), joint="curve")


def soap_bubble(ov, cx, cy, r, k=SS, grooves=False):
    """A soap bubble: a thin tinted rim, a faint film, two glints. The big one carries record grooves and a tiny label."""
    od = ImageDraw.Draw(ov)
    od.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=(210, 232, 244, 70))
    if grooves:
        for gr in (0.84, 0.72, 0.60, 0.49):
            od.ellipse([(cx - r * gr) * k, (cy - r * gr) * k, (cx + r * gr) * k, (cy + r * gr) * k], outline=(60, 110, 140, 70),
                       width=max(1, int(0.8 * k)))
        lr = r * 0.30
        od.ellipse([(cx - lr) * k, (cy - lr) * k, (cx + lr) * k, (cy + lr) * k], fill=(232, 78, 58, 150))
        od.ellipse([(cx - lr * 0.22) * k, (cy - lr * 0.22) * k, (cx + lr * 0.22) * k, (cy + lr * 0.22) * k], fill=(236, 232, 222, 230))
    od.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], outline=(90, 150, 180, 190), width=max(1, int(1.1 * k)))
    od.arc([(cx - r * 0.78) * k, (cy - r * 0.78) * k, (cx + r * 0.78) * k, (cy + r * 0.78) * k], 200, 255, fill=(255, 255, 255, 235),
           width=max(1, int(1.6 * k)))
    od.arc([(cx - r * 0.78) * k, (cy - r * 0.78) * k, (cx + r * 0.78) * k, (cy + r * 0.78) * k], 20, 50, fill=(255, 190, 170, 150),
           width=max(1, int(1.2 * k)))


def draw_face(im):
    x0, y0, w, h = FACE_X, FACE_Y, FACE_W, FACE_H
    cx = x0 + w / 2
    # the red dip banks peeking over the top edge (two bars, as in the photo), and the jacks on the sides
    d = ImageDraw.Draw(im, "RGBA")
    for xx in (cx - 164, cx + 2):
        d.rounded_rectangle([xx, y0 - 7, xx + 162, y0 + 8], radius=3, fill=rgba(DIP_RED))
        d.line([(xx + 4, y0 - 6), (xx + 158, y0 - 6)], fill=rgba(DIP_RED_HI), width=1)
        for k in range(8):                                   # the eight switches, seen end-on
            sx = xx + 10 + k * 18
            d.rectangle([sx, y0 - 3, sx + 9, y0 + 2], fill=rgba(DIP_RED_LO))
    enclosure(im, x0, y0, w, h, BODY_HI, BODY_LO, radius=20, seed=11)
    for jy in JACK_L:
        side_jack(im, x0, jy, True)
    for k, jy in enumerate(JACK_R):
        side_jack(im, x0 + w, jy, False, h=30 if k == 0 else 46)
    d = ImageDraw.Draw(im, "RGBA")
    # knob names, one ink per kind
    lab = mont(16, "SemiBold")
    rows = ((("DYNAMICS", GREEN_INK), ("SENSITIVITY", GREEN_INK), ("WET", BLUE_INK)),
            (("ATTACK", GREEN_INK), ("EQ", GREEN_INK), ("DRY", BLUE_INK)))
    for r, (ky, ndy) in enumerate(((K1Y, NAME_DY1), (K2Y, NAME_DY2))):
        for col, (name, ink) in enumerate(rows[r]):
            tracked(d, (COLS[col], ky + ndy), name, lab, rgba(ink), track=0.7)
    tracked(d, (COLS[1], K1Y + NAME_DY1 + 15), "(RAMP)", mont(15, "Bold"), rgba(GREEN_INK), track=0.7)
    # the DYNAMICS legend: two thin green arcs with arrowheads, the pinch and sag marks at their feet
    ov = Image.new("RGBA", (W * SS, 200 * SS), (0, 0, 0, 0))
    ar = KNOB / 2 + 9
    arrow_arc(ov, COLS[0], K1Y, ar, 146, 264, GREEN_INK, 1.6)
    arrow_arc(ov, COLS[0], K1Y, ar, 276, 394, GREEN_INK, 1.6)
    pinch_mark(ov, COLS[0] - 62, K1Y + NAME_DY1 - 1, GREEN_INK)
    sag_mark(ov, COLS[0] + 62, K1Y + NAME_DY1 - 1, GREEN_INK)
    im.alpha_composite(downsample(ov, W, 200))
    d = ImageDraw.Draw(im, "RGBA")
    # thin green lines from ATTACK and EQ down to the RELEASE and MODE toggles
    for col in (0, 1):
        d.line([(COLS[col], K2Y + KNOB // 2 + PDY2 + VAL_H + 1), (COLS[col], TOG_TOP - 2)], fill=rgba(GREEN_INK), width=2)
    # jack labels read along the edges, tiny, as the real pedal has none: left out on purpose
    # the wordmark, with the bubbles rising off it
    wm, lefts, rights = wordmark_image()
    wx = int(cx - wm.width / 2)
    wy = int(WORD_BASE - wm.height + 3)
    im.alpha_composite(wm, (wx, wy))
    ov = Image.new("RGBA", (W * SS, HT * SS), (0, 0, 0, 0))
    zx = wx + (lefts[-1] + rights[-1]) / 2
    bx = wx + (lefts[4] + rights[4]) / 2
    by = wy + 18                                     # the bubbles rise off the 'z', clear of the 'b' ascender
    soap_bubble(ov, zx + 20, by + 2, 15.5, grooves=True)
    soap_bubble(ov, zx - 4, by - 9, 6.0)
    soap_bubble(ov, zx + 10, by - 16, 3.6)
    soap_bubble(ov, zx + 46, by - 12, 4.4)
    soap_bubble(ov, zx + 36, by - 20, 2.8)
    im.alpha_composite(downsample(ov, W, HT))
    d = ImageDraw.Draw(im, "RGBA")
    # footswitch captions and the maker's mark
    cf = mont(16, "Bold")
    tracked(d, (COLS[0], FS_LABEL_Y), "AUX", cf, rgba(INK), track=1.2)
    tracked(d, (COLS[2], FS_LABEL_Y), "BYPASS", cf, rgba(INK), track=1.2)
    crate_mark(d, COLS[1], FS_Y + 10, 0.86, INK)
    tracked(d, (COLS[1], FS_Y + 31), "GREASYCRATEZ", font(FONT_SEMI, 15), rgba(INK, 235), track=1.6)


# Hidden options: what the pedal keeps out of sight (its hidden menu) and what we added
#   column: (names, params, captions, range words, caps colour)
HID_COLS = [
    dict(ink=GREEN_INK, base=GREEN_BASE, lit=GREEN_LIT, strip="knob_hg.png",
         items=[("GATE RELEASE", "Gate Release", "under DYNAMICS", ("SLOWER", "FASTER")),
                ("USER RELEASE", "User Release", "under ATTACK", ("50 ms", "1.5 s")),
                ("ENV TYPE", "Env Type", "under RELEASE", None),
                ("LEVEL", "Level", "ours", ("OFF", "+4 dB"))]),
    dict(ink=GREEN_INK, base=GREEN_BASE, lit=GREEN_LIT, strip="knob_hg.png",
         items=[("GATE THRESH", "Gate Thresh", "under SENSITIVITY", ("LOWER", "HIGHER")),
                ("ENV BALANCE", "Env Balance", "under EQ", ("MORE", "LESS")),
                ("SHIFTY MODE", "Shifty Mode", "under MODE", None),
                ("RAMP", "Ramp", "ours", ("SLOW", "FAST"))]),
    dict(ink=BLUE_INK, base=BLUE_BASE, lit=BLUE_LIT, strip="knob_hb.png",
         items=[("SWELL IN", "Swell In", "under WET", ("100 ms", "4 s")),
                ("SWELL OUT", "Swell Out", "under DRY", ("100 ms", "4 s")),
                ("SPREAD ROUTE", "Spread Route", "under PHYSICS", None),
                ("SC BUS", "SC Bus", "ours", ("SC 1", "SC 4"))]),
]
HID_LEV_H = 84
HID_LEGEND = {"Env Type": ("ANALOG", "COMBO", "ADAPTIVE"), "Shifty Mode": ("ASR", "ENV"), "Spread Route": ("EQ", "BOTH", "VOL")}
HID_LEV_STRIP = {"Env Type": "lev_envtype.png", "Shifty Mode": "lev_shifty.png", "Spread Route": "lev_spread.png"}
OUR_TAG = (232, 228, 160)


def hidden_panel(im):
    """The right part: graphite, a faint cream edge, three columns that mirror the pedal's three columns."""
    x0, y0, w, h = HID_X, FACE_Y, HID_W, FACE_H
    enclosure(im, x0, y0, w, h, HID_TOP, HID_BOT, radius=20, seed=23, edge=(18, 18, 20, 255), hl=(255, 255, 255, 40),
              shadow=190, noise=1.6)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0 + 8, y0 + 8, x0 + w - 9, y0 + h - 9], radius=14, outline=rgba(CREAM, 70), width=1)
    tracked(d, (x0 + w / 2, 30), "HIDDEN OPTIONS", mont(18, "Bold"), rgba(CREAM), track=5.0)
    lab = mont(16, "Bold")
    note = font(FONT_SEMI, 15)
    for col, spec in enumerate(HID_COLS):
        cx = HCOLS[col]
        for item, ty in enumerate(HID_TY):
            name, param, cap, ends = spec["items"][item]
            under = cap.startswith("under")
            tracked(d, (cx, ty), cap if under else "OURS", note, rgba(CREAM_DIM if under else OUR_TAG), track=1.2)
            if ends:                                                 # a knob: its name, and what the two ends of the travel do
                ky = ty + 8 + HKNOB // 2
                tracked(d, (cx, ty + 73), name, lab, rgba(spec["ink"] if False else CREAM), track=0.8)
                for sgn, word, anc in ((-1, ends[0], "rm"), (1, ends[1], "lm")):
                    tracked(d, (cx + sgn * (HKNOB / 2 + 3), ky + 16), word, note, rgba(CREAM_SOFT), track=0.5, anchor=anc)
    for dx in ((HCOLS[0] + HCOLS[1]) // 2, (HCOLS[1] + HCOLS[2]) // 2):          # dotted dividers
        for yy in range(50, 480, 9):
            d.ellipse([dx - 1, yy, dx + 1, yy + 2], fill=rgba(CREAM, 70))
    for xx in range(x0 + 26, x0 + w - 24, 9):
        d.ellipse([xx, 494, xx + 2, 496], fill=rgba(CREAM, 70))
    tracked(d, (HCOLS[0], SAVE_Y - SAVE // 2 - 14), "LEFT SLOT", note, rgba(CREAM_SOFT), track=1.6)
    tracked(d, (HCOLS[2], SAVE_Y - SAVE // 2 - 14), "RIGHT SLOT", note, rgba(CREAM_SOFT), track=1.6)
    tracked(d, (HCOLS[1], SAVE_Y - SAVE // 2 - 14), "BYPASS HELD", note, rgba(CREAM_SOFT), track=1.6)
    tracked(d, (x0 + w / 2, 603), "LEVEL, RAMP and SC BUS are ours, not on the pedal. SC BUS listens to a DualBank SC Send bus.",
            font(FONT_MED, 15), rgba(CREAM_DIM), track=0.5)


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_face(im)
    hidden_panel(im)
    return im


# --- DIPS: the back edge, as in the photo ---------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 46, 96, 56
DIP_Y = 158
BLOCK_W = 8 * DIP_PITCH + 18
BLOCK_X = [(W - 2 * BLOCK_W - 44) // 2, (W - 2 * BLOCK_W - 44) // 2 + BLOCK_W + 44]
# (bank title, ink, params left to right, labels). Seen from behind: the left block is CUSTOMIZE (switches 8..1), the
# right block CONTROL. A slider DOWN is ON (value 1), as on the pedal.
DIP_BANKS = [
    ("CUSTOMIZE", BLUE_INK, ["Dusty", "Swell Aux", "Motion", "Noise Gate", "Sidechain", "Latch", "Spread", "MISO"],
     ["DUSTY", "SWELL AUX", "MOTION", "NOISE GATE", "SIDECHAIN", "LATCH", "SPREAD", "MISO"]),
    ("CONTROL", GREEN_INK, ["Polarity", "Sweep", "Bounce", "Ramp Wet", "Ramp Dry", "Ramp EQ", "Ramp Attack", "Ramp Dynamics"],
     ["POLARITY", "SWEEP", "BOUNCE", "WET", "DRY", "EQ", "ATTACK", "DYNAMICS"]),
]
PANEL_X, PANEL_Y, PANEL_W, PANEL_H = 60, 10, 1160, 322


def dip_x(bank, k):
    return BLOCK_X[bank] + 9 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("DUSTY", "The limiter becomes a crumbly overdrive; SENSITIVITY sets how hard"),
    ("SWELL AUX", "AUX triggers one swell per press (SWELL IN / OUT set its shape)"),
    ("MOTION", "Compression swings while you play: DYNAMICS depth, ATTACK rate"),
    ("NOISE GATE", "A gate on the input; its threshold and release are in HIDDEN"),
    ("SIDECHAIN", "The compressor listens to the SC BUS instead of its own input"),
    ("LATCH", "Saved with the preset; does nothing on a touch screen (the pedals latch)"),
    ("SPREAD", "Stereo motion, the left and right sides move independently"),
    ("MISO", "Mono in, stereo out"),
    ("POLARITY", "Forward: the ramp or bounce rises.  Reverse: it falls"),
    ("SWEEP", "Bottom: 0 .. knob.  Top: knob .. full"),
    ("BOUNCE", "Ramps back and forth instead of once"),
    ("WET", "The WET knob ramps, bounces or follows the expression pedal"),
    ("DRY", "The DRY knob ramps, bounces or follows expression"),
    ("EQ", "The EQ knob ramps, bounces or follows expression"),
    ("ATTACK", "The ATTACK knob ramps, bounces or follows expression"),
    ("DYNAMICS", "The DYNAMICS knob ramps, bounces or follows expression"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, PANEL_X, PANEL_Y, PANEL_W, PANEL_H, BODY_HI, BODY_LO, radius=22, seed=31)
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 19)
    for b, (bank, ink, _, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([bx + 3, DIP_Y - 24 + 6, bx + BLOCK_W + 3, DIP_Y + DIP_H + 30 + 6], radius=6, fill=(60, 10, 10, 140))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        body = linear(BLOCK_W, DIP_H + 54, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=6, fill=255)
        im.paste(body, (bx, DIP_Y - 24), m)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([bx, DIP_Y - 24, bx + BLOCK_W - 1, DIP_Y + DIP_H + 29], radius=6, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            tracked(d, (x + DIP_W / 2, DIP_Y - 12), str(8 - k), font(FONT_SEMI, 15), (255, 226, 220, 235), track=0)
            t = rotated_text(legends[k], lab, rgba(ink), track=1.2)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 36 - t.height))
        d = ImageDraw.Draw(im, "RGBA")
        d.text((bx + BLOCK_W - 12, DIP_Y + DIP_H + 17), "ON", font=font(FONT_SEMI, 14), fill=(255, 226, 220, 235), anchor="rm")
        # OFF over ON at the outer side, as printed on the back
        sx = bx - 40 if b == 0 else bx + BLOCK_W + 40
        tracked(d, (sx, DIP_Y + 22), "OFF", font(FONT_SEMI, 17), rgba(ink), track=1)
        tracked(d, (sx, DIP_Y + DIP_H - 22), "ON", font(FONT_SEMI, 17), rgba(ink), track=1)
        # the underline and the bank's name, as printed
        ly = DIP_Y + DIP_H + 46
        lx0 = bx + 2 if b == 0 else dip_x(1, 2) - 6
        d.line([(lx0, ly), (bx + BLOCK_W - 2, ly)], fill=rgba(ink), width=2)
        tracked(d, ((lx0 + bx + BLOCK_W) / 2, ly + 17), bank, mont(16, "ExtraBold"), rgba(ink), track=2.2)
    # T B and R F, rotated, under SWEEP and POLARITY (as printed: top letter = up position)
    for k, txt in ((1, "T  B"), (0, "R  F")):
        t = rotated_text(txt, font(FONT_SEMI, 17), rgba(GREEN_INK), track=1.0, pad=2)
        im.alpha_composite(t, (int(dip_x(1, k) + DIP_W / 2 - t.width / 2), DIP_Y + DIP_H + 38))
    # one plain line per dip
    nf, kf = font(FONT_MED, 16), font(FONT_SEMI, 16)
    y0 = PANEL_Y + PANEL_H + 20
    d = ImageDraw.Draw(im, "RGBA")
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 8, i % 8
        x = 40 + col * 636
        y = y0 + row * 32
        ink = BLUE_INK if col == 0 else GREEN_INK
        d.text((x, y), k, font=kf, fill=rgba(mix(ink, (255, 255, 255), 0.25)))
        d.text((x + 116, y), txt, font=nf, fill=rgba(CREAM, 235))
    return im


# --- MIDI -----------------------------------------------------------------------------------------------------------
MIDI_KNOB_X = 130
MIDI_KY = (74, 218)             # EXPRESSION, MIDI CH (the Q-Link column)
MIDI_PDY = 30
MIDI_CC = [("14", "DYNAMICS"), ("15", "SENSITIVITY"), ("16", "WET"), ("17", "ATTACK"), ("18", "EQ"), ("19", "DRY"),
           ("20", "RAMP SPEED"), ("21", "RELEASE  1 fast  2 user  3 slow"), ("22", "MODE  1 shifty  2 manual  3 mod"),
           ("23", "PHYSICS  1 wobbly  2 off  3 twitchy"), ("24", "GATE RELEASE"), ("25", "GATE SENS"), ("26", "SWELL IN"),
           ("27", "USER RELEASE"), ("28", "BALANCE"), ("29", "SWELL OUT"), ("31", "ENVELOPE"), ("32", "SHIFTY MODE"),
           ("33", "SPREAD ROUTING"), ("61-68", "LEFT DIPS"), ("71-78", "RIGHT DIPS"), ("100", "EXPRESSION"),
           ("102", "BYPASS"), ("103", "SWELL (AUX)"), ("104", "HIDDEN MENU"), ("106", "DYNAMICS MAX")]


def draw_midi_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, 12, 8, 388, HT - 16, OUT_TOP, OUT_BOT, radius=18, seed=6, edge=(14, 14, 16, 255), hl=(255, 255, 255, 36), shadow=190, noise=1.4)
    enclosure(im, 416, 8, 852, HT - 16, OUT_TOP, OUT_BOT, radius=18, seed=7, edge=(14, 14, 16, 255), hl=(255, 255, 255, 36), shadow=190, noise=1.4)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([20, 16, 391, HT - 25], radius=13, outline=rgba(CREAM, 60), width=1)
    d.rounded_rectangle([424, 16, 1259, HT - 25], radius=13, outline=rgba(CREAM, 60), width=1)
    lab = mont(16, "Bold")
    for ky, n in zip(MIDI_KY, ("EXPRESSION", "MIDI CH")):
        tracked(d, (MIDI_KNOB_X, ky + KNOB // 2 + 14), n, lab, rgba(CREAM), track=1.0)
    cap = font(FONT_SEMI, 15)
    tracked(d, (300, 62), "EXP PEDAL", cap, rgba(CREAM_SOFT), track=1.6)
    tracked(d, (206, 330), "PRESET SLOTS", cap, rgba(CREAM_SOFT), track=1.6)
    notes = ["EXP ON: EXPRESSION moves every knob whose",
             "CONTROL dip is on.",
             "SAVE stores the settings in the LEFT or RIGHT",
             "slot of the preset toggle; the toggle recalls them.",
             "The MPC gives effects no MIDI, so inside the MPC",
             "the chart is labels. Automate the parameters."]
    for i, t in enumerate(notes):
        d.text((34, 428 + i * 22), t, font=font(FONT_MED, 15), fill=rgba(CREAM, 225))
    crate_mark(d, 300, 215, 1.5, CREAM_SOFT, fill=OUT_TOP)
    tracked(d, (842, 38), "THE MAKER'S CC CHART", mont(17, "Bold"), rgba(CREAM), track=3)
    cf, nf = font(FONT_SEMI, 16), font(FONT_MED, 15)
    per = 9
    for i, (c, n) in enumerate(MIDI_CC):
        col, row = i // per, i % per
        x = 440 + col * 290
        y = 74 + row * 60
        d.rounded_rectangle([x, y, x + 58, y + 28], radius=7, fill=rgba(CREAM))
        tracked(d, (x + 29, y + 14), c, cf, rgba(DARK), track=0.4)
        d.text((x + 66, y + 14), n, font=nf, fill=rgba(CREAM, 235), anchor="lm")
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def face_widgets(hidden=True):
    """PEDAL tab (both sub-tabs show the same screen)."""
    wg = []
    face_knobs = (("Dynamics", "Attack"), ("Sensitivity", "EQ"), ("Wet", "Dry"))
    for col in range(3):
        strip = "knob_b.png" if col == 2 else "knob_g.png"
        for r, ky in enumerate((K1Y, K2Y)):
            wg.append(dict(kind="knob", param=face_knobs[col][r], cx=COLS[col], cy=ky, size=KNOB, strip=strip,
                           pdy=PDY1 if r == 0 else PDY2, vtag="d"))
    for col, (p, strip) in enumerate((("Release", "lev_release.png"), ("Mode", "lev_mode.png"), ("Physics", "lev_physics.png"))):
        wg.append(dict(kind="lever", param=p, cx=COLS[col], top=TOG_TOP, w=CELL_W, h=LEV_H, strip=strip, frames=3))
    wg.append(dict(kind="lever", param="Preset", cx=COLS[1], top=PRE_Y - PRE // 2, w=PRE, h=PRE, strip="lev_preset.png", frames=3))
    wg.append(dict(kind="led", param="Aux", cx=COLS[0], cy=LED_Y, size=LEDS, strip="led_green.png", frames=2))
    wg.append(dict(kind="led", param="Preset", cx=COLS[1], cy=LED_Y, size=LEDS, strip="led_preset.png", frames=3))
    wg.append(dict(kind="led", param="Engage", cx=COLS[2], cy=LED_Y, size=LEDS, strip="led_red.png", frames=2))
    wg.append(dict(kind="stomp", param="Aux", cx=COLS[0], cy=FS_Y, size=FS))
    wg.append(dict(kind="stomp", param="Engage", cx=COLS[2], cy=FS_Y, size=FS))
    if hidden:
        for col, spec in enumerate(HID_COLS):
            for item, ty in enumerate(HID_TY):
                name, param, cap, ends = spec["items"][item]
                if ends:
                    wg.append(dict(kind="knob", param=param, cx=HCOLS[col], cy=ty + 8 + HKNOB // 2, size=HKNOB, strip=spec["strip"],
                                   pdy=HID_PDY, vtag="l"))
                else:
                    wg.append(dict(kind="lever", param=param, cx=HCOLS[col], top=ty + 8, w=CELL_W + 66, h=HID_LEV_H,
                                   strip=HID_LEV_STRIP[param], frames=len(HID_LEGEND[param])))
        wg.append(dict(kind="button", param="Save Left", cx=HCOLS[0], cy=SAVE_Y, size=SAVE, on="btn_savel_on.png", off="btn_savel_off.png"))
        wg.append(dict(kind="button", param="Save Right", cx=HCOLS[2], cy=SAVE_Y, size=SAVE, on="btn_saver_on.png", off="btn_saver_off.png"))
        wg.append(dict(kind="pill", param="Sag Max", idx=1, n=1, x=HCOLS[1] - 72, y=SAVE_Y - 22, w=144, h=44, img="pill_sag", text="SAG MAX",
                       led=RED_LED))
    return wg


def dips_widgets():
    wg = []
    for b, (_, _, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H))
    return wg


def midi_widgets():
    wg = []
    for ky, p in zip(MIDI_KY, ("Expression", "MIDI Ch")):
        wg.append(dict(kind="knob", param=p, cx=MIDI_KNOB_X, cy=ky, size=KNOB, strip="knob_g.png", pdy=MIDI_PDY, vtag="l"))
    wg.append(dict(kind="pill", param="Exp Active", idx=1, n=1, x=240, y=92, w=124, h=40, img="pill_exp", text="EXP ON", led=GREEN_LED))
    wg.append(dict(kind="pill", param="Save Left", idx=1, n=1, x=66, y=350, w=120, h=44, img="pill_savel", text="SAVE L"))
    wg.append(dict(kind="pill", param="Save Right", idx=1, n=1, x=226, y=350, w=120, h=44, img="pill_saver", text="SAVE R"))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def vcolour(tag):
    return INK if tag == "d" else CREAM


def knob_cell_name(wd):
    return "knob_%s_%d_%d_%s" % (wd["strip"].split(".")[0], wd["size"], wd["pdy"], wd["vtag"])


def knob_cell_def(wd):
    """Knob + value readout. The cell is the knob plus a value strip below it (the printed name is in the background)."""
    size, pdy = wd["size"], wd["pdy"]
    w, h = CELL_W, size + pdy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcolour(wd["vtag"])), 17.0),
                      "%d %d %d %d" % ((w - PILL_W) // 2, size + pdy, PILL_W, VAL_H), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def lever_def(strip, w, h, frames):
    children = [focus_child(w, h),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + wd["pdy"] + VAL_H
    if k == "lever":
        return wd["cx"] - wd["w"] // 2, wd["top"], wd["w"], wd["h"]
    if k in ("stomp", "button", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def build_tui(widgets_by_tab, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff141312"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            x, y, w, h = widget_box(wd)
            if k == "knob":
                ch.append(entry(p, knob_cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "lever":
                ch.append(entry(p + " lever", "lever_%s" % wd["strip"].split(".")[0], obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "pill":
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k in ("stomp", "button"):
                on, off = (("stomp_on.png", "stomp_off.png") if k == "stomp" else (wd["on"], wd["off"]))
                ch.append(entry(p, "Button", button_data(on, off, 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "led":
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "dip":
                ch.append(entry(p, "Button", button_data("dip_down.png", "dip_up.png", 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide",
                                "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, 0, "bg_pedal.png", widgets_by_tab["face"], pedal_qrects()),
             ("HIDDEN", 0, 1, "bg_pedal.png", widgets_by_tab["face"], hidden_qrects()),
             ("DIPS", 1, 0, "bg_dips.png", widgets_by_tab["dips"], [dip_qrect(g) for g in range(4)]),
             ("MIDI", 2, 0, "bg_midi.png", widgets_by_tab["midi"], [midi_qrect()])]
    for name, fk, sub, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", sub),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 3), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, ch in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(ch))))
    for n in BOOLS:
        if n not in CHOICES:
            replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom)
FACE_COLS = [["Dynamics", "Attack", "Release"], ["Sensitivity", "EQ", "Mode"], ["Wet", "Dry", "Physics"],
             ["Aux", "Preset", "Engage"]]
HID_QCOLS = [[it[1] for it in spec["items"]] for spec in HID_COLS]


def pedal_qrects():
    """One frame per strip of the pedal, each fitted round its knob + label + value-slot cells and the toggle; they end above
    the wordmark. The fourth is the footswitch strip."""
    rects = ["%d %d %d %d" % (cx - QHALF, COL_TOP, 2 * QHALF, COL_BOT - COL_TOP) for cx in COLS]
    l, r = COLS[0] - FS // 2 - 10, COLS[2] + FS // 2 + 10
    t, btm = LED_Y - LEDS // 2 - 4, FS_Y + FS // 2 + 4
    return rects + ["%d %d %d %d" % (l, t, r - l, btm - t)]


def hidden_qrects():
    return ["%d %d %d %d" % (cx - HHALF, HID_FRAME_TOP, 2 * HHALF, HID_FRAME_BOT - HID_FRAME_TOP) for cx in HCOLS]


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 6
    x1 = dip_x(b, k0 + 3) + DIP_W + 6
    return "%d %d %d %d" % (x0, DIP_Y - 6, x1 - x0, DIP_H + 12)


def midi_qrect():
    x0 = MIDI_KNOB_X - CELL_W // 2 - 8
    x1 = MIDI_KNOB_X + CELL_W // 2 + 8
    y0 = MIDI_KY[0] - KNOB // 2 - 8
    y1 = MIDI_KY[1] + KNOB // 2 + MIDI_PDY + VAL_H + 8
    return "%d %d %d %d" % (x0, y0, x1 - x0, y1 - y0)


def build_qlinks():
    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    dips = [DIP_BANKS[0][2][0:4], DIP_BANKS[0][2][4:8], DIP_BANKS[1][2][0:4], DIP_BANKS[1][2][4:8]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 1), ("SubTab", 2), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(HID_QCOLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(dips))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols([["Expression", "MIDI Ch"]]))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap_cols([["Level", "Dynamics", "Sensitivity", "Wet"], ["Attack", "EQ", "Dry", "Release"],
                      ["Mode", "Physics", "Aux", "Engage"], ["Gate Thresh", "Swell In", "Swell Out", "Ramp"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 100, "Dynamics": 38, "Sensitivity": 18, "Wet": 93, "Attack": 34, "EQ": 64, "Dry": 0, "Release": 1, "Mode": 1,
        "Physics": 1, "Aux": 0, "Preset": 1, "Engage": 1, "Sag Max": 0, "Gate Release": 64, "Gate Thresh": 20, "Swell In": 64,
        "User Release": 96, "Env Balance": 0, "Swell Out": 64, "Env Type": 1, "Shifty Mode": 0, "Spread Route": 1, "Ramp": 64,
        "Expression": 0, "Exp Active": 0, "SC Bus": 0, "Ramp Wet": 1, "Bounce": 1, "Sweep": 0, "Polarity": 0, "Dusty": 0,
        "Spread": 1, "Sidechain": 0, "Motion": 1, "MISO": 0, "MIDI Ch": 2}
KNOB_RANGE = {"MIDI Ch": (1, 16)}
DEMO_TEXT = {"Level": "+0.0 dB", "Dynamics": "4.0 : 1", "Sensitivity": "-20 dB", "Wet": "+8.3 dB", "Attack": "2.8 ms", "EQ": "Flat",
             "Dry": "Off", "Gate Release": "196 ms", "Gate Thresh": "-71 dB", "Swell In": "642 ms", "User Release": "654 ms",
             "Env Balance": "Full", "Swell Out": "642 ms", "Ramp": "1.4 s", "Expression": "0", "SC Bus": "SC 1", "MIDI Ch": "2"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi = KNOB_RANGE.get(p, (0, 127))
    return (v - lo) / (hi - lo)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        x, y, w, h = widget_box(wd)
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            txt = DEMO_TEXT.get(p) or (CHOICES[p][DEMO.get(p, 0)] if p in CHOICES else str(DEMO.get(p, "")))
            tracked(d, (wd["cx"], y + s + wd["pdy"] + VAL_H / 2), txt, vf, rgba(vcolour(wd["vtag"])), track=0.5)
        elif k == "lever":
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
        elif k == "pill":
            on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"] if wd["n"] > 1 else norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (x, y))
        elif k in ("stomp", "button"):
            on = norm_of(p) >= 0.5
            img = assets["stomp_on.png" if on else "stomp_off.png"] if k == "stomp" else assets[wd["on"] if on else wd["off"]]
            im.alpha_composite(img, (x, y))
        elif k == "led":
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
        elif k == "dip":
            im.alpha_composite(assets["dip_down.png" if DEMO.get(p, 0) else "dip_up.png"], (x, y))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p.get("choices"):
            CHOICES[p["name"]] = list(p["choices"])


def hid_legend_deco(param, ink):
    words = HID_LEGEND[param]
    name = [n for spec in HID_COLS for (n, pp, _, _) in spec["items"] if pp == param][0]

    def deco(d, bw, bh):
        f = font(FONT_MED, 15 * SS)
        ly = (40 + 15) * SS
        if len(words) == 3:
            tracked(d, (2 * SS, ly), words[0], f, rgba(CREAM_SOFT), track=0, anchor="lm")
            tracked(d, (bw / 2, ly), words[1], f, rgba(CREAM_SOFT), track=0)
            tracked(d, (bw - 2 * SS, ly), words[2], f, rgba(CREAM_SOFT), track=0, anchor="rm")
        else:
            tracked(d, (bw * 0.24, ly), words[0], f, rgba(CREAM_SOFT), track=SS * 0.5)
            tracked(d, (bw * 0.76, ly), words[1], f, rgba(CREAM_SOFT), track=SS * 0.5)
        tracked(d, (bw / 2, (40 + 15 + 18) * SS), name, mont(16 * SS, "Bold"), rgba(CREAM), track=SS * 0.8)
    return deco


def face_legend_deco(text):
    def deco(d, bw, bh):
        tracked(d, (bw / 2, (LEV + 12) * SS), text, mont(15 * SS, "Bold"), rgba(INK), track=SS * 0.9)
    return deco


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_g.png", knob_strip(KNOB, GREEN_BASE, GREEN_LIT))
    save("knob_b.png", knob_strip(KNOB, BLUE_BASE, BLUE_LIT))
    save("knob_hg.png", knob_strip(HKNOB, GREEN_BASE, GREEN_LIT))
    save("knob_hb.png", knob_strip(HKNOB, BLUE_BASE, BLUE_LIT))
    for nm, txt in (("release", "RELEASE"), ("mode", "MODE"), ("physics", "PHYSICS")):
        save("lev_%s.png" % nm, lever_strip(CELL_W, LEV_H, [-1, 0, 1], LEV, face_legend_deco(txt)))
    for p, fn in HID_LEV_STRIP.items():
        pos = [-1, 0, 1] if len(HID_LEGEND[p]) == 3 else [-1, 1]
        save(fn, lever_strip(CELL_W + 66, HID_LEV_H, pos, 40, hid_legend_deco(p, CREAM)))
    save("lev_preset.png", small_lever_strip(PRE, [-1, 0, 1]))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_green.png", led_strip(LEDS, [None, GREEN_LED]))
    save("led_red.png", led_strip(LEDS, [None, RED_LED]))
    save("led_preset.png", led_strip(LEDS, [AMBER_LED, None, AMBER_LED]))
    for wd in face_widgets() + midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            led = wd.get("led")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], CREAM, sub=wd.get("sub"), led=led))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], CREAM, sub=wd.get("sub"), led=led))
    for side in "LR":
        save("btn_save%s_on.png" % side.lower(), round_button(SAVE, "SAVE " + side, True, colour=CREAM, fpx=15))
        save("btn_save%s_off.png" % side.lower(), round_button(SAVE, "SAVE " + side, False, colour=CREAM, fpx=15))
    save("dip_down.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_up.png", dip_switch(False, DIP_W, DIP_H))

    def slot_img(light):
        big = Image.new("RGBA", (PILL_W * SS, VAL_H * SS), (0, 0, 0, 0))
        dd = ImageDraw.Draw(big)
        dd.rounded_rectangle([0, 0, PILL_W * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2,
                             fill=(70, 62, 50, 44) if light else (0, 0, 0, 120))
        dd.arc([0, 0, PILL_W * SS - 1, VAL_H * SS - 1], 195, 345, fill=(60, 50, 40, 70) if light else (0, 0, 0, 90), width=SS)
        return downsample(big, PILL_W, VAL_H)

    bg_pedal = draw_pedal_tab()
    bg_dips, bg_midi = draw_dips_tab(), draw_midi_tab()
    # Value slots are printed into the backgrounds (an Image widget under the value label was not drawn on the MPC):
    # a small engraved window in the enamel
    for bg, widgets in ((bg_pedal, face_widgets()), (bg_midi, midi_widgets())):
        for wd in widgets:
            if wd["kind"] == "knob":
                x = wd["cx"] - PILL_W // 2
                y = wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pdy"]
                light = wd["vtag"] == "d"
                bg.alpha_composite(slot_img(light), (x, y))
                ImageDraw.Draw(bg, "RGBA").line([(x + 8, y + VAL_H), (x + PILL_W - 8, y + VAL_H)],
                                                fill=(255, 255, 255, 110 if light else 26), width=1)
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_dips.png", bg_dips), ("bg_midi.png", bg_midi)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in face_widgets() + midi_widgets():
        if wd["kind"] == "knob":
            cell_defs.setdefault(knob_cell_name(wd), knob_cell_def(wd))
        if wd["kind"] == "lever":
            cell_defs.setdefault("lever_%s" % wd["strip"].split(".")[0], lever_def(wd["strip"], wd["w"], wd["h"], wd["frames"]))
    tui = build_tui({"face": face_widgets(), "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL", bg_pedal, face_widgets(), pedal_qrects()),
                                 ("HIDDEN", bg_pedal, face_widgets(), hidden_qrects()),
                                 ("DIPS", bg_dips, dips_widgets(), [dip_qrect(g) for g in range(4)]),
                                 ("MIDI", bg_midi, midi_widgets(), [midi_qrect()])):
            render_preview(bg, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Scrubz - %s.png" % name))
            render_preview(bg, wg, assets).convert("RGB").save(os.path.join(a.preview, "Scrubz - %s (clean).png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Scrubz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
