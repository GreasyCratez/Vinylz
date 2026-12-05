# Vinylz CC map

Source: the Warped Vinyl HiFi user manual (MIDI section). The default MIDI channel of the pedal is 6. Each Vinylz knob
value is the value that the pedal reads on that CC. You can send a setting from the plugin to the pedal with no
change. The same map is in `src/vinyl_params.h` (`kCC`) and on the MIDI page of the skin.

| Plugin parameter | CC | Values the pedal reads | Note |
|---|---|---|---|
| Tone | 14 | 0-127 | |
| Lag | 15 | 0-127 | |
| Mix | 16 | 0-127 | |
| RPM | 17 | 0-127 | |
| Depth | 18 | 0-127 | |
| Warp | 19 | 0-127 | |
| Ramp (hidden) | 20 | 0-127 | The second function of TONE on the pedal. |
| Clock Div | 21 | 0 whole, 1 half, 2 quarter triplet, 3 quarter, 4 eighth, 5 sixteenth | The plugin's choice index is the value. |
| MIDI Clock | 51 | 0 ignore, 127 follow | |
| Tap | 93 | any value | One tap for each message. |
| Expression | 100 | 0-127 | |
| Engage (BYPASS footswitch) | 102 | 0 bypass, 127 on | |
| Preset | PC | PC 0 = live, PC 1 = right slot, PC 2 = left slot | |
| Tap Div, Shape A, Shape B, the 16 dips | none | | The pedal has no CCs for its toggles and dip switches. Set them on the pedal. |
| Comp Trim, Spread, Hiss, Drive, Exp Active, BENT page | none | | Plugin only. Comp Trim is a trimmer inside the pedal. |

## Control the original pedal from an MPC

The MPC gives effect plugins no MIDI and does not pass plugin MIDI output. Vinylz thus cannot send this map. To
control the pedal with the same values:

1. Connect the MPC's MIDI output (or a USB MIDI interface) to the pedal's MIDI input. The pedal needs a MIDI box or
   adapter for its TRS jack.
2. Make a MIDI track. Set its output to that port and to channel 6 (or the channel set on the pedal).
3. Set the MPC Q-Links (Project or Track mode) to send CC 14-19 for the six knobs, CC 20 for Ramp and CC 100 for
   expression.
4. Record automation on the same CCs to record knob movements.
5. Send Program Change 1 or 2 to recall the right or left preset of the pedal. Send 0 for live.
