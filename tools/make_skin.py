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
import face3d      # noqa: E402  the PEDAL / HIDDEN page as a 3D scene (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)
import bent_spec   # noqa: E402  (registers Vinylz's olive mask and warped-record mascot)

CHASSIS = os.path.join(HERE, "chassis")
CH = None           # stomp3d.Chassis, loaded in main()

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
# Palette: black paint, turned silver knobs, gold print
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (46, 46, 49)        # black enclosure, a touch lighter at the top
BODY_LO = (24, 24, 27)
PRINT = (222, 194, 128)       # gold print
PRINT_SOFT = (160, 136, 84)
PRINT_LIT = (246, 222, 164)   # live values in the pedal's windows
PRINT_DARK = (24, 20, 10)     # text on a lit gold legend
BRASS = (176, 177, 180)       # knob silver
BRASS_HI = (244, 244, 246)
BRASS_LO = (84, 85, 90)
POINTER = (14, 14, 16)
HID_BG_TOP, HID_BG_BOT = (30, 30, 33), (14, 14, 16)
HID_LINE = (190, 162, 100)
HID_TEXT = (240, 226, 186)
HID_HI = (150, 120, 60)
VINYL = (16, 16, 18)
RED = (226, 38, 43)           # GreasyCratez red: the badge, the LEDs, the record label
DIP_RED = (204, 52, 46)
DIP_RED_HI = (226, 82, 72)
DIP_RED_LO = (150, 30, 30)
SIDE = (52, 52, 56)           # enclosure side (DIP tab)
RED_LED = (255, 70, 60)
AMBER_LED = (255, 176, 50)
BG_TOP, BG_BOT = (24, 24, 26), (8, 8, 9)
W, HT = 1280, 628
SS = 4

FACE_X, HID_X, STRIP = face3d.FACE[0], face3d.HID[0], face3d.STRIP
PILL_DY = 22                  # MIDI page: value pill top, below the knob's bottom edge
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
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def draw_pedal_tab():
    return CH.background()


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


def face_widgets():
    """PEDAL / HIDDEN tabs (same screen), in FLAT page positions: tools/face3d.py builds the 3D scene from this table
    and skin.place() moves every control to where it landed on the baked page."""
    F, wg = face3d, []
    face_knobs = (("Tone", "RPM"), ("Lag", "Depth"), ("Mix", "Warp"))
    hid_knobs = (("Ramp", "Hiss"), ("Comp Trim", "Drive"), ("Spread", "Clock Div"))
    for col in range(3):
        for r, ky in enumerate((F.K1Y, F.K2Y)):
            for px, names in ((FACE_X, face_knobs), (HID_X, hid_knobs)):
                if px == HID_X:
                    ky = (F.HK1Y, F.HK2Y)[r]
                wg.append(dict(kind="knob", param=names[col][r], cx=cx_of(px, col), cy=ky, wy=ky + F.WIN_DY, size=F.KNOB, style="silver",
                               ww=F.WIN_W, wh=F.WIN_H))
    f0, f1, f2 = (cx_of(FACE_X, c) for c in range(3))
    h0, h1, h2 = (cx_of(HID_X, c) for c in range(3))
    wg.append(dict(kind="knob", param="Expression", cx=h1, cy=F.RS_Y, wy=F.RS_Y + 74, size=F.EXP_KNOB, style="silver", ww=F.WIN_W, wh=F.WIN_H))

    def legend(param, k, n, img, text, x, y, w, h=27, fg=F.INK, size=18, **kw):
        wg.append(dict(kind="legend", param=param, idx=k, n=n, x=int(x), y=int(y), w=w, h=h, img=img, text=text, fg=fg, hi=F.GOLD,
                       on_fg=F.DARK, size=size, track=1.0, **kw))

    # the three toggles, each with its printed legends below (touch a legend to select it; drag the lever too)
    toggles = (("Tap Div", (("1/3", None), ("2/6", None), ("4/8", None)), True),
               ("Shape A", (("SIN", "sine"), ("TRI", "tri"), ("SQR", "square")), True),
               ("Shape B", (("SQR", "square"), ("TRI", "tri"), ("SIN", "sine")), False))
    for col, (p, legends, rising) in enumerate(toggles):
        x = cx_of(FACE_X, col)
        wg.append(dict(kind="lever", param=p, cx=x, cy=F.TOG_Y, pos=(-1, 0, 1), frames=3))
        for k, (t, icon) in enumerate(legends):
            kw = dict(icon=icon, rising=rising, draw=face3d.wave_legend) if icon else {}
            legend(p, k, 3, "lg_f%d_%d" % (col, k), t, *(((x - 80 + k * 55), F.LEG_Y - 13, 50) if icon else ((x - 91 + k * 62), F.LEG_Y - 13, 58)), **kw)
    # preset toggle (small) with L / LIVE / R
    wg.append(dict(kind="lever", param="Preset", cx=f1, cy=F.PRE_Y, pos=(-1, 0, 1), s=0.8, frames=3))
    for k, (t, w) in enumerate((("L", 44), ("LIVE", 58), ("R", 44))):
        legend("Preset", k, 3, "lg_preset_%d" % k, t, f1 + (k - 1) * 60 - w / 2, F.PRE_Y + 20, w)
    # footswitches + LEDs (the skin draws the LEDs straight from the footswitch parameters)
    for x, p, strip in ((f0, "Tap", "led_tap.png"), (f2, "Engage", "led_engage.png")):
        wg.append(dict(kind="led", param=p, cx=x, cy=F.LED_Y, r=7.5, colors=[RED_LED], strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=F.FS_Y, size=F.FS))
    # hidden: MPC tempo (MIDI CLOCK) lever with IGNORE / FOLLOW, bottom right; EXP key, bottom left
    wg.append(dict(kind="lever", param="MIDI Clock", cx=h2, cy=F.MC_Y, pos=(-1, 1), frames=2))
    for k, t in enumerate(("IGNORE", "FOLLOW")):
        legend("MIDI Clock", k, 2, "lg_mc_%d" % k, t, h2 - 78 + k * 80, F.MC_Y + 27, 76, fg=F.HLINE)
    wg.append(dict(kind="button", param="Exp Active", cx=h0, cy=F.KEY_Y, size=92, text="EXP", text_on="EXP ON", sizes=[20], lit=(255, 206, 110),
                   ink=F.CREAM, ink_on=F.DARK, on="btn_exp_on.png", off="btn_exp_off.png"))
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


cell_defs_size = {}


def value_colour(w):
    return PRINT_LIT if w["cx"] < 640 else HID_TEXT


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
            if skin.baked(wd):
                ch.append(skin.entry_for(wd, H, remap))
            elif k == "knob":
                name = cell_name(wd)
                cw, chh = cell_defs_size[name]
                ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
            elif k in ("legend", "pill"):
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
            elif k == "dip":
                ch.append(entry(p, "Button", button_data("dip_on.png", "dip_off.png", 1, 1),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", widgets_by_tab["face"], [skin.qrect(widgets_by_tab["face"], c, ch=CH) for c in FACE_COLS]),
             ("HIDDEN", 1, "bg_pedal.png", widgets_by_tab["face"], [skin.qrect(widgets_by_tab["face"], c, ch=CH) for c in HID_COLS]),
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


FACE_COLS = [["Tone", "RPM", "Tap Div", "Tap"], ["Lag", "Depth", "Shape A", "Preset"], ["Mix", "Warp", "Shape B", "Engage"]]
HID_COLS = [["Ramp", "Hiss", "Exp Active"], ["Comp Trim", "Drive", "Expression"], ["Spread", "Clock Div", "MIDI Clock"]]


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
        if skin.baked(wd):
            skin.preview(im, wd, assets, norm_of, DEMO_TEXT.get(p, str(DEMO.get(p, ""))), font(FONT_SEMI, 21), value_colour)
        elif k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k in ("legend", "pill"):
            if wd["n"] > 1:
                on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            else:
                on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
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
    ap.add_argument("--scene", help="only write the 3D scene for tools/stomp3d/bake.py into this folder")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if a.scene:
        face3d.build(face_widgets()).export(a.scene)
        return
    global CH
    CH = stomp3d.Chassis(CHASSIS)
    face = skin.place(CH, face_widgets())
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_mid.png", knob_strip(MIDI_KNOB))
    skin.save_parts(CH, face, save, {"silver": dict(color=(14, 14, 16), width=4.6, edge=(255, 255, 255, 110), r1=.80)}, FONT_SEMI)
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

    bg_pedal = draw_pedal_tab()
    bg_dips, bg_midi = draw_dips_tab(), draw_midi_tab()
    # Value pills are printed into the backgrounds (an Image widget under the value label was not drawn on the MPC)
    for bg, widgets in ((bg_midi, midi_widgets()),):
        for wd in widgets:
            if wd["kind"] == "knob":
                dark = wd["vcol"] == HID_TEXT
                pill = pill_img(wd["pw"], (255, 236, 190, 22) if dark else (0, 0, 0, 110))
                bg.alpha_composite(pill, (wd["cx"] - wd["pw"] // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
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
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"])
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
    cell_defs.update(skin.defs(face, value_colour))
    tui = build_tui({"face": face, "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL (clean)", bg_pedal, face, None), ("PEDAL", bg_pedal, face, skin.qrect(face, FACE_COLS[0], ch=CH)),
                                 ("HIDDEN", bg_pedal, face, skin.qrect(face, HID_COLS[0], ch=CH)),
                                 ("DIPS", bg_dips, dips_widgets(), dip_qrect(0)),
                                 ("MIDI", bg_midi, midi_widgets(), midi_qrect())):
            render_preview(bg, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Vinylz - %s.png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Vinylz - BENT.png"))
        # every Q-Link column, for checking the rectangles
        sheet = Image.new("RGB", (W, HT * 2))
        for k, qr in enumerate(skin.qrect(face, c, ch=CH) for c in FACE_COLS):
            sheet.paste(render_preview(bg_pedal, face, assets, qr).convert("RGB").resize((W // 2, HT // 2)),
                        ((k % 2) * W // 2, (k // 2) * HT // 2))
        for k, qr in enumerate(skin.qrect(face, c, ch=CH) for c in HID_COLS):
            sheet.paste(render_preview(bg_pedal, face, assets, qr).convert("RGB").resize((W // 2, HT // 2)),
                        ((k % 2) * W // 2, HT + (k // 2) * HT // 2))
        sheet.save(os.path.join(a.preview, "qlink-columns.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
