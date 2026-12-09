#include "api/rng_json.hpp"
#include "lighting/matrix.hpp"
#include <cassert>
#include <cstdio>
using namespace oml;

static void emit_mode(Mode mode,uint32_t nonce) {
    Settings settings; settings.mode=mode; settings.starting_hue=180;
    settings.brightness=.125; settings.saturation=1; settings.smoothing_ms=0;
    Walk walk; walk.reset(settings.starting_hue); Health health; ColorModes palette;
    palette.reset(settings.mode); RngDiagnostics rng; rng.boot_id=nonce;
    rng.reset(walk,0,settings,health.state(),palette,0,"trial_start",1,0);
    Matrix matrix; matrix.init(); RenderedColor color; int64_t now=0;
    for (uint32_t attempt=0;attempt<17;++attempt) {
        const uint32_t word=mode==Mode::WhiteToColor?(attempt<16?0x000fffff:7u):
            attempt==0?7u:0xaaaaaaaa;
        const bool healthy=health.observe(word); assert(healthy);
        const bool scored=mode==Mode::ColorOutcome && attempt==0;
        if (healthy && !scored) { walk.sample(word); palette.sample(word); }
        else if (scored) palette.choose_color(word&7);
        now+=50000;
        rng.sample(walk,health.words,word,healthy,healthy&&!scored,now,settings,0,0,0,palette,
            !healthy?"health_failure":scored?"fixed_color_scored_word":nullptr,
            scored,scored?static_cast<int>(word&7):-1);
        if ((attempt+1)%4==0 || attempt==16) {
            const auto step=walk.render(100,settings.smoothing_ms);
            const auto frame=color_mode_frame(settings,palette,step.after,100,now/1e6,word,false);
            assert(matrix.show(frame)); color.transmitted(frame,now+1,true,&step);
            rng.rendered(settings,settings,palette,step,frame,wire_bytes(frame.commanded_rgb,frame.rgb_order),
                true,color.frame_id,word,health.words,walk.window_id(),now+1,0,true,false,now/1e6);
        }
    }
    rng.commit(walk.commit(settings.sensitivity),health.words,settings.sensitivity,now+2,settings,0);
    TraceSnapshot snapshot; snapshot.rng=rng; snapshot.walk=walk; snapshot.settings=settings;
    snapshot.health=health; snapshot.color=color; snapshot.color_modes=palette;
    snapshot.latest_word=0xaaaaaaaa; snapshot.ready=true; snapshot.now_us=now+3;
    cJSON* trace=trace_json(snapshot,0);
    cJSON_ReplaceItemInObjectCaseSensitive(trace,"source",cJSON_CreateString("deterministic-diagnostic-TEST-ONLY"));
    cJSON_ReplaceItemInObjectCaseSensitive(cJSON_GetObjectItemCaseSensitive(trace,"rng"),"source",
        cJSON_CreateString("deterministic-diagnostic-TEST-ONLY"));
    char* text=cJSON_PrintUnformatted(trace); assert(text); std::puts(text);
    cJSON_free(text); cJSON_Delete(trace);
}

int main() {
    emit_mode(Mode::WhiteToColor,0x1001);
    emit_mode(Mode::Rainbow,0x1002);
    emit_mode(Mode::ColorOutcome,0x1003);
    return 0;
}
