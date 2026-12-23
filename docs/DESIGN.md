# Vinylz engineering notes

Sources: the Warped Vinyl HiFi user manual and its MIDI section. Only facts (controls, CC numbers, dip functions)
come from them. All code and art are original.

## Files

| File | Contents |
|---|---|
| `src/vinyl_engine.h` | The DSP, with no framework: BBD, two-half LFO, compander, filters, ramper, bends. |
| `src/vinyl_params.h` | The parameter order (48 parameters, frozen) and the CC map. |
| `src/Vinylz.cpp` | Parameters, tap and hold, ramping and expression, MPC tempo, preset slots, programs, value text. |
| `tests/dsp_test.cpp` | DSP checks (`python tools/build_all.py test`). |
| `tools/make_skin.py` | The skin from code. One layout table makes TUI.json, Q-Links.json and the previews. |
| `tools/bent_board.py` | The family's shared BENT board drawer. It is identical to the master copy. Do not edit it here. |
| `tools/bent_spec.py` | This plugin's board: parts, wires, notes, the olive mask and the warped-record mascot. |
| `tools/make_screenshot.py` | Makes the catalog screenshot `docs/screenshots/vinylz.png` (1280 x 640) from the offline render. |
| `tools/release.py` | Makes the OpenMPC release zips, checksums and pull-request text (see `docs/RELEASING.md`). |

## Engine

* **BBD.** A 64k-sample ring buffer, read with Hermite interpolation. The delay is LAG + DEPTH x LFO. The delay
  follows its target with a time constant equal to the delay. Its rate of change is limited to +-0.6 samples per
  sample. Square wave shapes thus give pitch steps without clicks.
* **Bandwidth.** 1024 stages at delay d run at 512/d Hz. The anti-alias and reconstruction low-pass filters are at
  0.4 x that frequency, with a 16 kHz limit. A long LAG is darker and has more hiss.
* **Compander.** A compressor before the BBD and the matching expander after it. The gains update every 16 samples.
  COMP TRIM sets the strength. The level does not change at any setting (tested).
* **LFO.** Each cycle has two halves: the rise with SHAPE A and the fall with SHAPE B. WARP moves the split between
  0.05 and 0.95 of the cycle. The sine is a polynomial (`sinQ`). There is no transcendental function call per sample.
* **TONE.** A tilt filter on the wet path only. Centre is flat. Left is a low-pass, right is a high-pass.
* **Stereo.** Both channels run the same circuit. SPREAD delays the right channel's LFO by up to 180 degrees.
* **Bypass.** A 10 ms fade. The dry path is exact: MIX 0 and bypass give the input back bit for bit (tested).

## Ranges

The manual gives no numbers. Vinylz uses these values:

| Control | Range | Note |
|---|---|---|
| LAG | 0.7 ms to 30 ms, squared taper | 0.7 ms gives vibrato with no audible delay. |
| DEPTH | 0 ms to 7 ms of sweep, squared | About +-20 % pitch at 5 Hz at full depth. |
| RPM | 0.08 Hz to 14 Hz, exponential | 33 1/3, 45 and 78 rpm (0.56, 0.75, 1.3 Hz) are at knob values 48, 55, 69. |
| RAMP | 20 s to 0.1 s per half-cycle | The same range as other GreasyCratez pedals. |
| DRIVE | -12 dB to +12 dB into the BBD | Compensated after the BBD. Only the overload changes. |
| Tap | 1, 2 or 4 (3, 6 or 8) LFO cycles per tap interval | As the manual describes TAP DIV. |
| MoToByp | stored, no effect | A touch screen has no momentary footswitch hold. BYPASS latches. |

## Threads and realtime

* Vinylz never calls the host, never writes its own parameters and starts no threads.
* `prepare()` and `reset()` only set a flag. The engine resets at the start of the next block, on the audio thread.
* TAP and SAVE L / SAVE R act on each change of their parameter. Nothing has to reset them.
* The preset toggle plays the stored values until their control moves (held values, audio thread only).
* There is no allocation, lock or I/O in `process()`.

## BENT page

Seven bends. Each one operates only when `bend && knob > 0`. The bends use their own random generator, so the stock
output never changes. Tests compare the output bit for bit with Bend off, at three base settings.

| Bend | Algorithm |
|---|---|
| Clock | Divides the BBD clock by 1 to 8 (`1 + 7 s^2`): longer delay, lower bandwidth, aliasing. |
| Touch | The LFO rate wanders and follows the input level. A little mains hum is added. |
| Regen | Feeds the output back into the BBD input. |
| Leak | Bucket droop, added grit and a faint clock whine. |
| Drag | Random events: the pitch sags, then catches up. |
| Throw | Overdrives the LFO into its rails, so every shape gets more square. |
| Cap | Stock, Slow (x 1/8) or Audio (40 Hz to 3 kHz, shallow FM). |

All bends are bounded (tested with all of them at full). With all bends on, Vinylz uses about 0.5 % of a desktop
core.

## Skin

* Olive-black enamel, gold foil print, turned brass knobs, an Art Deco VINYLZ word drawn from polygons, two records around
  the footswitches, a red LO-FI badge. The hidden panel is a darker inset.
* Q-Link banks, one Q-Link frame each:
  * PEDAL: three columns of four (knob, knob, toggle, footswitch or preset), `"Bank Direction": "Column"`.
  * HIDDEN: three columns of three, `"Column"`.
  * DIPS: four banks of four adjacent switches. The pedal's dip strip is horizontal, so each bank reads left to right.
  * MIDI: one bank, the row of three knobs (Expression, Clock Div, MIDI Ch).
  * BENT: the family's shared board, two rows of four panels, `"RowTopDown"`.
* Each PEDAL and HIDDEN frame has the same gap on all sides. `docs/skin-preview/qlink-columns.png` shows them.

## CPU

About 0.4 % of one desktop core per stereo instance (host simulator timing). Not measured on an MPC.

## Black and silver face (0.3.0, 2026-12-22)

The owner sent a photo of the original pedal and asked for a 3D copy at the family's scale. Followed: near-black box, turned
aluminium knobs with black lines, gold line print, a thin box round DEPTH, WARP and both shape toggles (our label: Wave Shape),
lamp / name / footswitch in one line, a scroll line joining the footswitches, lower-case tagline, OUT / IN on the sides.
Ours: the VINYLZ letters (`tools/nouveau.py`, our own strokes, no font), gold record grooves round the footswitches, value
windows, wider box. The olive paint, brass knobs, sunburst, coloured labels, 33 / 45 and the red sticker are gone (LO-FI is a
small gold ring on the hidden panel); the TAP lamp is red instead of amber. The two shape legends are 50 px wide at a 55 px pitch
to leave room for the box. Kit change in this copy only: knob style keys `aniso`, `aniso_rot`, `cut` (brushed fan of light).
DIPS and MIDI are the same flat pages in the new black, silver and gold; BENT keeps its olive board.

## 3D face (0.2.0, 2026-12-22)

Skin only; `skins/Q-Links.json` is byte-identical to 0.1.3's. PEDAL and HIDDEN are one baked page: `tools/face3d.py` holds the
artwork and the flat positions, `tools/stomp3d/` is the family kit (its README has the loop), `tools/chassis/` the checked-in
results. Re-bake with `python tools/stomp3d/bake.py` (Blender 5.1); `build_all.py` never needs Blender.
The word, frame, speed lines and tags are gold twice over, as ink (always readable) and as foil (they glint); small words are ink only.
The wave legends are drawn by `face3d.wave_legend`. The Greasy.wtf mark stands on the hidden panel, where it has room to be read.
