"""bent_spec.py - Scrubz's BENT page: the creative compressor's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Scrubz's board).

The board is a VCA compressor with an RMS detector: a two-stage VCA chip does the gain, an RMS detector chip watches
the level, a noise-reduction chip does the emphasis / de-emphasis round the compressor, a release capacitor sets how
fast the gain comes back, clip diodes keep the limiter honest and a quad op-amp buffers everything. The bends:
  PUMP     a trimpot across the release cap                 -> the release cap leaks: the gain pumps
  BLEED    a bodge wire from the detector to the output      -> the control voltage feeds through to the audio
  RIPPLE   one lead of the detector cap lifted               -> the detector ripples with the signal
  UPSIDE   a jumper over the detector's output               -> the ratio goes past infinity: louder in, quieter out
  STARVE   a trimpot in the supply rail                      -> the rail starved: the VCA sags and crumbles
  HISS     a lead from the op-amp's noisy input to the VCA   -> hiss into the VCA, ridden by the gain
  EMPHASIS three taped capacitors on the NR network          -> Stock, Raw (no emphasis), Swapped (emphasis the wrong way)
  BEND     the toggle that switches all of it in (down = the stock pedal)
Seafoam solder mask (a pale-to-mid sea green that reads apart from the face's green), a scrubbing brush in the copper
(an oval wooden back, a row of bristles), REV GC-59.

Q-Links in COLUMNS (the house direction): left column (bank 1) Pump, Bleed, Ripple, Upside; right column (bank 2)
Starve, Hiss, Emphasis, BEND. The two-column layout is registered here at import (the Ghostz way), so bent_board.py
stays identical to the master. The seafoam mask and the brush are registered here too.
"""

import math

import bent_board as bb

# ---- Scrubz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("seafoam", dict(sub=(34, 82, 76), pour=(98, 168, 150), hi=(122, 190, 170), hi2=(164, 218, 198),
                                    hatch=(150, 206, 186), panel=(14, 38, 36), line=(226, 242, 234),
                                    dim=(200, 226, 214), edge=(20, 56, 52), bevel=(138, 196, 176)))

_mascot_mask = bb.mascot_mask


def _brush_mask(kind, x, y, s=1.0):
    """A scrubbing brush seen from the side: an oval wooden back with a finger hole and grain, a row of bristle tufts
    below it, a few soap bubbles rising off the top."""
    if kind != "brush":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    cx, cy, rx, ry = 100, 46, 98, 34
    a = T(cx, cy)
    bb._ell(d, a[0], a[1], rx * s, ry * s, 255)                                 # the wooden back
    a = T(cx, cy - 2)
    bb._ell(d, a[0], a[1], 17 * s, 8 * s, 0)                                    # the finger hole
    for k in range(15):                                                         # bristle tufts, longer in the middle
        bx = 20 + k * 11.4
        top = cy + ry * math.sqrt(max(0.0, 1 - ((bx - cx) / rx) ** 2)) - 6
        ln = 46 - abs(k - 7) * 2.6
        p0, p1 = T(bx - 4.2, top), T(bx + 4.2, top + ln)
        d.rounded_rectangle([bb.P(p0[0]), bb.P(p0[1]), bb.P(p1[0]), bb.P(p1[1])], radius=bb.P(2.2 * s), fill=255)
    # wood grain and the line where the bristles go in (gold on the copper)
    for gy, gw in ((-10, 60), (6, 78), (22, 52)):
        extras.append(([T(cx - gw, cy + gy + 3 * math.sin(i / 3.0)) for i in range(0, 2 * gw + 1, 10)], 2.0))
    extras.append(([T(cx - 80, cy + 24), T(cx - 40, cy + 30), T(cx, cy + 33), T(cx + 40, cy + 30), T(cx + 80, cy + 24)], 2.4))
    for bx, by, br in ((152, -2, 7.0), (172, -24, 4.5), (140, -26, 5.5), (160, -46, 3.5)):   # bubbles
        dots.append((T(bx, by)[0], T(bx, by)[1], br * s))
    return m, extras, dots


bb.mascot_mask = _brush_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
VCA = (500, 96)          # the two-stage VCA chip
RMS = (500, 196)         # the RMS detector chip
NR = (700, 96)           # the noise-reduction emphasis chip
RELC = (640, 156)        # the release cap (PUMP's target): an electrolytic with a trimpot across it
DETC = (418, 330)        # the detector cap (RIPPLE): one lead lifted
DUMP = (620, 330)        # the clip diodes
QUAD = (700, 250)        # the quad op-amp
RAIL = (700, 380)        # the supply rail with the starving trimpot
DETP = (580, 262)        # UPSIDE's jumper over the detector's output
OUTP = (440, 500)        # the output pad


def parts(d, lyr):
    _ = lyr
    bb.dip(d, VCA[0], VCA[1], 8, 132, 44, ["VCA", "2-STAGE"], print_size=14)
    bb.silk_text(d, (VCA[0] - 90, VCA[1] - 14), "U1", 14)
    bb.dip(d, RMS[0], RMS[1], 8, 132, 44, ["RMS", "DETECT"], print_size=14)
    bb.silk_text(d, (RMS[0] - 90, RMS[1] - 14), "U2", 14)
    bb.dip(d, NR[0], NR[1], 8, 120, 44, ["NR", "EMPH"], print_size=14)
    bb.silk_text(d, (NR[0] + 70, NR[1] - 14), "U3", 14)
    bb.electrolytic(d, RELC[0] + 18, RELC[1] + 6, 17, "22u")
    bb.trimpot(d, RELC[0] - 22, RELC[1] + 4, 26, 150)
    bb.silk_text(d, (RELC[0] - 36, RELC[1] + 30), "REL", 12)
    bb.film_box(d, DETC[0] + 40, DETC[1] - 6, 40, 20, "DET")
    bb.silk_text(d, (DETC[0] + 20, DETC[1] - 38), "C7", 13)
    bb.glass_diode(d, DUMP[0], DUMP[1], (190, 120, 60), (30, 30, 30), 40, 13)
    bb.glass_diode(d, DUMP[0], DUMP[1] + 26, (190, 120, 60), (30, 30, 30), 40, 13)
    bb.silk_text(d, (DUMP[0] - 12, DUMP[1] - 30), "CLIP", 13)
    bb.dip(d, QUAD[0], QUAD[1], 14, 110, 40, ["QUAD", "OP-AMP"], print_size=13)
    bb.silk_text(d, (QUAD[0] + 62, QUAD[1] - 6), "U4", 14)
    bb.trimpot(d, RAIL[0], RAIL[1], 24, 30)
    bb.silk_text(d, (RAIL[0] - 18, RAIL[1] + 20), "VCC", 12)
    bb.trimpot(d, DETP[0], DETP[1], 24, 30)
    bb.silk_text(d, (DETP[0] - 18, DETP[1] + 20), "OUT", 12)
    bb.solder_joint(d, OUTP[0], OUTP[1], 8)
    bb.silk_text(d, (OUTP[0] - 16, OUTP[1] + 14), "OUT", 12)
    bb.resistor(d, 380, 470, 420)
    bb.silk_text(d, (410, 436), "R4", 13)


def on_tape(d, lyr):
    _ = lyr
    # EMPHASIS: three taped capacitors on the NR network (Stock, Raw, Swapped)
    for x, label, col in ((640, "10n", (196, 120, 40)), (724, "off", (40, 60, 150)), (808, "4n7", (200, 60, 50))):
        bb.film_box(d, x, 540, 46, 24, label, col)
        bb.leads(d, (x - 12, 552), (x - 16, 564), 2)
        bb.leads(d, (x + 12, 552), (x + 16, 564), 2)


PRODUCT = "Scrubz"
TABS = ["PEDAL", "DIPS", "MIDI", "BENT"]
ACTIVE = 3
DEMO = {"Pump": (0.4, "40 %"), "Bleed": (0.0, "Off"), "Ripple": (0.25, "25 %"), "Upside": (0.35, "35 %"),
        "Starve": (0.5, "50 %"), "Hiss": (0.15, "15 %"), "Emphasis": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="seafoam",
    title="SCRUBZ",
    rev="REV GC-59",
    mascot=("brush", 770, 150, 0.95),
    seed=59,
    top=[
        dict(kind="knob", param="Pump", name="Pump", pad_dx=LPAD, to=(RELC[0] - 40, RELC[1] + 8),
             path=bb.route_hv(lpad(0), (RELC[0] - 40, RELC[1] + 8))),
        dict(kind="knob", param="Bleed", name="Bleed", pad_dx=LPAD, to=(OUTP[0] + 14, OUTP[1] - 14),
             path=bb.route_hv(lpad(1), (OUTP[0] + 14, OUTP[1] - 14))),
        dict(kind="knob", param="Ripple", name="Ripple", pad_dx=LPAD, to=(DETC[0] + 14, DETC[1] + 40),
             path=bb.route_hv(lpad(2), (DETC[0] + 14, DETC[1] + 40))),
        dict(kind="knob", param="Upside", name="Upside", pad_dx=LPAD, to=(DETP[0] - 16, DETP[1] + 6),
             path=bb.route_hv(lpad(3), (DETP[0] - 16, DETP[1] + 6))),
    ],
    bottom=[
        dict(kind="knob", param="Starve", name="Starve", pad_dx=RPAD, to=(NR[0] + 66, NR[1] + 10),
             path=bb.route_hv(rpad(0), (NR[0] + 66, NR[1] + 10))),
        dict(kind="knob", param="Hiss", name="Hiss", pad_dx=RPAD, to=(QUAD[0] + 62, QUAD[1] + 10),
             path=bb.route_hv(rpad(1), (QUAD[0] + 62, QUAD[1] + 10))),
        dict(kind="seg", param="Emphasis", name="Emphasis", options=["Stock", "Raw", "Swapped"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(VCA[0] + 68, VCA[1]), (NR[0] - 62, NR[1])],                                   # VCA -> NR chip
        [(RMS[0] + 68, RMS[1]), (560, RMS[1]), (560, NR[1] + 14), (NR[0] - 62, NR[1] + 14)],   # detector -> NR
        [(DUMP[0] + 24, DUMP[1]), (QUAD[0] - 58, QUAD[1] + 14)],                        # clip diodes -> op-amp
        [(QUAD[0], QUAD[1] + 22), (RAIL[0], RAIL[1] - 22)],                             # op-amp -> rail
        [(RAIL[0] - 50, RAIL[1] - 8), (630, RAIL[1] - 8), (630, 140), (NR[0] - 40, NR[1] + 24)],   # rail -> NR
        [(VCA[0] - 68, VCA[1] + 8), (420, VCA[1] + 8), (420, RMS[1] - 8), (RMS[0] - 68, RMS[1] - 8)],   # chain
    ],
    parts=parts,
    tape=[(724, 544, 262, 46, 0.8, 59), (DETC[0] + 24, DETC[1] + 28, 90, 26, -4.0, 17)],
    on_tape=on_tape,
    wires=[
        ((QUAD[0] - 40, QUAD[1] + 24), (600, 300), (400, 290), (VCA[0] - 50, VCA[1] + 22), (240, 200, 40)),   # HISS: op-amp -> VCA
        ((RMS[0] + 40, RMS[1] + 24), (560, 460), (500, 470), (OUTP[0] + 8, OUTP[1] + 4), (226, 60, 60)),       # BLEED: detector -> out
        ((RAIL[0] - 40, RAIL[1] + 24), (640, 440), (560, 430), (DUMP[0] + 20, DUMP[1] + 40), (236, 236, 236)),  # STARVE: rail -> diodes
    ],
    leads=[],
    glue=[(DETP[0], DETP[1] + 2, 30, 24)],
    kapton=[(QUAD[0] - 30, QUAD[1] + 40, 56, 14, 6, 21)],
    notes=[
        (430, 22, "release cap leaks", 19, -2),
        (372, 396, "CV feed-through", 19, -3),
        (330, 244, "ratio past infinity", 19, 3),
        (450, 366, "detector cap lifted", 19, -2),
        (790, 66, "rail starved", 19, 3),
        (760, 408, "hiss into the VCA", 19, -3),
        (640, 500, "NR network miswired", 19, -3, bb.PAINT_RED),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(350, 170), (944, 440)],
    tag=(560, 420),
    legend=(360, 570),
)
