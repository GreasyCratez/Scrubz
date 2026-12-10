# Scrubz CC map

**The pedal's own chart.** These numbers come from the original pedal's MIDI manual (MIDI channel 2 by default), so
an MPC MIDI track can drive the real pedal with the same values you see on Scrubz's knobs. Inside the MPC the plugin
gets no MIDI (effects receive none), so there these are labels: automate the parameters instead.

| CC | Control | Values | Scrubz parameter |
|---|---|---|---|
| 14 | DYNAMICS | 0-127 | Dynamics (1) |
| 15 | SENSITIVITY | 0-127 | Sensitivity (2) |
| 16 | WET | 0-127 | Wet (3) |
| 17 | ATTACK | 0-127 | Attack (4) |
| 18 | EQ | 0-127 | EQ (5) |
| 19 | DRY | 0-127 | Dry (6) |
| 20 | RAMP SPEED | 0-127 | Ramp (23, ours on the screen) |
| 21 | RELEASE toggle | 0-1 fast, 2 user, 3+ slow | Release (7): 0 / 1 / 2 |
| 22 | MODE toggle | 0-1 shifty, 2 manual, 3+ modulated | Mode (8): 0 / 1 / 2 |
| 23 | PHYSICS toggle | 0-1 wobbly, 2 off, 3+ twitchy | Physics (9): 0 / 1 / 2 |
| 24 | NOISE GATE RELEASE | 0-127 | Gate Release (14) |
| 25 | NOISE GATE SENS | 0-127 | Gate Thresh (15) |
| 26 | SWELL IN | 0-127 | Swell In (16) |
| 27 | USER RELEASE | 0-127 | User Release (17) |
| 28 | BALANCE FILTER | 0-127 | Env Balance (18) |
| 29 | SWELL OUT | 0-127 | Swell Out (19) |
| 31 | ENVELOPE MODE | 0-1 analog, 2 hybrid, 3+ adaptive | Env Type (20): Analog / Combo / Adaptive |
| 32 | SHIFTY MODE | 0-1 ASR shifty, 3 env shifty | Shifty Mode (21): ASR / Envelope |
| 33 | SPREAD ROUTING | 0-1 EQ, 2 both, 3+ vol/comp | Spread Route (22): EQ / Both / Volume |
| 52 | RAMP / BOUNCE on / off | 0 / 1+ | (the CONTROL dips) |
| 61-68 | left dips: DYNAMICS, ATTACK, EQ, DRY, WET, BOUNCE, SWEEP (B 0 / T 1+), POLARITY (F 0 / R 1+) | | Ramp Dynamics .. Polarity (27-34) |
| 71-78 | right dips: MISO, SPREAD, LATCH, SIDECHAIN, NOISE GATE, MOTION, SWELL AUX, DUSTY | | MISO .. Dusty (35-42) |
| 100 | EXPRESSION (EOM) | 0-127 | Expression (24) |
| 102 | BYPASS | 0 / 1+ | Engage (12) |
| 103 or 105 | SWELL (AUX) | 0 / 1+ | Aux (10) |
| 104 | ALT (hidden) MENU | 0 exit / 1+ enter | (the hidden options are always on screen) |
| 106 | DYNAMICS MAX (hold right switch) | 0 / 1+ | Sag Max (13) |
| 111 | PRESET SAVE | 1-122 | (SAVE L / SAVE R) |
| PC 0..122 | recall preset; 0 = live | | (the Preset toggle; factory programs) |

The toggles count 1 / 2 / 3 on the pedal and 0 / 1 / 2 in Scrubz (send 1, 2, 3 to the pedal). Not on a CC: Level and
SC Bus (ours), the Preset toggle itself, the BENT page.
