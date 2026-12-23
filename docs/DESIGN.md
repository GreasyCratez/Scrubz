# Scrubz: design notes

Two-stage creative compressor modelled on the **Chase Bliss Clean** (2024: analog, true-stereo VCA compressor with a
dynamic EQ, swells, sag, a physics-modelled envelope and Dusty overdrive). Asked for by the user on 2026-12-09
("Please make a copy of Chase Bliss Clean ... follow the handbook ... be as accurate as you can ... checkout Tone3000
for any IR"). Name **Scrubz** proposed by Claude (a crate digger cleans records by scrubbing them; the family's z
plural), **not yet confirmed by the user**. uid `Scrz`, BENT REV **GC-59** (seafoam, scrubbing brush). Built on the
Ghostz 0.2.0 shell (no threads, no host calls, pedal-style preset hold, deferred reset, ramp / bounce / expression),
with Quackz's sidechain bus reader (`src/scbus.h`, DualBank SC Send).

## Sources

All in `briefs/Scrubz-ref/` (reference only; nothing copied into the plugin):

- `manual.pdf` / `manual.txt`: the maker's 23-page manual (controls, hidden options, compression zones, EQ modes,
  swells, Dusty, dips, ramping, signal-flow page).
- `midi-manual.pdf` / `midi-manual.txt`: the maker's MIDI manual **with a full CC chart**. So, unlike Ghostz, every
  CC number in `docs/CC-MAP.md` is the pedal's own, not our reading.
- `quick-start.pdf`, product photos `photo_front.jpg` (straight-on, the face reference), `photo_angle.jpg`,
  `dips.jpg` / `dips_zoom.jpg` (the back edge with both dip banks), manual spreads `manual_pg*.jpg`.
- **TONE3000** (tone3000.com, checked 2026-12-09): no capture or IR of this pedal. Searching "chase bliss clean" and
  "chase bliss" found only NAM captures of other pedals (Brothers AM, Automatone Preamp MkII). A compressor cannot
  be captured faithfully anyway: an IR holds a linear, time-invariant response and a NAM model a near-static
  nonlinearity, while a compressor's whole sound is its time-varying gain. So nothing from TONE3000 is used; see the
  handbook (`design-recipes.md`, "Read the real thing") for when it is worth checking.
- All DSP is original.

## What the manual says, and what we did with it

| Pedal | Manual | Scrubz |
|---|---|---|
| Two stages | stage one "shape-shifting" compressor, stage two "automatic" hard limiter that follows stage one | stage one VCA compressor; stage two a fast peak limiter whose threshold sits 9 dB (5 dB when fully feed-forward) over what stage one should be putting out for the input, so it only catches what slips past the attack. Stands down with SIDECHAIN (it would follow the key, not the audio) |
| SENSITIVITY (RAMP) | the threshold; higher = more sensitive; ramp speed while ramping | threshold -2 dBFS (0) .. -46 dBFS (127), **our range**, sized for MPC line level. The ramp speed is its own RAMP knob (ours, CC 20) so SENSITIVITY keeps its job while ramping |
| DYNAMICS | compression in the first half (2:1, 4:1, 10:1 on the manual's drawing), hard limiting from noon blending feedback into feed-forward, then sag | ratio 10^(d/63): 2:1 at 19, 4:1 at 38, 10:1 at 63 (measured 2.0 / 4.0 / 10.1); feedback detector there (its loop slows the attack at high ratios, scaled back so ATTACK keeps its time). 64..104 infinite ratio, feedback -> feed-forward blend (measured +0.4 dB out for +12 dB in). 104..127 sag: overcompression (louder plays quieter, up to -0.35 dB/dB), a supply that droops (-5 dB) and sputters (random drop-outs, more the harder you play). Measured: +15 dB in -> -9.8 dB out at 127 |
| ATTACK | 0.5 ms .. 300 ms; also speed of the moving EQ and MOTION | 0.5 x 600^(v/127) ms. Measured to 63 % of gain reduction: 5 ms at 0 (detector window included), 285 ms at 127. Speed for MOTION / MODULATED: 8 Hz (0) .. 0.1 Hz (127), our reading |
| RELEASE toggle | Fast 50 ms, User (hidden, default 650 ms), Slow 1.5 s | the same; measured 53 ms / 1.08 s (Slow measured on a 4:1 feedback setting: the curve's tail, not the coefficient) |
| ENVELOPE TYPE (hidden) | Analog; Adaptive (times adapt, knobs set the slowest); Combo (analog attack, adaptive release) | Adaptive attack speeds up with the overshoot (1 + over/3 dB); adaptive release speeds up to 5x after short peaks (gain reduction above its 0.5 s average). Default Combo (middle): **our reading**, the manual does not say |
| PHYSICS | spring model: wobbly / stable / twitchy | a mass-spring between the envelope and the VCA: Wobbly 4.5 Hz, damping 0.3; Stable bypasses it; Twitchy 16 Hz, damping 0.05, knocked at random ~12 times a second. Measured spread of loud-note levels: 0.0 / 2.9 / 1.8 dB |
| EQ + MODE | one knob, CCW cuts highs, CW cuts lows, noon off. SHIFTY moves to full range while you play (ATTACK / RELEASE speed); MANUAL fixed; MODULATED around the knob while you play (ATTACK = speed), fades when you stop | 2-pole state-variable filter, Q 0.8: low-pass 20 kHz -> 250 Hz (CCW), high-pass 20 Hz -> 2.5 kHz (CW), noon bypassed (measured 0.00 dB at 100 Hz and 8 kHz; -62 dB at 8 kHz fully CCW; -56 dB at 100 Hz fully CW). MODULATED swings 0.6 x the knob's distance from noon, so noon is off in every mode as the manual says |
| SHIFTY MODE (hidden, MIDI only in the manual: "ASR shifty" / "ENV shifty") | not described beyond the chart | ASR: a gate on the threshold, moves at attack / release speed. Envelope: follows how far over the threshold you play (18 dB = full). **Our reading** |
| SPREAD | stereo: comp, EQ and swells each get their own motion; independent L / R envelopes. EQ: Manual flickers, Modulated auto-pans, Shifty pans smoothly | unlinked detectors, the right side 1.35x slower and its spring 1.3x higher; swells 1.5x slower on the right; Manual EQ flickers L/R on every new note, Modulated runs the right LFO half a cycle behind, Shifty moves the right side 1.7x slower |
| SPREAD ROUTING (hidden) | EQ / Both / Vol-Comp | the same |
| Swell (AUX) | Dynamic (default): swell in over threshold, out under it. Manual (SWELL AUX dip): one swell per press, hold = mute | Dynamic as described (quadratic fade, SWELL IN / OUT 100 ms .. 4 s, 0.64 s at noon: our range). Manual: every touch of AUX starts one swell from silence. Holding cannot be read from a touch button, so "hold to mute" is not there |
| BYPASS held | maxes out the sag | SAG MAX latch button (CC 106) |
| LATCH dip | footswitches latch instead of momentary | saved, does nothing: touch buttons already latch |
| NOISE GATE dip + hidden threshold / release | mutes the input when you are not playing | peak gate on the input (wet and dry): -90 .. -30 dBFS, release 2 s .. 20 ms, 1 ms open |
| ENVELOPE BALANCE (hidden) | filters lows out of the control signal (also the sidechain) | one-pole high-pass on the detector, 20 Hz .. 1.2 kHz |
| MOTION dip | DYNAMICS = depth, ATTACK = rate; only while playing | the amount of compression swings between none and DYNAMICS while you play |
| DUSTY dip | the limiter (a clipping circuit) set loose: crumbly overdrive, SENSITIVITY = threshold; affects wet and dry | at the end of the chain: asymmetric soft clip whose threshold SENSITIVITY sets (-6 .. -36 dB), a small crossover dead zone that crumbles the decay, partial make-up so the level falls gently as it gets dirtier. Measured THD+N 18 % at SENSITIVITY 100 on a -6 dBFS sine |
| MISO dip | mono in, stereo out | (L+R)/2 into both channels |
| SIDECHAIN dip + 1/8" input | the compressor follows an external signal | the MPC has no sidechain input for plugins: the detector follows a **DualBank SC Send** bus (SC BUS, ours, SC 1..4; the shared-memory bus of `src/scbus.h`, as Quackz and DualBank 2). Measured 19 dB of ducking |
| Emphasis filters | cassette-style noise reduction around the compressor | first-order shelf +12 dB (1.5 kHz zero, 6 kHz pole) before stage one and its exact inverse after the EQ: the detector hears more top, the output is flat |
| CONTROL dips | DYNAMICS, ATTACK, EQ, DRY, WET ride the ramp / expression; BOUNCE; SWEEP B / T; POLARITY F / R | the same (Ghostz's Ramper). Expression with no dip on moves SENSITIVITY, as the manual says |
| Presets | L / R slots on the toggle, saved by holding the footswitches; 122 via MIDI | Preset L / Live / R + SAVE L / SAVE R buttons (MoodRing's hold); 30 factory programs instead of MIDI slots |
| WET / DRY | "a healthy boost" | off .. -40 dB .. unity at noon .. +18 dB: **our range** |

Not in Scrubz: the LED's compression brightness (the skin draws LEDs from parameters only; a meter would need host
calls), CV / expression jacks and MIDI (the MPC gives effects no MIDI: the CCs are labels; automate the parameters),
the 122 MIDI preset slots, the factory-reset gesture.

## Levels (house rule)

`briefs/level_check.exe` 2026-12-09: defaults -1.5 / +0.7 dB (pluck / pad), every program -2.0 .. +2.8 dB, highest
peak 0.86 (Twitchy Nerves), every other program 0.82 or under. Rechecked on the final 0.1.0 build. The real pedal has no
auto make-up, so the programs set WET (and LEVEL where WET ran out); Init's WET is 93 (+8.3 dB) because the default
compression (4:1 at -20 dBFS) takes about that much off a full-scale MPC signal.

## CPU

PC: 0.47 % of one core for 20 s of stereo at the busiest settings (sag + twitchy + modulated EQ + spread + swell +
gate + motion + Dusty). The gain computer, EQ coefficients, spring and swells run once per 8 samples. Not measured on
the MPC.

## Face

Art direction: `briefs/Scrubz-skin-brief.md`. Reference: `briefs/Scrubz-ref/photo_front.jpg`; side by side in
`briefs/Scrubz-ref/compare.png` (`face_compare.py`). Drawn in `tools/make_skin.py`, BENT board from `tools/bent_spec.py`.

| Real pedal | Scrubz |
|---|---|
| Cream enamel box, red top jacks | Same, satin cream with fine grain; the red top strip drawn at the top edge |
| Green DYNAMICS / SENSITIVITY / ATTACK / EQ knobs, blue WET / DRY, white line pointers | Same colours, knurled skirts, white pointers; a value slot under each (ours: a touch screen needs the number) |
| DYNAMICS arc with the pinch and sag marks | Same arc and both marks |
| Green lines from ATTACK and EQ down to RELEASE and MODE | Same |
| Three chrome toggles, RELEASE / MODE / PHYSICS | Chrome toggles seen from above (nut and ball), three positions |
| Wordmark "clean": tall, very condensed lowercase, green / blue / red, overlaps print black | "scrubz" in the same manner (Archivo Black, squeezed to 40 %, 'b' ascender like the real 'l'), overlaps print near-black |
| AUX, preset and BYPASS LEDs, preset toggle, two footswitches, maker's mark | Same layout; the Greasy.wtf mark in place of the maker's mark |
| Hidden options: knob functions printed only in the manual | Drawn on the right half as a dark HIDDEN OPTIONS panel, each control under the name of the knob it lives under |
| 16 dip switches on the back | DIPS page: both red banks, OFF up / ON down, Sweep B/T and Polarity F/R as on the real pedal, a line for each |

The spin (ours): soap bubbles rise off the 'z', the biggest one a record with grooves and a red label: a crate
digger's record scrub.

What still differs: the labels are heavier than the real thin print (kept for reading on the MPC screen); our face
is shorter than the real enclosure (the screen is 1280 x 628), so the wordmark sits closer to the toggles. The
wordmark was narrowed and made taller after the first review (2026-12-09) to match the real logo's proportions.

### 3D face (0.2.0)

PEDAL / HIDDEN is one baked picture: `tools/face3d.py` (artwork and hardware in flat page positions) goes through
`tools/stomp3d/` (Blender) into `tools/chassis/`, which `make_skin.py` reads; a normal build needs no Blender. Glossy ivory
enamel, turned and knurled green and blue aluminium knobs, the wordmark in three raised overprinted inks, soap bubbles with
a rainbow film, a powder-coated graphite panel. The pinch and sag marks stand at the feet of the DYNAMICS arcs, as on the
real pedal. The hidden panel is the densest of the family: its knobs are small (45 px) and low so that every "under ..."
caption and range word stays whole. SAG MAX is a push key with its own lamp. Order, places and Q-Links are those of 0.1.4.
The kit's LEDs already glow, so the old `led_glow.py` step is gone from the build.
