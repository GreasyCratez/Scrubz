// scrub_engine.h - Scrubz DSP: a two-stage "creative compressor" modelled on the Chase Bliss Clean (an analog,
// true-stereo VCA compressor with sag, a dynamic EQ, swells and a physics-modelled envelope), plus a BENT page.
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. Knob values are the
// pedal's MIDI values (0..127 floats). All DSP is original; every time constant the maker's manual does not give is
// our reading and is listed in docs/DESIGN.md.
//
// Signal path, per channel (the maker's signal-flow page: pre-gain, pre-emphasis, compressor, EQ, de-emphasis,
// mixer, limiter; the envelope follower reads the input or the sidechain):
//
//   in -> [MISO: L+R to both] -> NOISE GATE (dip; hidden threshold / release)
//      -> PRE-EMPHASIS (first-order high shelf, +12 dB above ~6 kHz: the cassette-style noise reduction)
//      -> STAGE ONE  VCA compressor. SENSITIVITY = threshold, DYNAMICS = 1:1 .. 10:1 (feedback detector) in the first
//                    half, hard limiting from noon that blends feedback -> feedforward, then SAG (overcompression, a
//                    drooping supply that falters and sputters). ATTACK 0.5..300 ms, RELEASE toggle 50 ms / user /
//                    1.5 s, ENVELOPE TYPE analog / combo / adaptive, PHYSICS = a spring on the gain (wobbly /
//                    stable / twitchy), MOTION dip = the amount of compression swings while you play.
//      -> STAGE TWO  an automatic peak limiter that follows stage one's threshold and catches what slips through
//      -> DYNAMIC EQ one knob: counter-clockwise a low-pass comes down, clockwise a high-pass comes up, noon = off.
//                    Modes: SHIFTY (moves to full range while you play), MANUAL (fixed), MODULATED (an LFO while you
//                    play, ATTACK = speed)
//      -> DE-EMPHASIS (the exact inverse of the pre-emphasis)
//      -> MIXER  WET x wet level + DRY x dry level (each up to +18 dB, noon = unity)
//      -> SWELL  (AUX: dynamic swells in / out on the threshold, or manual swells with the SWELL AUX dip)
//      -> LIMITER / DUSTY  normally a transparent ceiling; DUSTY turns it into a crumbly overdrive whose threshold
//                    SENSITIVITY sets (affects wet and dry, as on the pedal)
//      -> x LEVEL (ours) -> safety ceiling -> BYPASS (10 ms fade; bypassed = the input bit for bit)
//
// SPREAD (dip): unlinked left / right detectors with different timing, stereo swells and stereo EQ motion (each EQ
// mode its own: flickers, auto-pan, smooth dynamic panning); SPREAD ROUTING picks which of those it touches.
// SIDECHAIN (dip): the envelope follower listens to a DualBank SC Send bus instead of the input (the MPC has no
// sidechain inputs for plugins; see scbus.h).
//
// CPU: the gain computer, EQ coefficients, physics and swells run at a control rate of one step per 8 samples, with
// the VCA gain interpolated per sample; the audio path is multiply-adds and a few divisions.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace scz {

constexpr float kPi = 3.14159265358979f;
constexpr int kCR = 8;   // control rate divider

// ----------------------------------------------------------------------------------------------------------------
// Knob laws (pedal 0..127 -> engineering units). Ends from the manual where it gives them, else our reading.
// ----------------------------------------------------------------------------------------------------------------
inline float clamp127(float v) { return std::clamp(v, 0.0f, 127.0f); }
inline float n127(float v) { return clamp127(v) / 127.0f; }

// SENSITIVITY: the threshold, -2 dBFS at 0 (only the loudest hits) .. -46 dBFS at 127 (everything).
inline float threshDb(float v) { return -2.0f - 44.0f * n127(v); }
// ATTACK: 0.5 ms .. 300 ms (the manual's numbers).
inline float attackMs(float v) { return 0.5f * std::pow(600.0f, n127(v)); }
// RELEASE toggle: Fast 50 ms, User (hidden option under ATTACK, 50 ms .. 1.5 s, default 650 ms), Slow 1.5 s.
inline float userRelMs(float v) { return 50.0f * std::pow(30.0f, n127(v)); }
inline float releaseMs(int pos, float user) { return pos <= 0 ? 50.0f : (pos >= 2 ? 1500.0f : userRelMs(user)); }
// DYNAMICS zones: compression 0..63 (ratio 1:1 .. 10:1), limiting 64..104 (feedback blends into feedforward),
// sag 104..127.
inline float ratioOf(float d) { return d < 63.5f ? std::pow(10.0f, clamp127(d) / 63.0f) : 1000.0f; }
inline float ffBlend(float d) { return std::clamp((d - 64.0f) / 40.0f, 0.0f, 1.0f); }
inline float sagZone(float d) { return std::clamp((d - 104.0f) / 23.0f, 0.0f, 1.0f); }
// WET / DRY: off at 0, -40 dB just above, unity at noon (64), +18 dB at 127 ("a healthy boost").
inline float levelDb(float v)
{
    const float c = clamp127(v);
    if (c >= 64.0f) return 18.0f * (c - 64.0f) / 63.0f;
    const float t = 1.0f - c / 64.0f;
    return -40.0f * t * std::sqrt(t);
}
inline float levelLin(float v) { return v < 0.5f ? 0.0f : std::pow(10.0f, levelDb(v) / 20.0f); }
// LEVEL (ours, param 0): square law, 100 = unity, 127 = +4.2 dB.
inline float outGain(float v) { const float s = clamp127(v) / 100.0f; return s * s; }
// SWELL IN / OUT: 100 ms .. 4 s.
inline float swellSec(float v) { return 0.1f * std::pow(40.0f, n127(v)); }
// GATE THRESHOLD: -90 dBFS (lower) .. -30 dBFS (higher). GATE RELEASE: 2 s (slower) .. 20 ms (faster).
inline float gateThrDb(float v) { return -90.0f + 60.0f * n127(v); }
inline float gateRelSec(float v) { return 2.0f * std::pow(0.01f, n127(v)); }
// ENVELOPE BALANCE: high-pass on the control signal, 20 Hz (all of it) .. 1.2 kHz (ignores the bass).
inline float balanceHz(float v) { return 20.0f * std::pow(60.0f, n127(v)); }
// ATTACK as a speed for MOTION and the MODULATED EQ: 8 Hz at the fastest attack .. 0.1 Hz at the slowest.
inline float motionHz(float v) { return 8.0f * std::pow(0.1f / 8.0f, n127(v)); }
// EQ knob -> -1 (all highs cut) .. 0 (off) .. +1 (all lows cut).
inline float eqPos(float v) { const float c = clamp127(v); return c < 64.0f ? (c - 64.0f) / 64.0f : (c - 64.0f) / 63.0f; }
// Ramp / bounce speed (ours, CC 20): one way takes 20 s at 0 .. 0.1 s at 127.
inline double rampSec(float v) { return 20.0 * std::pow(0.1 / 20.0, (double)n127(v)); }

inline float dbToLin(float db) { return std::pow(10.0f, db * 0.05f); }
inline float sinQ(float x)   // sin(2 pi x) for x in [0, 1), parabolic approximation (smooth enough for slow LFOs)
{
    float t = x - std::floor(x);
    t = t < 0.5f ? t : t - 1.0f;           // -0.5 .. 0.5
    const float y = 8.0f * t - 16.0f * t * std::fabs(t);
    return 0.775f * y + 0.225f * y * std::fabs(y);
}
// tanh-like rational clip, exact 0, slope 1 at 0, -> +-1
inline float softClip(float x) { const float u = std::clamp(x, -3.0f, 3.0f); return u * (27.0f + u * u) / (27.0f + 9.0f * u * u); }
// safety ceiling: transparent below 0.89, smooth to +-1
inline float ceiling(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.89f) return x;
    const float o = 0.89f + 0.11f * softClip((a - 0.89f) / 0.11f);
    return x < 0.0f ? -o : o;
}

struct Rng
{
    uint32_t s = 0x9E3779B9u;
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s & 0xFFFFFF) / 16777216.0f; }   // 0..1
    float bi() { return 2.0f * next() - 1.0f; }
};

// First-order filter y = b0 x + b1 x1 - a1 y1.
struct Fo
{
    float b0 = 1.0f, b1 = 0.0f, a1 = 0.0f, x1 = 0.0f, y1 = 0.0f;
    float run(float x) { const float y = b0 * x + b1 * x1 - a1 * y1; x1 = x; y1 = y; return y; }
    void clear() { x1 = y1 = 0.0f; }
};
// First-order shelf H(s) = (s/wz + 1) / (s/wp + 1) by the bilinear transform (no prewarp needed for this use).
inline void shelf(Fo& f, float fz, float fp, float fs)
{
    const float k = 2.0f * fs;
    const float wz = 2.0f * kPi * fz, wp = 2.0f * kPi * fp;
    // numerator s/wz + 1 -> (k/wz)(1 - z^-1)/(1 + z^-1) + 1
    const float nz0 = k / wz + 1.0f, nz1 = 1.0f - k / wz;
    const float dp0 = k / wp + 1.0f, dp1 = 1.0f - k / wp;
    f.b0 = nz0 / dp0; f.b1 = nz1 / dp0; f.a1 = dp1 / dp0;
}
inline void onePoleHp(Fo& f, float hz, float fs)
{
    const float c = std::exp(-2.0f * kPi * std::min(hz, 0.45f * fs) / fs);
    f.b0 = (1.0f + c) * 0.5f; f.b1 = -(1.0f + c) * 0.5f; f.a1 = -c;
}
inline void onePoleLp(Fo& f, float hz, float fs)
{
    const float c = std::exp(-2.0f * kPi * std::min(hz, 0.45f * fs) / fs);
    f.b0 = 1.0f - c; f.b1 = 0.0f; f.a1 = -c;
}

// Topology-preserving state-variable filter (low / high outputs), coefficients set at control rate.
struct Svf
{
    float g = 0.1f, k = 1.4f, a1 = 0.0f, a2 = 0.0f, a3 = 0.0f, ic1 = 0.0f, ic2 = 0.0f;
    void set(float hz, float q, float fs)
    {
        g = std::tan(kPi * std::clamp(hz, 10.0f, 0.46f * fs) / fs);
        k = 1.0f / q;
        a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    // returns low-pass; hp out through the reference
    float run(float x, float& hp)
    {
        const float v3 = x - ic2;
        const float v1 = a1 * ic1 + a2 * v3;
        const float v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2.0f * v1 - ic1; ic2 = 2.0f * v2 - ic2;
        hp = x - k * v1 - v2;
        return v2;
    }
    void clear() { ic1 = ic2 = 0.0f; }
};

// ----------------------------------------------------------------------------------------------------------------
// Settings: what the plugin hands the engine once per block (plain pedal values)
// ----------------------------------------------------------------------------------------------------------------
struct Settings
{
    float dynamics = 40, sens = 64, wet = 64, attack = 30, eq = 64, dry = 0;
    int release = 1, mode = 1, physics = 1;            // toggles: 0 left, 1 middle, 2 right
    bool aux = false, engage = true, sagMax = false;
    int auxTriggers = 0;                               // manual swells started since the last block (SWELL AUX)
    float gateRel = 64, gateThr = 40, swellIn = 64, userRel = 96, balance = 0, swellOut = 64;
    int envType = 1, shiftyMode = 0, spreadRoute = 1;  // envType 0 Analog, 1 Combo, 2 Adaptive; route 0 EQ, 1 Both, 2 Vol
    bool miso = false, spread = false, sidechain = false, gate = false, motion = false, swellAux = false, dusty = false;
    float level = 100;
    // BENT
    bool bend = false;
    float bPump = 0, bBleed = 0, bRipple = 0, bUpside = 0, bStarve = 0, bHiss = 0;
    int bEmph = 0;                                     // 0 Stock, 1 Raw (no de-emphasis), 2 Swapped
};

// ----------------------------------------------------------------------------------------------------------------
// Engine
// ----------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        ctrlDt_ = (float)kCR / fs_;
        envA_ = 1.0f - std::exp(-1.0f / (0.0025f * fs_));      // detector RMS window ~2.5 ms
        gateAtk_ = 1.0f - std::exp(-1.0f / (0.001f * fs_));
        lim2Rel_ = std::exp(-1.0f / (0.04f * fs_));
        pkRel_ = std::exp(-1.0f / (0.05f * fs_));
        xfadeStep_ = 1.0f / (0.010f * fs_);
        for (Ch& c : ch_)
        {
            shelf(c.pre, 1500.0f, 6000.0f, fs_);              // +12 dB high shelf
            shelf(c.de, 6000.0f, 1500.0f, fs_);               // its exact inverse
            onePoleHp(c.dc, 10.0f, fs_);
            onePoleLp(c.bleedLp, 80.0f, fs_);
            onePoleHp(c.hissHp, 2000.0f, fs_);
        }
        balKey_ = -1.0f;
        reset();
    }

    void reset()
    {
        for (Ch& c : ch_)
        {
            c.pre.clear(); c.de.clear(); c.dc.clear(); c.bal.clear(); c.bleedLp.clear(); c.hissHp.clear(); c.eqf.clear();
            c.e2 = 0.0f; c.gr = 0.0f; c.grAvg = 0.0f; c.x = 0.0f; c.v = 0.0f; c.gLin = 1.0f; c.gInc = 0.0f;
            c.rail = 0.0f; c.sput = 1.0f; c.sputTarget = 1.0f; c.lim = 0.0f; c.pk = 0.0f; c.slow = 0.0f;
            c.gateG = 1.0f; c.gatePk = 0.0f; c.play = 0.0f; c.playing = false; c.swell = 1.0f; c.shift = 0.0f;
            c.flick = 0.0f; c.eqKey = 1e9f; c.gPrev = 1.0f; c.lastIn = 0.0f;
        }
        ctr_ = 0; motionPh_ = 0.0f; eqPh_ = 0.0f; pumpPh_ = 0.0f;
        xfade_ = set_.engage ? 1.0f : 0.0f;
    }

    void set(const Settings& s)
    {
        if (s.auxTriggers > 0 && s.swellAux)
            for (Ch& c : ch_) c.swell = 0.0f;               // a manual swell starts from silence
        set_ = s;
        const float d = s.sagMax ? 127.0f : s.dynamics;
        dyn_ = d;
        thrDb_ = threshDb(s.sens);
        wetG_ = levelLin(s.wet); dryG_ = levelLin(s.dry);
        outG_ = outGain(s.level);
        atkMs_ = attackMs(s.attack);
        relMs_ = releaseMs(s.release, s.userRel);
        eq_ = eqPos(s.eq);
        if (s.balance != balKey_)
        {
            balKey_ = s.balance;
            for (Ch& c : ch_) onePoleHp(c.bal, balanceHz(s.balance), fs_);
        }
        // Physics: a mass-spring on the gain reduction (Hz, damping ratio)
        if (s.physics == 0) { springHz_ = 4.5f; springZ_ = 0.3f; }
        else if (s.physics == 2) { springHz_ = 16.0f; springZ_ = 0.05f; }
        else { springHz_ = 0.0f; springZ_ = 1.0f; }
        // Dusty: the limiter's threshold from SENSITIVITY (higher = lower threshold = more dirt)
        dustT_ = dbToLin(-6.0f - 30.0f * n127(s.sens));
        dustMake_ = std::pow(0.5f / dustT_, 0.72f);
        gateThr_ = dbToLin(gateThrDb(s.gateThr));
        gateRel_ = std::exp(-1.0f / (gateRelSec(s.gateRel) * fs_));
        const bool spreadOn = s.spread;
        spreadEq_ = spreadOn && s.spreadRoute != 2;
        spreadVol_ = spreadOn && s.spreadRoute != 0;
    }

    // sc: mono sidechain for this block (may be nullptr: silence). Inputs may alias outputs.
    void process(const float* inL, const float* inR, const float* sc, float* outL, float* outR, int n)
    {
        const Settings& s = set_;
        const bool bend = s.bend;
        const float target = s.engage ? 1.0f : 0.0f;
        for (int i = 0; i < n; ++i)
        {
            float xin[2] = { inL[i], inR[i] };
            if (ctr_ == 0) controlStep();
            ctr_ = (ctr_ + 1) % kCR;

            if (xfade_ != target)
                xfade_ = target > xfade_ ? std::min(target, xfade_ + xfadeStep_) : std::max(target, xfade_ - xfadeStep_);
            if (xfade_ <= 0.0f)
            {
                // bypassed: the input, untouched (the detectors keep listening so engaging is smooth)
                for (int c = 0; c < 2; ++c) { Ch& h = ch_[c]; h.e2 += envA_ * (xin[c] * xin[c] - h.e2); h.lastIn = xin[c]; }
                outL[i] = xin[0]; outR[i] = xin[1];
                continue;
            }
            float src[2] = { xin[0], xin[1] };
            if (s.miso) src[0] = src[1] = 0.5f * (xin[0] + xin[1]);
            const float key = sc ? sc[i] : 0.0f;
            float y[2];
            for (int c = 0; c < 2; ++c)
            {
                Ch& h = ch_[c];
                float x = src[c];
                // NOISE GATE (on the input: wet and dry both)
                if (s.gate)
                {
                    const float a = std::fabs(x);
                    h.gatePk = a > h.gatePk ? a : h.gatePk * pkRel_;
                    const float tg = h.gatePk > gateThr_ ? 1.0f : 0.0f;
                    h.gateG = tg > h.gateG ? h.gateG + gateAtk_ * (tg - h.gateG) : h.gateG * gateRel_ + (1.0f - gateRel_) * tg;
                    x *= h.gateG;
                }
                const float dryIn = x;
                if (bend && s.bHiss > 0.0f)
                    x += s.bHiss / 127.0f * 0.006f * h.hissHp.run(rng_.bi());   // emphasis-less hiss, before the VCA
                // PRE-EMPHASIS (BENT "Swapped" puts the de-emphasis here instead)
                float pe = (bend && s.bEmph == 2) ? h.de.run(x) : h.pre.run(x);
                // envelope follower input: the signal itself, or the sidechain bus
                const float det = h.bal.run(s.sidechain ? key : pe);
                if (bend && s.bRipple > 0.0f)
                    h.e2 += envA_ * (det * det - h.e2) + (s.bRipple / 127.0f) * 0.5f * (det * det - h.e2);
                else
                    h.e2 += envA_ * (det * det - h.e2);
                // STAGE ONE: the VCA, gain interpolated from the control rate
                h.gLin += h.gInc;
                float g = h.gLin;
                if (bend && s.bRipple > 0.0f)
                {
                    const float r = s.bRipple / 127.0f;
                    g *= 1.0f - 0.55f * r * std::min(1.0f, std::fabs(pe) * thrLinInv_ * 0.5f);
                }
                float w = pe * g;
                // STAGE TWO: automatic peak limiter that follows stage one
                {
                    const float a = std::fabs(w);
                    h.lim = a > h.lim ? a : h.lim * lim2Rel_;
                    if (h.lim > h.lim2T) w *= h.lim2T / h.lim;
                }
                if (bend && s.bBleed > 0.0f)
                {
                    // VCA control feed-through: every gain move thumps
                    const float dg = (g - h.gPrev) * fs_ * 0.002f * (s.bBleed / 127.0f);
                    w += std::clamp(h.bleedLp.run(dg), -0.12f, 0.12f);
                }
                h.gPrev = g;
                if (bend && s.bStarve > 0.0f)
                {
                    // the VCA's rail starved: it clips low and lopsided, and quiet bits drop out
                    const float st = s.bStarve / 127.0f;
                    const float cl = 1.0f - 0.85f * st, bias = 0.3f * st;
                    w = cl * (softClip(w / cl + bias) - softClip(bias));
                    const float dz = 0.02f * st;
                    const float aw = std::fabs(w);
                    if (aw < dz) w *= (aw / dz) * (aw / dz);
                }
                // DYNAMIC EQ
                float hp;
                const float lp = h.eqf.run(w, hp);
                if (h.eqType < 0) w = lp; else if (h.eqType > 0) w = hp;
                // DE-EMPHASIS (BENT: Raw = none, Swapped = pre-emphasis here)
                if (!bend || s.bEmph == 0) w = h.de.run(w);
                else if (s.bEmph == 2) w = h.pre.run(w);
                // MIXER, SWELL
                float m = w * wetG_ + dryIn * dryG_;
                m *= h.swellG;
                // LIMITER / DUSTY
                if (s.dusty)
                {
                    float u = m / dustT_;
                    const float bias = 0.22f;
                    u = softClip(u * 1.6f + bias) - softClip(bias);
                    const float au = std::fabs(u);
                    const float dz = 0.05f;
                    if (au < dz) u *= (au / dz) * (au / dz);       // crumbly: the decay breaks up near the bottom
                    m = h.dc.run(u * dustT_ * dustMake_);
                }
                y[c] = ceiling(m * outG_);
                h.lastIn = xin[c];
            }
            if (xfade_ >= 1.0f) { outL[i] = y[0]; outR[i] = y[1]; }
            else
            {
                outL[i] = xin[0] + xfade_ * (y[0] - xin[0]);
                outR[i] = xin[1] + xfade_ * (y[1] - xin[1]);
            }
        }
    }

    // read-outs for tests and the skin
    float grDb(int c) const { return ch_[c].gr; }
    float swellGain(int c) const { return ch_[c].swellG; }
    float eqPosNow(int c) const { return ch_[c].eqNow; }
    float rail(int c) const { return ch_[c].rail; }

private:
    struct Ch
    {
        Fo pre, de, dc, bal, bleedLp, hissHp;
        Svf eqf;
        float e2 = 0;                         // detector power (input or sidechain)
        float gr = 0, grAvg = 0;              // gain reduction in dB (smoothed), its slow average (adaptive release)
        float x = 0, v = 0;                   // the physics spring's position (dB) and speed
        float gLin = 1, gInc = 0, gPrev = 1;  // VCA gain, per-sample step
        float rail = 0, sput = 1, sputTarget = 1;   // sag: supply droop, sputter gain
        float lim = 0, lim2T = 1, pk = 0, slow = 0;
        float gateG = 1, gatePk = 0;
        float play = 0; bool playing = false; // "you are playing": over the threshold
        float swell = 1, swellG = 1;          // swell position 0..1 and its gain
        float shift = 0;                      // Shifty: 0 = at the knob, 1 = full range
        float flick = 0;                      // Manual-mode SPREAD flicker
        float eqKey = 1e9f, eqNow = 0; int eqType = 0;
        float lastIn = 0;
    };

    static float fastDb(float p) { return 10.0f * std::log10(p + 1e-12f); }   // power -> dB (control rate only)

    void controlStep()
    {
        const Settings& s = set_;
        const float dt = ctrlDt_;
        const float ff = ffBlend(dyn_);
        thrLinInv_ = 1.0f / dbToLin(thrDb_);

        float lvl[2] = { fastDb(ch_[0].e2), fastDb(ch_[1].e2) };
        if (!spreadVol_ || s.sidechain) lvl[0] = lvl[1] = std::max(lvl[0], lvl[1]);

        // MOTION: the amount of compression swings while you play (DYNAMICS = depth, ATTACK = rate)
        motionPh_ += motionHz(s.attack) * dt; motionPh_ -= std::floor(motionPh_);
        eqPh_ += motionHz(s.attack) * dt; eqPh_ -= std::floor(eqPh_);
        const bool bend = s.bend;
        if (bend && s.bPump > 0.0f) { pumpPh_ += (1.5f + 6.0f * s.bPump / 127.0f) * dt; pumpPh_ -= std::floor(pumpPh_); }

        for (int c = 0; c < 2; ++c)
        {
            Ch& h = ch_[c];
            const float tscale = (spreadVol_ && c == 1) ? 1.35f : 1.0f;
            // --- playing? (3 dB hysteresis); "play" fades in / out for the motion effects
            const bool was = h.playing;
            h.playing = was ? lvl[c] > thrDb_ - 3.0f : lvl[c] > thrDb_;
            const float pt = h.playing ? 1.0f : 0.0f;
            h.play += (pt - h.play) * std::min(1.0f, dt / (h.playing ? 0.05f : 0.4f));

            // --- static curve
            float d = dyn_;
            if (s.motion) d = dyn_ * (1.0f - h.play * 0.5f * (1.0f + sinQ(motionPh_ + (spreadVol_ && c == 1 ? 0.25f : 0.0f))));
            const float ratio = ratioOf(d);
            const float slope = 1.0f - 1.0f / ratio;
            const float knee = 6.0f - 5.0f * std::min(1.0f, d / 64.0f);
            auto curve = [&](float over) {
                if (over <= -0.5f * knee) return 0.0f;
                if (over < 0.5f * knee) { const float t = over + 0.5f * knee; return slope * t * t / (2.0f * knee); }
                return slope * over;
            };
            const float overIn = lvl[c] - thrDb_;
            float grFf = curve(overIn);
            // feedback: the detector hears the VCA's output, out = in - GR, so GR = k (in - GR - thr) with k = ratio - 1
            // (capped: a feedback loop cannot reach infinity). Same static curve as feed-forward (k / (1 + k) =
            // 1 - 1 / ratio), but the loop slows the attack at high ratios: the "natural, smooth, relaxed" half.
            const float k = std::min(ratio - 1.0f, 30.0f);
            const float grFb = k * std::max(0.0f, overIn - h.gr);
            const float m = (s.sidechain ? 1.0f : ff);
            float tgt = (1.0f - m) * grFb + m * grFf;
            // SAG: overcompression past limiting (louder plays quieter), a supply that droops, and sputter
            if (d > 104.0f)
            {
                const float sz = sagZone(d);
                tgt += sz * 0.35f * std::max(0.0f, overIn);
                const float droop = sz * std::clamp(overIn / 18.0f, 0.0f, 1.0f);
                h.rail += (droop - h.rail) * std::min(1.0f, dt / (droop > h.rail ? 0.03f : 0.45f));
                if (rng_.next() < dt * 40.0f)                     // the supply falters ~40 times a second at most
                    h.sputTarget = rng_.next() < h.rail * 0.4f ? 0.25f : 1.0f;
            }
            else
            {
                h.rail += (0.0f - h.rail) * std::min(1.0f, dt / 0.45f);
                h.sputTarget = 1.0f;
            }
            if (bend)
            {
                if (s.bUpside > 0.0f) tgt *= 1.0f + 2.5f * s.bUpside / 127.0f;
                if (s.bPump > 0.0f)
                    tgt += (s.bPump / 127.0f) * 12.0f * (0.5f + 0.5f * sinQ(pumpPh_)) * std::min(1.0f, h.gr / 6.0f);
            }
            // --- envelope: ANALOG (the knobs' times), ADAPTIVE (faster when the playing asks for it), COMBO
            const float aAtt = std::min(1.0f, dt / (atkMs_ * 0.001f * tscale));
            const float aRel = std::min(1.0f, dt / (relMs_ * 0.001f * tscale));
            float aa = aAtt, ar = aRel;
            const bool adaptA = s.envType == 2, adaptR = s.envType >= 1;
            if (adaptA) aa = std::min(1.0f, aAtt * (1.0f + std::max(0.0f, tgt - h.gr) / 3.0f));
            if (adaptR) ar = std::min(1.0f, aRel * (1.0f + 4.0f * std::clamp((h.gr - h.grAvg) / 6.0f, 0.0f, 1.0f)));
            // The feedback loop speeds the envelope up by (1 + k): scale it back so ATTACK / RELEASE keep the manual's
            // times, which also keeps the loop stable (a < 1 per step, no ringing).
            const float loop = (grFb > 0.0f) ? 1.0f + k * (1.0f - m) : 1.0f;   // the loop only acts while it hears overs
            aa /= loop; ar /= loop;
            h.gr += (tgt - h.gr) * (tgt > h.gr ? aa : ar);
            h.grAvg += (h.gr - h.grAvg) * std::min(1.0f, dt / 0.5f);
            // --- PHYSICS: a spring between the envelope and the VCA
            float grOut = h.gr;
            if (springHz_ > 0.0f)
            {
                const float w = 2.0f * kPi * springHz_ * (spreadVol_ && c == 1 ? 1.3f : 1.0f);
                h.v += (w * w * (h.gr - h.x) - 2.0f * springZ_ * w * h.v) * dt;
                if (s.physics == 2 && rng_.next() < dt * 12.0f)   // twitchy: the spring gets knocked
                    h.v += rng_.bi() * (2.0f + h.gr) * w * 0.25f;
                h.x += h.v * dt;
                h.x = std::clamp(h.x, -3.0f, 80.0f);
                grOut = h.x;
            }
            else { h.x = h.gr; h.v = 0.0f; }
            h.sput += (h.sputTarget - h.sput) * std::min(1.0f, dt / 0.0015f);
            float gNew = dbToLin(-grOut) * (1.0f - 0.45f * h.rail) * h.sput;
            h.gInc = (gNew - h.gLin) / (float)kCR;
            // STAGE TWO follows stage one: it sits 6 dB over the level stage one should be putting out for this input
            // (peak, so +3 dB on a sine) and catches only what slips past stage one's attack. Tighter as limiting
            // turns feed-forward.
            const float expect = lvl[c] - std::max(0.0f, tgt);
            // With SIDECHAIN the detector hears the key, not this audio, so stage two stands down.
            h.lim2T = s.sidechain ? 1.0f : std::min(1.0f, dbToLin(std::max(expect, thrDb_) + 9.0f - 4.0f * ff));

            // --- SWELL
            float sw = 1.0f;
            const float spreadSw = (spreadVol_ && c == 1) ? 1.5f : 1.0f;
            if (s.swellAux || s.aux)
            {
                float up = dt / (swellSec(s.swellIn) * spreadSw), dn = dt / (swellSec(s.swellOut) * spreadSw);
                if (s.swellAux) h.swell = std::min(1.0f, h.swell + up);                         // manual: rises once
                else h.swell = h.playing ? std::min(1.0f, h.swell + up) : std::max(0.0f, h.swell - dn);
                sw = h.swell * h.swell;
            }
            else { h.swell = std::min(1.0f, h.swell + dt / 0.02f); sw = h.swell * h.swell; }   // AUX off: back up, no click
            h.swellG = sw;

            // --- DYNAMIC EQ
            float e = eq_;
            const bool eqSpread = spreadEq_;
            if (s.mode == 0)
            {
                // SHIFTY: away from the knob towards full range while you play (ATTACK / RELEASE speed)
                float tg;
                if (s.shiftyMode == 0) tg = h.playing ? 1.0f : 0.0f;
                else tg = std::clamp((lvl[c] - thrDb_ + 3.0f) / 18.0f, 0.0f, 1.0f);
                const float sc2 = (eqSpread && c == 1) ? 1.7f : 1.0f;
                const float tA = (20.0f + 3.0f * atkMs_) * 0.001f * sc2, tR = relMs_ * 0.001f * sc2;
                h.shift += (tg - h.shift) * std::min(1.0f, dt / (tg > h.shift ? tA : tR));
                e = eq_ * (1.0f - h.shift);
            }
            else if (s.mode == 2)
            {
                // MODULATED: an LFO round the knob while you play, fading out when you stop
                const float ph = eqPh_ + ((eqSpread && c == 1) ? 0.5f : 0.0f);
                e = eq_ + 0.6f * std::fabs(eq_) * h.play * sinQ(ph);
            }
            else if (eqSpread)
            {
                // MANUAL with SPREAD: flickering panning on every new note
                if (h.playing && !was && c == 0) flickNew_ = rng_.bi() * 0.6f;
                const float f = (c == 0 ? 1.0f : -1.0f) * flickNew_;
                h.flick += (f - h.flick) * std::min(1.0f, dt / 0.004f);
                flickNew_ *= 1.0f - std::min(1.0f, dt / 0.18f);
                e = eq_ * (1.0f + h.flick);
            }
            e = std::clamp(e, -1.0f, 1.0f);
            h.eqNow = e;
            if (std::fabs(e - h.eqKey) > 1e-4f)
            {
                h.eqKey = e;
                if (e < -0.004f) { h.eqType = -1; h.eqf.set(20000.0f * std::pow(250.0f / 20000.0f, -e), 0.8f, fs_); }
                else if (e > 0.004f) { h.eqType = 1; h.eqf.set(20.0f * std::pow(2500.0f / 20.0f, e), 0.8f, fs_); }
                else h.eqType = 0;
            }
        }
    }

    Settings set_;
    Ch ch_[2];
    Rng rng_;
    float fs_ = 48000.0f, ctrlDt_ = kCR / 48000.0f;
    float envA_ = 0.01f, gateAtk_ = 0.02f, lim2Rel_ = 0.999f, pkRel_ = 0.999f, xfadeStep_ = 0.002f;
    float dyn_ = 40, thrDb_ = -24, wetG_ = 1, dryG_ = 0, outG_ = 1, atkMs_ = 10, relMs_ = 650, eq_ = 0;
    float springHz_ = 0, springZ_ = 1, dustT_ = 0.5f, dustMake_ = 1, gateThr_ = 0.001f, gateRel_ = 0.999f;
    float thrLinInv_ = 1.0f, balKey_ = -1.0f, flickNew_ = 0.0f;
    float motionPh_ = 0, eqPh_ = 0, pumpPh_ = 0, xfade_ = 1;
    bool spreadEq_ = false, spreadVol_ = false;
    int ctr_ = 0;
};

// ----------------------------------------------------------------------------------------------------------------
// Ramping / bounce and expression: moves the knobs whose CONTROL dips are on. SWEEP B = between 0 and the knob,
// T = between the knob and the top; POLARITY F rises, R falls.
// ----------------------------------------------------------------------------------------------------------------
class Ramper
{
public:
    void trigger() { rampPos_ = 0.0; phase_ = 0.0; }
    void reset() { phase_ = 0.0; rampPos_ = 0.0; }
    float advance(double dt, float rampKnob, bool bounce, bool running)
    {
        const double half = rampSec(rampKnob);
        if (!bounce)
        {
            if (running && rampPos_ < 1.0) rampPos_ = std::min(1.0, rampPos_ + dt / half);
            return (float)rampPos_;
        }
        if (running) { phase_ += dt / (2.0 * half); phase_ -= std::floor(phase_); }
        const float ph = (float)phase_;
        return ph < 0.5f ? 2.0f * ph : 2.0f - 2.0f * ph;
    }
    static float apply(float knob, float w, bool sweepTop, bool rise)
    {
        const float lo = sweepTop ? knob : 0.0f, hi = sweepTop ? 127.0f : knob;
        return rise ? lo + (hi - lo) * w : hi - (hi - lo) * w;
    }
private:
    double phase_ = 0.0, rampPos_ = 0.0;
};

}  // namespace scz
