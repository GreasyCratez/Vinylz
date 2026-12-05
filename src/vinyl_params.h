// vinyl_params.h - Vinylz parameter list and its map onto the vibrato pedal's MIDI CCs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping depend on it).
// Only ever append.
//
// Every knob parameter holds the pedal's own MIDI value (0..127), so a plugin value is the CC value the real pedal
// wants (Warped Vinyl HiFi MIDI manual: CC 14-21, 51, 93, 100, 102; default MIDI channel 6). The pedal has no CCs for
// its toggles and dip switches. kCC below is that map; it is also drawn on the skin's MIDI tab and printed in
// docs/CC-MAP.md.

#pragma once

namespace vnp {

enum P
{
    // --- pedal face, in Q-Link rows (PEDAL tab, RowTopDown) -------------------------------------------------------
    kTone, kLag, kMix,                         // top knob row:     TONE (RAMP), LAG, MIX
    kRpm, kDepth, kWarp,                       // second knob row:  RPM, DEPTH, WARP
    kTapDiv, kShapeA, kShapeB,                 // toggle row:       TAP DIV (1 2 4 / 3 6 8 / R - +), wave shape A, B
    kTap, kPreset, kEngage,                    // bottom row:       TAP/HOLD footswitch, preset toggle, BYPASS footswitch
    // --- hidden options (HIDDEN tab): the alternate knob and the trimmers inside the box --------------------------
    kRamp,                                     // TONE's other job: ramp / bounce time (CC 20)
    kComp, kSpread,                            // compander trim (inside the pedal), stereo spread (plugin)
    kExpression, kHiss, kDrive,                // expression (CC 100), BBD hiss, input drive into the BBD
    kExpActive, kMidiClock,                    // expression pedal plugged in; follow the MPC's tempo (CC 51)
    // --- dip switches: left bank ASSIGN, right bank DIRECTION (left to right) ---------------------------------------
    kDipLag, kDipMix, kDipRpm, kDipDepth, kDipWarp, kDipBounce, kDipHold, kDipMoToByp,
    kDirLag, kDirMix, kDirRpm, kDirDepth, kDirWarp, kDipTapCtl, kDipTapDiv3, kDipSweep,
    // --- MIDI / misc --------------------------------------------------------------------------------------------
    kClockDiv, kMidiCh, kSaveL, kSaveR,
    // --- BENT page: circuit bends, all inert while Bend is down -----------------------------------------------------
    kBClock, kBTouch, kBRegen, kBLeak, kBDrag, kBThrow, kBCap, kBend,
    kNumParams
};

// CC number per parameter (-1 = plugin only, no pedal CC).
constexpr int kCC[kNumParams] = {
    14, 15, 16,
    17, 18, 19,
    -1, -1, -1,
    93, -1, 102,
    20,
    -1, -1,
    100, -1, -1,
    -1, 51,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    21, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

}  // namespace vnp
