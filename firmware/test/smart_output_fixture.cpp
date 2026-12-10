#include "pipeline_sequence.hpp"
#include "api/rng_json.hpp"
#include "lighting/smart_light.hpp"
#include "lighting/matrix.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
using namespace oml;
int main(int argc,char** argv) {
    assert(argc==2||argc==3);const int mode=std::atoi(argv[1]);assert(mode>=0&&mode<=8);
    TraceSnapshot s;s.output_schema=true;s.settings.mode=static_cast<Mode>(mode);s.settings.smoothing_ms=200;
    s.settings.gain_red=1.3;s.settings.gain_green=.7;s.settings.gain_blue=1.1;
    s.settings.palette_window_words=1;s.settings.palette_stage_net=2;s.settings.palette_stage_increment=0;s.settings.palette_leap_net=4;
    s.walk.reset(s.settings.starting_hue);s.color_modes.reset(s.settings.mode,s.settings);
    s.rng.boot_id=42;s.rng.reset(s.walk,0,s.settings,s.health.state(),s.color_modes,0,"boot",1,0);s.ready=true;
    SmartLight smart;smart.enabled=true;smart.boot=42;
    LightCommand request;std::snprintf(request.id,sizeof(request.id),"%032x",1);request.boot=42;
    request.valid_until_us=30000000;request.duration_us=2500000;request.priority=1;request.pattern=AlertPattern::Flash;
    if(argc==3) {request.pattern=!std::strcmp(argv[2],"pulse")?AlertPattern::Pulse:AlertPattern::Solid;request.transition_us=1000000;}
    if(argc==3 && !std::strcmp(argv[2],"follow")) {request.action=2;request.priority=0;}
    request.hue=240;request.brightness=.04;assert(smart.submit(request,0,.08)==CommandResult::Applied);
    Matrix matrix;matrix.init();uint64_t cursor=0;
    auto* snapshots=cJSON_CreateArray();
    for(unsigned i=0;i<40;++i) {
        s.latest_word=diagnostic_test::words[i%8];s.now_us+=100000;
        assert(s.health.observe(s.latest_word));s.walk.sample(s.latest_word);s.color_modes.sample(s.latest_word,s.now_us);
        s.rng.sample(s.walk,s.health.words,s.latest_word,true,true,s.now_us,s.settings,0,0,0,s.color_modes);
        s.rng.commit(s.walk.commit(s.settings.sensitivity),s.health.words,s.settings.sensitivity,++s.now_us,s.settings,0);
        const auto step=s.walk.render(100,s.settings.smoothing_ms);
        const auto base=color_mode_frame(s.settings,s.color_modes,s.walk.hue(),100,s.now_us/1e6,s.latest_word,false);
        const auto audit=smart.select(s.now_us,i>=10&&i<13,true,false,false);
        const auto actual=override_frame(base,s.settings,audit,s.now_us);
        assert(matrix.show(actual));s.color.transmitted(actual,s.now_us,true,&step);
        s.rng.rendered(s.settings,s.settings,s.color_modes,step,base,wire_bytes(base.commanded_rgb,base.rgb_order),true,s.color.frame_id,
            s.latest_word,s.health.words,s.walk.window_id(),s.now_us,0,true,false,s.now_us/1e6);
        auto& event=s.rng.events[(s.rng.sequence-1)%RngDiagnostics::capacity];event.output_tracked=true;event.output_audit=audit;event.effective_frame=actual;
        if(i>=25)assert(actual.logical_hue==base.logical_hue && actual.commanded_rgb.r==base.commanded_rgb.r);
        auto* snapshot=trace_json(s,cursor);cursor=s.rng.sequence;
        cJSON_ReplaceItemInObjectCaseSensitive(snapshot,"source",cJSON_CreateString(diagnostic_test::name));
        cJSON_AddItemToArray(snapshots,snapshot);
    }
    char* text=cJSON_PrintUnformatted(snapshots);std::puts(text);cJSON_free(text);cJSON_Delete(snapshots);
}
