# Scrubz

![Scrubz](docs/screenshots/scrubz.png)

Scrubz is a creative compressor insert effect for standalone Akai MPCs, in the style of a two-stage analog VCA
compressor pedal. It goes from transparent studio compression through hard
limiting into tube-like sag that falters and sputters when you dig in. It also has a dynamic EQ that moves with your
playing, volume swells, a spring-loaded envelope that can wobble or twitch, a crumbly overdrive mode, a noise gate,
stereo spread, and a sidechain that can follow your kick.

The first screen is split in two. The left half is the pedal face: six knobs, three toggles, two footswitches and a
preset toggle. The right half is HIDDEN OPTIONS, the nine settings the real pedal hides under its knobs and toggles,
plus our own LEVEL, RAMP and SC BUS. The other pages hold the 16 dip switches, MIDI, and a BENT page with seven circuit
bends. Every knob value is the 0 to 127 position of the original pedal's knob, and the CC numbers are the original
pedal's own (docs/CC-MAP.md).

Not affiliated with or endorsed by the makers of the original hardware.

**Status:** 0.2.0 (2026-12-22): new 3D look, sound unchanged; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-22. 0.1.4 (2026-12-16): default LEVEL 100 -> 94 (-1 dB) so the default tone sits inside the house level window (was +4.1 dB on a -12 dBFS tone, the Wet default adds +8 dB). Built and tested offline; tested on an MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.

**Status:** 0.1.2 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged); tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.

**Earlier status: 0.1.0, built and tested on the computer (2026-12-09).** Installed on an MPC Key 61 on 2026-12-10.
Not tried on an MPC Sample or a 64-bit MPC.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

1. Copy the folder `GreasyCratez - VST - Scrubz` into the folder `VST2 Plugins` at the root of an MPC drive.
2. Restart the MPC.
3. Add Scrubz as an insert effect: **External VST Plugins > GreasyCratez > Scrubz**.

To remove Scrubz, delete the folder.

## MPC Sample (Knob FX)

Scrubz also runs on the MPC Sample as a Knob FX. You need firmware 1.4.0 or later. Set **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support**. Install Scrubz through the microSD card in SD Card Access mode. The
MPC Sample shows no plugin pages. The other controls keep the values of the loaded program.

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Dynamics | Attack |
| 2 | Sensitivity | EQ |
| 3 | Wet | Dry |

## The controls

| Control | What it does |
|---|---|
| DYNAMICS | How much: the first half is compression from 1:1 to 10:1, noon is hard limiting (feedback blending into feed-forward), the last part is **sag**: louder playing gets quieter, the supply droops and sputters. |
| SENSITIVITY | The threshold, -2 dBFS (left) to -46 dBFS (right). Turn it up until things start to move. |
| WET | The compressed signal's level: off, unity at noon, up to +18 dB. Compression takes level away, so you will usually need some. |
| ATTACK | How fast compression sets in, 0.5 ms to 300 ms. Also the speed of the moving EQ and of MOTION. |
| EQ | One knob: left cuts highs (down to 250 Hz), right cuts lows (up to 2.5 kHz), noon is off. |
| DRY | The uncompressed signal, same range as WET: parallel compression. |
| RELEASE | Fast (50 ms), User (a hidden option, 650 ms by default), Slow (1.5 s). |
| MODE | The EQ's mode. Shifty: moves to full range while you play, back when you stop. Manual: fixed. Modulated: swings round the knob while you play, ATTACK sets the speed. |
| PHYSICS | A spring between the envelope and the gain. Wobbly: soft wobbles. Stable: off. Twitchy: nervous and unstable. |
| AUX | Swells: your signal swells in whenever you play over the threshold and out when you stop. With the SWELL AUX dip, every touch of AUX starts one swell from silence. |
| BYPASS | On / off. The preset toggle recalls the L or R slot (SAVE L / SAVE R on the hidden half store the current settings). |
| SAG MAX | What holding BYPASS does on the pedal: DYNAMICS all the way up while it is on. |
| Hidden options | Gate release and threshold, swell in and out times (100 ms to 4 s), user release time, envelope balance (makes the compressor ignore bass, e.g. the kick), envelope type (Analog / Combo / Adaptive), Shifty mode (ASR or follows the envelope), spread routing (EQ / both / volume). |
| LEVEL (ours) | Output level, 100 = unity (default 94, -1 dB, level-matched). |
| RAMP (ours) | Ramp / bounce speed, 20 s to 0.1 s (on the pedal SENSITIVITY doubles as this). |
| SC BUS (ours) | With the SIDECHAIN dip on, the compressor listens to a **DualBank SC Send** bus (SC 1 to 4) instead of its own input. Put DualBank SC Send on your kick track, pick the same SC, and the program Kick Pump SC1 pumps to it. |
| Dip switches | CONTROL: which knobs ramp / bounce / follow expression (Dynamics, Attack, EQ, Dry, Wet), Bounce, Sweep, Polarity. CUSTOMIZE: MISO, Spread, Latch, Sidechain, Noise Gate, Motion, Swell Aux, Dusty. |

30 programs, from Init (clear 4:1 compression) through the manual's classic settings (Transparent Enhancer, Tight &
Lively, Parallel Pop), limiting, sag, wobbly and twitchy envelopes, moving EQs, stereo autopan and flicker, swells
and blips, Motion, Dusty overdrive, a gated drum setting and a sidechain pump, to six Bent programs. Every program is
level-matched to the dry signal (-2.0 to +2.8 dB).

## Pages and Q-Links

Touch a control to put its Q-Link bank on the four Q-Link knobs. Each bank is one column of the screen, top to bottom.

| Page | Banks (each bank one column, top to bottom) |
|---|---|
| PEDAL | Dynamics, Attack, Release · Sensitivity, EQ, Mode · Wet, Dry, Physics · Aux, Preset, Bypass |
| PEDAL, HIDDEN side (touch a hidden control) | Gate Release, User Release, Env Type, Level · Gate Thresh, Env Balance, Shifty Mode, Ramp · Swell In, Swell Out, Spread Route, SC Bus |
| DIPS | Dusty, Swell Aux, Motion, Noise Gate · Sidechain, Latch, Spread, MISO · Polarity, Sweep, Bounce, Wet · Dry, EQ, Attack, Dynamics |
| MIDI | Expression, MIDI Ch |
| BENT | Pump, Bleed, Ripple, Upside · Starve, Hiss, Emphasis, Bend |

In Program mode the Q-Links hold Level, Dynamics, Sensitivity, Wet · Attack, EQ, Dry, Release · Mode, Physics, Aux,
Bypass · Gate Thresh, Swell In, Swell Out, Ramp. SAG MAX and the SAVE buttons are touch only.

## What works, what does not

* Works (tested on the computer, `tests/dsp_test.cpp`): ratios measured 2.0 / 4.0 / 10.1 : 1 at DYNAMICS 19 / 38 /
  60; limiting lets +0.4 dB through for +12 dB in; sag turns +15 dB in into -9.8 dB out; attack 5 ms (0) to 285 ms
  (127) to 63 % of the gain change; release 53 ms (Fast) and about 1.1 s (Slow); EQ flat at noon, -62 dB at 8 kHz
  fully left, -56 dB at 100 Hz fully right; dynamic swells, manual swells, the noise gate, Dusty (18 % THD+N), the
  physics spring, spread, the sidechain bus (19 dB of ducking), bypass bit-exact, BENT off bit-identical, 30 s of
  random settings with no NaN or overs. host_sim PASS.
* Not like the pedal: the LEDs do not show the amount of compression (the screen draws them from the switches); holding
  a footswitch cannot be read from a touch button, so manual swells start on a touch (no "hold to mute"); the LATCH dip
  is saved but does nothing; the sidechain comes from a DualBank SC Send bus, not a jack; no CV, expression jack or
  MIDI inside the MPC (automate the parameters); two preset slots plus 30 programs instead of 122 MIDI presets.
* Every time constant the manual does not give (threshold range, wet / dry range, swell range, spring tunings, gate
  ranges) is our reading; `docs/DESIGN.md` lists them.

## CPU

About 0.5 % of one PC core at the busiest settings (20 s of stereo in 0.09 s). Not measured on the MPC yet; expect a
few percent of one core.

## BENT

The compressor's board after a circuit bender got to it (REV GC-59). Bend down = the stock pedal, bit for bit.

| Bend | What it does |
|---|---|
| Pump | The release cap leaks into an oscillation: the gain pumps on its own while it compresses. |
| Bleed | VCA control feed-through: every gain move thumps. |
| Ripple | The detector's smoothing cap lifted: the gain follows the waveform (grit and ring). |
| Upside | The ratio pushed past infinity: loud plays quieter than soft. |
| Starve | The VCA's rail starved: it clips low and lopsided, quiet bits drop out. |
| Hiss | Tape hiss into the VCA: it breathes with the compression. |
| Emphasis | The noise-reduction filters: Stock, Raw (no de-emphasis: bright), Swapped (dull in, bright out). |

## Look

The face follows the real pedal (cream enamel, green and blue knurled knobs, chrome toggles and footswitches, the
overlapping multicolour lowercase wordmark), with our own wordmark "scrubz" and a few soap bubbles rising off it, one
of them a record being washed: a crate digger's record scrub. Details in `docs/DESIGN.md`.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. Fonts: OFL (`tools/fonts/`). All DSP is original; the original pedal's manual
was used as a reference only.

## Changes

* **0.2.0** (2026-12-22): the pedal and its hidden options are now two real 3D boxes on a wooden desk, with bigger, clearer words. The chosen position of the hidden toggles lights up and can be touched. Every control is where it was. Sound, parameters, Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
* **0.1.4** (2026-12-16): the default LEVEL is 94 (-1 dB) instead of 100, so the default tone sits inside the house level window. Skin and BENT page: the Greasy.wtf mark replaces the old crate icon in the board's legend. Tested on an MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.
* **0.1.3** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.2** (2026-12-10): First release. Tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.
