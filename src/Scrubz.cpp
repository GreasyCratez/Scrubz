// Scrubz.cpp - Scrubz: a two-stage creative compressor for standalone MPCs, modelled on the Chase Bliss Clean, with
// every control on the pedal's own MIDI values (its maker's MIDI chart), plus our own output level, sidechain bus
// and a BENT page of circuit bends.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/scrub_engine.h, the parameter list and CC map in src/scrub_params.h (both shared with the
// tests). This file feeds the engine and does what the pedal's microcontroller does: ramping / bounce on the knobs
// whose CONTROL dips are on, expression, the AUX footswitch's swells, the two preset slots of the preset toggle,
// and the SIDECHAIN dip's key signal (read from a DualBank SC Send bus, src/scbus.h).
//
// Threads: built the MoodRing 0.1.3 / Ghostz way. Scrubz never calls the host, never writes its own parameters and
// starts no threads:
//   * LEDs are drawn by the skin straight from the footswitch and preset parameters.
//   * SAVE L/R (and AUX with the SWELL AUX dip) act on any change of their parameter (each touch flips it), so
//     nothing has to reset them.
//   * The preset toggle works like the pedal's: recalling a slot changes the sound, not the knobs. Each stored value
//     plays until its control is moved, then the control takes over (updatePresetHold, audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//   * The sidechain bus is a shared-memory file mapped once in the constructor; the audio thread only does relaxed
//     atomic loads from it.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract), so there is no MIDI code. The
// knob values are the pedal's 0..127 positions; docs/CC-MAP.md shows the pedal's CC numbers.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "scrub_engine.h"
#include "scrub_params.h"
#include "scbus.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Scrubz starts no threads
#include <vector>

using namespace scp;

namespace {
constexpr int kChunk = 256;   // the sidechain is read in chunks of this many frames
}

class Scrubz : public mpc::Plugin
{
public:
    Scrubz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto tri = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        auto dip = [&](const char* id, const char* name) { addParam(boolParam(id, name, false)); };
        // param 0: LEVEL (ours; the pedal has WET and DRY but no master, and the host nudges parameter 0 on every load)
        knob("level", "Level", 94);          // output level, square law: 100 = unity, 94 = -1 dB (house level match), 127 = +4.2 dB
        // the pedal face
        knob("dynamics", "Dynamics", 38);    // amount: compression (1:1 .. 10:1) -> limiting (noon) -> sag (CC 14)
        knob("sens", "Sensitivity", 52);     // the threshold: higher = more sensitive, -2 .. -46 dBFS (CC 15)
        knob("wet", "Wet", 93);              // the compressed signal's level: off .. unity at noon .. +18 dB (CC 16)
        knob("attack", "Attack", 34);        // 0.5 ms .. 300 ms; also the speed of MOTION and the moving EQ (CC 17)
        knob("eq", "EQ", 64);                // one knob: CCW cuts highs, CW cuts lows, noon off (CC 18)
        knob("dry", "Dry", 0);               // the uncompressed signal's level, same law as WET (CC 19)
        tri("release", "Release", { "Fast", "User", "Slow" }, 1);              // 50 ms / hidden option / 1.5 s (CC 21)
        tri("mode", "Mode", { "Shifty", "Manual", "Modulated" }, 1);           // the EQ's mode (CC 22)
        tri("physics", "Physics", { "Wobbly", "Stable", "Twitchy" }, 1);       // the spring on the envelope (CC 23)
        addParam(boolParam("aux", "Aux", false));                              // AUX footswitch: swells (CC 103)
        tri("preset", "Preset", { "Left", "Live", "Right" }, 1);
        addParam(boolParam("engage", "Engage", true));                         // BYPASS footswitch (CC 102)
        addParam(boolParam("sagmax", "Sag Max", false));                       // BYPASS held: DYNAMICS at full (CC 106)
        // hidden options (both footswitches held on the pedal)
        knob("gaterel", "Gate Release", 64);     // under DYNAMICS: 2 s (slower) .. 20 ms (faster) (CC 24)
        knob("gatethr", "Gate Thresh", 40);      // under SENSITIVITY: -90 .. -30 dBFS (CC 25)
        knob("swellin", "Swell In", 64);         // under WET: 100 ms .. 4 s (CC 26)
        knob("userrel", "User Release", 96);     // under ATTACK: the RELEASE toggle's middle, 50 ms .. 1.5 s, 650 ms (CC 27)
        knob("balance", "Env Balance", 0);       // under EQ: high-pass on the control signal, 20 Hz .. 1.2 kHz (CC 28)
        knob("swellout", "Swell Out", 64);       // under DRY: 100 ms .. 4 s (CC 29)
        tri("envtype", "Env Type", { "Analog", "Combo", "Adaptive" }, 1);      // under RELEASE (CC 31)
        tri("shiftymode", "Shifty Mode", { "ASR", "Envelope" }, 0);            // under MODE (CC 32)
        tri("spreadroute", "Spread Route", { "EQ", "Both", "Volume" }, 1);     // under PHYSICS (CC 33)
        // outside the box (ours)
        knob("ramp", "Ramp", 64);                // ramp / bounce speed: 20 s .. 0.1 s (SENSITIVITY's other job, CC 20)
        knob("expr", "Expression", 0);           // the virtual expression pedal (CC 100)
        addParam(boolParam("expactive", "Exp Active", false));
        tri("scbus", "SC Bus", { "SC 1", "SC 2", "SC 3", "SC 4" }, 0);         // the SIDECHAIN dip's source
        // dip switches: CONTROL (left bank, CC 61-68)
        dip("dip_dynamics", "Ramp Dynamics"); dip("dip_attack", "Ramp Attack"); dip("dip_eq", "Ramp EQ");
        dip("dip_dry", "Ramp Dry"); dip("dip_wet", "Ramp Wet"); dip("dip_bounce", "Bounce");
        tri("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        tri("dip_polarity", "Polarity", { "Forward", "Reverse" }, 0);
        // dip switches: CUSTOMIZE (right bank, CC 71-78)
        dip("dip_miso", "MISO"); dip("dip_spread", "Spread"); dip("dip_latch", "Latch"); dip("dip_sidechain", "Sidechain");
        dip("dip_gate", "Noise Gate"); dip("dip_motion", "Motion"); dip("dip_swellaux", "Swell Aux"); dip("dip_dusty", "Dusty");
        // MIDI / misc
        addParam(intParam("midich", "MIDI Ch", 1, 16, 2));
        { Param p = boolParam("savel", "Save Left", false); p.automatable = false; addParam(p); }
        { Param p = boolParam("saver", "Save Right", false); p.automatable = false; addParam(p); }
        // BENT page: circuit bends on the compressor board. Plugin-only; all inert while Bend is down (the stock pedal,
        // bit for bit).
        knob("b_pump", "Pump", 0);          // the release cap leaks into an oscillation: the gain pumps on its own
        knob("b_bleed", "Bleed", 0);        // VCA control feed-through: every gain move thumps
        knob("b_ripple", "Ripple", 0);      // the detector's smoothing cap lifted: the gain follows the waveform
        knob("b_upside", "Upside", 0);      // the ratio pushed past infinity: loud plays quieter than soft
        knob("b_starve", "Starve", 0);      // the VCA's rail starved: it clips low and lopsided, quiet bits drop out
        knob("b_hiss", "Hiss", 0);          // tape hiss into the VCA: it breathes with the compression
        tri("b_emph", "Emphasis", { "Stock", "Raw", "Swapped" }, 0);          // the noise-reduction filters miswired
        addParam(boolParam("b_bend", "Bend", false));                          // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Scrubz: parameter count mismatch");

        addPrograms();
        engine_.prepare(48000.0f);   // coefficients ready even if a host skipped prepare(); redone on the audio thread
        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (auto& sl : slots_) { sl.valid.store(false); for (auto& v : sl.v) v.store(0.0f); }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (!inL || !outL || n <= 0) return;
        if (!inR) inR = inL;
        if (!outR) outR = outL;
        const double dt = (double)n / fs_;

        scz::Settings s;
        s.engage = getBool(kEngage);
        s.release = std::clamp(effInt(kRelease), 0, 2);
        s.mode = std::clamp(effInt(kMode), 0, 2);
        s.physics = std::clamp(effInt(kPhysics), 0, 2);
        s.aux = getBool(kAux);
        s.sagMax = getBool(kSagMax);
        s.gateRel = eff(kGateRel); s.gateThr = eff(kGateThr); s.swellIn = eff(kSwellIn); s.userRel = eff(kUserRel);
        s.balance = eff(kBalance); s.swellOut = eff(kSwellOut);
        s.envType = std::clamp(effInt(kEnvType), 0, 2);
        s.shiftyMode = std::clamp(effInt(kShiftyMode), 0, 1);
        s.spreadRoute = std::clamp(effInt(kSpreadRoute), 0, 2);
        s.miso = effBool(kDipMiso); s.spread = effBool(kDipSpread); s.sidechain = effBool(kDipSidechain);
        s.gate = effBool(kDipGate); s.motion = effBool(kDipMotion); s.swellAux = effBool(kDipSwellAux);
        s.dusty = effBool(kDipDusty);
        s.level = eff(kLevel);
        s.bend = effBool(kBend);
        s.bPump = eff(kBPump); s.bBleed = eff(kBBleed); s.bRipple = eff(kBRipple); s.bUpside = eff(kBUpside);
        s.bStarve = eff(kBStarve); s.bHiss = eff(kBHiss); s.bEmph = std::clamp(effInt(kBEmph), 0, 2);

        // --- AUX with the SWELL AUX dip: every press is one manual swell
        const float auxN = getNormalised(kAux);
        if (auxN != lastAuxN_) { lastAuxN_ = auxN; s.auxTriggers = 1; }
        if (s.swellAux) s.aux = false;

        // --- ramping / expression on the knobs whose CONTROL dips are on. On the pedal SENSITIVITY turns into the
        // ramp speed while ramping; here the speed is its own RAMP knob, so SENSITIVITY keeps its job.
        float dyn = eff(kDynamics), sens = eff(kSens), wet = eff(kWet), atk = eff(kAttack), eq = eff(kEq), dry = eff(kDry);
        if (s.engage && !prevEngage_) ramper_.trigger();               // engaging starts the ramp again
        if (!s.engage && prevEngage_) ramper_.reset();
        prevEngage_ = s.engage;
        const bool targets = effBool(kDipDynamics) || effBool(kDipAttack) || effBool(kDipEq) || effBool(kDipDry) || effBool(kDipWet);
        const bool top = effInt(kDipSweep) == 1, rise = effInt(kDipPolarity) == 0;
        if (effBool(kExpActive))
        {
            const float w = eff(kExpression) / 127.0f;
            if (targets) applyTargets(w, top, rise, dyn, atk, eq, dry, wet);
            else sens = scz::Ramper::apply(sens, w, top, rise);          // nothing chosen: the pedal moves SENSITIVITY
        }
        else if (targets)
        {
            const float w = ramper_.advance(dt, eff(kRamp), effBool(kDipBounce), s.engage);
            applyTargets(w, top, rise, dyn, atk, eq, dry, wet);
        }
        s.dynamics = dyn; s.sens = sens; s.wet = wet; s.attack = atk; s.eq = eq; s.dry = dry;
        engine_.set(s);

        const int sc = s.sidechain ? std::clamp(effInt(kScBus), 0, 3) + 1 : 0;
        if (sc != lastSc_) { reader_ = dualbank::ScReader(); lastSc_ = sc; }
        for (int done = 0; done < n;)
        {
            const int blk = std::min(kChunk, n - done);
            const float* scp = nullptr;
            if (sc >= 1)
            {
                reader_.read(bus_.bus(), sc - 1, scBuf_, blk);
                scp = scBuf_;
            }
            engine_.process(inL + done, inR + done, scp, outL + done, outR + done, blk);
            done += blk;
        }
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto ms = [&](double m) {
            if (m < 10.0) std::snprintf(buf, sizeof buf, "%.1f ms", m);
            else if (m < 1000.0) std::snprintf(buf, sizeof buf, "%d ms", (int)std::lround(m));
            else std::snprintf(buf, sizeof buf, "%.2f s", m / 1000.0);
            return std::string(buf);
        };
        auto lvl = [&](float x) {
            if (x < 0.5f) return std::string("Off");
            std::snprintf(buf, sizeof buf, "%+.1f dB", (double)scz::levelDb(x));
            return std::string(buf);
        };
        switch (index)
        {
            case kLevel:
            {
                const float g = scz::outGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kDynamics:
            {
                if (iv >= 104) std::snprintf(buf, sizeof buf, "Sag %d %%", (int)std::lround(scz::sagZone(v) * 100.0f));
                else if (iv >= 64) std::snprintf(buf, sizeof buf, "Limit %d", iv - 63);
                else std::snprintf(buf, sizeof buf, "%.1f : 1", (double)scz::ratioOf(v));
                out = buf; return true;
            }
            case kSens:
                std::snprintf(buf, sizeof buf, "%.0f dB", (double)scz::threshDb(v));
                out = buf; return true;
            case kWet: case kDry: out = lvl(v); return true;
            case kAttack: out = ms(scz::attackMs(v)); return true;
            case kUserRel: out = ms(scz::userRelMs(v)); return true;
            case kEq:
            {
                const float e = scz::eqPos(v);
                if (std::fabs(e) < 0.004f) { out = "Flat"; return true; }
                if (e < 0.0f) std::snprintf(buf, sizeof buf, "Hi Cut %.1fk", 20.0 * std::pow(250.0 / 20000.0, (double)-e));
                else
                {
                    const double hz = 20.0 * std::pow(2500.0 / 20.0, (double)e);
                    if (hz < 1000.0) std::snprintf(buf, sizeof buf, "Lo Cut %d", (int)std::lround(hz));
                    else std::snprintf(buf, sizeof buf, "Lo Cut %.1fk", hz / 1000.0);
                }
                out = buf; return true;
            }
            case kGateRel: out = ms(scz::gateRelSec(v) * 1000.0); return true;
            case kGateThr:
                std::snprintf(buf, sizeof buf, "%.0f dB", (double)scz::gateThrDb(v));
                out = buf; return true;
            case kSwellIn: case kSwellOut: out = ms(scz::swellSec(v) * 1000.0); return true;
            case kBalance:
            {
                const double hz = scz::balanceHz(v);
                if (iv <= 0) { out = "Full"; return true; }
                if (hz < 1000.0) std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(hz));
                else std::snprintf(buf, sizeof buf, "%.1f kHz", hz / 1000.0);
                out = buf; return true;
            }
            case kRamp:
            {
                const double sec = scz::rampSec(v);
                std::snprintf(buf, sizeof buf, sec < 1.0 ? "%.2f s" : "%.1f s", sec);
                out = buf; return true;
            }
            case kBPump: case kBBleed: case kBRipple: case kBUpside: case kBStarve: case kBHiss:
                out = iv <= 0 ? "Off" : pct(v); return true;
            case kSaveL: case kSaveR: out = ""; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project ---------------------------------------------------------------
    // "SCZ1" | u32 nParams | slot L {u8 valid, f32 x n} | slot R {...} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& v : sl.v) { const float f = v.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + 2 * slotBytes + np * (1 + sizeof(float))) return;
        for (;;)
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < 2; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);
    }

private:
    static constexpr uint32_t kMagic = 0x315A4353;   // "SCZ1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[2]; float v[2][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Scrubz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('S', 'c', 'r', 'z');   // == "uid" in plugin.json
        i.version = 2000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 0;     // no tail: a compressor stops with its input
        return i;
    }

    void applyTargets(float w, bool top, bool rise, float& dyn, float& atk, float& eq, float& dry, float& wet)
    {
        if (effBool(kDipDynamics)) dyn = scz::Ramper::apply(dyn, w, top, rise);
        if (effBool(kDipAttack)) atk = scz::Ramper::apply(atk, w, top, rise);
        if (effBool(kDipEq)) eq = scz::Ramper::apply(eq, w, top, rise);
        if (effBool(kDipDry)) dry = scz::Ramper::apply(dry, w, top, rise);
        if (effBool(kDipWet)) wet = scz::Ramper::apply(wet, w, top, rise);
    }

    // What a preset slot stores: everything that shapes the sound (dips included, as on the pedal), not the
    // footswitches, the toggle itself, the save buttons or the MIDI channel.
    static bool inPreset(int i)
    {
        return i != kAux && i != kEngage && i != kSagMax && i != kPreset && i != kMidiCh && i != kSaveL && i != kSaveR;
    }

    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only. The preset toggle, the pedal's way (see the header comment).
    void updatePresetHold()
    {
        for (int k = 0; k < 2; ++k)
        {
            const int p = k == 0 ? kSaveL : kSaveR;
            const float sv = getNormalised(p);
            if (sv == lastSave_[k]) continue;
            lastSave_[k] = sv;
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
            slots_[k].valid.store(true);
        }
        const int pr = getInt(kPreset);
        if (pr != lastPreset_)
        {
            lastPreset_ = pr;
            const bool recall = pr != 1 && slots_[pr == 0 ? 0 : 1].valid.load();
            for (int i = 0; i < kNumParams; ++i)
            {
                const bool hold = recall && inPreset(i);
                held_[i].store(hold);
                if (hold) { eff_[i].store(slots_[pr == 0 ? 0 : 1].v[i].load()); heldAt_[i] = getNormalised(i); }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        ramper_.reset();
        prevEngage_ = getBool(kEngage);
        if (prevEngage_) ramper_.trigger();
        lastAuxN_ = getNormalised(kAux);
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);
        for (int i = 0; i < kNumParams; ++i) { held_[i].store(false); eff_[i].store(getNormalised(i)); }
    }

    void applyStaged()
    {
        for (int k = 0; k < 2; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
    }

    // ----- factory programs ------------------------------------------------------------------------------------
    // Toggles: Release 0 Fast / 1 User / 2 Slow; Mode 0 Shifty / 1 Manual / 2 Modulated; Physics 0 Wobbly / 1 Stable /
    // 2 Twitchy. Dynamics: < 64 compression, 64..104 limiting, > 104 sag. Wet / Dry: 64 = unity.
    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        // the maker's "safe space": clear, balanced compression; plays with the six Knob FX knobs
        prog("Init", {});
        prog("Transparent Enhancer", { { kDynamics, 19 }, { kSens, 66 }, { kAttack, 72 }, { kRelease, 1 }, { kWet, 102 } });
        prog("Tight & Lively", { { kDynamics, 38 }, { kSens, 74 }, { kAttack, 14 }, { kRelease, 0 }, { kWet, 113 } });
        prog("Parallel Pop", { { kDynamics, 92 }, { kSens, 96 }, { kAttack, 10 }, { kWet, 60 }, { kDry, 58 } });
        prog("Brick Wall", { { kDynamics, 100 }, { kSens, 80 }, { kAttack, 0 }, { kRelease, 0 }, { kWet, 127 }, { kEnvType, 2 }, { kLevel, 127 } });
        prog("Stereo Glue", { { kDynamics, 22 }, { kSens, 58 }, { kAttack, 60 }, { kRelease, 1 }, { kUserRel, 70 }, { kWet, 97 },
                              { kEnvType, 1 } });
        prog("Tube Sag", { { kDynamics, 116 }, { kSens, 72 }, { kAttack, 20 }, { kWet, 127 }, { kDry, 30 }, { kLevel, 120 } });
        prog("Fluttering Sag", { { kDynamics, 112 }, { kSens, 74 }, { kAttack, 24 }, { kPhysics, 0 }, { kWet, 127 }, { kDry, 30 }, { kLevel, 122 } });
        prog("Wobbly Spring", { { kDynamics, 70 }, { kSens, 82 }, { kAttack, 8 }, { kPhysics, 0 }, { kRelease, 0 }, { kWet, 127 }, { kLevel, 105 } });
        prog("Twitchy Nerves", { { kDynamics, 76 }, { kSens, 64 }, { kAttack, 4 }, { kPhysics, 2 }, { kRelease, 0 }, { kWet, 113 } });
        prog("Shifty Vibe", { { kDynamics, 34 }, { kSens, 80 }, { kEq, 20 }, { kMode, 0 }, { kAttack, 50 }, { kRelease, 2 }, { kWet, 116 } });
        prog("Shifty Bloom", { { kDynamics, 30 }, { kSens, 78 }, { kEq, 108 }, { kMode, 0 }, { kShiftyMode, 1 }, { kAttack, 40 },
                               { kWet, 111 } });
        prog("Drifting EQ", { { kDynamics, 30 }, { kSens, 76 }, { kEq, 30 }, { kMode, 2 }, { kAttack, 70 }, { kWet, 113 } });
        prog("Wide Autopan", { { kDynamics, 30 }, { kSens, 80 }, { kEq, 26 }, { kMode, 2 }, { kAttack, 54 }, { kDipSpread, 1 },
                               { kSpreadRoute, 0 }, { kWet, 116 } });
        prog("Flicker Pan", { { kDynamics, 36 }, { kSens, 64 }, { kEq, 84 }, { kAttack, 0 }, { kDipSpread, 1 }, { kWet, 102 } });
        prog("Dynamic Swells", { { kDynamics, 40 }, { kSens, 86 }, { kAux, 1 }, { kSwellIn, 60 }, { kSwellOut, 60 }, { kWet, 125 } });
        prog("Blips", { { kDynamics, 50 }, { kSens, 90 }, { kAux, 1 }, { kSwellIn, 0 }, { kSwellOut, 0 }, { kWet, 127 }, { kLevel, 110 } });
        prog("Motion Pump", { { kDynamics, 90 }, { kSens, 84 }, { kAttack, 40 }, { kDipMotion, 1 }, { kWet, 124 } });
        prog("Breathing Dry", { { kDynamics, 60 }, { kSens, 80 }, { kWet, 119 }, { kDry, 64 }, { kDipDry, 1 }, { kDipBounce, 1 },
                                { kRamp, 82 }, { kLevel, 88 } });
        prog("Dusty Listen", { { kDynamics, 40 }, { kSens, 54 }, { kWet, 55 }, { kDipDusty, 1 } });
        prog("Dusty Bloom", { { kDynamics, 100 }, { kSens, 30 }, { kWet, 73 }, { kDipDusty, 1 }, { kLevel, 92 } });
        prog("Crumbled", { { kDynamics, 60 }, { kSens, 100 }, { kWet, 32 }, { kDry, 40 }, { kDipDusty, 1 }, { kPhysics, 0 } });
        prog("Gated Drums", { { kDynamics, 50 }, { kSens, 70 }, { kAttack, 20 }, { kRelease, 0 }, { kDipGate, 1 }, { kGateThr, 70 },
                              { kGateRel, 90 }, { kWet, 113 } });
        prog("Kick Pump SC1", { { kDynamics, 86 }, { kSens, 90 }, { kAttack, 0 }, { kRelease, 1 }, { kUserRel, 70 }, { kDipSidechain, 1 },
                                { kWet, 70 } });
        // the BENT page
        prog("Bent: Pumping Cap", { { kDynamics, 60 }, { kSens, 84 }, { kWet, 127 }, { kBend, 1 }, { kBPump, 80 }, { kLevel, 102 } });
        prog("Bent: Thumper", { { kDynamics, 80 }, { kSens, 62 }, { kAttack, 0 }, { kRelease, 0 }, { kWet, 104 }, { kBend, 1 }, { kBBleed, 90 } });
        prog("Bent: Ripple Grit", { { kDynamics, 76 }, { kSens, 70 }, { kAttack, 0 }, { kRelease, 0 }, { kWet, 127 }, { kBend, 1 },
                                    { kBRipple, 72 }, { kLevel, 105 } });
        prog("Bent: Upside Down", { { kDynamics, 50 }, { kSens, 80 }, { kWet, 124 }, { kBend, 1 }, { kBUpside, 90 } });
        prog("Bent: Starved Rail", { { kDynamics, 40 }, { kSens, 70 }, { kWet, 109 }, { kBend, 1 }, { kBStarve, 84 } });
        prog("Bent: Hiss & Swap", { { kDynamics, 90 }, { kSens, 62 }, { kEq, 40 }, { kWet, 103 }, { kBend, 1 }, { kBHiss, 70 }, { kBEmph, 2 }, { kLevel, 95 } });
    }

    scz::Engine engine_;
    scz::Ramper ramper_;
    double fs_ = 48000.0;
    bool prevEngage_ = true;
    float lastAuxN_ = 0.0f;
    // sidechain
    dualbank::ScBus bus_;
    dualbank::ScReader reader_;
    int lastSc_ = -1;
    float scBuf_[kChunk] = {};
    // deferred prepare / reset (set from any thread, done on the audio thread)
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    // preset slots
    SlotA slots_[2];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1;
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Scrubz)
