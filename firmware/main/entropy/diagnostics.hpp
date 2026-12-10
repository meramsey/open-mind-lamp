#pragma once
#include "lighting/core.hpp"
#include "lighting/color_modes.hpp"
#include "lighting/smart_light.hpp"
#include <cstddef>
#include <cstdio>
#include <cstring>
namespace oml {
enum class TraceKind : uint8_t { Reset, Sample, Commit, Rejected, Settings, Frame };
struct TraceEvent {
    uint64_t seq=0, sample_id=0, attempt_id=0, frame_id=0, reset_count=0;
    int64_t at_us=0;
    uint64_t window_id=0;
    double before=0, after=0, sensitivity=0;
    uint32_t word=0;
    int32_t net=0;
    uint32_t count=0;
    TraceKind kind=TraceKind::Reset;
    bool healthy=true, applied=false;
    bool color_choice=false;
    int32_t color_index=-1;
    bool readiness_ready=true, transmission_success=true;
    uint32_t missed_slots=0, revision=0;
    uint64_t late_us=0;
    Settings settings;
    Settings render_settings;
    HealthState health_state;
    WalkRender render_step;
    ColorFrame frame;
    ColorFrame effective_frame;
    OutputAudit output_audit;
    bool output_tracked=false;
    RGB wire_bytes{0,0,0};
    int32_t palette_index=-1, palette_net=0;
    uint32_t palette_level=0, palette_words=0, activity_word=0;
    double palette_target=0,palette_rendered=0,palette_saturation=0,color_seconds=0;
    bool experiment_active=false,palette_reset=false;
    PaletteDynamicsState palette_dynamics{};
    double palette_target_saturation=0;
    char reason[32]{};
    char reset_id[33]{};
};
// v2 adds the complete palette checkpoint (including scores) to each event.
// Capacity remains fixed at 64: at most 64 KiB, including output-layer evidence.
static_assert(sizeof(TraceEvent)<=1024,"Keep diagnostic events bounded in the RAM ring");
// Always-on, fixed RAM ring: no flash writes, capture mode, sample injection,
// experiment allocation, or extra hardware RNG reads per sample/poll. A boot
// nonce is generated once and is never counted as a measurement.
struct RngDiagnostics {
    static constexpr size_t capacity=64;
    TraceEvent events[capacity]{};
    uint64_t sequence=0, reset_sequence=1;
    uint64_t attempts=0;
    uint64_t rejected_reads=0;
    uint32_t boot_id=0;
    int64_t sampled_at_us=0, window_started_us=0;
    bool last_applied=false;
    static void palette(TraceEvent& e,const ColorModes& modes) {
        e.palette_dynamics=modes.dynamics(); e.palette_target_saturation=modes.target_saturation();
        e.palette_index=modes.index(); e.palette_level=modes.level();
        e.palette_words=modes.words_in_step(); e.palette_net=modes.pending_net();
        e.palette_target=modes.target_hue(); e.palette_rendered=modes.rendered_hue();
        e.palette_saturation=modes.saturation();
    }
    void add(const TraceEvent& event) {
        auto& slot=events[sequence%capacity]; slot=event; slot.seq=++sequence;
    }
    void reset(const Walk& w,uint64_t samples,int64_t now) {
        window_started_us=now;
        TraceEvent e; e.kind=TraceKind::Reset; e.at_us=now; e.sample_id=samples; e.attempt_id=attempts;
        e.after=w.target(); add(e); reset_sequence=sequence;
    }
    void reset(const Walk& w,uint64_t samples,const Settings& settings,const HealthState& health,
               const ColorModes& modes,
               int64_t now,const char* reason,uint64_t reset_count,uint32_t revision,
               const char* request_id=nullptr) {
        reset(w,samples,now);
        auto& event=events[(sequence-1)%capacity];
        event.settings=settings; event.health_state=health; event.reset_count=reset_count; event.revision=revision;
        std::snprintf(event.reason,sizeof(event.reason),"%s",reason?reason:"unknown");
        std::snprintf(event.reset_id,sizeof(event.reset_id),"%s",request_id?request_id:"");
        palette(event,modes);
    }
    void settings_changed(const Settings& settings,uint64_t samples,int64_t now,uint32_t revision,
                          double old_sensitivity,bool pending_committed,bool palette_reset,
                          const ColorModes& modes) {
        TraceEvent e; e.kind=TraceKind::Settings; e.at_us=now; e.sample_id=samples;
        e.settings=settings; e.revision=revision; e.sensitivity=old_sensitivity;
        e.applied=pending_committed; e.palette_reset=palette_reset; palette(e,modes); add(e);
    }
    void sample(const Walk& w,uint64_t samples,uint32_t word,bool healthy,bool applied,int64_t now,
                const Settings& settings,uint32_t revision,uint64_t late_us,uint32_t missed,
                const ColorModes& modes,const char* not_applied_reason=nullptr,
                bool color_choice=false,int color_index=-1) {
        sampled_at_us=now; last_applied=applied;
        TraceEvent e; e.kind=TraceKind::Sample; e.at_us=now; e.sample_id=samples;
        e.attempt_id=attempts++;
        e.window_id=w.window_id(); e.word=word; e.net=net_bits(word); e.late_us=late_us; e.missed_slots=missed;
        e.healthy=healthy; e.applied=healthy && applied; e.settings=settings; e.revision=revision;
        e.color_choice=color_choice; e.color_index=color_index;
        if (not_applied_reason) std::snprintf(e.reason,sizeof(e.reason),"%s",not_applied_reason);
        palette(e,modes); add(e);
    }
    void rejected(const Walk& w,uint64_t samples,int64_t now,uint32_t missed,bool ready,
                  const Settings& settings,uint32_t revision,const ColorModes& modes) {
        TraceEvent e; e.kind=TraceKind::Rejected; e.at_us=now; e.sample_id=samples;
        e.attempt_id=attempts++; e.window_id=w.window_id(); e.missed_slots=missed;
        e.readiness_ready=ready; e.settings=settings; e.revision=revision;
        std::strcpy(e.reason,ready?"sdk_read_failed":"source_not_ready"); palette(e,modes); add(e);
    }
    void commit(const WalkCommit& c,uint64_t samples,int64_t now) {
        TraceEvent e; e.kind=TraceKind::Commit; e.at_us=now; e.sample_id=samples;
        e.window_id=c.window_id; e.net=c.net; e.count=c.samples; e.before=c.before; e.after=c.after;
        add(e); window_started_us=now;
    }
    void commit(const WalkCommit& c,uint64_t samples,double sensitivity,int64_t now,
                const Settings& settings,uint32_t revision) {
        commit(c,samples,now); auto& event=events[(sequence-1)%capacity];
        event.sensitivity=sensitivity; event.settings=settings; event.revision=revision;
    }
    void rendered(const Settings& settings,const Settings& render_settings,const ColorModes& modes,const WalkRender& step,
                  const ColorFrame& frame,RGB wire,bool success,uint64_t frame_number,
                  uint32_t activity,uint64_t samples,uint64_t window_id,int64_t now,
                  uint32_t revision,bool ready,bool experiment_active,double seconds) {
        TraceEvent e; e.kind=TraceKind::Frame; e.at_us=now; e.sample_id=samples;
        e.window_id=window_id;
        e.settings=settings; e.render_settings=render_settings;
        e.render_step=step; e.frame=frame; e.wire_bytes=wire;
        e.activity_word=activity;
        e.transmission_success=success; e.frame_id=frame_number; e.revision=revision; e.color_seconds=seconds;
        e.readiness_ready=ready; e.experiment_active=experiment_active; palette(e,modes); add(e);
    }
    uint64_t oldest() const {
        const auto retained=sequence>=capacity ? sequence-capacity+1 : 1;
        return retained>reset_sequence ? retained : reset_sequence;
    }
};
}
