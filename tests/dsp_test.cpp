// DSP tests for src/scrub_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
#include "scrub_engine.h"
#include "scrub_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace scz;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e->set(s); e->prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const Settings& s, const std::function<float(int)>& fr = nullptr,
              const std::function<float(int)>& key = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B), k(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int j = 0; j < m; ++j) { a[j] = f(i + j); b[j] = fr ? fr(i + j) : a[j]; k[j] = key ? key(i + j) : 0.0f; }
            e->set(s);
            e->process(a.data(), b.data(), key ? k.data() : nullptr, oa.data(), ob.data(), m);
            for (int j = 0; j < m; ++j) { L[i + j] = oa[j]; R[i + j] = ob[j]; }
        }
    }
    static float rms(const std::vector<float>& x, int from, int to)
    {
        double s = 0;
        for (int i = from; i < to; ++i) s += (double)x[i] * x[i];
        return (float)std::sqrt(s / std::max(1, to - from));
    }
    float rms(int from, int to) const { return rms(L, from, to); }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static float db(float a) { return 20.0f * std::log10(std::max(a, 1e-9f)); }
static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static float ampOfDbfs(float dbfs) { return std::pow(10.0f, dbfs / 20.0f) * std::sqrt(2.0f); }   // sine peak for an rms level

// steady-state output level (dB rms) for a 200 Hz sine at inDb rms
static float steady(Settings s, float inDb)
{
    Run r(s);
    const int n = (int)(FS * 1.5f);
    r.feed(n, sine(200.0f, ampOfDbfs(inDb)), s);
    return db(r.rms(n - (int)(0.3f * FS), n));
}

static Settings base()
{
    Settings s;
    s.dynamics = 0; s.sens = 64; s.wet = 64; s.dry = 0; s.attack = 20; s.eq = 64; s.release = 0;
    s.physics = 1; s.mode = 1; s.envType = 0;
    return s;
}

int main()
{
    // ---- 1. bypass is the input, bit for bit (after the 10 ms fade)
    {
        Settings s = base(); s.dynamics = 100; s.engage = false; s.dusty = true;
        Run r(s);
        Rng g;
        std::vector<float> in((size_t)FS);
        for (auto& v : in) v = 0.5f * g.bi();
        r.feed((int)FS, [&](int i) { return in[(size_t)i]; }, s);
        bool same = true;
        for (int i = 0; i < (int)FS; ++i) if (r.L[(size_t)i] != in[(size_t)i] || r.R[(size_t)i] != in[(size_t)i]) same = false;
        CHECK(same, "bypass is not bit-exact");
    }
    // ---- 2. unity: no compression, WET at noon -> the input level
    {
        Settings s = base();
        const float o = steady(s, -20.0f);
        CHECK(std::fabs(o + 20.0f) < 0.3f, "Dynamics 0 / Wet noon not unity: %.2f dB", o);
        s.wet = 0; s.dry = 64;
        const float d = steady(s, -20.0f);
        CHECK(std::fabs(d + 20.0f) < 0.05f, "Dry noon not unity: %.2f dB", d);
        s.wet = 127; s.dry = 0;
        const float w = steady(s, -30.0f);
        CHECK(std::fabs(w - (-30.0f + 18.0f)) < 0.5f, "Wet 127 not +18 dB: %.2f", w + 30.0f);
    }
    // ---- 3. ratios: above the threshold, output change / input change
    {
        const float thr = threshDb(64.0f);   // -24.2 dBFS
        struct { float d, ratio; } cases[] = { { 19.0f, 2.0f }, { 38.0f, 4.0f }, { 60.0f, 9.0f } };
        for (auto c : cases)
        {
            Settings s = base(); s.dynamics = c.d; s.envType = 0;
            const float a = steady(s, thr + 8.0f), b = steady(s, thr + 20.0f);
            const float measured = 12.0f / std::max(0.01f, b - a);
            std::printf("  Dynamics %.0f: +12 dB in -> %+.2f dB out (%.1f:1, expect ~%.0f:1)\n", c.d, b - a, measured, c.ratio);
            CHECK(measured > c.ratio * 0.7f && measured < c.ratio * 1.45f, "ratio at Dynamics %.0f: %.2f", c.d, measured);
        }
        // limiting: 12 dB more in, under 1 dB more out
        Settings s = base(); s.dynamics = 90;
        const float a = steady(s, thr + 6.0f), b = steady(s, thr + 18.0f);
        std::printf("  Dynamics 90 (limiting): +12 dB in -> %+.2f dB out\n", b - a);
        CHECK(b - a < 1.0f, "limiting lets %.2f dB through", b - a);
        // sag: past limiting, louder plays quieter
        s.dynamics = 127;
        const float c1 = steady(s, thr + 3.0f), c2 = steady(s, thr + 18.0f);
        std::printf("  Dynamics 127 (sag): +15 dB in -> %+.2f dB out\n", c2 - c1);
        CHECK(c2 < c1 - 1.0f, "sag does not fall away: %.2f dB", c2 - c1);
    }
    // ---- 4. attack and release times (dB-domain gain reduction, time to 63 %)
    {
        // Gain reduction (dB) over time for a 200 Hz sine that jumps -50 -> -4 dBFS at 0.5 s (attack) or drops back at
        // 1.5 s (release); returns the ms to 63 % of the change.
        auto grTime = [&](float attack, int release, bool measureRelease) {
            Settings s = base(); s.dynamics = 50; s.attack = attack; s.release = release;
            Engine e2; e2.set(s); e2.prepare(FS);
            std::vector<float> a(B), b(B), oa(B), ob(B);
            const float lo = ampOfDbfs(-50.0f), hi = ampOfDbfs(-4.0f);
            const int on = (int)(0.5f * FS), off = (int)(1.5f * FS), total = (int)(4.0f * FS);
            std::vector<float> gr;
            for (int i = 0; i < total; i += B)
            {
                for (int j = 0; j < B; ++j)
                {
                    const int t = i + j;
                    const bool loud = t >= on && (!measureRelease || t < off);
                    a[j] = b[j] = (loud ? hi : lo) * std::sin(2.0f * kPi * 200.0f * (float)t / FS);
                }
                e2.set(s);
                e2.process(a.data(), b.data(), nullptr, oa.data(), ob.data(), B);
                gr.push_back(e2.grDb(0));
            }
            const int edge = (measureRelease ? off : on) / B;
            const float g0 = gr[(size_t)std::max(0, edge - 1)];
            const float g1 = measureRelease ? gr.back() : gr[(size_t)(off / B) - 1];
            for (size_t k = (size_t)edge; k < gr.size(); ++k)
                if (std::fabs(gr[k] - g0) >= 0.63f * std::fabs(g1 - g0)) return 1000.0f * (float)((int)k - edge + 1) * B / FS;
            return -1.0f;
        };
        const float a0 = grTime(0.0f, 0, false), a1 = grTime(127.0f, 0, false);
        const float r0 = grTime(20.0f, 0, true), r2 = grTime(20.0f, 2, true);
        std::printf("  attack 0 -> %.1f ms, attack 127 -> %.0f ms; release Fast %.0f ms, Slow %.0f ms\n", a0, a1, r0, r2);
        CHECK(a0 >= 0.0f && a0 < 12.0f, "fastest attack %.1f ms", a0);
        CHECK(a1 > 150.0f && a1 < 600.0f, "slowest attack %.0f ms", a1);
        CHECK(r0 > 15.0f && r0 < 160.0f, "fast release %.0f ms", r0);
        CHECK(r2 > 700.0f && r2 < 3000.0f, "slow release %.0f ms", r2);
    }
    // ---- 5. EQ: CCW cuts highs, CW cuts lows, noon flat
    {
        auto at = [&](float eq, float hz) {
            Settings s = base(); s.eq = eq;
            Run r(s); const int n = (int)(0.5f * FS);
            r.feed(n, sine(hz, 0.1f), s);
            return db(r.rms(n / 2, n)) - db(0.1f / std::sqrt(2.0f));
        };
        const float flat1 = at(64, 100), flat2 = at(64, 8000), hc = at(0, 8000), lc = at(127, 100), hcLow = at(0, 100);
        std::printf("  EQ noon 100 Hz %+.2f / 8 kHz %+.2f dB; EQ 0 at 8 kHz %+.1f dB (100 Hz %+.1f); EQ 127 at 100 Hz %+.1f dB\n",
                    flat1, flat2, hc, hcLow, lc);
        CHECK(std::fabs(flat1) < 0.3f && std::fabs(flat2) < 0.3f, "EQ noon not flat");
        CHECK(hc < -30.0f, "EQ fully CCW leaves highs: %.1f", hc);
        CHECK(lc < -20.0f, "EQ fully CW leaves lows: %.1f", lc);
    }
    // ---- 6. dynamic swell: after silence, a note swells in over SWELL IN
    {
        Settings s = base(); s.aux = true; s.dynamics = 30; s.swellIn = 64; s.swellOut = 30;
        Run r(s);
        const int n = (int)(2.0f * FS), on = (int)(0.5f * FS);
        r.feed(n, [&](int i) { return i < on ? 0.0f : 0.3f * std::sin(2.0f * kPi * 220.0f * (float)i / FS); }, s);
        const float early = r.rms(on, on + 2400), late = r.rms(n - 4800, n);
        std::printf("  swell: first 50 ms %.1f dB under the swelled level\n", db(late) - db(early));
        CHECK(db(late) - db(early) > 12.0f, "dynamic swell does not swell");
        // manual swell (SWELL AUX): a trigger drops to silence and comes back
        Settings m = base(); m.swellAux = true; m.swellIn = 50;
        Run r2(m);
        r2.feed((int)(0.5f * FS), sine(220.0f, 0.3f), m);
        m.auxTriggers = 1; Run& rr = r2; rr.e->set(m); m.auxTriggers = 0;
        rr.feed((int)(0.05f * FS), sine(220.0f, 0.3f), m);
        const float justAfter = rr.rms(0, 1200);
        rr.feed((int)(1.5f * FS), sine(220.0f, 0.3f), m);
        const float later = rr.rms((int)(1.2f * FS), (int)(1.5f * FS));
        CHECK(db(later) - db(justAfter) > 12.0f, "manual swell does not restart from silence");
    }
    // ---- 7. noise gate mutes what is under the threshold, passes what is over
    {
        Settings s = base(); s.gate = true; s.gateThr = 60;   // -61.7 dBFS
        const float q = steady(s, -75.0f), l = steady(s, -30.0f);
        std::printf("  gate: -75 dBFS in -> %.1f dBFS, -30 in -> %.1f\n", q, l);
        CHECK(q < -110.0f, "gate leaves %.1f dBFS", q);
        CHECK(std::fabs(l + 30.0f) < 0.5f, "gate eats the signal");
    }
    // ---- 8. Dusty: distortion appears, stays bounded
    {
        Settings s = base(); s.dusty = true; s.sens = 100; s.dynamics = 40;
        Run r(s); const int n = (int)FS;
        r.feed(n, sine(200.0f, 0.5f), s);
        // energy outside the fundamental: subtract a fitted sine
        double c = 0, sn = 0;
        for (int i = n / 2; i < n; ++i) { const double ph = 2.0 * 3.141592653589793 * 200.0 * i / FS; c += r.L[(size_t)i] * std::cos(ph); sn += r.L[(size_t)i] * std::sin(ph); }
        c *= 2.0 / (n / 2); sn *= 2.0 / (n / 2);
        double res = 0, tot = 0;
        for (int i = n / 2; i < n; ++i) { const double ph = 2.0 * 3.141592653589793 * 200.0 * i / FS; const double f = c * std::cos(ph) + sn * std::sin(ph); res += (r.L[(size_t)i] - f) * (r.L[(size_t)i] - f); tot += (double)r.L[(size_t)i] * r.L[(size_t)i]; }
        const float thd = (float)(100.0 * std::sqrt(res / std::max(1e-12, tot)));
        std::printf("  Dusty THD+N %.1f %%\n", thd);
        CHECK(thd > 5.0f, "Dusty is clean: %.1f %%", thd);
        CHECK(r.finite(), "Dusty not finite / over full scale");
        s.dusty = false;
        Run r2(s); r2.feed(n, sine(200.0f, 0.05f), s);
        CHECK(r2.finite(), "clean path out of range");
    }
    // ---- 9. physics: wobbly moves the gain more than stable
    {
        auto wob = [&](int phys) {
            Settings s = base(); s.dynamics = 70; s.physics = phys; s.attack = 0;
            Run r(s); const int n = (int)(2.0f * FS);
            r.feed(n, [&](int i) { const float env = (i / 4800) % 2 ? 0.5f : 0.05f; return env * std::sin(2.0f * kPi * 200.0f * (float)i / FS); }, s);
            // peak gain-reduction overshoot shows as the output envelope's spread in the loud halves
            float mx = 0, mn = 1;
            for (int k = 1; k < 20; k += 2) { const float v = r.rms(k * 4800 + 1200, k * 4800 + 4800); mx = std::max(mx, v); mn = std::min(mn, v); }
            return db(mx) - db(mn);
        };
        const float stable = wob(1), wobbly = wob(0), twitchy = wob(2);
        std::printf("  physics spread across notes: stable %.2f, wobbly %.2f, twitchy %.2f dB\n", stable, wobbly, twitchy);
        CHECK(twitchy > stable || wobbly > stable, "physics does nothing");
    }
    // ---- 10. spread: identical inputs give identical channels without it, different ones with it
    {
        Settings s = base(); s.dynamics = 60; s.mode = 2; s.eq = 30; s.attack = 50;
        Run r(s); const int n = (int)FS;
        r.feed(n, sine(300.0f, 0.4f), s);
        float diff = 0; for (int i = 0; i < n; ++i) diff = std::max(diff, std::fabs(r.L[(size_t)i] - r.R[(size_t)i]));
        CHECK(diff == 0.0f, "channels differ without SPREAD");
        s.spread = true;
        Run r2(s); r2.feed(n, sine(300.0f, 0.4f), s);
        diff = 0; for (int i = 0; i < n; ++i) diff = std::max(diff, std::fabs(r2.L[(size_t)i] - r2.R[(size_t)i]));
        CHECK(diff > 0.01f, "SPREAD does nothing");
    }
    // ---- 11. sidechain: a key ducks the signal; no key, no ducking
    {
        Settings s = base(); s.dynamics = 90; s.sidechain = true; s.attack = 0; s.release = 0;
        Run r(s); const int n = (int)FS;
        r.feed(n, sine(200.0f, 0.1f), s, nullptr, [&](int i) { return (i / 12000) % 2 ? 0.8f * std::sin(0.02f * i) : 0.0f; });
        const float quiet = r.rms(12000 + 6000, 24000), open = r.rms(24000 + 6000, 36000);
        std::printf("  sidechain duck %.1f dB\n", db(open) - db(quiet));
        CHECK(db(open) - db(quiet) > 10.0f, "sidechain does not duck");
    }
    // ---- 12. Bend off: bit-identical whatever the bends say; Bend on: finite
    {
        Settings a = base(); a.dynamics = 70;
        Settings b = a; b.bPump = 120; b.bBleed = 90; b.bRipple = 100; b.bUpside = 127; b.bStarve = 90; b.bHiss = 127; b.bEmph = 2;
        Run ra(a), rb(b); const int n = (int)FS;
        Rng g1, g2;
        ra.feed(n, [&](int) { return 0.4f * g1.bi(); }, a);
        rb.feed(n, [&](int) { return 0.4f * g2.bi(); }, b);
        bool same = true; for (int i = 0; i < n; ++i) if (ra.L[(size_t)i] != rb.L[(size_t)i] || ra.R[(size_t)i] != rb.R[(size_t)i]) same = false;
        CHECK(same, "Bend off is not bit-identical");
        b.bend = true;
        for (int e = 0; e < 3; ++e)
        {
            b.bEmph = e;
            Run rc(b); Rng g3; rc.feed(n, [&](int) { return 0.6f * g3.bi(); }, b);
            CHECK(rc.finite(), "Bend on (emph %d) out of range", e);
        }
    }
    // ---- 13. fuzz: random settings every block, every mode, 30 s
    {
        Settings s = base();
        Engine e; e.set(s); e.prepare(44100.0f);
        Rng g; std::vector<float> a(512), b(512), oa(512), ob(512), k(512);
        bool ok = true;
        for (int blk = 0; blk < 44100 * 30 / 256; ++blk)
        {
            const int m = 32 + (int)(g.next() * 480.0f);
            if (blk % 3 == 0)
            {
                s.dynamics = 127 * g.next(); s.sens = 127 * g.next(); s.wet = 127 * g.next(); s.attack = 127 * g.next();
                s.eq = 127 * g.next(); s.dry = 127 * g.next(); s.release = (int)(3 * g.next()); s.mode = (int)(3 * g.next());
                s.physics = (int)(3 * g.next()); s.aux = g.next() < 0.5f; s.engage = g.next() < 0.9f; s.sagMax = g.next() < 0.1f;
                s.auxTriggers = g.next() < 0.1f ? 1 : 0;
                s.gateRel = 127 * g.next(); s.gateThr = 127 * g.next(); s.swellIn = 127 * g.next(); s.userRel = 127 * g.next();
                s.balance = 127 * g.next(); s.swellOut = 127 * g.next(); s.envType = (int)(3 * g.next());
                s.shiftyMode = g.next() < 0.5f; s.spreadRoute = (int)(3 * g.next());
                s.miso = g.next() < 0.3f; s.spread = g.next() < 0.5f; s.sidechain = g.next() < 0.2f; s.gate = g.next() < 0.3f;
                s.motion = g.next() < 0.3f; s.swellAux = g.next() < 0.2f; s.dusty = g.next() < 0.3f; s.level = 127 * g.next();
                s.bend = g.next() < 0.5f; s.bPump = 127 * g.next(); s.bBleed = 127 * g.next(); s.bRipple = 127 * g.next();
                s.bUpside = 127 * g.next(); s.bStarve = 127 * g.next(); s.bHiss = 127 * g.next(); s.bEmph = (int)(3 * g.next());
            }
            const float amp = g.next() < 0.1f ? 4.0f : g.next();
            for (int j = 0; j < m; ++j) { a[j] = amp * g.bi(); b[j] = amp * g.bi(); k[j] = g.bi(); }
            e.set(s);
            e.process(a.data(), b.data(), s.sidechain ? k.data() : nullptr, oa.data(), ob.data(), m);
            for (int j = 0; j < m; ++j)
                if (!std::isfinite(oa[j]) || !std::isfinite(ob[j]) || ((s.engage) && (std::fabs(oa[j]) > 1.0001f || std::fabs(ob[j]) > 1.0001f) && amp <= 1.0f))
                    ok = false;
        }
        CHECK(ok, "fuzz: non-finite or over full scale");
    }
    // ---- 14. CPU: the busiest settings, x real time
    {
        Settings s = base(); s.dynamics = 115; s.physics = 2; s.mode = 2; s.eq = 20; s.spread = true; s.aux = true; s.gate = true;
        s.motion = true; s.dusty = true;
        Engine e; e.set(s); e.prepare(48000.0f);
        std::vector<float> a(256), b(256), oa(256), ob(256);
        Rng g; for (int j = 0; j < 256; ++j) { a[j] = 0.3f * g.bi(); b[j] = 0.3f * g.bi(); }
        const int blocks = 48000 * 20 / 256;
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < blocks; ++i) { e.set(s); e.process(a.data(), b.data(), nullptr, oa.data(), ob.data(), 256); }
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  CPU: 20 s of stereo in %.3f s (%.2f %% of one PC core)\n", sec, 100.0 * sec / 20.0);
    }
    std::printf(fails ? "\n%d FAILED\n" : "\nall DSP tests passed\n", fails);
    return fails ? 1 : 0;
}
