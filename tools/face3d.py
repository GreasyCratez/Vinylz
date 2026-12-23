"""Vinylz's PEDAL / HIDDEN page as a stomp3d scene (0.3.0): the artwork, the hardware, in the flat page's own positions.
The black pedal with turned aluminium knobs and fine gold line print (the art-nouveau VINYLZ word is tools/nouveau.py), and
its black hidden-options panel, side by side on the desk. make_skin.py --scene exports it, tools/stomp3d/bake.py bakes it
into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import nouveau  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")      # small words, ranges, legends
GEO = os.path.join(HERE, "fonts", "Montserrat-SemiBold.ttf")                # names, like the round gothic on such pedals
GEO_VF = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
K = stomp3d.K

FACE = (10, 6, 612, 616)
HID = (658, 6, 612, 616)
STRIP = 204
K1Y, K2Y = 72, 226
HK1Y = 70                                # the same on the hidden panel, which is lower
HK2Y = 222
KNOB, EXP_KNOB = 78, 66
NAME_DY, WIN_DY = 50, 76                 # printed name / value window centres below a knob's centre
WIN_W, WIN_H = 108, 27
TOG_Y = 374
LEG_Y = 411                              # legends under the toggles
BOX = (221, 171, 608.5, 434.5)             # the gold line round DEPTH, WARP and their two shape toggles
WORD_Y, WORD_H = 474, 58                 # VINYLZ
FS_Y, FS = 570, 72
LED_Y = 463                              # lamp, name, footswitch: one line down each outer column
TAG_Y = 491
PRE_Y = 566
KEY_Y = 556
RS_Y = 492                               # EXPRESSION knob
MC_Y = 522                               # MPC TEMPO toggle

BLACK, BLACK_LO = (23, 23, 25), (13, 13, 15)
PANEL, PANEL_LO = (30, 30, 32), (19, 19, 21)
GOLD = (236, 206, 138)                   # foil and lit legends
INK = (240, 220, 172)                    # words: plain warm cream-gold ink
CREAM = (248, 238, 210)
HLINE = (216, 194, 142)
DARK = (22, 19, 12)


def cx(panel, col):
    return panel[0] + STRIP // 2 + STRIP * col


# --- the records -----------------------------------------------------------------------------------------------------
def grooves(d, col, x, y, r0, r1, n, base, w=.9):
    """Fine record grooves round a footswitch, rising out of the line at `base` like a sun."""
    for k in range(n):
        r = r0 + (r1 - r0) * k / (n - 1)
        a = math.degrees(math.asin(max(-1, min(1, (base - y) / r))))
        d.arc([x - r, y - r, x + r, y + r], 180 - a, 360 + a, fill=col, width=w * (1.7 if k in (0, n - 1) else 1))


def flourish(d, col, pts, ball=None):
    """A tapering line through (x, y, width) points, the same pen as the word."""
    _, lf, rt = nouveau.outline(pts)
    for j in range(len(lf) - 1):
        d.polygon([lf[j], lf[j + 1], rt[j + 1], rt[j]], fill=col)
    if ball:
        x, y, r = ball
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def nouveau_word(pr, x, y, word, h):
    """The word in raised gold foil with a shadow under it. Returns its width."""
    m, w, pad = nouveau.word_mask(word, h, K, fit=lambda u: (.09 - .09 * abs(2 * u - 1) ** 1.6, .88 + .12 * abs(2 * u - 1) ** 1.6), grow=.6)
    mask = Image.new("L", pr.im.size, 0)
    x0, y0 = int((x - w / 2 - pad) * K), int((y - h / 2 - pad) * K)
    mask.paste(m, (x0, y0))
    grad = Image.new("RGBA", (1, 64))
    for i in range(64):                                                   # pale at the top, deeper gold at the feet
        t = i / 63
        grad.putpixel((0, i), tuple(int(p + (s - p) * t) for p, s in zip((255, 244, 208), (226, 180, 98))) + (255,))
    gold = Image.new("RGBA", pr.im.size, (0, 0, 0, 0))
    gold.paste(grad.resize((m.width, int(h * K)), Image.BICUBIC), (x0, y0 + pad * K))
    sh = Image.new("RGBA", pr.im.size, (0, 0, 0, 0))
    sh.putalpha(ImageChops.offset(mask, int(.9 * K), int(1.8 * K)).filter(ImageFilter.GaussianBlur(1.1 * K)).point(lambda v: int(v * .8)))
    pr.im.alpha_composite(sh)
    gold.putalpha(mask)
    pr.im.alpha_composite(gold)
    fo = gold.copy()
    fo.putalpha(mask.point(lambda v: int(v * .60)))
    pr._foil().alpha_composite(fo)
    pr.raise_mask(mask, 70)
    pr.note(word, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), h, GOLD)
    return w


def gilt(pr, draw):
    """Gold rules and ornaments: the same strokes as ink (always readable) and as foil (they glint)."""
    draw(pr.d, INK)
    with pr.layer(opacity=.7, foil=True) as f:
        draw(f, GOLD)


def wave_points(kind, rising, x, y, w, h):
    """Half an LFO cycle: a sine S-curve, a ramp or a step, rising (shape A) or falling (shape B)."""
    if kind == "square":
        u, y0, y1 = x - w / 2 + w * .08, (y + h / 2), (y - h / 2)
        if not rising:
            y0, y1 = y1, y0
        return [(x - w / 2, y0), (u, y0), (u, y1), (x + w / 2, y1)]
    pts = []
    for i in range(41):
        u = i / 40
        v = u if kind == "tri" else (1 - math.cos(math.pi * u)) / 2
        pts.append((x - w / 2 + w * u, y + h / 2 - h * (v if rising else 1 - v)))
    return pts


def wave_legend(w, on):
    """A wave-shape legend: the curve, on a gold pill when it is selected."""
    S = 4
    im = Image.new("RGBA", (w["w"] * S, w["h"] * S), tuple(w["hi"] if on else w["fg"]) + (0,))
    d = ImageDraw.Draw(im)
    if on:
        d.rounded_rectangle([S, S, im.width - S - 1, im.height - S - 1], radius=im.height / 2 - S, fill=tuple(w["hi"]) + (255,))
    col = tuple(w["on_fg"] if on else w["fg"]) + (255,)
    pts = [(a * S, b * S) for a, b in wave_points(w["icon"], w["rising"], w["w"] / 2, w["h"] / 2, 29, 12.5)]
    d.line(pts, fill=col, width=int(2.5 * S), joint="curve")
    for a, b in (pts[0], pts[-1]):
        d.ellipse([a - 1.25 * S, b - 1.25 * S, a + 1.25 * S, b + 1.25 * S], fill=col)
    return stomp3d.downsample(im, w["w"], w["h"])


def build(widgets):
    """widgets = make_skin.face_widgets(): every live control in flat positions."""
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=30, color=BLACK, color2=BLACK_LO, finish="satin", finish_opts=dict(spec=.26, coat=.28), bevel=.085,
                    jacks=[[-1, 330], [-1, 440], [1, 330], [1, 440]], dips=[[210, 310], [322, 422]]),
               dict(id="hidden", rect=list(HID), height=.42, radius=24, color=PANEL, color2=PANEL_LO, finish="powder", bevel=.07)],
        styles={"silver": dict(shape="spun", height=.30, skirt=(186, 188, 193), cap_color=(190, 192, 198), metal=1.0, rough=.34, aniso=.9, aniso_rot=.25, cut=.0018)})
    pr = sc.print
    f0, f1, f2 = (cx(FACE, c) for c in range(3))
    # ---- the pedal: gold line work
    with pr.layer(opacity=.62) as d:
        for c in (f0, f2):
            grooves(d, GOLD + (255,), c, FS_Y, 45, 63, 7, PRE_Y + 2)

    def rules(d, col):
        x0, y0, x1, y1 = BOX
        q, r = 11, []
        for cx_, cy_, a0 in ((x0 + q, y1 - q, 90), (x0 + q, y0 + q, 180), (x1 - q, y0 + q, 270), (x1 - q, y1 - q, 0)):
            r += [(cx_ + q * math.cos(math.radians(a0 + 6 * i)), cy_ + q * math.sin(math.radians(a0 + 6 * i))) for i in range(16)]
        d.line([(f2 - 60, y1)] + r + [(f2 + 60, y1)], fill=col, width=1.8)
        y = PRE_Y + 2                                                     # the line that ties the footswitches together
        for c, s in ((f0, 1), (f2, -1)):
            d.line([(c - s * 88, y), (c - s * 45, y)], fill=col, width=1.6)
            p = lambda *q: [(f1 - s * a, y + b, w) for a, b, w in q]  # noqa: E731,B023
            a = abs(f1 - c)
            flourish(d, col, p((a - 45, 0, 1.6), (a - 80, 0, 1.6), (92, 0, 2.2), (70, -3, 3.6), (52, -13, 3.4), (50, -26, 2.8), (61, -30, 2.2), (67, -22, 1.8), (61, -17, 1.6)),
                     (f1 - s * 61.5, y - 18, 2.7))
            flourish(d, col, p((100, 0, 1.4), (88, -5, 2.4), (80, -14, 2.4), (84, -22, 1.8), (91, -19, 1.4)), (f1 - s * 90.5, y - 18.5, 2.1))
    gilt(pr, rules)
    nouveau_word(pr, f1, WORD_Y, "VINYLZ", WORD_H)
    pr.text((f1, WORD_Y + 41), "analog vibrato / chorus", GEO_VF, 17.5, INK, track=-.45, variation="Medium")
    # names
    for c, names in ((f0, ("TONE (RAMP)", "RPM")), (f1, ("LAG", "DEPTH")), (f2, ("MIX", "WARP"))):
        for y, t in zip((K1Y, K2Y), names):
            pr.text((c, y + NAME_DY), t, GEO, 20, INK, track=1.0)
    pr.text((f2, BOX[3]), "Wave Shape", GEO, 17.5, INK, track=.2)           # sits in a gap of the box's own line
    for hz in (.5556, .75, 1.3):                                          # RPM: the three record speeds, as ticks
        a = math.radians(-150 + 300 * math.log(hz / .08) / math.log(14.0 / .08))
        p = [(f0 + math.sin(a) * r, K2Y - math.cos(a) * r) for r in (51, 56.5)]
        pr.d.line(p, fill=INK, width=2.2)
        pr.note("rpm tick", (min(p[0][0], p[1][0]) - 1, p[1][1], max(p[0][0], p[1][0]) + 1, p[0][1]), None, INK)
    pr.text((f2 - 58, K1Y + 30), "DRY", SEMI, 17.5, INK, track=.6)
    pr.text((f2 + 58, K1Y + 30), "WET", SEMI, 17.5, INK, track=.6)
    for s in (-1, 1):                                                     # WARP: quick rise / quick fall
        x, y = f2 + s * 58, K2Y + 30
        pr.d.line([(x - 11, y + 6), (x + s * 6, y - 6), (x + 11, y + 6)], fill=INK, width=2.3)
        pr.note("warp icon", (x - 12, y - 7, x + 12, y + 7), None, INK)
    for c, t in ((f0, "TAP DIV"), (f1, "RISE"), (f2, "FALL")):
        pr.text((c, TOG_Y - 37), t, GEO, 17.5, INK, track=1.2)
    for k, t in enumerate(("R", "\u2013", "+")):                           # what TAP DIV picks in HOLD mode
        pr.text((f0 - 62 + 62 * k, LEG_Y + 23), t, SEMI, 17.5, INK, track=0)
    for c, t in ((f0, "TAP / HOLD"), (f2, "BYPASS")):
        pr.text((c, TAG_Y), t, GEO, 17.5, INK, track=1.0)
    pr.text((f1, PRE_Y - 27), "PRESET", GEO, 17.5, INK, track=1.0)
    pr.text((FACE[0] + 17, 480), "OUT", GEO, 19, INK, track=1.0, angle=90)
    pr.text((FACE[0] + FACE[2] - 17, 480), "IN", GEO, 19, INK, track=1.0, angle=90)
    # ---- the hidden panel
    h0, h1, h2 = (cx(HID, c) for c in range(3))
    gilt(pr, lambda d, col: d.rounded_rectangle([HID[0] + 10, HID[1] + 10, HID[0] + HID[2] - 10, HID[1] + HID[3] - 10], radius=15, outline=col, width=1.2))
    for c in (1, 2):
        x = HID[0] + STRIP * c
        pr.d.line([(x, 34), (x, 594)], fill=(104, 92, 64), width=1)
    pr.text((HID[0] + 27, 506), "HIDDEN OPTIONS", SEMI, 17.5, HLINE, track=3.2, angle=90)
    for c, names, under in ((h0, ("RAMP", "HISS"), ("TONE", "TRIM")), (h1, ("COMP TRIM", "DRIVE"), ("TRIM", "TRIM")), (h2, ("SPREAD", "CLOCK DIV"), ("PLUGIN", "SYNC"))):
        for y, t, u in zip((HK1Y, HK2Y), names, under):
            pr.text((c, y + NAME_DY), t, GEO, 18.5, CREAM, track=.8)
            pr.text((c - 40, y - 34), u, SEMI, 17.5, HLINE, track=.5, anchor="rm")
    for c, y, a, b in ((h0, HK1Y, "SLOW", "FAST"), (h2, HK1Y, "MONO", "WIDE"), (h1, HK2Y, "-12", "+12")):
        pr.text((c - 62, y + 30), a, SEMI, 17.5, HLINE, track=.5)
        pr.text((c + 62, y + 30), b, SEMI, 17.5, HLINE, track=.5)
    rnd = random.Random(5)                                                # hiss: a small burst of noise
    for k in range(10):
        x, h = h0 + 50 + k * 3.8, 2.5 + rnd.uniform(0, 7.5)
        pr.d.line([(x, HK2Y - 33 - h), (x, HK2Y - 33 + h)], fill=HLINE, width=1.6)
    pr.note("hiss icon", (h0 + 49, HK2Y - 43, h0 + 85, HK2Y - 23), None, HLINE)
    for c, lines in ((h0, ("TONE BECOMES RAMP", "WHEN AN ASSIGN DIP", "IS ON (PEDAL)")), (h1, ("NO DIPS ON:", "EXPRESSION BENDS", "THE PITCH DIRECTLY")),
                     (h2, ("HOLD DIP: TAP DIV", "R RAMPS WHILE HELD", "\u2013 STOPS, + STARTS"))):
        for k, t in enumerate(lines):
            pr.text((c, 343 + 21 * k), t, SEMI, 17.5, CREAM if k == 0 else HLINE, track=.5)

    def scroll(d, col):                                                   # LO-FI in a gold ring between two small scrolls
        d.rounded_rectangle([h1 - 26, 411, h1 + 26, 433], radius=11, outline=col, width=1.3)
        for s in (-1, 1):
            p = [(h1 + s * a, 421 + b, w) for a, b, w in ((27, 1, 1.4), (44, 5, 2.2), (60, 1, 2.8), (65, -8, 2.3), (57, -11, 1.8), (54, -5, 1.4))]
            flourish(d, col, p, (h1 + s * 54.5, 415, 2.3))
    gilt(pr, scroll)
    pr.text((h1, 422), "LO-FI", SEMI, 17.5, INK, track=.3)
    pr.mark(gc_mark, h0, 436, 116, GOLD)
    pr.text((h0, KEY_Y - 61), "EXP PEDAL", GEO, 17.5, HLINE, track=.6)
    pr.text((h1, RS_Y + 48), "EXPRESSION", GEO, 18.5, CREAM, track=.8)
    pr.text((h2, MC_Y - 38), "MPC TEMPO", GEO, 17.5, HLINE, track=.8)
    # ---- hardware from the live table
    skin.scene(sc, widgets, SEMI, window=(9, 9, 10), rim=lambda w: (150, 126, 74) if w["cx"] < 640 else (112, 96, 60), key=(44, 44, 47))
    return sc
