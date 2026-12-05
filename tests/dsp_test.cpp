// DSP tests for src/vinyl_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
#include "vinyl_engine.h"
#include "vinyl_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace vnl;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e->set(s); e->prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const Settings& s, const std::function<float(int)>& fr = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = fr ? fr(i + k) : a[k]; }
            e->set(s);
            e->process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float rms(int from, int to, int ch = 2) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to; ++i)
        {
            if (ch != 1) { s += (double)L[i] * L[i]; ++c; }
            if (ch != 0) { s += (double)R[i] * R[i]; ++c; }
        }
        return (float)std::sqrt(s / std::max(1, c));
    }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static float db(float a, float b) { return 20.0f * std::log10(std::max(a, 1e-9f) / std::max(b, 1e-9f)); }
static std::function<float(int)> sine(float hz, float amp = 0.25f) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static std::function<float(int)> noise(float amp = 0.25f)
{
    auto r = std::make_shared<Rng>(77u);
    return [=](int) { return amp * r->next(); };
}

static Settings wetOnly()
{
    Settings s;
    s.mix = 127; s.hiss = 0; s.comp = 64;
    return s;
}

static bool same(const Run& a, const Run& b)
{
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) return false;
    return true;
}

// Frequencies (from zero crossings) of consecutive windows.
static std::vector<float> freqs(const std::vector<float>& x, int from, int to, int win)
{
    std::vector<float> out;
    for (int w = from; w + win <= to; w += win)
    {
        int first = -1, last = -1, z = 0;
        for (int i = w + 1; i < w + win; ++i)
            if (x[(size_t)i - 1] < 0.0f && x[(size_t)i] >= 0.0f)
            {
                if (first < 0) first = i;
                last = i;
                ++z;
            }
        if (z > 2) out.push_back((float)(z - 1) * FS / (float)(last - first));
    }
    return out;
}

static void testDryAndBypass()
{
    Settings s = wetOnly(); s.mix = 0; s.depth = 127; s.hiss = 127;
    Run r(s);
    r.feed(48000, noise(), s);
    auto in = noise();
    bool exact = true;
    for (int i = 0; i < 48000; ++i) { const float x = in(i); if (r.L[i] != x || r.R[i] != x) { exact = false; break; } }
    CHECK(exact, "MIX 0 is not exactly the dry signal");

    Settings b = wetOnly(); b.engage = false; b.depth = 127; b.hiss = 127;
    Run rb(b);
    rb.feed(48000, noise(), b);
    in = noise();
    exact = true;
    for (int i = 0; i < 48000; ++i) { const float x = in(i); if (rb.L[i] != x || rb.R[i] != x) { exact = false; break; } }
    CHECK(exact, "bypassed is not exactly the dry signal");
}

static void testVibrato()
{
    // depth 0: one steady pitch, the delay sits at LAG
    Settings s = wetOnly(); s.lag = 0; s.depth = 0;
    Run r0(s);
    r0.feed(96000, sine(1000.0f), s);
    auto f0 = freqs(r0.L, 24000, 96000, 4800);
    float lo = 1e9f, hi = 0.0f;
    for (float f : f0) { lo = std::min(lo, f); hi = std::max(hi, f); }
    CHECK(hi - lo < 4.0f && std::fabs(0.5f * (hi + lo) - 1000.0f) < 4.0f, "depth 0 pitch %.1f .. %.1f Hz", lo, hi);
    // depth up: the pitch swings around 1 kHz, wider with more depth
    auto swing = [&](float depth) {
        Settings v = wetOnly(); v.lag = 0; v.depth = depth; v.rpm = rpmKnobFor(2.0f);
        Run r(v);
        r.feed(96000, sine(1000.0f), v);
        auto f = freqs(r.L, 24000, 96000, 1200);
        float a = 1e9f, b = 0.0f;
        for (float x : f) { a = std::min(a, x); b = std::max(b, x); }
        return std::make_pair(a, b);
    };
    auto m = swing(64), x = swing(127);
    CHECK(m.first < 990.0f && m.second > 1010.0f, "depth 64 swing %.1f .. %.1f Hz", m.first, m.second);
    CHECK(x.second - x.first > 2.0f * (m.second - m.first), "depth 127 swing %.1f .. %.1f vs %.1f .. %.1f", x.first, x.second, m.first, m.second);
    CHECK(x.first > 600.0f && x.second < 1500.0f, "depth 127 swing too wild %.1f .. %.1f", x.first, x.second);
    std::printf("  vibrato swing at 2 Hz: depth 64 %.0f..%.0f Hz, depth 127 %.0f..%.0f Hz (1 kHz in)\n", m.first, m.second, x.first, x.second);

    // LAG sets the static delay: an impulse comes out after lag (depth 0)
    Settings l = wetOnly(); l.lag = 127; l.depth = 0; l.comp = 0;
    Run ri(l);
    ri.feed(48000, [](int i) { return i == 24000 ? 0.5f : 0.0f; }, l);
    int peak = 0; float pv = 0.0f;
    for (int i = 24000; i < 48000; ++i) if (std::fabs(ri.L[i]) > pv) { pv = std::fabs(ri.L[i]); peak = i; }
    const float ms = (float)(peak - 24000) / FS * 1000.0f;
    CHECK(std::fabs(ms - 30.0f) < 0.6f, "LAG 127 delay %.2f ms (want 30)", ms);
}

static void testLfo()
{
    // RPM: the LFO rate is rpmHz(knob)
    for (float hz : { 0.556f, 2.0f, 9.0f })
    {
        Settings s = wetOnly(); s.rpm = rpmKnobFor(hz);
        Run r(s);
        double prev = 0.0; int wraps = 0;
        std::vector<float> a(B, 0.0f), b(B, 0.0f);
        const int blocks = (int)(20.0f * FS) / B;
        for (int k = 0; k < blocks; ++k)
        {
            r.e->set(s);
            r.e->process(a.data(), b.data(), a.data(), b.data(), B);
            if (r.e->phase() < prev) ++wraps;
            prev = r.e->phase();
        }
        const float meas = (float)wraps / 20.0f;
        CHECK(std::fabs(meas - hz) < 0.08f * hz + 0.06f, "RPM %.2f Hz measured %.2f", hz, meas);
    }
    CHECK(std::fabs(rpmHz(0) - 0.08f) < 1e-4f && std::fabs(rpmHz(127) - 14.0f) < 1e-3f, "RPM range");
    // WARP: counter-clockwise rises fast, clockwise falls fast, noon symmetric
    CHECK(warpSplit(0) < 0.06f && warpSplit(127) > 0.94f && std::fabs(warpSplit(64) - 0.5f) < 1e-6f, "warp split");
    CHECK(lfoAt(0.049f, warpSplit(0), kTri, kTri) > 0.95f && lfoAt(0.10f, warpSplit(0), kTri, kTri) > 0.85f,
          "warp ccw: fast rise, slow fall");
    CHECK(lfoAt(0.5f, 0.5f, kSine, kSine) > 0.999f && lfoAt(0.0f, 0.5f, kSine, kSine) < -0.999f, "sine ends");
    CHECK(std::fabs(lfoAt(0.25f, 0.5f, kSine, kSine)) < 1e-3f && std::fabs(lfoAt(0.125f, 0.5f, kSine, kSine) + 0.7071f) < 2e-3f,
          "sine shape %.4f", lfoAt(0.125f, 0.5f, kSine, kSine));
    CHECK(std::fabs(lfoAt(0.125f, 0.5f, kTri, kTri) + 0.5f) < 1e-5f, "triangle shape");
    bool sq = true;
    for (int k = 1; k < 100; ++k) { const float v = lfoAt(k / 100.0f, 0.5f, kSquare, kSquare); if (std::fabs(std::fabs(v) - 1.0f) > 1e-6f) sq = false; }
    CHECK(sq, "square is not +-1");
    // mixed halves: sine rise, square fall
    CHECK(lfoAt(0.6f, 0.5f, kSine, kSquare) == -1.0f && std::fabs(lfoAt(0.25f, 0.5f, kSine, kSquare)) < 1e-3f, "mixed halves");
    // continuity of the drawn wave where halves meet (no square involved)
    for (int a : { kSine, kTri })
        for (int b : { kSine, kTri })
            for (float sp : { 0.1f, 0.5f, 0.9f })
                CHECK(std::fabs(lfoAt(sp - 1e-4f, sp, a, b) - lfoAt(sp, sp, a, b)) < 0.01f, "seam %d %d %.1f", a, b, sp);
    // square in the audio: the delay still never jumps (speed held to 0.4 .. 1.6)
    Settings s = wetOnly(); s.lag = 0; s.depth = 127; s.shapeA = kSquare; s.shapeB = kSquare; s.rpm = rpmKnobFor(3.0f);
    Run r(s);
    float prev = -1.0f, maxStep = 0.0f;
    std::vector<float> a(1, 0.0f), b(1, 0.0f);
    for (int i = 0; i < 48000; ++i)
    {
        r.e->set(s);
        r.e->process(a.data(), b.data(), a.data(), b.data(), 1);
        const float d = r.e->delaySamples(0);
        if (prev >= 0.0f) maxStep = std::max(maxStep, std::fabs(d - prev));
        prev = d;
    }
    CHECK(maxStep <= 0.6001f, "square: delay moved %.3f samples in one sample", maxStep);
}

static void testCompanderToneSpread()
{
    // the compander is (about) level-neutral on a steady tone
    auto level = [](float comp, float amp) {
        Settings s = wetOnly(); s.depth = 0; s.comp = comp; s.lag = 0;
        Run r(s);
        r.feed(48000, sine(440.0f, amp), s);
        return db(r.rms(24000, 48000), amp / std::sqrt(2.0f));
    };
    for (float amp : { 0.05f, 0.25f })
    {
        const float a = level(0, amp), b = level(127, amp);
        CHECK(std::fabs(a) < 0.5f && std::fabs(b) < 1.5f, "compander level at %.2f: off %.2f dB, full %.2f dB", amp, a, b);
    }
    // tone: counter-clockwise darkens the wet, clockwise thins it
    auto gain = [](float tone, float hz) {
        Settings s = wetOnly(); s.depth = 0; s.tone = tone; s.comp = 0;
        Run r(s);
        r.feed(48000, sine(hz), s);
        return db(r.rms(24000, 48000), 0.25f / std::sqrt(2.0f));
    };
    CHECK(std::fabs(gain(64, 1000)) < 0.5f, "tone noon not flat at 1k: %.2f", gain(64, 1000));
    CHECK(gain(0, 8000) < -12.0f, "tone 0 at 8k: %.2f dB", gain(0, 8000));
    CHECK(gain(127, 100) < -12.0f, "tone 127 at 100 Hz: %.2f dB", gain(127, 100));
    // long LAG: darker (BBD bandwidth follows its clock)
    Settings l = wetOnly(); l.depth = 0; l.lag = 127; l.comp = 0;
    Run rl(l); rl.feed(48000, sine(9000.0f), l);
    Settings sh = l; sh.lag = 0;
    Run rs(sh); rs.feed(48000, sine(9000.0f), sh);
    CHECK(rl.rms(24000, 48000) < 0.5f * rs.rms(24000, 48000), "long lag is not darker at 9k");
    // spread 0: both channels identical; spread up: they differ
    Settings m = wetOnly(); m.depth = 100;
    Run rm(m); rm.feed(48000, sine(500.0f), m);
    bool eq = true;
    for (int i = 0; i < 48000; ++i) if (rm.L[i] != rm.R[i]) { eq = false; break; }
    CHECK(eq, "spread 0: left and right differ");
    Settings sp = m; sp.spread = 127;
    Run rsp(sp); rsp.feed(48000, sine(500.0f), sp);
    double diff = 0; for (int i = 24000; i < 48000; ++i) diff += std::fabs(rsp.L[i] - rsp.R[i]);
    CHECK(diff / 24000.0 > 0.01, "spread 127: channels do not differ (%.4f)", diff / 24000.0);
}

static void testRamper()
{
    CHECK(Ramper::apply(40, 0, true, true) == 40 && Ramper::apply(40, 1, true, true) == 127, "sweep T rise");
    CHECK(Ramper::apply(40, 0, true, false) == 127 && Ramper::apply(40, 1, true, false) == 40, "sweep T fall");
    CHECK(Ramper::apply(40, 0, false, true) == 0 && Ramper::apply(40, 1, false, true) == 40, "sweep B rise");
    CHECK(Ramper::apply(40, 0, false, false) == 40 && Ramper::apply(40, 1, false, false) == 0, "sweep B fall");
    Ramper r; r.reset(); r.trigger();
    float w = 0.0f;
    for (int k = 0; k < 100; ++k) w = r.advance(0.01, 127.0f, false, true);   // 0.1 s ramp, 1 s of time
    CHECK(w == 1.0f, "ramp did not finish (%.3f)", w);
    Ramper b; b.reset();
    float lo = 1.0f, hi = 0.0f;
    for (int k = 0; k < 400; ++k) { const float v = b.advance(0.01, 127.0f, true, true); lo = std::min(lo, v); hi = std::max(hi, v); }
    CHECK(lo < 0.05f && hi > 0.95f, "bounce range %.2f .. %.2f", lo, hi);
}

// BENT: with Bend down every bend knob is ignored (bit-identical to stock); Bend up with every bend at rest is still the
// stock pedal; each bend changes the sound; all of them at once stay finite and bounded everywhere.
static void testBend()
{
    for (int base = 0; base < 3; ++base)
    {
        Settings s = wetOnly();
        if (base == 1) { s.mix = 64; s.lag = 60; s.depth = 40; s.spread = 80; s.shapeA = kTri; s.shapeB = kSquare; }
        if (base == 2) { s.lag = 0; s.depth = 127; s.rpm = 100; s.warp = 10; s.hiss = 60; s.comp = 127; s.drive = 120; }
        Run r0(s); r0.feed(48000, noise(), s);
        Settings knobs = s;
        knobs.bClock = 100; knobs.bTouch = 100; knobs.bRegen = 100; knobs.bLeak = 100; knobs.bDrag = 100; knobs.bThrow = 100; knobs.bCap = 2;
        Run r1(knobs); r1.feed(48000, noise(), knobs);
        CHECK(same(r0, r1), "bend knobs change the sound while Bend is down (base %d)", base);
        Settings rest = s; rest.bend = true;
        Run r2(rest); r2.feed(48000, noise(), rest);
        CHECK(same(r0, r2), "Bend up with every bend at rest is not the stock pedal (base %d)", base);
    }
    Settings c = wetOnly(); c.bend = true; c.mix = 100;
    Run ref(c); ref.feed(48000, noise(), c);
    struct One { const char* name; std::function<void(Settings&)> f; };
    const One ones[] = {
        { "clock", [](Settings& x) { x.bClock = 90; } }, { "touch", [](Settings& x) { x.bTouch = 90; } },
        { "regen", [](Settings& x) { x.bRegen = 90; } }, { "leak", [](Settings& x) { x.bLeak = 90; } },
        { "drag", [](Settings& x) { x.bDrag = 127; } }, { "throw", [](Settings& x) { x.bThrow = 90; } },
        { "cap slow", [](Settings& x) { x.bCap = 1; } }, { "cap audio", [](Settings& x) { x.bCap = 2; } },
    };
    for (const One& o : ones)
    {
        Settings x = c; o.f(x);
        Run r(x); r.feed(48000, noise(), x);
        double d = 0; for (int i = 0; i < 48000; ++i) d += std::fabs(r.L[i] - ref.L[i]);
        CHECK(d / 48000.0 > 1e-3, "bend %s does nothing (%.5f)", o.name, d / 48000.0);
        CHECK(r.finite(), "bend %s: not finite / out of range", o.name);
    }
    // the CLOCK bend stretches the delay up to 8x
    Settings ck = wetOnly(); ck.bend = true; ck.bClock = 127; ck.depth = 0; ck.lag = 64;
    Run rck(ck); rck.feed(48000, sine(300.0f), ck);
    const float want = lagSec(64) * 8.0f * FS;
    CHECK(std::fabs(rck.e->delaySamples(0) - want) < 0.02f * want, "clock bend delay %.0f, want %.0f", rck.e->delaySamples(0), want);
    // DRAG pulls the pitch down now and then
    Settings dg = wetOnly(); dg.bend = true; dg.bDrag = 127; dg.depth = 0;
    Run rdg(dg);
    float maxDrag = 0.0f;
    for (int k = 0; k < 40; ++k) { rdg.feed(4800, sine(300.0f), dg); maxDrag = std::max(maxDrag, rdg.e->dragSec()); }
    CHECK(maxDrag > 0.004f, "drag never dragged (%.4f s)", maxDrag);
    // everything at once, loud, every shape: bounded
    for (int sh = 0; sh < 3; ++sh)
    {
        Settings x = wetOnly(); x.bend = true; x.bClock = 127; x.bTouch = 127; x.bRegen = 127; x.bLeak = 127; x.bDrag = 127;
        x.bThrow = 127; x.bCap = sh; x.depth = 127; x.drive = 127; x.lag = 127; x.spread = 127; x.hiss = 127;
        Run r(x); r.feed(96000, sine(220.0f, 0.95f), x);
        CHECK(r.finite(), "all bends, cap %d: not finite / out of range", sh);
    }
}

static void testStability()
{
    for (float lag : { 0.0f, 64.0f, 127.0f })
        for (float depth : { 0.0f, 127.0f })
            for (float rpm : { 0.0f, 127.0f })
            {
                Settings s = wetOnly(); s.lag = lag; s.depth = depth; s.rpm = rpm; s.drive = 127; s.hiss = 127;
                Run r(s); r.feed(48000, noise(1.0f), s);
                CHECK(r.finite(), "lag %.0f depth %.0f rpm %.0f: not finite", lag, depth, rpm);
            }
    // direct (expression) control: sweeping it bends the pitch, and stays bounded
    Settings d = wetOnly(); d.direct = true; d.depth = 127; d.lag = 0;
    Run r(d);
    r.feed(24000, sine(1000.0f), d);
    d.directPos = 1.0f;
    r.feed(24000, sine(1000.0f), d);
    CHECK(r.finite(), "direct control not finite");
    CHECK(r.e->delaySamples(0) > 0.012f * FS, "direct control at 1: delay %.0f", r.e->delaySamples(0));
}

int main()
{
    testDryAndBypass();
    testVibrato();
    testLfo();
    testCompanderToneSpread();
    testRamper();
    testBend();
    testStability();
    {
        Settings s = wetOnly(); s.mix = 64; s.depth = 80; s.lag = 60; s.spread = 64; s.hiss = 30;
        Run r(s);
        auto t0 = std::chrono::steady_clock::now();
        r.feed(480000, noise(), s);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  CPU (stock, 10 s at 48k, stereo): %.2f %% of one core\n", 100.0 * sec / 10.0);
        s.bend = true; s.bClock = 60; s.bTouch = 127; s.bRegen = 100; s.bLeak = 127; s.bDrag = 127; s.bThrow = 127; s.bCap = 2;
        Run rb(s);
        t0 = std::chrono::steady_clock::now();
        rb.feed(480000, noise(), s);
        const double sb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  CPU (every bend, 10 s at 48k, stereo): %.2f %% of one core\n", 100.0 * sb / 10.0);
    }
    if (fails) { std::printf("dsp_test: %d FAILED\n", fails); return 1; }
    std::printf("dsp_test: all passed\n");
    return 0;
}
