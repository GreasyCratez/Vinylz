#!/usr/bin/env python3
"""Vinylz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Built the MoodRing / GenLoss way (two enclosures side by side, the same widgets), in the vibrato pedal's own look:
an olive-black enclosure, brass knurled knobs, gold print, Art Deco lettering, with a GreasyCratez twist: each
footswitch is the spindle of a record (the left one warped), the deco VINYLZ word (drawn from straight strokes, no
font needed) and a red LO-FI badge.

Five tabs (function keys):
  PEDAL   the pedal face, as on the real enclosure: TONE (RAMP) / LAG / MIX, RPM / DEPTH / WARP, the TAP DIV and the
          two wave-shape toggles (RISE, FALL), the TAP/HOLD and BYPASS footswitches and the preset toggle. Q-Links in
          COLUMNS (one bank per column of the pedal: knob, knob, toggle, footswitch / preset, top to bottom).
          To its right the HIDDEN OPTIONS panel: RAMP (TONE's other job), the trimmers inside the box, tempo sync and
          expression.
  HIDDEN  the same screen; the Q-Links now drive the hidden panel's three columns.
  DIPS    the two red dip switch banks (ASSIGN, DIRECTION): touch switches, four Q-Link banks of four adjacent switches.
  MIDI    expression, clock division, MIDI channel (one Q-Link bank), MPC tempo sync, expression source, preset save,
          and the pedal's CC chart.
  BENT    the circuit-bent vibrato board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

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

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Vinylz's olive mask and warped-record mascot)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/vinyl_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Tone", "Lag", "Mix", "RPM", "Depth", "Warp", "Tap Div", "Shape A", "Shape B", "Tap", "Preset", "Engage",
          "Ramp", "Comp Trim", "Spread", "Expression", "Hiss", "Drive", "Exp Active", "MIDI Clock",
          "Ramp Lag", "Ramp Mix", "Ramp RPM", "Ramp Depth", "Ramp Warp", "Bounce", "Hold", "MoToByp",
          "Dir Lag", "Dir Mix", "Dir RPM", "Dir Depth", "Dir Warp", "Tap Ctl", "Tap Div 3", "Sweep",
          "Clock Div", "MIDI Ch", "Save Left", "Save Right",
          "Clock", "Touch", "Regen", "Leak", "Drag", "Throw", "Cap", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
RF = ["Rise", "Fall"]
CHOICES = {"Tap Div": ["1 / 3", "2 / 6", "4 / 8"], "Shape A": ["Sine", "Tri", "Square"], "Shape B": ["Square", "Tri", "Sine"],
           "Preset": ["Left", "Live", "Right"], "MIDI Clock": ["Ignore", "Follow"],
           "Dir Lag": RF, "Dir Mix": RF, "Dir RPM": RF, "Dir Depth": RF, "Dir Warp": RF,
           "Tap Ctl": ["RPM", "Ramp"], "Tap Div 3": ["1 2 4", "3 6 8"], "Sweep": ["Bottom", "Top"],
           "Clock Div": ["Whole", "Half", "Q Trip", "Quarter", "Eighth", "16th"], "Cap": ["Stock", "Slow", "Audio"]}
BOOLS = ["Tap", "Engage", "Exp Active", "Ramp Lag", "Ramp Mix", "Ramp RPM", "Ramp Depth", "Ramp Warp", "Bounce", "Hold",
         "MoToByp", "Save Left", "Save Right", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: olive-black paint, brass knobs, gold print
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (60, 62, 44)        # olive-black enclosure, a touch lighter at the top
BODY_LO = (32, 34, 23)
PRINT = (222, 194, 128)       # gold print
PRINT_SOFT = (160, 136, 84)
PRINT_DARK = (24, 20, 10)     # text on a lit gold legend
BRASS = (204, 164, 88)        # knob brass
BRASS_HI = (250, 228, 168)
BRASS_LO = (110, 80, 34)
POINTER = (30, 22, 10)
HID_BG_TOP, HID_BG_BOT = (30, 30, 22), (14, 14, 10)
HID_LINE = (190, 162, 100)
HID_TEXT = (240, 226, 186)
HID_HI = (150, 120, 60)
VINYL = (16, 16, 18)
RED = (226, 38, 43)           # GreasyCratez red: the badge, the LEDs, the record label
DIP_RED = (204, 52, 46)
DIP_RED_HI = (226, 82, 72)
DIP_RED_LO = (150, 30, 30)
SIDE = (66, 68, 48)           # enclosure side (DIP tab)
RED_LED = (255, 70, 60)
AMBER_LED = (255, 176, 50)
BG_TOP, BG_BOT = (26, 26, 20), (8, 8, 6)
W, HT = 1280, 628
SS = 4

# Geometry: two enclosures side by side, three 204 px strips each (MoodRing's)
FACE_X, HID_X, PANEL_W, STRIP = 10, 658, 612, 204
K1Y, K2Y = 62, 212            # knob centres
KNOB = 92
TOG_Y = 356
LET_Y = 460                   # VINYLZ lettering centre
LED_Y = 536
FS_Y = 580
FS = 80
REC_R = 92                    # record radius around each footswitch
PRE_Y = 570                   # preset toggle
HID_BTN_Y = 560               # bottom row of the hidden panel
HID_LEV_Y = 524               # the MPC TEMPO lever in that row
RS_Y = 494                    # EXPRESSION knob (hidden, bottom centre)
NAME_DY, PILL_DY = 10, 22     # printed name centre / value pill top, below the knob's bottom edge
VAL_H = 22


def cx_of(panel_x, col):
    return panel_x + STRIP // 2 + STRIP * col


def font(path, size):
    return ImageFont.truetype(path, size)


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


def rotated_text(text, fnt, fill, track=1.5, pad=4):
    """Text rotated 90 degrees counter-clockwise (reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    im = Image.new("RGB", (w, h))
    px = im.load()
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """The pedal's knob: knurled brass skirt, a machined brass top with fine rings, a dark pointer line."""
    big = size * SS
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.06, big * 0.10, big * 0.96, big * 1.0], fill=(0, 0, 0, 170))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    rim_r = big * 0.46
    c, cy = big / 2, big * 0.48
    rim = linear(big, big, mix(BRASS_HI, BRASS, 0.35), BRASS_LO, 55)
    base.paste(rim, (0, 0), circle_mask(big, rim_r, c, cy))
    d = ImageDraw.Draw(base)
    d.ellipse([c - rim_r, cy - rim_r, c + rim_r, cy + rim_r], outline=rgba(mix(BRASS_LO, (0, 0, 0), 0.4), 230), width=int(SS * 1.2))
    for k in range(60):                                    # the knurling
        a = 2 * math.pi * k / 60
        r0, r1 = rim_r * 0.80, rim_r * 0.985
        lit = math.cos(a + 0.8)
        col = (255, 240, 200, int(40 + 50 * max(0.0, lit))) if k % 2 == 0 else (60, 40, 10, int(70 + 40 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * r0, cy + math.sin(a) * r0), (c + math.cos(a) * r1, cy + math.sin(a) * r1)], fill=col, width=int(SS * 1.4))
    top_r = big * 0.33
    top = radial(big, mix(BRASS_HI, BRASS, 0.25), mix(BRASS, BRASS_LO, 0.25), centre=(0.40, 0.36), power=0.9)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))
    d = ImageDraw.Draw(base)
    for k, rr in enumerate((0.92, 0.74, 0.56, 0.38)):      # machined rings
        d.ellipse([c - top_r * rr, cy - top_r * rr, c + top_r * rr, cy + top_r * rr], outline=(255, 236, 190, 46 - 6 * k), width=SS)
    d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=rgba(BRASS_LO, 200), width=int(SS * 1.0))
    d.arc([c - top_r - SS * 2, cy - top_r - SS * 2, c + top_r + SS * 2, cy + top_r + SS * 2], 200, 340, fill=(255, 246, 214, 150), width=SS * 2)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        p0 = (c + math.cos(ang) * top_r * 0.10, cy + math.sin(ang) * top_r * 0.10)
        p1 = (c + math.cos(ang) * rim_r * 0.97, cy + math.sin(ang) * rim_r * 0.97)
        w_ = int(big * 0.05)
        dd.line([p0, p1], fill=rgba(POINTER), width=w_)
        for p in (p0, p1):
            dd.ellipse([p[0] - w_ / 2, p[1] - w_ / 2, p[0] + w_ / 2, p[1] + w_ / 2], fill=rgba(POINTER))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = linear(big, big, light, dark, 60)
    layer.paste(g, (0, 0), circle_mask(big, r, cx, cy))
    return layer


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def toggle_strip(size, positions):
    """Mini bat toggle seen from above. positions: list of lever directions per frame: -1 left, 0 centre, 1 right."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.34, 30), fill=(0, 0, 0, 150))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    nut = linear(big, big, (232, 232, 236), (122, 120, 128), 50)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hex_points(c, c, big * 0.34, 30), fill=255)
    base.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.34, 30), outline=(90, 88, 96, 255), width=SS)
    base = Image.alpha_composite(base, chrome(big, big * 0.21, c, c, (210, 210, 216), (90, 88, 96)))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=(40, 36, 44, 255))
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        dd = ImageDraw.Draw(im)
        tip = (c + pos * big * 0.30, c)
        if pos:
            for k in range(14, 0, -1):
                t = k / 14
                w_ = big * (0.075 + 0.04 * (1 - t))
                px_ = c + (tip[0] - c) * t
                col = mix((250, 250, 252), (130, 128, 136), 0.25 + 0.5 * (1 - t))
                dd.ellipse([px_ - w_, c - w_, px_ + w_, c + w_], fill=rgba(col))
            dd.ellipse([tip[0] - big * 0.10, tip[1] - big * 0.10, tip[0] + big * 0.10, tip[1] + big * 0.10], fill=(236, 236, 240, 255),
                       outline=(110, 108, 116, 255), width=SS)
            dd.ellipse([tip[0] - big * 0.05, tip[1] - big * 0.07, tip[0] + big * 0.02, tip[1] - big * 0.01], fill=(255, 255, 255, 200))
        else:
            im = Image.alpha_composite(im, chrome(big, big * 0.12, c, c, (255, 255, 255), (130, 128, 136)))
            dd = ImageDraw.Draw(im)
            dd.ellipse([c - big * 0.12, c - big * 0.12, c + big * 0.12, c + big * 0.12], outline=(100, 98, 106, 255), width=SS)
            dd.ellipse([c - big * 0.06, c - big * 0.08, c + big * 0.01, c - big * 0.02], fill=(255, 255, 255, 220))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """3PDT footswitch from above: dark hex nut, chrome ring, domed chrome cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.04, big * 0.08, big * 0.98, big * 1.0], fill=(0, 0, 0, 170))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=(28, 26, 30, 255))
    im = Image.alpha_composite(im, chrome(big, big * 0.40, c, c, (238, 238, 242), (96, 94, 102)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], outline=(70, 68, 76, 255), width=SS)
    capr = big * (0.27 if not pressed else 0.255)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (252, 252, 254), (140, 138, 146)))
    d = ImageDraw.Draw(im)
    for k, a in enumerate((0.22, 0.16)):
        d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 148, 156, 160 - 40 * k), width=SS)
    d.ellipse([c - big * 0.15, c - big * 0.20, c - big * 0.02, c - big * 0.10], fill=(255, 255, 255, 170))
    return downsample(im, size, size)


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
        im = Image.alpha_composite(im, chrome(big, big * 0.27, c, c, (240, 240, 244), (100, 98, 106)))
        d = ImageDraw.Draw(im)
        lens = col if col else (60, 44, 50)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        d.ellipse([c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], fill=(255, 255, 255, 150))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def wave_icon(d, cx, cy, w, h, kind, rising, col, width):
    """Half an LFO cycle: a sine S-curve, a ramp or a step, rising (shape A) or falling (shape B)."""
    pts = []
    for k in range(41):
        u = k / 40
        if kind == "square":
            v = 0.0 if u < 0.08 else 1.0
        elif kind == "tri":
            v = u
        else:
            v = (1 - math.cos(math.pi * u)) / 2
        if not rising:
            v = 1 - v
        pts.append((cx - w / 2 + w * u, cy + h / 2 - h * v))
    if kind == "square":                               # make the step a clean vertical
        x = cx - w / 2 + w * 0.08
        y0, y1 = (cy + h / 2, cy - h / 2) if rising else (cy - h / 2, cy + h / 2)
        pts = [(cx - w / 2, y0), (x, y0), (x, y1), (cx + w / 2, y1)]
    d.line(pts, fill=col, width=width, joint="curve")


def label_button(text, on, w, h, colours, size=15, icon=None, rising=True):
    """A printed legend that lights up when its position is selected (touch to select). icon: a wave half instead of text."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    fg, hi_bg = colours
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=(min(w, h) // 2 - 1) * SS, fill=rgba(hi_bg, 240))
        col = rgba(PRINT_DARK)
    else:
        col = rgba(fg, 255)
    if icon:
        wave_icon(d, w * SS / 2, h * SS / 2, w * SS * 0.46, h * SS * 0.5, icon, rising, col, int(SS * 2.2))
    else:
        tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, size * SS), col, track=1.2 * SS)
    return downsample(big, w, h)


def round_button(size, label, on, colour, ring=HID_LINE, off_fill=(20, 20, 14), off_text=None):
    """Hidden-panel button (EXP)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else rgba(off_fill),
              outline=rgba(ring), width=int(SS * 2.5))
    fnt = font(FONT_SEMI, int(big * 0.19))
    tracked(d, (c, c), label, fnt, rgba(PRINT_DARK) if on else rgba(off_text or ring), track=SS)
    return downsample(im, size, size)


def pill_button(text, on, w, h, colour, text_on=PRINT_DARK):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (0, 0, 0, 70), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            rgba(text_on) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)


def dip_switch(on, w, h):
    """One slot of a red dip switch bank: a dark recess with a white slider (ON = slider down, as MoodRing draws it)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(110, 18, 20, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if on else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(60, 8, 10, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(248, 246, 244, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(200, 196, 196, 255), width=SS)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Art Deco lettering, drawn from straight strokes (V I N Y L Z need nothing else): thick and thin strokes, gold
# ------------------------------------------------------------------------------------------------------------------
def deco_glyphs(h, thick, thin):
    """Polygons per letter, in a box h high. Returns {letter: (width, [polygons])}."""
    T, t = thick, thin
    out = {}
    w = h * 0.80
    out["V"] = (w, [[(0, 0), (T, 0), (w / 2 + T * 0.34, h), (w / 2 - T * 0.66, h)],
                    [(w - t, 0), (w, 0), (w / 2 + T * 0.34, h), (w / 2 + T * 0.34 - t * 1.4, h)]])
    out["I"] = (T, [[(0, 0), (T, 0), (T, h), (0, h)]])
    w = h * 0.78
    out["N"] = (w, [[(0, 0), (t, 0), (t, h), (0, h)], [(0, 0), (T, 0), (w, h), (w - T, h)], [(w - t, 0), (w, 0), (w, h), (w - t, h)]])
    w = h * 0.80
    mid = h * 0.52
    out["Y"] = (w, [[(0, 0), (T, 0), (w / 2 + T / 2, mid), (w / 2 - T / 2, mid)],
                    [(w - t, 0), (w, 0), (w / 2 + T / 2, mid), (w / 2 + T / 2 - t * 1.4, mid)],
                    [(w / 2 - T / 2, mid - 1), (w / 2 + T / 2, mid - 1), (w / 2 + T / 2, h), (w / 2 - T / 2, h)]])
    w = h * 0.62
    out["L"] = (w, [[(0, 0), (T, 0), (T, h), (0, h)], [(0, h - t), (w, h - t), (w, h), (0, h)]])
    w = h * 0.70
    out["Z"] = (w, [[(0, 0), (w, 0), (w, t), (0, t)], [(w - T, t), (w, t), (T, h - t), (0, h - t)], [(0, h - t), (w, h - t), (w, h), (0, h)]])
    return out


def deco_word(word, h, gap, thick, thin, scale=SS):
    """Returns an RGBA image of the word in gold with a dark drop shadow, and a mask of the letters."""
    g = deco_glyphs(h * scale, thick * scale, thin * scale)
    total = sum(g[ch][0] for ch in word) + gap * scale * (len(word) - 1)
    pad = 10 * scale
    W_, H_ = int(total + 2 * pad), int(h * scale + 2 * pad)
    m = Image.new("L", (W_, H_), 0)
    d = ImageDraw.Draw(m)
    x = pad
    for ch in word:
        w_, polys = g[ch]
        for poly in polys:
            d.polygon([(x + px, pad + py) for px, py in poly], fill=255)
        x += w_ + gap * scale
    gold = linear(W_, H_, (250, 226, 160), (168, 128, 60), 90).convert("RGBA")
    word_im = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 200), (int(1.5 * scale), int(2.5 * scale)), m)
    word_im = Image.alpha_composite(word_im, shadow.filter(ImageFilter.GaussianBlur(1.6 * scale)))
    word_im.paste(gold, (0, 0), m)
    # a fine dark inline through the thick strokes: the deco "engraved" look
    inner = m.filter(ImageFilter.MinFilter(int(thick * scale * 0.55) | 1))
    edge_in = ImageChops.subtract(inner, inner.filter(ImageFilter.MinFilter(int(scale * 1.2) * 2 + 1)))
    word_im.paste((70, 50, 20, 210), (0, 0), edge_in)
    return word_im, m


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, top, bot, outline, radius=30):
    """Rounded enclosure with a soft drop shadow and an edge highlight."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    body = linear(w, h, top, bot, 90).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 200), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 30), width=1)
    return m


def record(big, cx, cy, r, label_col, warp=0.0, seed=1):
    """A vinyl record (RGBA layer, drawn at SS x): grooves, a sheen, a coloured label. warp > 0 bends the rim."""
    lay = Image.new("RGBA", big, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    def outline(rr, n=120):
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n
            q = rr * (1.0 + warp * math.sin(3 * a + 0.7))
            pts.append((cx + math.cos(a) * q, cy + math.sin(a) * q * (1.0 - warp * 0.6)))
        return pts

    d.polygon(outline(r), fill=rgba(VINYL))
    rnd = random.Random(seed)
    k = 0
    rr = r * 0.96
    while rr > r * 0.56:                             # grooves: fine rings, a few wider gaps between "tracks"
        a = 26 if k % 9 else 60
        d.line(outline(rr) + outline(rr)[:1], fill=(70, 70, 74, a), width=max(1, SS // 2))
        rr -= SS * (1.6 + 0.6 * rnd.random())
        k += 1
    # sheen: two soft light wedges
    sheen = Image.new("L", big, 0)
    ds = ImageDraw.Draw(sheen)
    for a0 in (-60, 120):
        ds.pieslice([cx - r, cy - r, cx + r, cy + r], a0 - 14, a0 + 14, fill=60)
    sheen = sheen.filter(ImageFilter.GaussianBlur(SS * 6))
    disc = Image.new("L", big, 0)
    ImageDraw.Draw(disc).polygon(outline(r), fill=255)
    sheen = ImageChops.multiply(sheen, disc)
    lay.paste((230, 222, 200, 255), (0, 0), sheen)
    d = ImageDraw.Draw(lay)
    lr = r * 0.50
    d.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], fill=rgba(label_col))
    d.ellipse([cx - lr * 0.94, cy - lr * 0.94, cx + lr * 0.94, cy + lr * 0.94], outline=rgba(mix(label_col, (255, 255, 255), 0.35), 200),
              width=SS)
    return lay


def face_art(w, h):
    """The lower half of the face (RGBA, face-local x, screen y): two records under the footswitches (the left one
    warped), the VINYLZ deco word with its rules and the LO-FI badge."""
    big = (w * SS, HT * SS)
    art = Image.new("RGBA", big, (0, 0, 0, 0))
    lx, rx = (STRIP // 2) * SS, (STRIP // 2 + 2 * STRIP) * SS
    ry = FS_Y * SS
    art = Image.alpha_composite(art, record(big, lx, ry, REC_R * SS, RED, warp=0.05, seed=3))
    art = Image.alpha_composite(art, record(big, rx, ry, REC_R * SS, (200, 160, 80), warp=0.0, seed=7))
    d = ImageDraw.Draw(art)
    # the label print around each footswitch (tiny, curved feel by two short lines)
    fnt = font(FONT_SEMI, 11 * SS)
    for x, a in ((lx, "33"), (rx, "45")):
        tracked(d, (x, ry - 41 * SS), a, fnt, (255, 240, 220, 230), track=SS)
    # the word
    word, _ = deco_word("VINYLZ", 38, 6, 10, 3.4)
    cx, cy = w * SS // 2, LET_Y * SS
    art.alpha_composite(word, (cx - word.width // 2, cy - word.height // 2))
    # deco rules either side and under it
    half = word.width // 2 - 8 * SS
    # the side rules live in the outer columns: they end before the middle column's Q-Link rectangle
    li, ri = (STRIP - 14) * SS, (2 * STRIP + 14) * SS
    for k, dy in enumerate((-8, 0, 8)):
        L = (70 - 18 * abs(k - 1)) * SS
        y = cy + dy * SS
        d.line([(li - L, y), (li, y)], fill=rgba(PRINT, 220), width=int(SS * 1.6))
        d.line([(ri, y), (ri + L, y)], fill=rgba(PRINT, 220), width=int(SS * 1.6))
    uy = cy + 24 * SS
    d.line([(cx - half, uy), (cx - 10 * SS, uy)], fill=rgba(PRINT, 200), width=int(SS * 1.4))
    d.line([(cx + 10 * SS, uy), (cx + half, uy)], fill=rgba(PRINT, 200), width=int(SS * 1.4))
    d.polygon([(cx, uy - 6 * SS), (cx + 6 * SS, uy), (cx, uy + 6 * SS), (cx - 6 * SS, uy)], fill=rgba(PRINT))
    tracked(d, (cx, uy + 13 * SS), "ANALOG VIBRATO · CHORUS", font(FONT_SEMI, 11 * SS), rgba(PRINT, 230), track=1.4 * SS)
    # the LO-FI badge, a sticker on the word's top right corner (inside the middle column)
    bx, by = cx + half - 22 * SS, cy - 33 * SS
    bw_, bh_ = 44 * SS, 18 * SS
    badge = Image.new("RGBA", (bw_ + 8 * SS, bh_ + 8 * SS), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    bd.rounded_rectangle([4 * SS, 4 * SS, 4 * SS + bw_, 4 * SS + bh_], radius=7 * SS, fill=rgba(RED), outline=rgba((255, 214, 190)), width=SS)
    tracked(bd, (4 * SS + bw_ / 2, 4 * SS + bh_ / 2), "LO-FI", font(FONT_SEMI, 13 * SS), (255, 244, 230, 255), track=1.2 * SS)
    badge = badge.rotate(-7, expand=True, resample=Image.BICUBIC)
    art.alpha_composite(badge, (bx - badge.width // 2, by - badge.height // 2))
    return downsample(art, w, HT)


def deco_frame(d, x0, y0, x1, y1, col, step=12):
    """A thin double gold rule with stepped (deco) corners."""
    for inset, a in ((0, 200), (5, 110)):
        a_ = rgba(col, a)
        X0, Y0, X1, Y1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
        s = step - inset * 0.5
        pts = [(X0 + s, Y0), (X1 - s, Y0), (X1 - s, Y0 + s * 0.5), (X1 - s * 0.5, Y0 + s * 0.5), (X1 - s * 0.5, Y0 + s), (X1, Y0 + s),
               (X1, Y1 - s), (X1 - s * 0.5, Y1 - s), (X1 - s * 0.5, Y1 - s * 0.5), (X1 - s, Y1 - s * 0.5), (X1 - s, Y1),
               (X0 + s, Y1), (X0 + s, Y1 - s * 0.5), (X0 + s * 0.5, Y1 - s * 0.5), (X0 + s * 0.5, Y1 - s), (X0, Y1 - s),
               (X0, Y0 + s), (X0 + s * 0.5, Y0 + s), (X0 + s * 0.5, Y0 + s * 0.5), (X0 + s, Y0 + s * 0.5), (X0 + s, Y0)]
        d.line(pts, fill=a_, width=2 if inset == 0 else 1)


def draw_face(im):
    x0, y0, w, h = FACE_X, 6, PANEL_W, HT - 12
    m = enclosure(im, x0, y0, w, h, BODY_HI, BODY_LO, PRINT_SOFT)
    art = face_art(w, h)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    layer.paste(art, (x0, 0))
    full_m = Image.new("L", im.size, 0)
    full_m.paste(m, (x0, y0))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), full_m))
    im.alpha_composite(layer)
    d = ImageDraw.Draw(im, "RGBA")
    # the red dip switch banks peeking over the top edge
    for xx in (x0 + 200, x0 + 312):
        d.rounded_rectangle([xx, y0 - 4, xx + 100, y0 + 4], radius=3, fill=rgba(DIP_RED))
    # the knob field: a deco double rule
    deco_frame(d, x0 + 16, 10, x0 + w - 16, 308, PRINT)
    lab = font(FONT_SEMI, 22)
    ny1 = K1Y + KNOB // 2 + NAME_DY
    ny2 = K2Y + KNOB // 2 + NAME_DY
    names = (("TONE (RAMP)", "RPM"), ("LAG", "DEPTH"), ("MIX", "WARP"))
    for col, rows in enumerate(names):
        cx = cx_of(FACE_X, col)
        for name, ny in zip(rows, (ny1, ny2)):
            tracked(d, (cx, ny), name, lab, rgba(PRINT), track=2)
    # RPM: the three record speeds printed round the dial
    small = font(FONT_SEMI, 12)
    rc = (cx_of(FACE_X, 0), K2Y)
    for txt, hz in (("33", 0.5556), ("45", 0.75), ("78", 1.3)):
        v = math.log(hz / 0.08) / math.log(14.0 / 0.08)
        a = math.radians(-90 - 150 + 300 * v)
        # ticks only, inside the knob's cell; the value display says "33 rpm" on these spots
        d.line([(rc[0] + math.cos(a) * 44, rc[1] + math.sin(a) * 44), (rc[0] + math.cos(a) * 50, rc[1] + math.sin(a) * 50)],
               fill=rgba(PRINT, 230), width=2)
    # MIX: DRY .. WET;  WARP: rise-fast .. fall-fast glyphs
    tiny = font(FONT_SEMI, 11)
    mc = cx_of(FACE_X, 2)
    tracked(d, (mc - 56, K1Y + 40), "DRY", tiny, rgba(PRINT_SOFT), track=1)
    tracked(d, (mc + 56, K1Y + 40), "WET", tiny, rgba(PRINT_SOFT), track=1)
    for sgn in (-1, 1):
        x = mc + sgn * 60
        y = K2Y + 40
        if sgn < 0:
            pts = [(x - 9, y + 5), (x - 5, y - 5), (x + 9, y + 5)]
        else:
            pts = [(x - 9, y + 5), (x + 5, y - 5), (x + 9, y + 5)]
        d.line(pts, fill=rgba(PRINT_SOFT), width=2)
    # toggle captions (the hold functions printed small beside TAP DIV, as on the pedal)
    cap = font(FONT_SEMI, 15)
    for col, txt in enumerate(("TAP DIV", "RISE", "FALL")):
        tracked(d, (cx_of(FACE_X, col), TOG_Y - 36), txt, cap, rgba(PRINT), track=3)
    hold = font(FONT_SEMI, 12)
    tc = cx_of(FACE_X, 0)
    for k, t in enumerate(("R", "–", "+")):
        tracked(d, (tc - 62 + k * 62, TOG_Y + 64), t, hold, rgba(PRINT_SOFT), track=0)
    # footswitch captions and the preset caption
    tagf = font(FONT_SEMI, 13)
    for col, txt in ((0, "TAP / HOLD"), (2, "BYPASS")):
        cx = cx_of(FACE_X, col)
        tw = text_width(txt, tagf, 2.5)
        ty = FS_Y - REC_R - 2
        d.rounded_rectangle([cx - tw / 2 - 10, ty - 11, cx + tw / 2 + 10, ty + 11], radius=11, fill=rgba(BODY_LO), outline=rgba(PRINT), width=1)
        tracked(d, (cx, ty), txt, tagf, rgba(PRINT), track=2.5)
    tracked(d, (cx_of(FACE_X, 1), PRE_Y - 38), "PRESET", font(FONT_SEMI, 12), rgba(PRINT), track=2.5)


def draw_hidden(im, active):
    x0, y0, w, h = HID_X, 6, PANEL_W, HT - 12
    enclosure(im, x0, y0, w, h, HID_BG_TOP, HID_BG_BOT, HID_LINE)
    title = rotated_text("HIDDEN OPTIONS", font(FONT_SEMI, 19), rgba(HID_TEXT if active else HID_LINE), track=4)
    im.alpha_composite(title, ((FACE_X + PANEL_W + HID_X) // 2 - title.width // 2, HT // 2 - title.height // 2))
    d = ImageDraw.Draw(im, "RGBA")
    for col in (1, 2):
        xx = HID_X + STRIP * col
        for yy in range(24, HT - 20, 9):
            d.ellipse([xx - 1, yy, xx + 1, yy + 2], fill=rgba(HID_LINE, 70))
    lab = font(FONT_SEMI, 19)
    names = (("RAMP", "HISS"), ("COMP TRIM", "DRIVE"), ("SPREAD", "CLOCK DIV"))
    under = (("TONE", "TRIM"), ("TRIM", "TRIM"), ("PLUGIN", "SYNC"))
    ny1 = K1Y + KNOB // 2 + NAME_DY
    ny2 = K2Y + KNOB // 2 + NAME_DY
    tiny = font(FONT_MED, 12)
    for col in range(3):
        cx = cx_of(HID_X, col)
        tracked(d, (cx, ny1), names[col][0], lab, rgba(HID_TEXT), track=1.5)
        tracked(d, (cx, ny2), names[col][1], lab, rgba(HID_TEXT), track=1.5)
        for ky, u in zip((K1Y, K2Y), under[col]):
            tracked(d, (cx - 82, ky - 36), u, tiny, rgba(HID_LINE, 150), track=1.2, anchor="lm")
    c0, c1, c2 = cx_of(HID_X, 0), cx_of(HID_X, 1), cx_of(HID_X, 2)
    tracked(d, (c0 - 60, K1Y + 40), "SLOW", tiny, rgba(HID_LINE), track=1)
    tracked(d, (c0 + 60, K1Y + 40), "FAST", tiny, rgba(HID_LINE), track=1)
    tracked(d, (c2 - 60, K1Y + 40), "MONO", tiny, rgba(HID_LINE), track=1)
    tracked(d, (c2 + 60, K1Y + 40), "WIDE", tiny, rgba(HID_LINE), track=1)
    tracked(d, (c1 - 60, K2Y + 40), "-12", tiny, rgba(HID_LINE), track=1)
    tracked(d, (c1 + 60, K2Y + 40), "+12", tiny, rgba(HID_LINE), track=1)
    # hiss: a little noise burst
    rnd = random.Random(5)
    for k in range(10):
        xx = c0 + 50 + k * 3
        hh = 2 + rnd.uniform(0, 7)
        d.line([(xx, K2Y - 30 - hh), (xx, K2Y - 30 + hh)], fill=rgba(HID_LINE, 120 + 10 * k), width=1)
    # notes row, one note per column, between the knob rows and the bottom row
    notes = {0: ("TONE BECOMES RAMP", "WHEN AN ASSIGN DIP", "IS ON (PEDAL)"),
             1: ("NO DIPS ON:", "EXPRESSION BENDS", "THE PITCH DIRECTLY"),
             2: ("HOLD DIP: TAP DIV", "R RAMPS WHILE HELD", "– STOPS, + STARTS")}
    for col, lines in notes.items():
        for k, t in enumerate(lines):
            tracked(d, (cx_of(HID_X, col), TOG_Y - 12 + k * 18), t, tiny, rgba(HID_LINE, 200 if k == 0 else 150), track=1.2)
    # a small record between the notes and the bottom row
    rcx, rcy = c1, TOG_Y + 60
    for k, rr in enumerate((14, 10, 6)):
        d.ellipse([rcx - rr, rcy - rr, rcx + rr, rcy + rr], outline=rgba(HID_LINE, 150 - 30 * k), width=1)
    d.ellipse([rcx - 3, rcy - 3, rcx + 3, rcy + 3], fill=rgba(RED, 200))
    # bottom row: EXP button | EXPRESSION knob | MPC TEMPO lever
    tracked(d, (c0, HID_BTN_Y - 56), "EXP PEDAL", tiny, rgba(HID_LINE, 190), track=2)
    tracked(d, (c1, RS_Y + 38 + NAME_DY), "EXPRESSION", font(FONT_SEMI, 17), rgba(HID_TEXT), track=1.5)
    tracked(d, (c2, HID_LEV_Y - 38), "MPC TEMPO", font(FONT_SEMI, 16), rgba(HID_LINE), track=2)


def draw_pedal_tab(active_hidden):
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_face(im)
    draw_hidden(im, active_hidden)
    return im


# --- DIPS ---------------------------------------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 50, 104, 60
DIP_Y = 250
DIP_BANKS = [
    ("ASSIGN", ["Ramp Lag", "Ramp Mix", "Ramp RPM", "Ramp Depth", "Ramp Warp", "Bounce", "Hold", "MoToByp"],
     ["LAG", "MIX", "RPM", "DEPTH", "WARP", "BOUNCE", "HOLD", "MOTOBYP"]),
    ("DIRECTION", ["Dir Lag", "Dir Mix", "Dir RPM", "Dir Depth", "Dir Warp", "Tap Ctl", "Tap Div 3", "Sweep"],
     ["LAG", "MIX", "RPM", "DEPTH", "WARP", "TAP CTL", "TAP DIV", "SWEEP"]),
]
BLOCK_W = 8 * DIP_PITCH + 22
BLOCK_X = [(W - 2 * BLOCK_W - 56) // 2, (W - 2 * BLOCK_W - 56) // 2 + BLOCK_W + 56]


def dip_x(bank, k):
    return BLOCK_X[bank] + 11 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("LAG ... WARP", "ASSIGN: knobs that ramp / follow expression (TONE becomes RAMP)"),
    ("BOUNCE", "On: back and forth (a slow second LFO). Off: one ramp each time it is engaged"),
    ("HOLD", "TAP/HOLD holds instead of tapping; TAP DIV picks R, - or +"),
    ("MOTOBYP", "Momentary bypass on the pedal (a touch screen latches anyway)"),
    ("LAG ... WARP", "DIRECTION: R rises (clockwise), F falls; also the expression polarity"),
    ("TAP CTL", "P: taps set RPM.   R: taps set the ramp time (at half speed)"),
    ("TAP DIV", "On: the TAP DIV toggle reads 3 / 6 / 8 cycles per tap"),
    ("SWEEP", "B: range is 0 .. knob.   T: range is knob .. full"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, mix(SIDE, (0, 0, 0), 0.05), mix(SIDE, (0, 0, 0), 0.55), 90).convert("RGBA"))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (W / 2, 28), "DIP SWITCHES", font(FONT_SEMI, 24), rgba(PRINT), track=4)
    tracked(d, (W / 2, 52), "THE PEDAL'S TOP EDGE  -  SAVED WITH EACH PRESET", font(FONT_MED, 14), rgba(PRINT, 190), track=2)
    lab = font(FONT_SEMI, 17)
    for b, (bank, _, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([bx + 4, DIP_Y - 18 + 8, bx + BLOCK_W + 4, DIP_Y + DIP_H + 40 + 8], radius=8, fill=(0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        body = linear(BLOCK_W, DIP_H + 58, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=8, fill=255)
        im.paste(body, (bx, DIP_Y - 18), m)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([bx, DIP_Y - 18, bx + BLOCK_W - 1, DIP_Y + DIP_H + 39], radius=8, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            tracked(d, (x + DIP_W / 2, DIP_Y - 8), str(k + 1), font(FONT_SEMI, 14), (255, 225, 220, 230), track=0)
            t = rotated_text(legends[k], lab, rgba(HID_TEXT), track=1.4)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 26 - t.height))
        tracked(d, (bx + BLOCK_W / 2, DIP_Y + DIP_H + 22), "ON", font(FONT_SEMI, 13), (255, 225, 220, 220), track=3)
        d.text((bx - 40, DIP_Y + 4), "OFF", font=font(FONT_SEMI, 15), fill=rgba(HID_TEXT))
        d.text((bx - 34, DIP_Y + DIP_H - 22), "ON", font=font(FONT_SEMI, 15), fill=rgba(HID_TEXT))
        yy = DIP_Y + DIP_H + 58
        d.line([(bx + 10, yy), (bx + BLOCK_W - 10, yy)], fill=rgba(PRINT, 200), width=2)
        tracked(d, (bx + BLOCK_W / 2, yy + 18), bank, font(FONT_SEMI, 18), rgba(PRINT), track=4)
        marks = {"ASSIGN": (), "DIRECTION": tuple((k, "R / F") for k in range(5)) + ((5, "P / R"), (6, "- / 3"), (7, "B / T"))}[bank]
        for k, txt in marks:
            tracked(d, (dip_x(b, k) + DIP_W / 2, DIP_Y + DIP_H + 44), txt, font(FONT_SEMI, 12), (255, 225, 220, 255), track=1)
    nf, bf = font(FONT_MED, 15), font(FONT_SEMI, 15)
    y0 = DIP_Y + DIP_H + 104
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 4, i % 4
        x = 30 + col * 624
        y = y0 + row * 24
        d.text((x, y), k, font=bf, fill=rgba(PRINT))
        d.text((x + 116, y), txt, font=nf, fill=rgba(HID_TEXT, 220))
    return im


# --- MIDI ---------------------------------------------------------------------------------------------------------
MIDI_ROW_Y = 150
MIDI_X = [150, 380, 610]
MIDI_KNOB = 84


def draw_midi_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, 10, 6, 740, HT - 12, BODY_HI, BODY_LO, PRINT_SOFT)
    enclosure(im, 768, 6, 502, HT - 12, HID_BG_TOP, HID_BG_BOT, HID_LINE)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (380, 30), "MIDI  &  TEMPO", font(FONT_SEMI, 22), rgba(PRINT), track=4)
    lab = font(FONT_SEMI, 18)
    for x, n in zip(MIDI_X, ("EXPRESSION", "CLOCK DIV", "MIDI CH")):
        tracked(d, (x, MIDI_ROW_Y + 54), n, lab, rgba(PRINT), track=1.5)
    deco_frame(d, 24, 92, 736, 264, PRINT)
    cap = font(FONT_SEMI, 16)
    for (x, y, t) in ((150, 300, "MPC TEMPO (MIDI CLOCK)"), (150, 400, "EXPRESSION SOURCE"), (520, 300, "SAVE PRESET SLOT")):
        tracked(d, (x, y), t, cap, rgba(PRINT), track=2)
    # a record, for the corner
    rcx, rcy = 590, 440
    for k, rr in enumerate((54, 46, 40, 34)):
        d.ellipse([rcx - rr, rcy - rr, rcx + rr, rcy + rr], outline=rgba(PRINT_SOFT, 200 - 40 * k), width=2 if k == 0 else 1)
    d.ellipse([rcx - 18, rcy - 18, rcx + 18, rcy + 18], fill=rgba(RED, 210))
    d.ellipse([rcx - 3, rcy - 3, rcx + 3, rcy + 3], fill=rgba(BODY_LO))
    tiny = font(FONT_MED, 13)
    notes = ["Follow: RPM locks to the MPC's tempo at CLOCK DIV, in phase with the song while it plays.",
             "Exp On: EXPRESSION moves the ASSIGN-dip knobs; with no dips on it bends the pitch directly.",
             "Save stores the current settings in the preset toggle's L or R slot (the toggle recalls them)."]
    for i, t in enumerate(notes):
        d.text((26, 556 + i * 19), t, font=tiny, fill=rgba(PRINT))
    tracked(d, (1019, 30), "PEDAL CC MAP", font(FONT_SEMI, 20), rgba(HID_TEXT), track=3)
    tracked(d, (1019, 50), "MIDI CH 6 BY DEFAULT  -  VALUE = PLUGIN VALUE", font(FONT_MED, 12), rgba(HID_LINE, 200), track=1.5)
    rows = [("14", "TONE"), ("15", "LAG"), ("16", "MIX"), ("17", "RPM"), ("18", "DEPTH"), ("19", "WARP"), ("20", "RAMP"),
            ("21", "CLOCK DIV 0-5"), ("51", "MIDI CLOCK 0 / 127"), ("93", "TAP (any value)"), ("100", "EXPRESSION"),
            ("102", "BYPASS 0 / 127"), ("PC 0", "live (knobs)"), ("PC 1", "R slot"), ("PC 2", "L slot"),
            ("--", "no CCs for the toggles"), ("--", "or the dip switches")]
    cf, nf = font(FONT_SEMI, 15), font(FONT_MED, 15)
    for i, (c, n) in enumerate(rows):
        col, row = i // 9, i % 9
        x = 786 + col * 244
        y = 76 + row * 56
        d.rounded_rectangle([x, y, x + 54, y + 26], radius=6, fill=rgba(HID_LINE, 40))
        tracked(d, (x + 27, y + 13), c, cf, rgba(HID_TEXT), track=0.5)
        d.text((x + 62, y + 4), n, font=nf, fill=rgba(HID_TEXT, 230))
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
TOG = 66
LEG_W, LEG_H = 62, 24


def face_widgets():
    """PEDAL / HIDDEN tabs (same screen)."""
    wg = []
    face_knobs = (("Tone", "RPM"), ("Lag", "Depth"), ("Mix", "Warp"))
    hid_knobs = (("Ramp", "Hiss"), ("Comp Trim", "Drive"), ("Spread", "Clock Div"))
    for col in range(3):
        for r, ky in enumerate((K1Y, K2Y)):
            p = face_knobs[col][r]
            wg.append(dict(kind="knob", param=p, cx=cx_of(FACE_X, col), cy=ky, size=KNOB, strip="knob_face.png",
                           pill=PILL_DY, pw=104, vcol=PRINT))
            wg.append(dict(kind="knob", param=hid_knobs[col][r], cx=cx_of(HID_X, col), cy=ky, size=KNOB, strip="knob_face.png",
                           pill=PILL_DY, pw=104, vcol=HID_TEXT))
    # the three toggles, each with its printed legends below (touch a legend to select it; drag the lever too)
    toggles = (("Tap Div", (("1/3", None), ("2/6", None), ("4/8", None)), True),
               ("Shape A", (("SIN", "sine"), ("TRI", "tri"), ("SQR", "square")), True),
               ("Shape B", (("SQR", "square"), ("TRI", "tri"), ("SIN", "sine")), False))
    for col, (p, legends, rising) in enumerate(toggles):
        cx = cx_of(FACE_X, col)
        wg.append(dict(kind="lever", param=p, cx=cx, cy=TOG_Y, strip="tog3_lcr.png", frames=3))
        for k, (t, icon) in enumerate(legends):
            wg.append(dict(kind="legend", param=p, idx=k, n=3, x=cx - LEG_W * 3 // 2 + k * LEG_W, y=TOG_Y + 34, w=LEG_W, h=LEG_H,
                           img="lg_f%d_%d" % (col, k), text=t, icon=icon, rising=rising, fg=PRINT, hi=PRINT, size=13))
    # preset toggle (small) with L / LIVE / R
    mid_cx = cx_of(FACE_X, 1)
    wg.append(dict(kind="lever", param="Preset", cx=mid_cx, cy=PRE_Y, strip="tog3_small.png", frames=3, size=52))
    for k, t in enumerate(("L", "LIVE", "R")):
        wg.append(dict(kind="legend", param="Preset", idx=k, n=3, x=mid_cx - 27 + (k - 1) * 60, y=PRE_Y + 28,
                       w=54, h=20, img="lg_preset_%d" % k, text=t, fg=PRINT, hi=PRINT, size=13))
    # footswitches + LEDs (the skin draws the LEDs straight from the footswitch parameters)
    for col, p, strip in ((0, "Tap", "led_amber.png"), (2, "Engage", "led_red.png")):
        cx = cx_of(FACE_X, col)
        wg.append(dict(kind="led", param=p, cx=cx + (52 if col == 0 else -52), cy=LED_Y, size=34, strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=cx, cy=FS_Y, size=FS))
    # hidden: MPC tempo (MIDI CLOCK) lever with IGNORE / FOLLOW, bottom right
    c1, c2 = cx_of(HID_X, 1), cx_of(HID_X, 2)
    wg.append(dict(kind="lever", param="MIDI Clock", cx=c2, cy=HID_LEV_Y, strip="tog2_lr.png", frames=2))
    for k, t in enumerate(("IGNORE", "FOLLOW")):
        wg.append(dict(kind="legend", param="MIDI Clock", idx=k, n=2, x=c2 - 74 + k * 76, y=HID_LEV_Y + 34, w=72,
                       h=LEG_H, img="lg_mc_%d" % k, text=t, fg=HID_LINE, hi=HID_LINE, size=13))
    # hidden bottom row
    wg.append(dict(kind="button", param="Exp Active", cx=cx_of(HID_X, 0), cy=HID_BTN_Y, size=86, on="btn_exp_on.png", off="btn_exp_off.png"))
    wg.append(dict(kind="knob", param="Expression", cx=c1, cy=RS_Y, size=76, strip="knob_small.png", pill=38, pw=96, vcol=HID_TEXT))
    return wg


def dips_widgets():
    wg = []
    for b, (_, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H))
    return wg


def midi_widgets():
    wg = []
    for x, p in zip(MIDI_X, ("Expression", "Clock Div", "MIDI Ch")):
        wg.append(dict(kind="knob", param=p, cx=x, cy=MIDI_ROW_Y, size=MIDI_KNOB, strip="knob_mid.png", pill=PILL_DY + 14, pw=104,
                       vcol=PRINT))
    for k, t in enumerate(("IGNORE", "FOLLOW")):
        wg.append(dict(kind="pill", param="MIDI Clock", idx=k, n=2, x=40 + k * 122, y=322, w=114, h=40, img="pill_mc_%d" % k, text=t))
    wg.append(dict(kind="pill", param="Exp Active", idx=1, n=1, x=96, y=422, w=104, h=40, img="pill_exp", text="EXP ON"))
    wg.append(dict(kind="pill", param="Save Left", idx=1, n=1, x=420, y=322, w=96, h=44, img="pill_savel", text="SAVE L"))
    wg.append(dict(kind="pill", param="Save Right", idx=1, n=1, x=526, y=322, w=96, h=44, img="pill_saver", text="SAVE R"))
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


def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus a strip below it (the printed name is in the background)."""
    w = max(size + 40, 150)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 21.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


cell_defs_size = {}


def cell_name(wd):
    return "knob_%s_%d_%d_%d" % (wd["strip"].split(".")[0], wd["size"], wd["pill"], wd["pw"]) + ("_dark" if wd["vcol"] == HID_TEXT else "")


def build_tui(widgets_by_tab, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff14140e"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            if k == "knob":
                name = cell_name(wd)
                cw, chh = cell_defs_size[name]
                ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
            elif k == "lever":
                size = wd.get("size", TOG)
                name = "lever_%s" % wd["strip"].split(".")[0]
                ch.append(entry(p + " lever", name, obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (wd["cx"] - size // 2, wd["cy"] - size // 2, size, size), "Yes", "Hide", "Always", remap=remap))
            elif k in ("legend", "pill"):
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
            elif k in ("stomp", "button"):
                s = wd["size"]
                on, off = (("stomp_on.png", "stomp_off.png") if k == "stomp" else (wd["on"], wd["off"]))
                ch.append(entry(p, "Button", button_data(on, off, 1, 1),
                                "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
            elif k == "led":
                s = wd["size"]
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                                remap=remap))
            elif k == "dip":
                ch.append(entry(p, "Button", button_data("dip_on.png", "dip_off.png", 1, 1),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", widgets_by_tab["face"], face_qrects()),
             ("HIDDEN", 1, "bg_hidden.png", widgets_by_tab["face"], hidden_qrects()),
             ("DIPS", 2, "bg_dips.png", widgets_by_tab["dips"], [dip_qrect(g) for g in range(4)]),
             ("MIDI", 3, "bg_midi.png", widgets_by_tab["midi"], [midi_qrect()])]
    for name, fk, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 4), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, ch in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(ch))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        cw = max(wd["size"] + 40, 150)
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, wd["size"] + wd["pill"] + VAL_H
    if k in ("lever", "stomp", "button", "led"):
        s = wd.get("size", TOG)
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def rect_around(widgets, pad=8, clip=None):
    boxes = [widget_box(wd) for wd in widgets]
    l = min(b[0] for b in boxes) - pad
    t = min(b[1] for b in boxes) - pad
    r = max(b[0] + b[2] for b in boxes) + pad
    btm = max(b[1] + b[3] for b in boxes) + pad
    if clip:
        l, t, r, btm = max(l, clip[0]), max(t, clip[1]), min(r, clip[2]), min(btm, clip[3])
    return "%d %d %d %d" % (l, t, r - l, btm - t)


# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom). The pedal face is
# three columns of four (knob, knob, toggle, footswitch / preset); the hidden panel three columns of three.
FACE_COLS = [["Tone", "RPM", "Tap Div", "Tap"], ["Lag", "Depth", "Shape A", "Preset"], ["Mix", "Warp", "Shape B", "Engage"]]
HID_COLS = [["Ramp", "Hiss", "Exp Active"], ["Comp Trim", "Drive", "Expression"], ["Spread", "Clock Div", "MIDI Clock"]]


def _col_widgets(names):
    return [wd for wd in face_widgets() if wd.get("param") in names]


def _even_rect(names, px, py):
    """The rectangle round a column's controls, the same gap left / right (px) and top / bottom (py)."""
    boxes = [widget_box(wd) for wd in _col_widgets(names)]
    l, t = min(b[0] for b in boxes) - px, min(b[1] for b in boxes) - py
    r, btm = max(b[0] + b[2] for b in boxes) + px, max(b[1] + b[3] for b in boxes) + py
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def face_qrects():
    # the toggle legends make every column 186 px wide: 8 px each side keeps the records and tags inside
    return [_even_rect(c, 8, 8) for c in FACE_COLS]


def hidden_qrects():
    # wider sides so the little TONE / TRIM / PLUGIN headers at each column's left sit inside
    return [_even_rect(c, 22, 8) for c in HID_COLS]


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 6
    x1 = dip_x(b, k0 + 3) + DIP_W + 6
    return "%d %d %d %d" % (x0, DIP_Y - 6, x1 - x0, DIP_H + 12)


def midi_qrect():
    return "%d %d %d %d" % (MIDI_X[0] - 100, MIDI_ROW_Y - 52, MIDI_X[2] - MIDI_X[0] + 200, 160)


def build_qlinks():
    def qmap_rows(rows):
        m = {}
        for r, params in enumerate(rows):
            for c, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    dips = [DIP_BANKS[0][1][0:4], DIP_BANKS[0][1][4:8], DIP_BANKS[1][1][0:4], DIP_BANKS[1][1][4:8]]
    # DIPS and MIDI: each bank (a grid column) holds one block of adjacent switches / the knob trio, so the
    # physical Q-Links still run left to right across the switches. BENT keeps the family's shared row layout.
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(HID_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(dips))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols([["Expression", "Clock Div", "MIDI Ch"]]))),
               obj(("Tab", 5), ("SubTab", 1), ("Bank Direction", "RowTopDown"),
                   ("Q-Links", qmap_rows(bent_board.qlink_rows(bent_spec.SPEC))))]
    prog = qmap_cols([["Tone", "Lag", "Mix", "RPM"], ["Depth", "Warp", "Ramp", "Spread"],
                      ["Comp Trim", "Hiss", "Drive", "Expression"], ["Tap Div", "Shape A", "Shape B", "Engage"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Tone": 64, "Lag": 24, "Mix": 64, "RPM": 58, "Depth": 48, "Warp": 64, "Tap Div": 0, "Shape A": 0, "Shape B": 2,
        "Tap": 0, "Preset": 1, "Engage": 1, "Ramp": 64, "Comp Trim": 64, "Spread": 0, "Expression": 0, "Hiss": 24,
        "Drive": 64, "Exp Active": 0, "MIDI Clock": 0, "Ramp Depth": 1, "Bounce": 1, "Dir Mix": 1, "Sweep": 1,
        "Clock Div": 3, "MIDI Ch": 6}
KNOB_RANGE = {"MIDI Ch": (1, 16)}
DEMO_TEXT = {"Tone": "Flat", "Lag": "3.8 ms", "Mix": "50 %", "RPM": "1.4 Hz", "Depth": "38 %", "Warp": "Even",
             "Ramp": "1.4 s", "Comp Trim": "50 %", "Spread": "Mono", "Hiss": "24", "Drive": "+0.0 dB", "Clock Div": "Quarter",
             "Expression": "0", "MIDI Ch": "6"}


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


def render_preview(bg, widgets, assets, qrect=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s = wd.get("size", TOG)
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k in ("legend", "pill"):
            if wd["n"] > 1:
                on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            else:
                on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k in ("stomp", "button"):
            s = wd["size"]
            on = norm_of(p) >= 0.5
            img = assets["stomp_on.png" if on else "stomp_off.png"] if k == "stomp" else assets[wd["on"] if on else wd["off"]]
            im.alpha_composite(img, (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "dip":
            im.alpha_composite(assets["dip_on.png" if DEMO.get(p, 0) else "dip_off.png"], (wd["x"], wd["y"]))
    if qrect:
        x, y, w, h = map(int, qrect.split())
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
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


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

    save("knob_face.png", knob_strip(KNOB))
    save("knob_small.png", knob_strip(76))
    save("knob_mid.png", knob_strip(MIDI_KNOB))
    save("tog3_lcr.png", toggle_strip(TOG, [-1, 0, 1]))
    save("tog2_lr.png", toggle_strip(TOG, [-1, 1]))
    save("tog3_small.png", toggle_strip(52, [-1, 0, 1]))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_red.png", led_strip(34, [None, RED_LED]))
    save("led_amber.png", led_strip(34, [None, AMBER_LED]))
    for wd in face_widgets():
        if wd["kind"] == "legend":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"),
                     label_button(wd["text"], on, wd["w"], wd["h"], (wd["fg"], wd["hi"]), wd.get("size", 15),
                                  icon=wd.get("icon"), rising=wd.get("rising", True)))
    save("btn_exp_on.png", round_button(86, "EXP ON", True, PRINT))
    save("btn_exp_off.png", round_button(86, "EXP", False, PRINT))
    for wd in midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], PRINT))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], PRINT))
    save("dip_on.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_off.png", dip_switch(False, DIP_W, DIP_H))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal, bg_hidden = draw_pedal_tab(False), draw_pedal_tab(True)
    bg_dips, bg_midi = draw_dips_tab(), draw_midi_tab()
    # Value pills are printed into the backgrounds (an Image widget under the value label was not drawn on the MPC)
    for bg, widgets in ((bg_pedal, face_widgets()), (bg_hidden, face_widgets()), (bg_midi, midi_widgets())):
        for wd in widgets:
            if wd["kind"] == "knob":
                dark = wd["vcol"] == HID_TEXT
                pill = pill_img(wd["pw"], (255, 236, 190, 22) if dark else (0, 0, 0, 110))
                bg.alpha_composite(pill, (wd["cx"] - wd["pw"] // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_hidden.png", bg_hidden), ("bg_dips.png", bg_dips), ("bg_midi.png", bg_midi)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in face_widgets() + midi_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"])
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
        if wd["kind"] == "lever":
            name = "lever_%s" % wd["strip"].split(".")[0]
            cell_defs[name] = lever_def(wd["strip"], wd.get("size", TOG), wd["frames"])
    tui = build_tui({"face": face_widgets(), "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL", bg_pedal, face_widgets(), face_qrects()[0]),
                                 ("HIDDEN", bg_hidden, face_widgets(), hidden_qrects()[0]),
                                 ("DIPS", bg_dips, dips_widgets(), dip_qrect(0)),
                                 ("MIDI", bg_midi, midi_widgets(), midi_qrect())):
            render_preview(bg, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Vinylz - %s.png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Vinylz - BENT.png"))
        # every Q-Link column, for checking the rectangles
        sheet = Image.new("RGB", (W, HT * 2))
        for k, qr in enumerate(face_qrects()):
            sheet.paste(render_preview(bg_pedal, face_widgets(), assets, qr).convert("RGB").resize((W // 2, HT // 2)),
                        ((k % 2) * W // 2, (k // 2) * HT // 2))
        for k, qr in enumerate(hidden_qrects()):
            sheet.paste(render_preview(bg_hidden, face_widgets(), assets, qr).convert("RGB").resize((W // 2, HT // 2)),
                        ((k % 2) * W // 2, HT + (k // 2) * HT // 2))
        sheet.save(os.path.join(a.preview, "qlink-columns.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
