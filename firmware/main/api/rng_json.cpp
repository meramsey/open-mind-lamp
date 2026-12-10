#include "rng_json.hpp"
#include "smart_home.hpp"
#include "color_json.hpp"
#include "palette_json.hpp"
#include "storage/settings.hpp"
#include <algorithm>
#include <cinttypes>
#include <cstdio>
namespace oml {
static const char* trace_mode_name(Mode mode) {
    switch(mode) {
    case Mode::Ambient:return "ambient"; case Mode::Walk:return "walk";
    case Mode::Breathing:return "breathing"; case Mode::Pixel:return "pixel";
    case Mode::Calibration:return "calibration"; case Mode::Activity:return "activity";
    case Mode::Experiment:return "experiment"; case Mode::WhiteToColor:return "white_to_color_v2";
    case Mode::Rainbow:return "rainbow_v2"; case Mode::ColorOutcome:return "color_outcome_v1";
    }
    return "unknown";
}
static cJSON* trace_palette_json(int index,unsigned level,uint32_t words,int32_t net,
                                 double target,double rendered,double saturation) {
    auto* palette=cJSON_CreateObject();
    cJSON_AddNumberToObject(palette,"index",index);
    cJSON_AddNumberToObject(palette,"level",level);
    cJSON_AddNumberToObject(palette,"words_in_step",words);
    cJSON_AddNumberToObject(palette,"pending_net",net);
    cJSON_AddNumberToObject(palette,"target_hue",target);
    cJSON_AddNumberToObject(palette,"rendered_hue",rendered);
    cJSON_AddNumberToObject(palette,"saturation",saturation);
    return palette;
}
cJSON* rng_json(const RngDiagnostics& d,const Walk& w,const Settings& s,const Health& h,
                uint32_t word,bool ready,int64_t now) {
    auto* j=cJSON_CreateObject();
    cJSON_AddStringToObject(j,"source",hardware_source_name);
    cJSON_AddBoolToObject(j,"ready",ready);
    cJSON_AddBoolToObject(j,"health_failed",h.failed());
    cJSON_AddNumberToObject(j,"successful_samples",static_cast<double>(h.words));
    cJSON_AddNumberToObject(j,"rejected_reads",static_cast<double>(d.rejected_reads));
    cJSON_AddNumberToObject(j,"sample_hz",s.sample_hz);
    cJSON_AddNumberToObject(j,"accumulation_ms",s.accumulation_ms);
    cJSON_AddNumberToObject(j,"frame_hz",s.frame_hz);
    if (h.words) {
        char hex[11]; std::snprintf(hex,sizeof(hex),"0x%08" PRIx32,word);
        cJSON_AddNumberToObject(j,"latest_word",word); cJSON_AddStringToObject(j,"latest_word_hex",hex);
        cJSON_AddNumberToObject(j,"ones",__builtin_popcount(word));
        cJSON_AddNumberToObject(j,"zeros",32-__builtin_popcount(word));
        cJSON_AddNumberToObject(j,"net",net_bits(word));
        cJSON_AddBoolToObject(j,"latest_applied",d.last_applied);
        cJSON_AddNumberToObject(j,"sampled_at_us",static_cast<double>(d.sampled_at_us));
        cJSON_AddNumberToObject(j,"sample_age_ms",std::max<int64_t>(0,now-d.sampled_at_us)/1000.0);
    } else cJSON_AddNullToObject(j,"latest_word");
    cJSON_AddNumberToObject(j,"window_id",static_cast<double>(w.window_id()));
    cJSON_AddNumberToObject(j,"window_samples",w.pending_samples());
    cJSON_AddNumberToObject(j,"window_net",w.pending_net());
    cJSON_AddNumberToObject(j,"pending_movement_deg",w.pending_net()*s.sensitivity);
    cJSON_AddNumberToObject(j,"window_started_us",static_cast<double>(d.window_started_us));
    cJSON_AddNumberToObject(j,"target_hue",w.target());
    cJSON_AddNumberToObject(j,"smoothed_hue",w.hue());
    const auto& c=w.last_commit();
    auto* last=cJSON_AddObjectToObject(j,"last_commit");
    cJSON_AddBoolToObject(last,"valid",w.window_id()>0);
    cJSON_AddNumberToObject(last,"window_id",static_cast<double>(c.window_id));
    cJSON_AddNumberToObject(last,"samples",c.samples); cJSON_AddNumberToObject(last,"net",c.net);
    cJSON_AddNumberToObject(last,"movement_deg",c.movement_deg);
    cJSON_AddNumberToObject(last,"target_before",c.before); cJSON_AddNumberToObject(last,"target_after",c.after);
    return j;
}
cJSON* trace_metadata_json(const TraceSnapshot& s) {
    auto* j=cJSON_CreateObject();
    cJSON_AddStringToObject(j,"type","rng_pipeline_trace"); cJSON_AddNumberToObject(j,"schema",2);
    cJSON_AddStringToObject(j,"trace_contract",s.output_schema?"raw-attempts-commits-and-output-layers-v2":"raw-attempts-commits-and-transmitted-frames-v1");
    cJSON_AddStringToObject(j,"source",hardware_source_name); cJSON_AddBoolToObject(j,"experimental_record",false);
    cJSON_AddNumberToObject(j,"boot_id",s.rng.boot_id); cJSON_AddNumberToObject(j,"revision",s.revision);
    cJSON_AddBoolToObject(j,"provenance_complete",s.provenance_valid);
    cJSON_AddStringToObject(j,"device_id",s.provenance.device_id);
    cJSON_AddStringToObject(j,"source_commit",s.provenance.source_commit);
    cJSON_AddBoolToObject(j,"source_dirty",s.provenance.source_dirty);
    cJSON_AddStringToObject(j,"sdk_commit",s.provenance.sdk_commit);
    cJSON_AddStringToObject(j,"firmware_elf_sha256",s.provenance.firmware_elf_sha256);
    cJSON_AddNumberToObject(j,"firmware_elf_hash_chars",s.provenance.firmware_elf_hash_chars);
    cJSON_AddStringToObject(j,"dependency_lock_sha256",s.provenance.dependency_sha256);
    cJSON_AddStringToObject(j,"build_config_sha256",s.provenance.config_sha256);
    cJSON_AddNumberToObject(j,"captured_at_us",static_cast<double>(s.now_us));
    cJSON_AddNumberToObject(j,"capacity",RngDiagnostics::capacity);
    cJSON_AddNumberToObject(j,"oldest_seq",static_cast<double>(s.rng.oldest()));
    cJSON_AddNumberToObject(j,"latest_seq",static_cast<double>(s.rng.sequence));
    cJSON_AddNumberToObject(j,"reset_seq",static_cast<double>(s.rng.reset_sequence));
    cJSON_AddNumberToObject(j,"acquisition_attempts",static_cast<double>(s.rng.attempts));
    cJSON_AddStringToObject(j,"replay_contract","samples+window-commits+actual-frame-and-transmission-events; ring-gaps-fail-closed");
    cJSON_AddBoolToObject(j,"calibration_active",s.calibration_active);
    cJSON_AddBoolToObject(j,"experiment_active",s.experiment_active);
    cJSON_AddItemToObject(j,"settings",settings_json(s.settings));
    auto* palette=cJSON_AddObjectToObject(j,"palette_state");
    cJSON_AddNumberToObject(palette,"index",s.color_modes.index());
    cJSON_AddNumberToObject(palette,"target_hue",s.color_modes.target_hue());
    cJSON_AddNumberToObject(palette,"rendered_hue",s.color_modes.rendered_hue());
    cJSON_AddNumberToObject(palette,"saturation",s.color_modes.saturation());
    cJSON_AddNumberToObject(palette,"level",s.color_modes.level());
    cJSON_AddNumberToObject(palette,"words_in_step",s.color_modes.words_in_step());
    cJSON_AddNumberToObject(palette,"pending_net",s.color_modes.pending_net());
    add_palette_dynamics(palette,s.color_modes.dynamics(),s.color_modes.target_saturation());
    cJSON* checkpoint=cJSON_CreateObject();
    cJSON_AddNumberToObject(checkpoint,"event_seq",static_cast<double>(s.rng.sequence));
    cJSON_AddNumberToObject(checkpoint,"attempt_id",static_cast<double>(s.rng.attempts));
    cJSON_AddNumberToObject(checkpoint,"target_hue",s.walk.target());
    cJSON_AddNumberToObject(checkpoint,"rendered_hue",s.walk.hue());
    cJSON_AddNumberToObject(checkpoint,"pending_net",s.walk.pending_net());
    cJSON_AddNumberToObject(checkpoint,"pending_samples",s.walk.pending_samples());
    cJSON_AddNumberToObject(checkpoint,"window_id",static_cast<double>(s.walk.window_id()));
    cJSON* health_state=cJSON_CreateObject();
    const auto health=s.health.state();
    cJSON_AddStringToObject(health_state,"algorithm","health-v1-lsb-window-1024-run-64-balance-384-640");
    cJSON_AddNumberToObject(health_state,"words",static_cast<double>(health.words));
    cJSON_AddNumberToObject(health_state,"ones",static_cast<double>(health.ones));
    cJSON_AddNumberToObject(health_state,"run",health.run);
    cJSON_AddNumberToObject(health_state,"window_bits",health.window_bits);
    cJSON_AddNumberToObject(health_state,"window_ones",health.window_ones);
    cJSON_AddBoolToObject(health_state,"last_valid",health.last_valid);
    cJSON_AddBoolToObject(health_state,"last_bit",health.last_bit);
    cJSON_AddBoolToObject(health_state,"failed",health.failed);
    cJSON_AddItemToObject(checkpoint,"health_state",health_state);
    cJSON_AddItemToObject(checkpoint,"palette_state",cJSON_Duplicate(palette,true));
    if (s.health.words) cJSON_AddNumberToObject(checkpoint,"latest_word",s.latest_word);
    else cJSON_AddNullToObject(checkpoint,"latest_word");
    cJSON_AddItemToObject(checkpoint,"last_transmitted_frame",color_json(s.color,s.now_us));
    cJSON_AddBoolToObject(checkpoint,"source_ready",s.ready);
    cJSON_AddBoolToObject(checkpoint,"led_transmission_valid",s.color.valid);
    cJSON_AddBoolToObject(checkpoint,"calibration_active",s.calibration_active);
    cJSON_AddBoolToObject(checkpoint,"experiment_active",s.experiment_active);
    cJSON_AddItemToObject(checkpoint,"settings",settings_json(s.settings));
    cJSON_AddNumberToObject(checkpoint,"revision",s.revision);
    cJSON_AddNumberToObject(checkpoint,"captured_at_us",static_cast<double>(s.now_us));
    cJSON_AddItemToObject(j,"replay_checkpoint",checkpoint);
    cJSON_AddItemToObject(j,"rng",rng_json(s.rng,s.walk,s.settings,s.health,s.latest_word,s.ready,s.now_us));
    cJSON_AddItemToObject(j,"color",color_json(s.color,s.now_us));
    if (s.session_status) cJSON_AddItemToObject(j,"session",cJSON_Duplicate(s.session_status,true));
    return j;
}
cJSON* trace_event_json(const TraceEvent& e) {
    auto* item=cJSON_CreateObject();
    const char* kind=e.kind==TraceKind::Sample?"sample":e.kind==TraceKind::Commit?"commit":
        e.kind==TraceKind::Rejected?"rejected":e.kind==TraceKind::Settings?"settings":
        e.kind==TraceKind::Frame?"frame":"reset";
    cJSON_AddStringToObject(item,"kind",kind);
    cJSON_AddNumberToObject(item,"seq",static_cast<double>(e.seq));
    cJSON_AddNumberToObject(item,"at_us",static_cast<double>(e.at_us));
    cJSON_AddNumberToObject(item,"sample_id",static_cast<double>(e.sample_id));
    cJSON_AddNumberToObject(item,"window_id",static_cast<double>(e.window_id));
    if (e.kind==TraceKind::Reset) {
        cJSON_AddNumberToObject(item,"attempt_id",static_cast<double>(e.attempt_id));
        cJSON_AddNumberToObject(item,"reset_count",static_cast<double>(e.reset_count));
        cJSON_AddStringToObject(item,"reason",e.reason); cJSON_AddStringToObject(item,"request_id",e.reset_id);
        cJSON_AddNumberToObject(item,"target_after",e.after);
        cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
        cJSON_AddNumberToObject(item,"revision",e.revision);
        cJSON* health=cJSON_CreateObject();
        cJSON_AddStringToObject(health,"algorithm","health-v1-lsb-window-1024-run-64-balance-384-640");
        cJSON_AddNumberToObject(health,"words",static_cast<double>(e.health_state.words));
        cJSON_AddNumberToObject(health,"ones",static_cast<double>(e.health_state.ones));
        cJSON_AddNumberToObject(health,"run",e.health_state.run);
        cJSON_AddNumberToObject(health,"window_bits",e.health_state.window_bits);
        cJSON_AddNumberToObject(health,"window_ones",e.health_state.window_ones);
        cJSON_AddBoolToObject(health,"last_valid",e.health_state.last_valid);
        cJSON_AddBoolToObject(health,"last_bit",e.health_state.last_bit);
        cJSON_AddBoolToObject(health,"failed",e.health_state.failed);
        cJSON_AddItemToObject(item,"health_state",health);
        cJSON_AddItemToObject(item,"palette_state",trace_palette_json(e.palette_index,e.palette_level,
            e.palette_words,e.palette_net,e.palette_target,e.palette_rendered,e.palette_saturation));
    } else if (e.kind==TraceKind::Settings) {
        cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
        cJSON_AddNumberToObject(item,"revision",e.revision);
        cJSON_AddBoolToObject(item,"pending_committed_with_old_sensitivity",e.applied);
        cJSON_AddNumberToObject(item,"previous_sensitivity",e.sensitivity);
        cJSON_AddBoolToObject(item,"palette_reset",e.palette_reset);
        cJSON_AddItemToObject(item,"palette_state",trace_palette_json(e.palette_index,e.palette_level,
            e.palette_words,e.palette_net,e.palette_target,e.palette_rendered,e.palette_saturation));
    } else if (e.kind==TraceKind::Rejected) {
        cJSON_AddNumberToObject(item,"attempt_id",static_cast<double>(e.attempt_id));
        cJSON_AddNumberToObject(item,"missed_slots",e.missed_slots);
        cJSON_AddBoolToObject(item,"readiness_ready",e.readiness_ready);
        cJSON_AddStringToObject(item,"reason",e.reason);
        cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
        cJSON_AddNumberToObject(item,"revision",e.revision);
        cJSON_AddItemToObject(item,"palette_state",trace_palette_json(e.palette_index,e.palette_level,
            e.palette_words,e.palette_net,e.palette_target,e.palette_rendered,e.palette_saturation));
    } else if (e.kind==TraceKind::Frame) {
        cJSON_AddNumberToObject(item,"frame_id",static_cast<double>(e.frame_id));
        cJSON_AddNumberToObject(item,"revision",e.revision);
        cJSON_AddBoolToObject(item,"source_ready",e.readiness_ready);
        cJSON_AddBoolToObject(item,"experiment_active",e.experiment_active);
        cJSON_AddBoolToObject(item,"transmission_success",e.transmission_success);
        cJSON_AddNumberToObject(item,"activity_word",e.activity_word);
        cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
        cJSON_AddItemToObject(item,"render_settings",settings_json(e.render_settings));
        cJSON* step=cJSON_CreateObject();
        cJSON_AddNumberToObject(step,"before",e.render_step.before);
        cJSON_AddNumberToObject(step,"target",e.render_step.target);
        cJSON_AddNumberToObject(step,"dt_ms",e.render_step.dt_ms);
        cJSON_AddNumberToObject(step,"smoothing_ms",e.render_step.smoothing_ms);
        cJSON_AddNumberToObject(step,"after",e.render_step.after);
        cJSON_AddItemToObject(item,"walk_render",step);
        cJSON* frame=cJSON_CreateObject();
        cJSON_AddStringToObject(frame,"mode",trace_mode_name(e.frame.mode));
        cJSON_AddNumberToObject(frame,"mode_id",static_cast<int>(e.frame.mode));
        cJSON_AddNumberToObject(frame,"walk_hue",e.frame.walk_hue);
        cJSON_AddNumberToObject(frame,"logical_hue",e.frame.logical_hue);
        cJSON_AddNumberToObject(frame,"saturation",e.frame.saturation);
        cJSON_AddNumberToObject(frame,"brightness",e.frame.brightness);
        cJSON_AddNumberToObject(frame,"color_seconds",e.color_seconds);
        cJSON_AddBoolToObject(frame,"rgb_order",e.frame.rgb_order);
        char mask[17]; std::snprintf(mask,sizeof(mask),"%016" PRIx64,e.frame.lit_mask);
        cJSON_AddStringToObject(frame,"lit_mask",mask);
        cJSON_AddNumberToObject(frame,"lit_pixels",__builtin_popcountll(e.frame.lit_mask));
        cJSON_AddStringToObject(frame,"channel_order",e.frame.rgb_order?"RGB":"GRB");
        cJSON* logical=cJSON_AddArrayToObject(frame,"logical_rgb");
        cJSON_AddItemToArray(logical,cJSON_CreateNumber(e.frame.logical_rgb.r));
        cJSON_AddItemToArray(logical,cJSON_CreateNumber(e.frame.logical_rgb.g));
        cJSON_AddItemToArray(logical,cJSON_CreateNumber(e.frame.logical_rgb.b));
        cJSON* commanded=cJSON_AddArrayToObject(frame,"commanded_rgb");
        cJSON_AddItemToArray(commanded,cJSON_CreateNumber(e.frame.commanded_rgb.r));
        cJSON_AddItemToArray(commanded,cJSON_CreateNumber(e.frame.commanded_rgb.g));
        cJSON_AddItemToArray(commanded,cJSON_CreateNumber(e.frame.commanded_rgb.b));
        cJSON* wire=cJSON_AddArrayToObject(frame,"wire_bytes");
        cJSON_AddItemToArray(wire,cJSON_CreateNumber(e.wire_bytes.r));
        cJSON_AddItemToArray(wire,cJSON_CreateNumber(e.wire_bytes.g));
        cJSON_AddItemToArray(wire,cJSON_CreateNumber(e.wire_bytes.b));
        cJSON_AddNumberToObject(frame,"calibration_run",e.frame.calibration_run);
        cJSON_AddNumberToObject(frame,"calibration_step",e.frame.calibration_step);
        cJSON_AddItemToObject(item,"frame",frame);
        if(e.output_tracked) {
            cJSON_AddItemToObject(item,"output_audit",output_audit_json(e.output_audit));
            RenderedColor actual;actual.transmitted(e.effective_frame,e.at_us,true);
            actual.valid=e.transmission_success;actual.frame_id=e.frame_id;
            auto* effective=color_json(actual,e.at_us);
            cJSON_ReplaceItemInObjectCaseSensitive(effective,"meaning",cJSON_CreateString("post-composition command; success is transmission_success, not optical evidence"));
            cJSON_AddItemToObject(item,"effective_frame",effective);
        }
        cJSON* palette=cJSON_CreateObject();
        cJSON_AddNumberToObject(palette,"index",e.palette_index);
        cJSON_AddNumberToObject(palette,"level",e.palette_level);
        cJSON_AddNumberToObject(palette,"words_in_step",e.palette_words);
        cJSON_AddNumberToObject(palette,"pending_net",e.palette_net);
        cJSON_AddNumberToObject(palette,"target_hue",e.palette_target);
        cJSON_AddNumberToObject(palette,"rendered_hue",e.palette_rendered);
        cJSON_AddNumberToObject(palette,"saturation",e.palette_saturation);
        cJSON_AddItemToObject(item,"palette_state",palette);
    }
    if (e.kind==TraceKind::Sample) {
        cJSON_AddNumberToObject(item,"word",e.word); cJSON_AddNumberToObject(item,"net",e.net);
        cJSON_AddNumberToObject(item,"attempt_id",static_cast<double>(e.attempt_id));
        cJSON_AddNumberToObject(item,"late_us",static_cast<double>(e.late_us));
        cJSON_AddNumberToObject(item,"missed_slots",e.missed_slots);
        cJSON_AddBoolToObject(item,"healthy",e.healthy); cJSON_AddBoolToObject(item,"applied",e.applied);
        cJSON_AddBoolToObject(item,"color_choice",e.color_choice);
        if (e.color_choice) cJSON_AddNumberToObject(item,"color_index",e.color_index);
        cJSON_AddStringToObject(item,"application_reason",e.reason);
        cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
        cJSON_AddNumberToObject(item,"revision",e.revision);
        cJSON_AddItemToObject(item,"palette_state",trace_palette_json(e.palette_index,e.palette_level,
            e.palette_words,e.palette_net,e.palette_target,e.palette_rendered,e.palette_saturation));
    } else {
        if (e.kind==TraceKind::Commit) {
            cJSON_AddNumberToObject(item,"samples",e.count); cJSON_AddNumberToObject(item,"net",e.net);
            cJSON_AddNumberToObject(item,"target_before",e.before);
            cJSON_AddNumberToObject(item,"target_after",e.after);
            cJSON_AddNumberToObject(item,"sensitivity",e.sensitivity);
            cJSON_AddItemToObject(item,"settings",settings_json(e.settings));
            cJSON_AddNumberToObject(item,"revision",e.revision);
        }
    }
    if(auto* palette=cJSON_GetObjectItemCaseSensitive(item,"palette_state"))
        add_palette_dynamics(palette,e.palette_dynamics,e.palette_target_saturation);
    return item;
}
cJSON* trace_json(const TraceSnapshot& s,uint64_t after) {
    auto* j=trace_metadata_json(s);
    auto* list=cJSON_AddArrayToObject(j,"events");
    for (uint64_t seq=s.rng.oldest();seq<=s.rng.sequence;++seq) {
        if (seq<=after) continue;
        const auto& e=s.rng.events[(seq-1)%RngDiagnostics::capacity];
        cJSON_AddItemToArray(list,trace_event_json(e));
    }
    return j;
}
}
