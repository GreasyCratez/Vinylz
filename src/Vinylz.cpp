// Vinylz.cpp - Vinylz: an analog-style bucket-brigade vibrato / chorus for standalone MPCs, modelled on the Chase
// Bliss Warped Vinyl HiFi, with every knob on the pedal's own MIDI CC values.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/vinyl_engine.h, the parameter list and CC map in src/vinyl_params.h (both shared with the
// tests). This file feeds the engine and runs what the pedal's microcontroller does: ramping / bounce on the knobs
// whose ASSIGN dips are on, expression (including direct "whammy" control of the pitch), tap tempo with its
// divisions, the TAP/HOLD footswitch's hold modes, MPC tempo sync, and the two preset slots of the preset toggle.
//
// Threads: built the MoodRing 0.1.3 way. Vinylz never calls the host (the one exception: after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no
// threads:
//   * LEDs are drawn by the skin straight from the footswitch parameters.
//   * TAP and SAVE L/R act on any change of their parameter (each touch flips it), so nothing has to reset them.
//   * The preset toggle works like the pedal's: recalling a slot changes the sound, not the knobs. Each stored value
//     plays until its control is moved, then the control takes over (updatePresetHold, audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract), so there is no MIDI code. The
// knob values are the pedal's CC values; docs/CC-MAP.md shows how to drive the real pedal from an MPC MIDI track.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "vinyl_engine.h"
#include "vinyl_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Vinylz starts no threads
#include <vector>

using namespace vnp;

class Vinylz : public mpc::Plugin
{
public:
    Vinylz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto tri = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        // pedal face
        knob("tone", "Tone", 64);           // tilt on the wet path: noon flat, left darker, right thinner (CC 14)
        knob("lag", "Lag", 24);             // the BBD's static delay: 0.7 ms (vibrato) .. 30 ms (lush chorus) (CC 15)
        knob("mix", "Mix", 64);             // dry .. wet: noon = chorus, full = vibrato (CC 16)
        knob("rpm", "RPM", 58);             // LFO rate 0.08 .. 14 Hz (CC 17)
        knob("depth", "Depth", 48);         // LFO width (CC 18)
        knob("warp", "Warp", 64);           // where the rise ends: left = fast rise / slow fall, right = the reverse (CC 19)
        tri("tapdiv", "Tap Div", { "1 / 3", "2 / 6", "4 / 8" }, 0);   // LFO cycles per tap; R / - / + in HOLD mode
        tri("shapea", "Shape A", { "Sine", "Tri", "Square" }, 0);      // first half of the LFO cycle (the rise)
        tri("shapeb", "Shape B", { "Square", "Tri", "Sine" }, 2);      // second half (the fall), mirrored like the pedal
        { Param p = boolParam("tap", "Tap", false); p.automatable = false; addParam(p); }   // TAP/HOLD footswitch (CC 93)
        tri("preset", "Preset", { "Left", "Live", "Right" }, 1);
        addParam(boolParam("engage", "Engage", true));                 // BYPASS footswitch (CC 102)
        // hidden options: TONE's other job and the trimmers inside the box
        knob("ramp", "Ramp", 64);           // ramp / bounce time: 20 s .. 0.1 s (CC 20)
        knob("comp", "Comp Trim", 64);      // the internal compander trimmer
        knob("spread", "Spread", 0);        // plugin: the right channel's LFO 0 .. 180 degrees behind
        knob("expr", "Expression", 0);      // the virtual expression pedal (CC 100)
        knob("hiss", "Hiss", 24);           // BBD clock / bucket noise
        knob("drive", "Drive", 64);         // level into the BBD, -12 .. +12 dB (compensated after it)
        addParam(boolParam("expactive", "Exp Active", false));         // an expression pedal is plugged in
        tri("midiclock", "MIDI Clock", { "Ignore", "Follow" }, 0);     // follow the MPC's tempo (CC 51)
        // dip switches, left bank ASSIGN (ramp / expression targets + modes), right bank DIRECTION
        addParam(boolParam("dip_lag", "Ramp Lag", false));
        addParam(boolParam("dip_mix", "Ramp Mix", false));
        addParam(boolParam("dip_rpm", "Ramp RPM", false));
        addParam(boolParam("dip_depth", "Ramp Depth", false));
        addParam(boolParam("dip_warp", "Ramp Warp", false));
        addParam(boolParam("dip_bounce", "Bounce", false));
        addParam(boolParam("dip_hold", "Hold", false));
        addParam(boolParam("dip_motobyp", "MoToByp", false));
        tri("dir_lag", "Dir Lag", { "Rise", "Fall" }, 0);
        tri("dir_mix", "Dir Mix", { "Rise", "Fall" }, 0);
        tri("dir_rpm", "Dir RPM", { "Rise", "Fall" }, 0);
        tri("dir_depth", "Dir Depth", { "Rise", "Fall" }, 0);
        tri("dir_warp", "Dir Warp", { "Rise", "Fall" }, 0);
        tri("dip_tapctl", "Tap Ctl", { "RPM", "Ramp" }, 0);
        tri("dip_tapdiv3", "Tap Div 3", { "1 2 4", "3 6 8" }, 0);
        tri("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        // MIDI / misc
        tri("clockdiv", "Clock Div", { "Whole", "Half", "Q Trip", "Quarter", "Eighth", "16th" }, 3);   // CC 21
        addParam(intParam("midich", "MIDI Ch", 1, 16, 6));
        { Param p = boolParam("savel", "Save Left", false); p.automatable = false; addParam(p); }
        { Param p = boolParam("saver", "Save Right", false); p.automatable = false; addParam(p); }
        // BENT page: circuit bends on the vibrato board. Plugin-only (no pedal CC); every one is inert while Bend is
        // down (the stock pedal, bit for bit).
        knob("b_clock", "Clock", 0);        // a pot in the BBD clock driver: clock / 1 .. 8, longer, darker, aliasing
        knob("b_touch", "Touch", 0);        // body contacts on the LFO cap: the rate wanders and follows you, hum
        knob("b_regen", "Regen", 0);        // output back into the BBD: flanger ring .. runaway howl
        knob("b_leak", "Leak", 0);          // leaky buckets: droop, grit, clock whine
        knob("b_drag", "Drag", 0);          // a hand on the platter: the pitch sags and catches up
        knob("b_throw", "Throw", 0);        // the LFO overdriven into its rails: the wave squares off
        tri("b_cap", "Cap", { "Stock", "Slow", "Audio" }, 0);   // the LFO's timing cap
        addParam(boolParam("b_bend", "Bend", false));           // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Vinylz: parameter count mismatch");

        addPrograms();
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
        const double dt = (double)n / fs_;
        sampleCount_ += n;
        vnl::Settings s;
        static const int kShapeBMap[3] = { vnl::kSquare, vnl::kTri, vnl::kSine };
        s.shapeA = std::clamp(effInt(kShapeA), 0, 2);
        s.shapeB = kShapeBMap[std::clamp(effInt(kShapeB), 0, 2)];
        s.engage = getBool(kEngage);
        s.tone = eff(kTone);
        s.comp = eff(kComp); s.spread = eff(kSpread); s.hiss = eff(kHiss); s.drive = eff(kDrive);
        s.bend = effBool(kBend);
        s.bClock = eff(kBClock); s.bTouch = eff(kBTouch); s.bRegen = eff(kBRegen); s.bLeak = eff(kBLeak);
        s.bDrag = eff(kBDrag); s.bThrow = eff(kBThrow); s.bCap = effInt(kBCap);

        // --- TAP / HOLD footswitch: every change of Tap is a stomp (tap tempo); with the HOLD dip, Tap On = held ---
        const bool holdMode = effBool(kDipHold);
        const bool tapOn = getBool(kTap);
        const float tapN = getNormalised(kTap);
        const int div = std::clamp(effInt(kTapDiv), 0, 2);
        if (tapN != lastTapN_)
        {
            lastTapN_ = tapN;
            if (!holdMode) onTap();
        }
        bool rampRunning = s.engage;
        if (holdMode)
        {
            if (div == 0) rampRunning = s.engage && tapOn;            // R: ramping runs while held
            else if (div == 1) s.vibGate = tapOn ? 0.0f : 1.0f;       // -: the vibrato stops while held
            else s.vibGate = tapOn ? 1.0f : 0.0f;                     // +: the vibrato runs only while held
        }

        // --- ramping / expression on the knobs whose ASSIGN dips are on ---
        float lag = eff(kLag), mix = eff(kMix), rpm = eff(kRpm), depth = eff(kDepth), warp = eff(kWarp);
        const bool bounce = effBool(kDipBounce);
        if (s.engage && !prevEngage_) ramper_.trigger();               // engaging starts the ramp again
        if (!s.engage && prevEngage_) ramper_.reset();                 // bypass always resets ramping
        prevEngage_ = s.engage;
        const bool targets = effBool(kDipLag) || effBool(kDipMix) || effBool(kDipRpm) || effBool(kDipDepth) || effBool(kDipWarp);
        const bool top = effInt(kDipSweep) == 1;
        // tap tempo: the RPM knob, or the ramp time with the TAP CTL dip on R; a knob move takes over again
        if (rpmTapSec_ > 0.0 && eff(kRpm) != rpmAtTap_) rpmTapSec_ = 0.0;
        if (rampTapSec_ > 0.0 && eff(kRamp) != rampAtTap_) rampTapSec_ = 0.0;
        if (effBool(kExpActive))
        {
            const float w = eff(kExpression) / 127.0f;
            if (targets) applyTargets(w, top, lag, mix, rpm, depth, warp);
            else { s.direct = true; s.directPos = w; }                 // no dips: the pedal moves the pitch directly
        }
        else if (targets)
        {
            const float rampKnob = rampTapSec_ > 0.0 ? rampKnobFor(rampTapSec_) : eff(kRamp);
            const float w = ramper_.advance(dt, rampKnob, bounce, rampRunning);
            applyTargets(w, top, lag, mix, rpm, depth, warp);
        }
        s.lag = lag; s.mix = mix; s.rpm = rpm; s.depth = depth; s.warp = warp;

        // --- LFO period: MPC tempo (MIDI Clock Follow), else tap tempo, else the RPM knob ---
        const mpc::Transport& tr = ctx.transport;
        static const double kDivBeats[6] = { 4.0, 2.0, 2.0 / 3.0, 1.0, 0.5, 0.25 };
        if (effInt(kMidiClock) == 1 && tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0)
        {
            const double beats = kDivBeats[std::clamp(effInt(kClockDiv), 0, 5)];
            s.periodSec = beats * 60.0 / tr.bpm;
            if (tr.playing && tr.ppqValid) { const double c = tr.ppqPos / beats; s.lockPhase = c - std::floor(c); }
        }
        else if (rpmTapSec_ > 0.0 && !(targets && effBool(kDipRpm)))
            s.periodSec = rpmTapSec_;

        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto hz = [&](float f) {
            if (f < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f Hz", (double)f);
            else std::snprintf(buf, sizeof buf, "%.1fk", (double)f * 0.001);
            return std::string(buf);
        };
        switch (index)
        {
            case kTone:
            {
                const float t = (vnl::clamp127(v) - 64.0f) / 63.0f;
                if (std::fabs(t) < 0.02f) { out = "Flat"; return true; }
                if (t < 0.0f) out = "LP " + hz(20000.0f * std::pow(1500.0f / 20000.0f, -t));
                else out = "HP " + hz(20.0f * std::pow(1200.0f / 20.0f, t));
                return true;
            }
            case kLag: std::snprintf(buf, sizeof buf, "%.1f ms", (double)vnl::lagSec(v) * 1000.0); out = buf; return true;
            case kMix:
                if (iv <= 0) out = "Dry";
                else if (iv >= 127) out = "Wet";
                else out = pct(v);
                return true;
            case kRpm:
            {
                const float f = vnl::rpmHz(v);
                // knob values 48 / 55 / 69 land on a record's own speed: say so
                if (iv == 48) std::snprintf(buf, sizeof buf, "33 rpm");
                else if (iv == 55) std::snprintf(buf, sizeof buf, "45 rpm");
                else if (iv == 69) std::snprintf(buf, sizeof buf, "78 rpm");
                else std::snprintf(buf, sizeof buf, f < 1.0f ? "%.2f Hz" : "%.1f Hz", (double)f);
                out = buf; return true;
            }
            case kDepth: case kComp: out = iv <= 0 ? "Off" : pct(v); return true;
            case kWarp:
            {
                const int r = (int)std::lround(vnl::warpSplit(v) * 100.0f);
                if (r == 50) out = "Even";
                else { std::snprintf(buf, sizeof buf, "%d / %d", r, 100 - r); out = buf; }
                return true;
            }
            case kRamp:
            {
                const double sec = vnl::rampSec(v);
                std::snprintf(buf, sizeof buf, sec < 1.0 ? "%.2f s" : "%.1f s", sec);
                out = buf; return true;
            }
            case kSpread:
                if (iv <= 0) { out = "Mono"; return true; }
                std::snprintf(buf, sizeof buf, "%d deg", (int)std::lround(v / 127.0f * 180.0f)); out = buf; return true;
            case kHiss: out = iv <= 0 ? "Off" : std::to_string(iv); return true;
            case kDrive:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)(vnl::clamp127(v) - 64.0f) / 64.0 * 12.0);
                out = buf; return true;
            case kBClock:
                if (iv <= 0) { out = "Stock"; return true; }
                std::snprintf(buf, sizeof buf, "/ %.1f", (double)vnl::bendClockMul(v)); out = buf; return true;
            case kBTouch: case kBRegen: case kBLeak: case kBDrag: case kBThrow:
                out = iv <= 0 ? "Off" : pct(v); return true;
            case kTap: case kSaveL: case kSaveR: out = ""; return true;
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
    // "VNZ1" | u32 nParams | slot L {u8 valid, f32 x n} | slot R {...} | held {u8 x n} | held values {f32 x n}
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
        // A state from an older version holds fewer parameters (they are only ever appended): the rest keep theirs.
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + 2 * slotBytes + np * (1 + sizeof(float))) return;
        // Take the staging buffer: wait (UI thread, microseconds) while the audio thread is reading a previous one.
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
        stage_.store(kStageReady, std::memory_order_release);   // taken over by the audio thread (applyStaged)
    }

private:
    static constexpr uint32_t kMagic = 0x315A4E56;   // "VNZ1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[2]; float v[2][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Vinylz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('V', 'n', 'l', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    // RAMP knob value whose ramp time is sec (inverse of vnl::rampSec), for the tapped ramp time.
    static float rampKnobFor(double sec)
    {
        const double v = 127.0 * std::log(std::clamp(sec, 0.1, 20.0) / 20.0) / std::log(0.1 / 20.0);
        return (float)std::clamp(v, 0.0, 127.0);
    }

    // One stomp on TAP: the last two set the time. 1 / 2 / 4 (or 3 / 6 / 8 with the TAP DIV dip) LFO cycles per tap;
    // the ramp time (TAP CTL dip on R) runs at half that speed.
    void onTap()
    {
        const double now = (double)sampleCount_ / fs_;
        const double gap = now - lastTapTime_;
        lastTapTime_ = now;
        if (gap < 0.06 || gap > 4.0) return;                          // the first tap of a new tempo
        static const int kN[2][3] = { { 1, 2, 4 }, { 3, 6, 8 } };
        const int n = kN[effInt(kDipTapDiv3) == 1 ? 1 : 0][std::clamp(effInt(kTapDiv), 0, 2)];
        if (effInt(kDipTapCtl) == 1) { rampTapSec_ = 2.0 * gap / n; rampAtTap_ = eff(kRamp); }
        else { rpmTapSec_ = gap / n; rpmAtTap_ = eff(kRpm); }
    }

    void applyTargets(float w, bool top, float& lag, float& mix, float& rpm, float& depth, float& warp)
    {
        if (effBool(kDipLag)) lag = vnl::Ramper::apply(lag, w, top, effInt(kDirLag) == 0);
        if (effBool(kDipMix)) mix = vnl::Ramper::apply(mix, w, top, effInt(kDirMix) == 0);
        if (effBool(kDipRpm)) rpm = vnl::Ramper::apply(rpm, w, top, effInt(kDirRpm) == 0);
        if (effBool(kDipDepth)) depth = vnl::Ramper::apply(depth, w, top, effInt(kDirDepth) == 0);
        if (effBool(kDipWarp)) warp = vnl::Ramper::apply(warp, w, top, effInt(kDirWarp) == 0);
    }

    // Parameters that a preset slot stores: everything that shapes the sound, not the footswitches, the toggle itself,
    // the save buttons or the MIDI channel.
    static bool inPreset(int i)
    {
        return i != kTap && i != kEngage && i != kPreset && i != kMidiCh && i != kSaveL && i != kSaveR;
    }

    // ----- effective values: the parameters, except where a recalled preset slot still holds them -------------
    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only. The preset toggle, the pedal's way: moving it to L or R plays that slot's values without
    // moving any control; each held value is released as soon as its own control is touched. LIVE releases them all.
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
                if (cur == heldAt_[i]) continue;          // control untouched: the slot keeps playing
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
        lastTapN_ = getNormalised(kTap);
        lastTapTime_ = -10.0;
        rpmTapSec_ = rampTapSec_ = 0.0;
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);           // a loaded or restored toggle position recalls nothing by itself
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
        prog("Init", {});
        prog("Lush Chorus", { { kLag, 70 }, { kMix, 64 }, { kRpm, 52 }, { kDepth, 40 }, { kTone, 56 } });
        prog("Seasick", { { kLag, 0 }, { kMix, 127 }, { kRpm, 62 }, { kDepth, 76 } });
        prog("Warped Platter", { { kLag, 0 }, { kMix, 127 }, { kRpm, 40 }, { kDepth, 92 }, { kWarp, 24 }, { kTone, 46 } });
        prog("Spinning Cabinet", { { kLag, 10 }, { kMix, 90 }, { kRpm, 98 }, { kDepth, 30 }, { kSpread, 127 } });
        prog("Square Jumps", { { kLag, 0 }, { kMix, 127 }, { kRpm, 50 }, { kDepth, 60 }, { kShapeA, 2 }, { kShapeB, 0 } });
        prog("Slow Wax Swell", { { kLag, 40 }, { kMix, 80 }, { kDepth, 90 }, { kDipDepth, 1 }, { kDipBounce, 1 }, { kRamp, 40 } });
        prog("Flange Lag Bounce", { { kLag, 30 }, { kMix, 64 }, { kRpm, 30 }, { kDepth, 20 }, { kDipLag, 1 }, { kDipBounce, 1 },
                                    { kDipSweep, 0 }, { kRamp, 54 } });
        prog("Tape Lean", { { kLag, 0 }, { kMix, 127 }, { kRpm, 30 }, { kDepth, 70 }, { kWarp, 120 }, { kShapeA, 0 }, { kShapeB, 1 } });
        prog("Whammy Pedal", { { kLag, 0 }, { kMix, 127 }, { kDepth, 127 }, { kExpActive, 1 }, { kExpression, 0 } });
        prog("Stereo Wide", { { kLag, 60 }, { kMix, 64 }, { kRpm, 46 }, { kDepth, 36 }, { kSpread, 127 } });
        // the BENT page
        prog("Bent: Melted Wax", { { kLag, 30 }, { kMix, 127 }, { kRpm, 44 }, { kDepth, 70 }, { kBend, 1 }, { kBClock, 80 },
                                   { kBLeak, 50 }, { kBDrag, 40 } });
        prog("Bent: Runaway Groove", { { kLag, 8 }, { kMix, 64 }, { kRpm, 30 }, { kDepth, 30 }, { kBend, 1 }, { kBRegen, 110 },
                                       { kBTouch, 30 } });
        prog("Bent: Buzz Cut", { { kLag, 10 }, { kMix, 100 }, { kRpm, 60 }, { kDepth, 60 }, { kBend, 1 }, { kBCap, 2 },
                                 { kBThrow, 40 } });
        prog("Bent: Hand Brake", { { kLag, 0 }, { kMix, 127 }, { kRpm, 36 }, { kDepth, 40 }, { kBend, 1 }, { kBDrag, 100 },
                                   { kBCap, 1 }, { kBThrow, 70 } });
    }

    vnl::Engine engine_;
    vnl::Ramper ramper_;
    double fs_ = 48000.0;
    bool prevEngage_ = true;
    // tap tempo
    int64_t sampleCount_ = 0;
    float lastTapN_ = 0.0f;
    double lastTapTime_ = -10.0, rpmTapSec_ = 0.0, rampTapSec_ = 0.0;
    float rpmAtTap_ = 0.0f, rampAtTap_ = 0.0f;
    // deferred prepare / reset (set from any thread, done on the audio thread)
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    // preset slots: written by the audio thread, read by saveExtraState (UI thread)
    SlotA slots_[2];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1;
    // a loaded state, handed from loadExtraState (UI thread) to the audio thread
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Vinylz)
