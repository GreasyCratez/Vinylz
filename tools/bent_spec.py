"""bent_spec.py - Vinylz's BENT page: the vibrato pedal's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Vinylz's board).

The board is an analog vibrato: the bucket-brigade delay line (U2) and its clock driver (U3), the LFO op-amp (U1) on
its timing cap (C5), the output / regen amp (U4) and the microcontroller that runs the knobs (U5). The bends:
  CLOCK   a pot hot-glued into the BBD clock driver            -> the clock runs slow: longer, darker, aliasing grit
  TOUCH   two brass body contacts on the LFO timing cap         -> the wobble wanders with you, mains hum gets in
  REGEN   a bodge wire from the output back into the BBD input  -> feedback: flanger ring, then a runaway howl
  LEAK    a trimpot on the BBD's bias pin                       -> leaky buckets: grit, clock whine, smeared highs
  DRAG    an alligator lead from the LFO cap to ground          -> a hand on the platter: the pitch sags and drags
  THROW   the LFO op-amp's gain cranked into the rails           -> the sine squares off: the pitch jumps, not glides
  CAP     three timing caps taped above the switch              -> the LFO's cap: Stock, Slow (x 1/8), Audio (FM buzz)
  BEND    the toggle that switches all of it in (down = the stock pedal)
Olive solder mask (the pedal's olive-black paint), a warped record in the copper, REV GC-15.

The olive mask and the record are registered here, not in bent_board.py, so that file stays identical in every
plugin (MoodRing's copy is the master).
"""

import math

import bent_board as bb

# ---- Vinylz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("olive", dict(sub=(22, 24, 10), pour=(58, 62, 30), hi=(72, 78, 38), hi2=(98, 104, 54),
                                  hatch=(94, 100, 50), panel=(14, 15, 7), line=(222, 222, 198),
                                  dim=(204, 204, 172), edge=(12, 13, 4), bevel=(90, 96, 46)))

_mascot_mask = bb.mascot_mask


def _record_mask(kind, x, y, s=1.0):
    """A warped record on its spindle, with the tone arm riding the wave (Vinylz's mascot)."""
    if kind != "warped record":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def disc_outline(rx, ry, wob, n=96):
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n
            r = 1.0 + wob * math.sin(3 * a + 0.6)        # three warps round the edge
            pts.append(T(110 + math.cos(a) * rx * r, 78 + math.sin(a) * ry * r - wob * 18 * math.sin(2 * a)))
        return pts

    d.polygon(bb.pts(disc_outline(104, 62, 0.07)), fill=255)                            # the record, warped
    for rx, ry in ((88, 52), (74, 44), (60, 36)):                                       # grooves (cut out)
        g = disc_outline(rx, ry, 0.06)
        d.line(bb.pts(g + g[:1]), fill=0, width=bb.PW(2.2 * s))
    d.ellipse(bb.pts([T(82, 61), T(138, 95)]), fill=0)                                  # the label ...
    d.ellipse(bb.pts([T(88, 65), T(132, 91)]), fill=255)
    d.ellipse(bb.pts([T(106, 75), T(114, 81)]), fill=0)                                 # ... and the spindle hole
    # the tone arm, gold, riding the warp
    extras.append(([T(232, 6), T(226, 40), T(196, 70), T(160, 58)], 5.0))
    extras.append(([T(160, 58), T(146, 52)], 7.0))                                      # head shell
    dots.append((T(232, 6)[0], T(232, 6)[1], 9 * s))                                    # pivot
    for k in range(4):                                                                  # wobble lines beside it
        extras.append((bb.bezier(T(-14 - k * 3, 40 + k * 14), T(-24 - k * 3, 46 + k * 14), T(-4 - k * 3, 52 + k * 14),
                                 T(-14 - k * 3, 58 + k * 14), 12), 1.6))
    return m, extras, dots


bb.mascot_mask = _record_mask

POT = (100, 236)      # the CLOCK pot, hot-glued
U3 = (268, 282)       # BBD clock driver
U2 = (566, 282)       # the bucket brigade
REGEN = (872, 236)    # regen trimpot
VGG = (1064, 236)     # bias trimpot (LEAK)
C5 = (250, 410)       # LFO timing cap
U1 = (420, 410)       # LFO op-amp
GAIN = (540, 432)     # LFO gain trimpot (THROW)
U4 = (904, 300)       # output / regen amp


def film_cap(d, x, y, label, w=40, h=22, col=(196, 120, 40)):
    """A boxy film cap, the LFO timing cap."""
    d.rounded_rectangle([bb.P(x - w / 2), bb.P(y - h / 2), bb.P(x + w / 2), bb.P(y + h / 2)], radius=bb.P(4),
                        fill=col, outline=tuple(int(c * 0.5) for c in col), width=bb.PW(1))
    d.line(bb.pts([(x - w / 2 + 4, y - h / 2 + 4), (x + w / 2 - 4, y - h / 2 + 4)]),
           fill=tuple(min(255, c + 60) for c in col), width=bb.PW(1.5))
    d.text((bb.P(x), bb.P(y + 1)), label, font=bb.sys_font("consolab.ttf", 11), fill=(40, 24, 10), anchor="mm")


def parts(d, lyr):
    _ = lyr
    # the BBD, its clock driver and the CLOCK pot hot-glued into it
    bb.pot(d, POT[0], POT[1], 24, "CLOCK")
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["CLK DRV", "~100k"], print_size=13)
    bb.silk_text(d, (U3[0] - 70, U3[1] - 44), "U3", 14)
    bb.dip(d, U2[0], U2[1], 16, 176, 56, ["BBD  4096", "BUCKET BRIGADE"], print_size=14)
    bb.silk_text(d, (U2[0] - 110, U2[1] + 38), "U2", 14)
    bb.electrolytic(d, 404, 214, 13, "C2 22u")
    bb.film_box(d, 700, 214, 44, 20, "220n")
    # TOUCH: two brass body contacts by the LFO cap
    bb.body_contact(d, 470, 202)
    bb.body_contact(d, 520, 202)
    # REGEN and LEAK trimpots
    bb.trimpot(d, REGEN[0], REGEN[1], 26, 120)
    bb.silk_text(d, (REGEN[0] - 26, REGEN[1] + 20), "REGEN", 12)
    bb.trimpot(d, VGG[0], VGG[1], 26, 60)
    bb.silk_text(d, (VGG[0] - 14, VGG[1] + 20), "VGG", 12)
    # the LFO: op-amp, timing cap, gain trim (THROW)
    film_cap(d, C5[0], C5[1], "1u")
    bb.silk_text(d, (C5[0] - 14, C5[1] - 30), "C5", 13)
    bb.dip(d, U1[0], U1[1], 8, 90, 40, ["LFO", "TL072"], print_size=13)
    bb.silk_text(d, (U1[0] - 70, U1[1] - 4), "U1", 14)
    bb.trimpot(d, GAIN[0], GAIN[1], 24, 10)
    bb.silk_text(d, (GAIN[0] - 18, GAIN[1] + 18), "GAIN", 12)
    # output / regen amp
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["OUT", "NE5532"], print_size=13)
    bb.silk_text(d, (U4[0] + 54, U4[1] - 6), "U4", 14)


def on_tape(d, lyr):
    _ = lyr
    # CAP: three timing caps taped above the switch (Stock, Slow, Audio)
    for x, label, col in ((717, "1u", (196, 120, 40)), (801, "10u", (40, 60, 150)), (885, "1n", (200, 60, 50))):
        film_cap(d, x, 446, label, w=46, h=24, col=col)
        bb.leads(d, (x - 12, 458), (x - 16, 470), 2)
        bb.leads(d, (x + 12, 458), (x + 16, 470), 2)


PRODUCT = "Vinylz"
TABS = ["PEDAL", "HIDDEN", "DIPS", "MIDI", "BENT"]
ACTIVE = 4
DEMO = {"Clock": (0.35, "/ 1.9"), "Touch": (0.4, "40 %"), "Regen": (0.3, "30 %"), "Leak": (0.0, "Off"),
        "Drag": (0.25, "25 %"), "Throw": (0.55, "55 %"), "Cap": (0, ""), "Bend": (1, "")}

SPEC = dict(
    mask="olive",
    title="VINYLZ",
    rev="REV GC-15",
    mascot=("warped record", 1000, 292, 0.62),
    seed=15,
    top=[
        dict(kind="knob", param="Clock", name="Clock", to=(POT[0], 202), pad_dx=POT[0] - 23),
        dict(kind="knob", param="Touch", name="Touch", to=(470, 186), pad_dx=470 - 343),
        dict(kind="knob", param="Regen", name="Regen", to=(REGEN[0], 222), pad_dx=REGEN[0] - 663),
        dict(kind="knob", param="Leak", name="Leak", to=(VGG[0], 222), pad_dx=VGG[0] - 983),
    ],
    bottom=[
        dict(kind="knob", param="Drag", name="Drag", to=(C5[0], 424), pad_dx=C5[0] - 23),
        dict(kind="knob", param="Throw", name="Throw", to=(GAIN[0], 446), pad_dx=GAIN[0] - 343),
        dict(kind="seg", param="Cap", name="LFO Cap", options=["Stock", "Slow", "Audio"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U3[0] + 48, U3[1]), (U2[0] - 100, U3[1])],                                     # clock -> BBD
        [(U3[0] + 48, U3[1] + 12), (420, 294), (440, 314), (U2[0] - 100, 314)],
        [(U2[0] + 88, 270), (640, 270), (660, 250), (REGEN[0] - 14, 250)],             # BBD out -> regen
        [(U2[0] + 88, 296), (U4[0] - 46, 296)],                                         # BBD out -> out amp
        [(C5[0] + 20, C5[1]), (U1[0] - 46, C5[1])],                                     # cap -> LFO
        [(U1[0] + 46, U1[1] - 8), (480, 360), (500, 340), (U2[0] - 40, 340), (U2[0] - 40, U2[1] + 40)],   # LFO -> clock
        [(VGG[0], 250), (VGG[0], 270), (1040, 290), (1040, 300)],
    ],
    parts=parts,
    tape=[(801, 450, 262, 46, 0.8, 41)],
    on_tape=on_tape,
    wires=[
        ((POT[0] + 10, POT[1] + 38), (140, 330), (200, 330), (U3[0] - 40, U3[1] + 20), (240, 200, 40)),       # pot -> clock driver
        ((470, 214), (470, 260), (330, 360), (C5[0] + 8, C5[1] - 10), (236, 236, 236)),                     # touch -> LFO cap
        ((520, 214), (530, 260), (430, 330), (U1[0], U1[1] - 22), (236, 236, 236)),                         # touch -> LFO
        ((U4[0] + 40, U4[1] - 8), (970, 270), (930, 230), (REGEN[0] + 12, REGEN[1] + 8), (60, 160, 236)),    # out -> regen
        ((REGEN[0] - 10, REGEN[1] - 8), (820, 180), (640, 180), (U2[0] + 60, U2[1] - 30), (60, 160, 236)),   # regen -> BBD in
        ((VGG[0] - 12, VGG[1] - 6), (1000, 190), (760, 200), (U2[0] + 82, U2[1] - 24), (226, 60, 60)),       # leak -> bias pin
    ],
    leads=[((C5[0] - 20, C5[1] + 6), (150, 452), 200, 0, (220, 40, 40), 50)],
    glue=[(POT[0], POT[1] + 4, 30, 24)],
    kapton=[(612, 226, 40, 16, -10, 23)],
    sticker=(1206, 318),
    notes=[
        (126, 146, "slow the clock", 19, -3),
        (540, 150, "touch here", 20, 3),
        (838, 160, "feed it back", 19, -2),
        (1100, 168, "leaky", 20, 4),
        (64, 444, "drag it", 21, -6),
        (434, 458, "throw it", 20, -3),
        (690, 390, "spin speed", 19, -4, bb.PAINT_RED),
        (1120, 448, "flip it", 20, -5),
    ],
    arrows=[[(112, 440), (130, 428), (150, 420)]],
    circles=[(U2[0], U2[1], 110, 50)],
    skulls=[(1222, 172, 10)],
    stars=[(40, 186), (1244, 446)],
    tag=(980, 420),
    legend=(604, 352),
)
