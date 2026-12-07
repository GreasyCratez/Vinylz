// vinyl_engine.h - Vinylz DSP: an analog-style bucket-brigade vibrato / chorus, modelled on the Chase Bliss Warped
// Vinyl HiFi (a 1024-stage BBD whose clock is swept by a digitally drawn LFO).
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. Knob values are the
// pedal's MIDI values (0..127 floats), so a value here equals the CC value on the pedal. All DSP is original.
//
// Signal path, per channel (the pedal is mono; the MPC hands us stereo, so both channels run the same circuit, the
// right one optionally with its LFO shifted by SPREAD):
//
//   in -+---------------------------------------------------------------------------------------> DRY --+
//       |                                                                                                |
//       +-> x DRIVE -> compressor (COMP trim) -> BBD overload -> anti-alias LP (tracks the BBD clock)    MIX -> BYPASS
//           -> bucket brigade: a delay of LAG (0.7..30 ms) + DEPTH x LFO, smoothed like a real BBD,      |   (10 ms
//              read with Hermite interpolation  -> + clock hiss (HISS, more with LAG) -> reconstruction LP |    fade)
//           -> expander (undoes the compressor, makes the hiss breathe) -> TONE tilt -> / DRIVE  -> WET ---+
//
// The LFO ("wave shape"): each cycle is two halves. The first half rises from -1 to +1 with SHAPE A (sine, triangle
// or square), the second falls back with SHAPE B (square, triangle or sine, the second toggle's order is mirrored on
// the pedal). WARP moves the split between the halves: counter-clockwise rises fast and falls slowly, noon is
// symmetric, clockwise rises slowly and falls fast. RPM sets the rate (0.08..14 Hz; 33, 45 and 78 rpm are ticked on
// the dial and named in its value display), unless tap tempo or the MPC's tempo sets the period.
//
// BBD behaviour that matters for the sound:
//   * The delay never jumps. A real BBD's contents were clocked in at the old rate, so a clock change takes one transit
//     time to show up; here the delay is smoothed with a time constant equal to the delay itself and its speed is held
//     to 0.4..1.6x (so SQUARE gives the pitch jumps the pedal is known for, not clicks).
//   * Bandwidth follows the clock: 1024 stages at delay d clock at 512/d Hz, and the filters sit at 0.4 x that,
//     capped at 16 kHz (the HiFi's wide response). Long LAG settings are darker and hissier, as on the pedal.
//
// BENT page: circuit bends (CLOCK, TOUCH, REGEN, LEAK, DRAG, THROW, CAP). They draw from their own random generator
// and every one of them is skipped while BEND is down (or its knob is at 0), so the stock output never changes
// (tests/dsp_test.cpp checks it bit for bit).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace vnl {

constexpr float kPi = 3.14159265358979f;
constexpr int kRingBits = 16;                       // 65536 samples: 0.68 s at 96 kHz (the CLOCK bend needs ~0.36 s)
constexpr int kRing = 1 << kRingBits;
constexpr int kRingMask = kRing - 1;
constexpr int kCtl = 16;                            // control-rate block (samples)
constexpr int kStages = 1024;                       // bucket-brigade stages

enum Shape { kSine = 0, kTri = 1, kSquare = 2 };

// ----------------------------------------------------------------------------------------------------------------
// Value maps (the manual gives no numbers; see docs/DESIGN.md "Interpretations")
// ----------------------------------------------------------------------------------------------------------------
inline float clamp127(float v) { return std::clamp(v, 0.0f, 127.0f); }
inline float n127(float v) { return clamp127(v) / 127.0f; }
// RPM: 0.08 Hz .. 14 Hz, exponential. 33 1/3 rpm = 0.556 Hz sits at about 48, 45 rpm at 55, 78 rpm at 69.
inline float rpmHz(float v) { return 0.08f * std::pow(14.0f / 0.08f, n127(v)); }
inline float rpmKnobFor(float hz) { return 127.0f * std::log(std::max(hz, 0.08f) / 0.08f) / std::log(14.0f / 0.08f); }
// LAG: the BBD's static delay, 0.7 ms (no perceived latency: vibrato) .. 30 ms (a lush, lagging chorus).
inline float lagSec(float v) { const float s = n127(v); return 0.0007f + 0.0293f * s * s; }
// DEPTH: modulation half-width in seconds of delay, up to 7 ms (a +-20 % pitch swing at 5 Hz: "crazier").
inline float depthSec(float v) { const float s = n127(v); return 0.007f * s * s; }
// WARP: where the rise ends and the fall begins, 0.05 .. 0.95 of the cycle (noon = 0.5).
inline float warpSplit(float v) { return 0.5f + 0.45f * (clamp127(v) - 64.0f) / 63.0f * (v < 64.0f ? 63.0f / 64.0f : 1.0f); }
// RAMP (TONE's other job): one ramp / bounce half-cycle from 20 s (0) down to 0.1 s (127), the family's way.
inline double rampSec(float v) { return 20.0 * std::pow(0.1 / 20.0, (double)n127(v)); }
// DRIVE: -12 .. +12 dB into the BBD, compensated after it (so only the overload changes).
inline float driveGain(float v) { return std::pow(10.0f, (clamp127(v) - 64.0f) / 64.0f * 12.0f / 20.0f); }
// HISS: clock / bucket noise of the BBD (the HiFi is quiet: default 24).
inline float hissAmp(float v) { const float s = n127(v); return 0.0012f * s * s; }
// BENT CLOCK: the BBD clock divided by 1 .. 8 (a pot in the clock driver).
inline float bendClockMul(float v) { const float s = n127(v); return 1.0f + 7.0f * s * s; }

// ----------------------------------------------------------------------------------------------------------------
// Small helpers
// ----------------------------------------------------------------------------------------------------------------
struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 8388608.0f) - 1.0f; }   // -1..1
    float uni() { return 0.5f * next() + 0.5f; }
};

// sin(pi/2 x) for x in 0..1 (polynomial, < 1e-5 error): no transcendental calls in the sample loop.
inline float sinQ(float x)
{
    const float x2 = x * x;
    return x * (1.5707963f - x2 * (0.6459640f - x2 * (0.0796926f - 0.0046817f * x2)));
}

// tanh-like saturation, rational: exact 0, slope 1 at 0, never above 1.
inline float satR(float x)
{
    x = std::clamp(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}

// Linear below 0.8, then rounds off to a ceiling of 1 (the wet path's safety; transparent at normal levels).
inline float ceilClip(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.8f) return x;
    const float y = 0.8f + 0.2f * satR((a - 0.8f) * 5.0f);
    return x < 0.0f ? -y : y;
}

// BBD overload: clean up to 0.6, then a soft knee into a 1.0 ceiling (loud input distorts, as on the pedal).
inline float bbdSat(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.6f) return x;
    const float y = 0.6f + 0.4f * satR((a - 0.6f) * 2.5f);
    return x < 0.0f ? -y : y;
}

struct BqC { float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f; };
struct Bq
{
    float z1 = 0.0f, z2 = 0.0f;
    float run(float x, const BqC& c)
    {
        const float y = c.b0 * x + z1;
        z1 = c.b1 * x - c.a1 * y + z2;
        z2 = c.b2 * x - c.a2 * y;
        return y;
    }
    void clear() { z1 = z2 = 0.0f; }
};

// RBJ cookbook
inline BqC bqLowpass(float f, float q, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al;
    BqC r; r.b0 = 0.5f * (1.0f - c) / a0; r.b1 = (1.0f - c) / a0; r.b2 = r.b0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al) / a0;
    return r;
}
inline BqC bqHighpass(float f, float q, float fs)
{
    f = std::clamp(f, 5.0f, 0.45f * fs);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al;
    BqC r; r.b0 = 0.5f * (1.0f + c) / a0; r.b1 = -(1.0f + c) / a0; r.b2 = r.b0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al) / a0;
    return r;
}

// Smooth random: smoothstep glides between random points at random intervals. -1..1
struct SmoothRnd
{
    float a = 0.0f, b = 0.0f, ph = 1.0f, inc = 0.0f;
    float step(Rng& r, float lenMin, float lenMax, float rate)
    {
        ph += inc;
        if (ph >= 1.0f)
        {
            ph = std::min(ph - 1.0f, 0.999f);
            a = b; b = r.next();
            inc = 1.0f / (std::max(0.001f, lenMin + (lenMax - lenMin) * r.uni()) * rate);
        }
        const float t = ph;
        return a + (b - a) * t * t * (3.0f - 2.0f * t);
    }
    void reset() { a = b = 0.0f; ph = 1.0f; inc = 0.0f; }
};

// Quadrature sine oscillator (no sin() per sample): the TOUCH hum and the LEAK clock whine.
struct QuadOsc
{
    float c = 1.0f, s = 0.0f, k1 = 1.0f, k2 = 0.0f;
    void setHz(float hz, float fs) { const float w = 2.0f * kPi * hz / fs; k1 = std::cos(w); k2 = std::sin(w); }
    float run()
    {
        const float nc = c * k1 - s * k2, ns = c * k2 + s * k1;
        const float g = 1.5f - 0.5f * (nc * nc + ns * ns);   // keep the amplitude at 1
        c = nc * g; s = ns * g;
        return s;
    }
};

inline float hermite(const float* b, double pos)
{
    const double fl = std::floor(pos);
    const int64_t i = (int64_t)fl;
    const float f = (float)(pos - fl);
    const float xm1 = b[(i - 1) & kRingMask], x0 = b[i & kRingMask], x1 = b[(i + 1) & kRingMask], x2 = b[(i + 2) & kRingMask];
    const float c1 = 0.5f * (x1 - xm1);
    const float c2 = xm1 - 2.5f * x0 + 2.0f * x1 - 0.5f * x2;
    const float c3 = 0.5f * (x2 - xm1) + 1.5f * (x0 - x1);
    return ((c3 * f + c2) * f + c1) * f + x0;
}

// One half of the LFO: progress u 0..1 -> 0..1 with the given shape.
inline float halfShape(int shape, float u)
{
    if (shape == kSquare) return 1.0f;                       // jumps straight to the far end (the BBD smooths it)
    if (shape == kTri) return u;
    const float s = sinQ(u);                                 // sine: (1 - cos(pi u)) / 2 = sin^2(pi u / 2)
    return s * s;
}

// The wave-shape LFO at phase 0..1: -1..1.
inline float lfoAt(float ph, float split, int shapeA, int shapeB)
{
    if (ph < split) return -1.0f + 2.0f * halfShape(shapeA, ph / split);
    return 1.0f - 2.0f * halfShape(shapeB, (ph - split) / (1.0f - split));
}

// ----------------------------------------------------------------------------------------------------------------
// Settings for one block (host rate). Knobs are 0..127 pedal values, after ramping / expression.
// ----------------------------------------------------------------------------------------------------------------
struct Settings
{
    float tone = 64, lag = 20, mix = 64, rpm = 50, depth = 50, warp = 64;
    int shapeA = kSine, shapeB = kSine;                     // per half: kSine / kTri / kSquare
    bool engage = true;
    float comp = 64, spread = 0, hiss = 24, drive = 64;
    float vibGate = 1.0f;                                   // 0..1: TAP/HOLD "-" / "+" stop or start the vibrato
    double periodSec = 0.0;                                 // > 0: tap tempo / MPC tempo sets the LFO period
    double lockPhase = -1.0;                                // >= 0: the MPC's song position sets the LFO phase
    bool direct = false;                                    // expression moves the pitch directly ("whammy")
    float directPos = 0.0f;                                 // 0..1
    // BENT page
    bool bend = false;
    float bClock = 0, bTouch = 0, bRegen = 0, bLeak = 0, bDrag = 0, bThrow = 0;
    int bCap = 0;                                           // 0 Stock, 1 Slow (x 1/8), 2 Audio
};

// ----------------------------------------------------------------------------------------------------------------
// Engine
// ----------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    Engine() { ring_[0].assign(kRing, 0.0f); ring_[1].assign(kRing, 0.0f); }

    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        reset();
    }

    void reset()
    {
        for (auto& r : ring_) std::fill(r.begin(), r.end(), 0.0f);
        w_ = 0;
        phase_ = 0.0;
        for (Ch& c : ch_) c = Ch{};
        lockPending_ = false;
        engageG_ = s_.engage ? 1.0f : 0.0f;
        gate_ = s_.vibGate;
        directSm_ = s_.directPos;
        rng_ = Rng(0xA11CE5EDu);
        // BENT state (own generator: the stock path never touches it)
        brng_ = Rng(0xB0BB1E5u);
        touchRnd_.reset();
        dragCur_ = dragTgt_ = 0.0f; dragHold_ = 0.0f;
        hum_ = QuadOsc{}; whine_ = QuadOsc{};
        lastWet_[0] = lastWet_[1] = 0.0f;
        shPh_[0] = shPh_[1] = 1.0f; shV_[0] = shV_[1] = 0.0f;
    }

    void set(const Settings& s) { s_ = s; lockPending_ = s.lockPhase >= 0.0; }

    // Where the LFO is (0..1), for tests.
    double phase() const { return phase_; }
    float lfoRateHz() const { return rate_; }
    float delaySamples(int c) const { return ch_[c].dSm; }
    float dragSec() const { return dragCur_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kCtl, n - i);
            control(m);
            for (int k = 0; k < m; ++k, ++i)
            {
                const float xl = inL[i], xr = inR[i];
                const float lfoL = nextLfo();
                float lfoR = lfoL;
                if (spreadOn_) lfoR = lfoValue(wrap1(phase_ + spreadPh_));
                const float wl = channel(0, xl, lfoL);
                const float wr = channel(1, xr, lfoR);
                w_ = (w_ + 1) & kRingMask;
                engageG_ += (engageT_ - engageG_) * engageCoef_;
                // level-matched, 2026-12-06: a linear MIX of the dry with a modulated (decorrelated) copy loses about 3 dB at noon;
                // mixNorm_ is 1 at both ends (bypass and full wet unchanged) and up to x1.41 in the middle
                float ml = xl + mix_ * (wl - xl), mr = xr + mix_ * (wr - xr);
                if (mixNorm_ > 1.0001f) { ml = ceilClip(ml * mixNorm_); mr = ceilClip(mr * mixNorm_); }
                outL[i] = xl + engageG_ * (ml - xl);
                outR[i] = xr + engageG_ * (mr - xr);
            }
        }
    }

private:
    struct Ch
    {
        float dSm = 0.0f;                  // smoothed delay (samples)
        float envIn = 0.0f, envOut = 0.0f; // compander detectors
        float gc = 1.0f, ge = 1.0f, gcT = 1.0f, geT = 1.0f;
        Bq pre1, pre2, post1, post2, toneLp, toneHp;
        float leakLp = 0.0f;
    };

    static double wrap1(double p) { return p - std::floor(p); }

    float lfoValue(double ph) const
    {
        float v = lfoAt((float)ph, split_, s_.shapeA, s_.shapeB);
        if (throwOn_) v = satR(v * throwDrive_) * throwNorm_;     // BENT THROW: the LFO driven into its rails
        return v;
    }

    float nextLfo()
    {
        phase_ += phInc_;
        if (phase_ >= 1.0) phase_ -= std::floor(phase_);
        if (s_.direct)
        {
            directSm_ += (s_.directPos - directSm_) * 0.002f;
            return 2.0f * directSm_ - 1.0f;
        }
        return lfoValue(phase_);
    }

    // ---- control rate: rates, delay targets, filters, compander gains --------------------------------------------
    void control(int m)
    {
        const Settings& s = s_;
        const bool b = s.bend;
        // the LFO rate
        double hz = s.periodSec > 0.0 ? 1.0 / s.periodSec : (double)rpmHz(s.rpm);
        if (b && s.bCap == 1) hz *= 0.125;
        if (b && s.bCap == 2) hz = std::min(3000.0, 40.0 + hz * 150.0);
        if (b && s.bTouch > 0.0f)
        {
            const float x = n127(s.bTouch);
            const float wander = touchRnd_.step(brng_, 0.15f, 0.9f, fs_ / (float)kCtl);
            const float env = 0.5f * (ch_[0].envIn + ch_[1].envIn);
            hz *= (double)std::max(0.05f, 1.0f + 0.7f * x * wander + 3.0f * x * env);
        }
        rate_ = (float)hz;
        phInc_ = hz / (double)fs_;
        if (lockPending_) { phase_ = wrap1(s.lockPhase); lockPending_ = false; }   // MPC song position, once per block
        split_ = warpSplit(s.warp);
        spreadOn_ = s.spread > 0.0f;
        spreadPh_ = 0.5 * (double)n127(s.spread);
        throwOn_ = b && s.bThrow > 0.0f;
        if (throwOn_)
        {
            throwDrive_ = 1.0f + 12.0f * n127(s.bThrow);
            throwNorm_ = 1.0f / satR(throwDrive_);
        }
        // the vibrato gate (TAP/HOLD - / +) and bypass fades
        const float gc = 1.0f - std::exp(-(float)m / (0.04f * fs_));
        gate_ += (s.vibGate - gate_) * gc;
        engageT_ = s.engage ? 1.0f : 0.0f;
        engageCoef_ = 1.0f - std::exp(-1.0f / (0.010f * fs_));
        mix_ = n127(s.mix);
        mixNorm_ = 1.0f / std::sqrt((1.0f - mix_) * (1.0f - mix_) + mix_ * mix_);

        // delay target (samples): LAG + DEPTH x (1 + LFO), the CLOCK bend stretches it, DRAG adds to it
        float cm = 1.0f;
        if (b && s.bClock > 0.0f) cm = bendClockMul(s.bClock);
        float amp = depthSec(s.depth) * gate_;
        if (b && s.bCap == 2) amp *= 0.04f;                       // audio-rate LFO: an FM buzz, not a siren
        baseS_ = lagSec(s.lag) * cm * fs_;
        ampS_ = amp * cm * fs_;
        if (b && s.bDrag > 0.0f) dragControl(m);
        dragS_ = b && s.bDrag > 0.0f ? dragCur_ * fs_ : 0.0f;

        // the BBD's bandwidth follows its clock (stock clock: the filters do not know about the CLOCK bend)
        const float dStock = lagSec(s.lag) + depthSec(s.depth);
        const float fclkStock = (float)kStages * 0.5f / std::max(dStock, 0.0005f);
        float fc = std::min(16000.0f, 0.4f * fclkStock);
        if (std::fabs(fc - fcBbd_) > 1.0f)
        {
            fcBbd_ = fc;
            pre1C_ = bqLowpass(fc, 0.54f, fs_); pre2C_ = bqLowpass(fc, 1.31f, fs_);
            post1C_ = pre1C_; post2C_ = pre2C_;
        }
        // the bent clock: the buckets are sampled at the real (slower) clock -> aliasing grit
        shOn_ = false;
        if (b && s.bClock > 0.0f)
        {
            const float dReal = 0.5f * (ch_[0].dSm + ch_[1].dSm) / fs_;
            const float fclk = (float)kStages * 0.5f / std::max(dReal, 0.0005f);
            shInc_ = fclk / fs_;
            shOn_ = shInc_ < 1.0f;
        }
        // TONE tilt on the wet path: noon flat, counter-clockwise shaves highs, clockwise shaves lows
        if (s.tone != toneLast_)
        {
            toneLast_ = s.tone;
            const float t = (clamp127(s.tone) - 64.0f) / 63.0f;
            const float lp = t < 0.0f ? 20000.0f * std::pow(1500.0f / 20000.0f, -t) : 20000.0f;
            const float hp = t > 0.0f ? 20.0f * std::pow(1200.0f / 20.0f, t) : 20.0f;
            toneLpC_ = bqLowpass(lp, 0.707f, fs_);
            toneHpC_ = bqHighpass(hp, 0.707f, fs_);
        }
        // compander (COMP trim): compressor before the BBD, matching expander after it
        const float k = n127(s.comp);
        const float ref = 0.25f;
        const float e = k * 0.5f;
        const float ex = e / (1.0f - e);
        for (Ch& c : ch_)
        {
            c.gcT = k > 0.0f ? std::clamp(std::pow(std::max(c.envIn, 1e-5f) / ref, -e), 0.25f, 16.0f) : 1.0f;
            c.geT = k > 0.0f ? std::clamp(std::pow(std::max(c.envOut, 1e-5f) / ref, ex), 0.0f, 4.0f) : 1.0f;
        }
        gcCoef_ = 1.0f - std::exp(-1.0f / (0.003f * fs_));
        drive_ = driveGain(s.drive);
        undrive_ = 1.0f / drive_;
        hissA_ = hissAmp(s.hiss) * (1.0f + 2.0f * n127(s.lag));
        envA_ = 1.0f - std::exp(-1.0f / (0.002f * fs_));
        envR_ = 1.0f - std::exp(-1.0f / (0.080f * fs_));
        // smoothing of the delay: one transit time (at least 1.5 ms)
        const float dNow = baseS_ + ampS_;
        dCoef_ = 1.0f - std::exp(-1.0f / std::max(0.0015f * fs_, dNow));
        // BENT
        regen_ = b && s.bRegen > 0.0f ? 1.1f * n127(s.bRegen) : 0.0f;
        leak_ = b && s.bLeak > 0.0f ? n127(s.bLeak) : 0.0f;
        touch_ = b && s.bTouch > 0.0f ? n127(s.bTouch) : 0.0f;
        if (touch_ > 0.0f) hum_.setHz(50.0f, fs_);
        if (leak_ > 0.0f)
        {
            const float dReal = std::max(0.5f * (ch_[0].dSm + ch_[1].dSm), 1.0f) / fs_;
            float f = (float)kStages * 0.5f / dReal;                 // the clock, folded back into the audio band
            f = std::fmod(f, fs_);
            if (f > 0.5f * fs_) f = fs_ - f;
            whine_.setHz(std::clamp(f, 200.0f, 0.45f * fs_), fs_);
            leakA_ = 1.0f - std::exp(-2.0f * kPi * (16000.0f * (1.0f - 0.85f * leak_)) / fs_);
        }
    }

    void dragControl(int m)
    {
        const float x = n127(s_.bDrag);
        const float dt = (float)m / fs_;
        if (dragHold_ > 0.0f)
        {
            dragHold_ -= dt;
            if (dragHold_ <= 0.0f) dragTgt_ = 0.0f;                  // let go: the platter catches up
        }
        else if (dragTgt_ == 0.0f && brng_.uni() < dt * (0.15f + 1.6f * x))
        {
            dragTgt_ = (0.004f + 0.030f * x) * (0.4f + 0.6f * brng_.uni());   // a hand on the platter
            dragHold_ = 0.15f + 0.6f * brng_.uni();
        }
        const float tc = dragTgt_ > dragCur_ ? 0.18f : 0.32f;
        dragCur_ += (dragTgt_ - dragCur_) * (1.0f - std::exp(-dt / tc));
    }

    // ---- one channel, one sample -----------------------------------------------------------------------------------
    float channel(int c, float in, float lfo)
    {
        Ch& h = ch_[c];
        float* ring = ring_[c].data();
        // compressor
        const float x = in * drive_;
        const float ax = std::fabs(x);
        h.envIn += (ax - h.envIn) * (ax > h.envIn ? envA_ : envR_);
        h.gc += (h.gcT - h.gc) * gcCoef_;
        float bin = x * h.gc;
        if (regen_ > 0.0f) bin += regen_ * lastWet_[c];              // BENT REGEN: the output back into the BBD
        bin = bbdSat(bin);
        bin = h.pre2.run(h.pre1.run(bin, pre1C_), pre2C_);
        if (shOn_)                                                    // BENT CLOCK: buckets sampled at the slow clock
        {
            shPh_[c] += shInc_;
            if (shPh_[c] >= 1.0f) { shPh_[c] -= 1.0f; shV_[c] = bin; }
            bin = shV_[c];
        }
        ring[w_] = bin;
        // the bucket brigade: smoothed delay, speed held to 0.4..1.6x
        const float dT = std::min((float)(kRing - 8), std::max(3.0f, baseS_ + ampS_ * (1.0f + lfo) + dragS_));
        float step = (dT - h.dSm) * dCoef_;
        step = std::clamp(step, -0.6f, 0.6f);
        h.dSm += step;
        float y = hermite(ring, (double)w_ - (double)h.dSm);
        y += hissA_ * rng_.next();
        if (leak_ > 0.0f)                                             // BENT LEAK: leaky buckets
        {
            const float droop = 1.0f - 0.55f * leak_ * std::min(1.0f, h.dSm / (0.03f * fs_));
            h.leakLp += (y - h.leakLp) * leakA_;
            y = h.leakLp * droop + leak_ * (0.012f * whine_.run() + 0.006f * brng_.next());
        }
        y = h.post2.run(h.post1.run(y, post1C_), post2C_);
        // expander
        const float ay = std::fabs(y);
        h.envOut += (ay - h.envOut) * (ay > h.envOut ? envA_ : envR_);
        h.ge += (h.geT - h.ge) * gcCoef_;
        y *= h.ge;
        if (touch_ > 0.0f) y += touch_ * 0.02f * hum_.run();         // BENT TOUCH: mains hum through your body
        y = h.toneHp.run(h.toneLp.run(y, toneLpC_), toneHpC_);
        y = ceilClip(y * undrive_);
        if (regen_ > 0.0f) lastWet_[c] = y;
        return y;
    }

    float fs_ = 48000.0f;
    Settings s_;
    std::vector<float> ring_[2];
    int w_ = 0;
    Ch ch_[2];
    double phase_ = 0.0, phInc_ = 0.0, spreadPh_ = 0.0;
    float rate_ = 1.0f, split_ = 0.5f;
    bool spreadOn_ = false, lockPending_ = false;
    float mixNorm_ = 1.0f, gate_ = 1.0f, engageG_ = 1.0f, engageT_ = 1.0f, engageCoef_ = 0.002f, mix_ = 0.5f;
    float directSm_ = 0.0f;
    float baseS_ = 0.0f, ampS_ = 0.0f, dragS_ = 0.0f, dCoef_ = 0.01f;
    float fcBbd_ = -1.0f, toneLast_ = -1.0f;
    BqC pre1C_, pre2C_, post1C_, post2C_, toneLpC_, toneHpC_;
    float gcCoef_ = 0.01f, drive_ = 1.0f, undrive_ = 1.0f, hissA_ = 0.0f, envA_ = 0.01f, envR_ = 0.001f;
    Rng rng_{ 0xA11CE5EDu };
    // BENT
    Rng brng_{ 0xB0BB1E5u };
    SmoothRnd touchRnd_;
    QuadOsc hum_, whine_;
    bool throwOn_ = false, shOn_ = false;
    float throwDrive_ = 1.0f, throwNorm_ = 1.0f, shInc_ = 1.0f;
    float shPh_[2] = { 1.0f, 1.0f }, shV_[2] = { 0.0f, 0.0f };
    float regen_ = 0.0f, leak_ = 0.0f, touch_ = 0.0f, leakA_ = 1.0f;
    float lastWet_[2] = { 0.0f, 0.0f };
    float dragCur_ = 0.0f, dragTgt_ = 0.0f, dragHold_ = 0.0f;
};

// ----------------------------------------------------------------------------------------------------------------
// Ramping (BOUNCE) and expression: moves the knobs whose ASSIGN dip switches are on, in the direction their
// DIRECTION dip says, over the range SWEEP picks.
// ----------------------------------------------------------------------------------------------------------------
class Ramper
{
public:
    void trigger() { rampPos_ = 0.0; phase_ = 0.0; }     // the pedal was engaged: ramp again from the start
    void reset() { phase_ = 0.0; rampPos_ = 0.0; }

    // Advances by dt seconds and returns the modulation position 0..1. Bounce: back and forth (a second, slow LFO);
    // otherwise one ramp from 0 to 1 that then holds.
    float advance(double dt, float rampKnob, bool bounce, bool running)
    {
        const double half = rampSec(rampKnob);
        if (!bounce)
        {
            if (running && rampPos_ < 1.0) rampPos_ = std::min(1.0, rampPos_ + dt / half);
            return (float)rampPos_;
        }
        if (running)
        {
            phase_ += dt / (2.0 * half);
            phase_ -= std::floor(phase_);
        }
        const float ph = (float)phase_;
        return ph < 0.5f ? 2.0f * ph : 2.0f - 2.0f * ph;   // triangle
    }

    // Where a knob sits for position w. SWEEP T: the range is knob..127, SWEEP B: 0..knob. RISE moves clockwise
    // through it as w goes 0 -> 1, FALL counter-clockwise. The knob is where the ramp starts or stops.
    static float apply(float knob, float w, bool sweepTop, bool rise)
    {
        const float lo = sweepTop ? knob : 0.0f, hi = sweepTop ? 127.0f : knob;
        return rise ? lo + (hi - lo) * w : hi - (hi - lo) * w;
    }

private:
    double phase_ = 0.0, rampPos_ = 0.0;
};

}  // namespace vnl
