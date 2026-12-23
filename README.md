# Vinylz

Vinylz is a bucket-brigade vibrato and chorus insert effect for standalone Akai MPCs (Warped Vinyl HiFi-style).

![Vinylz, PEDAL page](docs/screenshots/vinylz.png)

The PEDAL page shows the pedal face: six knobs, three toggles, two footswitches and a preset toggle. The other pages
hold the hidden options, the 16 dip switches, MIDI and tempo settings, and a BENT page with seven circuit bends.
Every knob value is the CC value of the original pedal. The full manual is [docs/MANUAL.md](docs/MANUAL.md).

Not affiliated with or endorsed by the makers of the original hardware.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

**With the OpenMPC Plugin Manager:** find Vinylz (id `vinylz`) in the [OpenMPC catalog](https://open-mpc.github.io/),
select it and push **Apply**.

**By hand:**

1. Download `Vinylz-<version>-mpc-sdk.zip` from the [Releases](../../releases) page.
2. Unzip it.
3. Copy the folder `GreasyCratez - VST - Vinylz` into the folder `VST2 Plugins` at the root of an MPC drive.
4. Restart the MPC.
5. Add Vinylz as an insert effect: **External VST Plugins > GreasyCratez > Vinylz**.

To remove Vinylz, delete the folder.

## MPC Sample (Knob FX)

Vinylz also runs on the MPC Sample as a Knob FX. You need firmware 1.4.0 or later. Set **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support**. Install Vinylz through the microSD card in SD Card Access mode. The
MPC Sample shows no plugin pages. The other controls keep the values of the loaded program.

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Mix | Warp |
| 2 | RPM | Lag |
| 3 | Depth | Tone |

## Pages and Q-Links

Touch a control to put its Q-Link bank on the four Q-Link knobs. The tables give each bank's controls in Q-Link
order (the top Q-Link knob first).

| Page | Bank 1 | Bank 2 | Bank 3 | Bank 4 |
|---|---|---|---|---|
| PEDAL | Tone, RPM, Tap Div, Tap | Lag, Depth, Shape A, Preset | Mix, Warp, Shape B, Engage | |
| HIDDEN | Ramp, Hiss, Exp Active | Comp Trim, Drive, Expression | Spread, Clock Div, MIDI Clock | |
| DIPS | Ramp Lag, Ramp Mix, Ramp RPM, Ramp Depth | Ramp Warp, Bounce, Hold, MoToByp | Dir Lag, Dir Mix, Dir RPM, Dir Depth | Dir Warp, Tap Ctl, Tap Div 3, Sweep |
| MIDI | Expression, Clock Div, MIDI Ch | | | |
| BENT | Clock, Touch, Regen, Leak | Drag, Throw, Cap, Bend | | |

* PEDAL and HIDDEN: each bank is one column of the screen, from top to bottom.
* DIPS: each bank is four adjacent switches of the horizontal dip strip, from left to right.
* MIDI: the bank is the row of three knobs, from left to right.
* BENT: each bank is one row of four panels (top row: bank 1, bottom row: bank 2), from left to right.

| PEDAL | HIDDEN | DIPS |
|---|---|---|
| ![PEDAL](docs/skin-preview/Vinylz%20-%20PEDAL.png) | ![HIDDEN](docs/skin-preview/Vinylz%20-%20HIDDEN.png) | ![DIPS](docs/skin-preview/Vinylz%20-%20DIPS.png) |

| MIDI | BENT |
|---|---|
| ![MIDI](docs/skin-preview/Vinylz%20-%20MIDI.png) | ![BENT](docs/skin-preview/Vinylz%20-%20BENT.png) |

## Tested on

| Version | Device | MPC OS | Date |
|---|---|---|---|
| 0.1.0 | MPC Key 61 | 3.10.1.12 | 2026-12-05 |
| 0.1.1 | MPC Key 61 | 3.10.1.12 | 2026-12-06 |
| 0.1.2 | MPC Key 61 | 3.10.1.12 | 2026-12-12 |
| 0.1.3 | MPC Key 61 | 3.11.0.12 | 2026-12-20 |
| 0.3.0 | MPC Key 61 | 3.11.0.12 | 2026-12-22 |

0.3.0 is a new face only: sound, parameters and Q-Links are the same as in 0.1.3.

The record is in [tested.json](tested.json).

## Build from source

Put this repo in `plugins/Vinylz` of [Akai's MPC Plugin SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk).
Run `python tools/build_all.py` (Python with Pillow). The steps for a release are in [docs/RELEASING.md](docs/RELEASING.md).

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT, see [LICENSE](LICENSE). All DSP is original. The skin uses Barlow Semi Condensed and Sedgwick Ave (SIL Open Font
License, [tools/fonts/](tools/fonts/)). Engineering notes: [docs/DESIGN.md](docs/DESIGN.md).

## Changes

* **0.3.0** (2026-12-22): new face: black enclosure, turned aluminium knobs, gold line print, a hand-drawn art-nouveau name, and a line box round the wave-shape controls. Same controls in the same places. Sound, parameters, Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
* **0.2.0** (2026-12-22): the PEDAL and HIDDEN pages in 3D: the pedal and its hidden-options panel on a wooden desk, turned metal knobs, bigger print, glass value windows. Sound, parameters, Q-Links unchanged.
* **0.1.3** (2026-12-20): BENT page: the Greasy.wtf mark replaces the old crate logo. Sound, parameters, Q-Links unchanged.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-06): Level-matched: switching it on no longer jumps in volume against the dry signal (mix law: a linear MIX with a modulated copy lost about 3 dB at noon, now normalised, x1 at both ends and x1.41 in the middle, soft-limited; saved projects with a mid MIX get louder; Bent: Runaway Groove self-oscillates, exempt).
* **0.1.0** First version: pedal face, hidden options, 16 dip switches, preset slots, tap and hold, ramping,
  expression, MPC tempo sync, BENT page, 15 programs.
