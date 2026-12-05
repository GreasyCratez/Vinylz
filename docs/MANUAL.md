# Vinylz manual

Vinylz is a stereo insert effect for standalone MPCs. It models a bucket-brigade (BBD) vibrato and chorus pedal
(Warped Vinyl HiFi-style). A low-frequency oscillator (LFO) moves the delay time of a BBD line. This changes the pitch
of the wet signal. The MIX knob sets the blend of dry and wet signal.

Not affiliated with or endorsed by the makers of the original hardware.

## Contents

1. [Signal flow](#signal-flow)
2. [General operation](#general-operation)
3. [PEDAL page](#pedal-page)
4. [HIDDEN page](#hidden-page)
5. [DIPS page](#dips-page)
6. [MIDI page](#midi-page)
7. [BENT page](#bent-page)
8. [MPC Sample (Knob FX)](#mpc-sample-knob-fx)
9. [Programs](#programs)
10. [Procedures](#procedures)
11. [Limits and CPU](#limits-and-cpu)

## Signal flow

```
input -+-----------------------------------------------------------------------------+-> MIX -> BYPASS -> output
       |                                                                             |
       +-> DRIVE -> compressor -> BBD delay line (LAG + DEPTH x LFO) -> expander -> TONE -+
```

* The dry path is exact. With MIX at 0, or in bypass, the output is the input.
* The pedal is mono. Vinylz runs the same circuit on the left and right channels. SPREAD moves the right channel's
  LFO behind the left channel's LFO.
* The bandwidth of the BBD follows its clock. A long LAG gives a darker and noisier wet signal.

## General operation

* Drag a knob up or down to change it. Double-tap a knob to open the large editor.
* Tap a legend under a toggle to select that position. You can also drag the lever.
* Tap a footswitch to change its state.
* Touch a control to put its Q-Link bank on the Q-Link knobs. The README lists the banks of each page.
* All values show on the screen. The RPM display shows "33 rpm", "45 rpm" and "78 rpm" at those record speeds.

## PEDAL page

The pedal face. The HIDDEN OPTIONS panel is at the right of the same page.

| Control | Range | Default | Function |
|---|---|---|---|
| Tone | LP 20 kHz to 1.5 kHz, Flat, HP 20 Hz to 1.2 kHz | Flat | Tilts the wet signal. Turn left for a darker sound, right for a thinner sound. |
| Lag | 0.7 ms to 30 ms | 3.8 ms | Sets the base delay of the BBD. Short is vibrato. Long is chorus with a delay. |
| Mix | Dry, 1 % to 99 %, Wet | 50 % | Sets the blend of dry and wet signal. 50 % gives chorus. Wet gives vibrato. |
| RPM | 0.08 Hz to 14 Hz | 1.4 Hz | Sets the LFO rate. |
| Depth | Off, 1 % to 100 % | 38 % | Sets the LFO width (up to 7 ms of delay change). |
| Warp | 5 / 95 to Even to 95 / 5 | Even | Sets the split between the rise and the fall of each LFO cycle. Left: fast rise, slow fall. Right: slow rise, fast fall. |
| Tap Div | 1 / 3, 2 / 6, 4 / 8 | 1 / 3 | Sets the LFO cycles for each tap (1, 2 or 4; 3, 6 or 8 with the Tap Div 3 dip). In hold mode it selects R, - or +. |
| Shape A (RISE) | Sine, Tri, Square | Sine | Sets the wave shape of the rise. |
| Shape B (FALL) | Square, Tri, Sine | Sine | Sets the wave shape of the fall. The order is mirrored, as on the pedal. |
| Tap (TAP / HOLD) | footswitch | | Tap tempo. In hold mode, the function of Tap Div operates while you hold it on. |
| Preset | L, LIVE, R | LIVE | Plays the left or right preset slot. LIVE plays the controls as they are. |
| Engage (BYPASS) | On, Off | On | Switches the effect on or off, with a 10 ms fade. |

## HIDDEN page

The same screen as PEDAL. The Q-Links now operate the HIDDEN OPTIONS panel.

| Control | Range | Default | Function |
|---|---|---|---|
| Ramp | 20 s to 0.1 s | 1.4 s | Sets the ramp and bounce time. On the pedal this is the second function of TONE. |
| Hiss | Off, 1 to 127 | 24 | Sets the level of the BBD noise. |
| Exp Active (EXP) | Off, On | Off | Tells Vinylz that an expression pedal is connected. EXPRESSION then operates. |
| Comp Trim | Off, 1 % to 100 % | 50 % | Sets the strength of the compander around the BBD. The level does not change. |
| Drive | -12 dB to +12 dB | +0.0 dB | Sets the level into the BBD. Vinylz compensates the level after the BBD. Only the overload changes. |
| Expression | 0 to 127 | 0 | The position of the expression pedal. |
| Spread | Mono, 1 to 180 deg | Mono | Moves the right channel's LFO behind the left channel's LFO. This makes the effect stereo. |
| Clock Div | Whole, Half, Q Trip, Quarter, Eighth, 16th | Quarter | Sets the LFO cycle length when MPC TEMPO is on FOLLOW. |
| MIDI Clock (MPC TEMPO) | Ignore, Follow | Ignore | Follow: the LFO rate locks to the MPC tempo. |

Hiss, Drive and Spread are not on the pedal. At their default values, the sound is the same as the pedal.

## DIPS page

The two dip-switch banks of the pedal. All dip settings are saved with each preset slot.

ASSIGN bank (left):

| Switch | Function |
|---|---|
| Ramp Lag, Ramp Mix, Ramp RPM, Ramp Depth, Ramp Warp | Selects the knobs that ramp, or that follow the expression pedal. |
| Bounce | On: the knobs move back and forth. Off: one ramp each time you engage the effect. |
| Hold | On: TAP / HOLD operates while held, not as a tap. Tap Div selects R, - or +. |
| MoToByp | Momentary bypass on the pedal. Vinylz saves this switch, but it has no effect (see Limits). |

DIRECTION bank (right):

| Switch | Positions | Function |
|---|---|---|
| Dir Lag, Dir Mix, Dir RPM, Dir Depth, Dir Warp | Rise, Fall | Sets the ramp direction of each knob. It also sets the polarity of the expression pedal. |
| Tap Ctl | RPM, Ramp | RPM: taps set the LFO rate. Ramp: taps set the ramp time (at half speed). |
| Tap Div 3 | 1 2 4, 3 6 8 | Sets the cycles for each tap that the Tap Div toggle selects. |
| Sweep | Bottom, Top | Bottom: the ramp goes from 0 to the knob value. Top: from the knob value to full. |

## MIDI page

| Control | Range | Default | Function |
|---|---|---|---|
| Expression | 0 to 127 | 0 | The position of the expression pedal (the same control as on HIDDEN). |
| Clock Div | Whole to 16th | Quarter | The same control as on HIDDEN. |
| MIDI Ch | 1 to 16 | 6 | The MIDI channel of the original pedal, for the CC map only. Vinylz sends no MIDI. |
| MPC TEMPO (MIDI Clock) | Ignore, Follow | Ignore | The same control as on HIDDEN. |
| SAVE L, SAVE R | button | | Stores the current settings in the left or right preset slot. |
| EXP ON (Exp Active) | Off, On | Off | The same control as on HIDDEN. |

The right side of the page shows the CC map of the original pedal. [CC-MAP.md](CC-MAP.md) has the full map.

## BENT page

The BENT page shows the circuit board of the pedal with circuit bends. These controls are not on the pedal. They
have no CC. All bends have no effect while BEND is down (Off). Then the output is the same as the stock effect, bit
for bit.

| Control | Range | Default | Function |
|---|---|---|---|
| Clock | Stock, / 1.0 to / 8.0 | Stock | Divides the BBD clock. The delay gets longer and darker, with aliasing. |
| Touch | Off, 1 % to 100 % | Off | Body contacts on the LFO. The rate moves at random and follows the input level. Adds a little hum. |
| Regen | Off, 1 % to 100 % | Off | Feeds the output back into the BBD. Low values ring like a flanger. High values howl. |
| Leak | Off, 1 % to 100 % | Off | Leaky BBD buckets: level droop, grit and a faint clock whine. |
| Drag | Off, 1 % to 100 % | Off | Random drops in pitch that then recover, as a hand on a turntable platter. |
| Throw | Off, 1 % to 100 % | Off | Drives the LFO into its supply rails. Every wave shape becomes more square. |
| Cap (LFO Cap) | Stock, Slow, Audio | Stock | Changes the LFO timing capacitor. Slow: 1/8 of the rate. Audio: 40 Hz to 3 kHz, a light FM buzz. |
| Bend | Off, On | Off | Switches all bends on. |

## MPC Sample (Knob FX)

On the MPC Sample, Vinylz has no pages. Six parameters are on the knobs:

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Mix | Warp |
| 2 | RPM | Lag |
| 3 | Depth | Tone |

All other controls keep the values of the loaded program.

## Programs

| # | Name | Description |
|---|---|---|
| 1 | Init | All controls at their default values. |
| 2 | Lush Chorus | Long lag, 50 % mix, slow rate. |
| 3 | Seasick | Full wet vibrato, medium rate, wide depth. |
| 4 | Warped Platter | Slow, deep vibrato with a fast rise and a dark tone. |
| 5 | Spinning Cabinet | Fast vibrato, wide stereo spread. |
| 6 | Square Jumps | Square rise and square fall: the pitch jumps between two values. |
| 7 | Slow Wax Swell | Depth ramps up and down (Bounce). |
| 8 | Flange Lag Bounce | Lag ramps up and down: a slow flange sweep. |
| 9 | Tape Lean | Slow rise and fast fall, triangle fall. |
| 10 | Whammy Pedal | Full wet. EXPRESSION bends the pitch. |
| 11 | Stereo Wide | Chorus with 180 degrees of spread. |
| 12 | Bent: Melted Wax | Slow clock, leaky buckets, drag. |
| 13 | Bent: Runaway Groove | High regeneration and touch. |
| 14 | Bent: Buzz Cut | Audio-rate LFO cap and throw. |
| 15 | Bent: Hand Brake | Strong drag, slow LFO cap, throw. |

## Procedures

### Set the tap tempo

1. Make sure that the Hold dip is off.
2. Set Tap Div to the number of LFO cycles for each tap.
3. Tap TAP / HOLD two or more times at the tempo you want.
4. To go back to the knob rate, turn RPM.

### Ramp a knob

1. On the DIPS page, set the ASSIGN dip of the knob to on (for example, Ramp Depth).
2. Set the DIRECTION dip of the same knob to Rise or Fall.
3. Set Sweep to Bottom or Top.
4. Set Ramp on the HIDDEN page to the ramp time.
5. Set Bounce to on for a continuous movement.
6. Engage the effect. The ramp starts each time you engage it.

### Use the expression control

1. Push EXP on the HIDDEN page (or EXP ON on the MIDI page).
2. Set the ASSIGN dips of the knobs that you want to move.
3. Turn EXPRESSION. Automate it, or assign it to a Q-Link.
4. To bend the pitch directly, set all ASSIGN dips to off.

### Lock the LFO to the MPC tempo

1. Set MPC TEMPO to FOLLOW.
2. Set Clock Div to the cycle length that you want.
3. Start the sequencer. The LFO stays in phase with the song.

### Store and recall a preset slot

1. Set the controls to the sound that you want.
2. On the MIDI page, push SAVE L or SAVE R.
3. Set the preset toggle to L or R to play the slot. The controls on the screen do not move.
4. Touch a control to take over from the slot value for that control.
5. Set the preset toggle to LIVE to play the controls as they are.

The preset slots are saved with the project. The footswitch states are not part of a slot.

### Control the original pedal from the MPC

Vinylz cannot send MIDI. To control the original pedal with the same values, see [CC-MAP.md](CC-MAP.md).

## Limits and CPU

* MoToByp has no effect. A touch screen has no "hold the footswitch" action, so BYPASS always latches.
* The MPC gives effect plugins no MIDI input and does not pass MIDI output. MIDI Ch and the CC map are for reference.
* The pedal's manual gives no numbers. The ranges of Lag, Depth, RPM, Ramp, Drive and Spread are estimates.
* CPU: about 0.4 % of one desktop core for each stereo instance (0.5 % with all bends on). An MPC core is slower.
  Expect a few percent of one core. This was not measured on an MPC.
