// scrub_params.h - Scrubz parameter list and its map onto the creative compressor pedal's MIDI CCs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// Every knob parameter holds the pedal's own value range (0..127) and every CC number below is the one in the pedal
// maker's MIDI manual (briefs/Scrubz-ref/midi-manual.pdf): face knobs 14-19, ramp speed 20, toggles 21-23 (1 / 2 / 3),
// hidden options 24-33, footswitches 102-106, dips 61-68 / 71-78. See docs/CC-MAP.md.

#pragma once

namespace scp {

enum P
{
    // --- param 0: LEVEL (ours; the host nudges parameter 0 on every load: an output level is harmless) ------------
    kLevel,
    // --- the pedal face, top row then second row, left to right -------------------------------------------------
    kDynamics, kSens, kWet,                    // DYNAMICS, SENSITIVITY (RAMP), WET
    kAttack, kEq, kDry,                        // ATTACK, EQ, DRY
    kRelease, kMode, kPhysics,                 // the three toggles: RELEASE, MODE, PHYSICS
    kAux, kPreset, kEngage,                    // AUX footswitch (swell), preset toggle, BYPASS footswitch
    kSagMax,                                   // BYPASS held: DYNAMICS maxed out (the pedal's CC 106)
    // --- hidden options (both footswitches held), in the order of the knobs / toggles that set them -------------
    kGateRel,                                  // under DYNAMICS:    gate release, slower .. faster
    kGateThr,                                  // under SENSITIVITY: gate threshold, lower .. higher
    kSwellIn,                                  // under WET:         swell in, 100 ms .. 4 s
    kUserRel,                                  // under ATTACK:      the RELEASE toggle's middle time, 50 ms .. 1.5 s
    kBalance,                                  // under EQ:          envelope balance (high-pass on the control path)
    kSwellOut,                                 // under DRY:         swell out, 100 ms .. 4 s
    kEnvType,                                  // under RELEASE:     Analog / Combo / Adaptive
    kShiftyMode,                               // under MODE:        Shifty follows a gate (ASR) or the envelope (Env)
    kSpreadRoute,                              // under PHYSICS:     SPREAD acts on the EQ / both / the volume effects
    // --- outside the box (ours) ---------------------------------------------------------------------------------
    kRamp,                                     // ramp / bounce speed (SENSITIVITY's other job on the pedal, CC 20)
    kExpression, kExpActive,                   // the virtual expression pedal (CC 100); plugged in or not
    kScBus,                                    // which DualBank SC Send bus the SIDECHAIN dip listens to
    // --- dip switches: left bank CONTROL (61-68), right bank CUSTOMIZE (71-78) ------------------------------------
    kDipDynamics, kDipAttack, kDipEq, kDipDry, kDipWet, kDipBounce, kDipSweep, kDipPolarity,
    kDipMiso, kDipSpread, kDipLatch, kDipSidechain, kDipGate, kDipMotion, kDipSwellAux, kDipDusty,
    // --- MIDI / misc --------------------------------------------------------------------------------------------
    kMidiCh, kSaveL, kSaveR,
    // --- BENT page: circuit bends on the compressor board, all inert while Bend is down ---------------------------
    kBPump, kBBleed, kBRipple, kBUpside, kBStarve, kBHiss, kBEmph, kBend,
    kNumParams
};

// The pedal's CC per parameter (-1 = plugin only). From the maker's MIDI manual.
constexpr int kCC[kNumParams] = {
    -1,                         // Level (ours)
    14, 15, 16,                 // Dynamics, Sensitivity, Wet
    17, 18, 19,                 // Attack, EQ, Dry
    21, 22, 23,                 // Release, Mode, Physics (1 / 2 / 3 = left / middle / right)
    103, -1, 102,               // Aux (swell), Preset, Bypass
    106,                        // Dynamics max
    24, 25, 26, 27, 28, 29,     // gate release, gate sens, swell in, user release, balance filter, swell out
    31, 32, 33,                 // envelope mode, shifty mode, spread routing
    20,                         // ramp speed
    100, -1,                    // expression (EOM)
    -1,                         // SC bus (ours)
    61, 62, 63, 64, 65, 66, 67, 68,
    71, 72, 73, 74, 75, 76, 77, 78,
    -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

}  // namespace scp
