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
import gc_mark     # noqa: E402  the Greasy.wtf mark
import face3d      # noqa: E402  the PEDAL / HIDDEN page as a 3D scene (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)

CHASSIS = os.path.join(HERE, "chassis")
CH = None           # stomp3d.Chassis, loaded in main()

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")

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
GREEN_BASE, GREEN_LIT = (52, 176, 84), (98, 214, 120)
BLUE_BASE, BLUE_LIT = (14, 150, 196), (70, 196, 232)
CREAM = (236, 232, 222)         # print on the dark panels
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

# The PEDAL / HIDDEN geometry lives in tools/face3d.py; these are the MIDI page's knobs
KNOB = 66
PILL_W, VAL_H = 92, 18
CELL_W = 110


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


# Hidden options: what the pedal keeps out of sight (its hidden menu) and what we added
#   column: (names, params, captions, range words, caps colour)
HID_COLS = [
    dict(style="green",
         items=[("GATE RELEASE", "Gate Release", "under DYNAMICS", ("SLOWER", "FASTER")),
                ("USER RELEASE", "User Release", "under ATTACK", ("50 ms", "1.5 s")),
                ("ENV TYPE", "Env Type", "under RELEASE", None),
                ("LEVEL", "Level", "ours", ("OFF", "+4 dB"))]),
    dict(style="green",
         items=[("GATE THRESH", "Gate Thresh", "under SENSITIVITY", ("LOWER", "HIGHER")),
                ("ENV BALANCE", "Env Balance", "under EQ", ("MORE", "LESS")),
                ("SHIFTY MODE", "Shifty Mode", "under MODE", None),
                ("RAMP", "Ramp", "ours", ("SLOW", "FAST"))]),
    dict(style="blue",
         items=[("SWELL IN", "Swell In", "under WET", ("100 ms", "4 s")),
                ("SWELL OUT", "Swell Out", "under DRY", ("100 ms", "4 s")),
                ("SPREAD ROUTE", "Spread Route", "under PHYSICS", None),
                ("SC BUS", "SC Bus", "ours", ("SC 1", "SC 4"))]),
]
HID_LEGEND = {"Env Type": ("ANALOG", "COMBO", "ADAPTIVE"), "Shifty Mode": ("ASR", "ENV"), "Spread Route": ("EQ", "BOTH", "VOL")}


def draw_pedal_tab():
    return CH.background()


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
    gc_mark.stamp(im, 248, 196, 104, CREAM_SOFT)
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
def face_widgets():
    """PEDAL tab (both sub-tabs show the same screen), in FLAT page positions: tools/face3d.py builds the 3D scene from
    this table and skin.place() moves every control to where it landed on the baked page."""
    F, wg = face3d, []
    for col, names in enumerate((("Dynamics", "Attack"), ("Sensitivity", "EQ"), ("Wet", "Dry"))):
        for p, y, dy in zip(names, (F.K1Y, F.K2Y), (F.WIN1_DY, F.WIN2_DY)):
            wg.append(dict(kind="knob", param=p, cx=F.COLS[col], cy=y, wy=y + dy, size=F.KNOB, style="blue" if col == 2 else "green",
                           ww=F.WIN_W, wh=F.WIN_H))
    for col, p in enumerate(("Release", "Mode", "Physics")):
        wg.append(dict(kind="lever", param=p, cx=F.COLS[col], cy=F.TOG_Y, pos=(-1, 0, 1), s=.92, frames=3))
    wg.append(dict(kind="lever", param="Preset", cx=F.COLS[1], cy=F.PRE_Y, pos=(-1, 0, 1), s=.8, frames=3))
    for p, col, c, img, fr, order in (("Aux", 0, GREEN_LED, "led_aux.png", 2, (0, 1)), ("Preset", 1, AMBER_LED, "led_preset.png", 3, (1, 0, 1)),
                                      ("Engage", 2, RED_LED, "led_engage.png", 2, (0, 1))):
        wg.append(dict(kind="led", param=p, id=p + " led", cx=F.COLS[col], cy=F.LED_Y, colors=[c], strip=img, frames=fr, order=order))
    wg.append(dict(kind="stomp", param="Aux", cx=F.COLS[0], cy=F.FS_Y, size=F.FS))
    wg.append(dict(kind="stomp", param="Engage", cx=F.COLS[2], cy=F.FS_Y, size=F.FS))
    for col, spec in enumerate(HID_COLS):
        for item, y in enumerate(F.HROW):
            _, param, _, ends = spec["items"][item]
            x = F.HCOLS[col]
            if ends:
                wg.append(dict(kind="knob", param=param, cx=x, cy=y + F.HKN_DY, wy=y + F.HWIN_DY, size=F.HKNOB, style=spec["style"] + "_low",
                               ww=F.HWIN_W, wh=F.HWIN_H))
                continue
            words = HID_LEGEND[param]
            wg.append(dict(kind="lever", param=param, cx=x, cy=y + F.HTOG_DY, pos=(-1, 0, 1) if len(words) == 3 else (-1, 1), s=.84, frames=len(words)))
            spots = {"Env Type": ((-72, 72), (0, 62), (81, 84)), "Shifty Mode": ((-46, 52), (46, 52)), "Spread Route": ((-66, 42), (0, 60), (68, 50))}
            for k, (t, (dx, w)) in enumerate(zip(words, spots[param])):
                wg.append(dict(kind="legend", param=param, idx=k, n=len(words), x=x + dx - w // 2, y=y + F.HLEG_DY - 12, w=w, h=24,
                               img="lg_%s_%d" % (param.lower().replace(" ", ""), k), text=t, fg=CREAM, hi=CREAM, on_fg=DARK, size=18, track=.8))
    for p, x, t in (("Save Left", F.HCOLS[0], "SAVE L"), ("Save Right", F.HCOLS[2], "SAVE R")):
        wg.append(dict(kind="button", param=p, cx=x, cy=F.SAVE_Y, size=F.SAVE, lines=t.split(), sizes=[17, 17], lit=(244, 236, 214), ink=CREAM, ink_on=DARK,
                       on="btn_%s_on.png" % p.lower().replace(" ", ""), off="btn_%s_off.png" % p.lower().replace(" ", "")))
    x = F.HCOLS[1]
    wg.append(dict(kind="led", param="Sag Max", id="Sag Max lamp", cx=x - 62, cy=F.SAVE_Y, r=7, colors=[RED_LED], strip="led_sag.png", frames=2))
    wg.append(dict(kind="button", param="Sag Max", cx=x + 13, cy=F.SAVE_Y, w=118, h=44, text="SAG MAX", sizes=[20], lit=(244, 236, 214), ink=CREAM,
                   ink_on=DARK, on="pill_sag_on.png", off="pill_sag_off.png"))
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


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + wd["pdy"] + VAL_H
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
            if skin.baked(wd):
                ch.append(skin.entry_for(wd, H, remap))
                continue
            x, y, w, h = widget_box(wd)
            if k == "knob":
                ch.append(entry(p, knob_cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k in ("pill", "legend"):
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "dip":
                ch.append(entry(p, "Button", button_data("dip_down.png", "dip_up.png", 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide",
                                "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, 0, "bg_pedal.png", widgets_by_tab["face"], pedal_qrects(widgets_by_tab["face"])),
             ("HIDDEN", 0, 1, "bg_pedal.png", widgets_by_tab["face"], hidden_qrects(widgets_by_tab["face"])),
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


VALUE_COL = (246, 242, 232)


def pedal_qrects(face):
    """One frame per strip of the pedal, round the controls as they landed; the toggles' names are inside their frames."""
    out = [skin.qrect(face, c, pad=4, ch=CH) for c in FACE_COLS]
    for i in range(3):
        x, y, w, h = map(int, out[i].split())
        bottom = CH.at(face3d.COLS[i], face3d.TOG_Y + face3d.TOG_NAME_DY + 7)[1] + 3
        out[i] = "%d %d %d %d" % (x, y, w, max(h, int(bottom - y)))
    return out


def hidden_qrects(face):
    return [skin.qrect(face, c, pad=4, ch=CH) for c in HID_QCOLS]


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
        if skin.baked(wd):
            txt = DEMO_TEXT.get(p) or (CHOICES[p][DEMO.get(p, 0)] if p in CHOICES else str(DEMO.get(p, "")))
            skin.preview(im, wd, assets, norm_of, txt, font(FONT_SEMI, 20), VALUE_COL)
            continue
        x, y, w, h = widget_box(wd)
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            txt = DEMO_TEXT.get(p) or (CHOICES[p][DEMO.get(p, 0)] if p in CHOICES else str(DEMO.get(p, "")))
            tracked(d, (wd["cx"], y + s + wd["pdy"] + VAL_H / 2), txt, vf, rgba(vcolour(wd["vtag"])), track=0.5)
        elif k in ("pill", "legend"):
            on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"] if wd["n"] > 1 else norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (x, y))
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--scene", help="only write the 3D scene for tools/stomp3d/bake.py into this folder")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if a.scene:
        face3d.build(face_widgets(), HID_COLS).export(a.scene)
        return
    global CH
    CH = stomp3d.Chassis(CHASSIS)
    face = skin.place(CH, face_widgets(), val_h=22)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_g.png", knob_strip(KNOB, GREEN_BASE, GREEN_LIT))
    white = dict(color=(250, 250, 246), width=5, edge=(10, 40, 30, 130), r0=.20, r1=.80)
    skin.save_parts(CH, face, save, {k: white for k in ("green", "blue", "green_low", "blue_low")}, FONT_SEMI)
    for wd in midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            led = wd.get("led")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], CREAM, sub=wd.get("sub"), led=led))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], CREAM, sub=wd.get("sub"), led=led))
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
    for bg, widgets in ((bg_midi, midi_widgets()),):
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
    for wd in midi_widgets():
        if wd["kind"] == "knob":
            cell_defs.setdefault(knob_cell_name(wd), knob_cell_def(wd))
    cell_defs.update(skin.defs(face, VALUE_COL, 22.0))
    tui = build_tui({"face": face, "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL", bg_pedal, face, pedal_qrects(face)),
                                 ("HIDDEN", bg_pedal, face, hidden_qrects(face)),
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
