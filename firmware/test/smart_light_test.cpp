#include "lighting/smart_light.hpp"
#include "lighting/matrix.hpp"
#include "api/smart_home.hpp"
#include "platform.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>
using namespace oml;
static LightCommand command(unsigned id,int64_t now,uint8_t priority=0) {
    LightCommand c;std::snprintf(c.id,sizeof(c.id),"%032x",id);c.boot=42;
    c.valid_until_us=now+30000000;c.duration_us=10000000;c.priority=priority;return c;
}
int main() {
    static_assert(sizeof(SmartLight)<8192,"Bound smart-light RAM independently of request count");
    assert(integration_route("/api/light/v1/state") && !integration_route("/api/session/clear") && !integration_route("/api/wifi"));
    assert(!integration_route("/api/light/v1/state?token=secret"));
    for(const auto* route:{"/api/export","/api/settings","/api/calibration/start","/api/walk/restart","/api/duo/config","/api/integrations","/api/integrations/clock"})assert(!integration_route(route));
    for(uint8_t action:{0,1,2}) {
        assert(!light_action_allowed(action,true,false,false,false));
        assert(!light_action_allowed(action,false,true,false,false));
        assert(light_action_allowed(action,false,true,true,false)==(action!=2));
        assert(light_action_allowed(action,false,false,false,true)==(action!=2));
        assert(light_action_allowed(action,false,false,false,false));
    }
    const char* token="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    assert(token_matches("Bearer aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",token));
    assert(!token_matches("Bearer bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",token));
    const char* body="{\"request_id\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\"boot_id\":42,\"valid_until_ms\":30000,\"on\":true,\"brightness\":0.64,\"transition_s\":1.5,\"hue\":120,\"saturation\":1,\"mode\":0,\"persist\":false}";
    auto* json=cJSON_Parse(body);LightCommand parsed;
    assert(parse_light_command(json,2,parsed) && parsed.brightness==.08 && parsed.transition_us==1500000);
    for(int mode=0;mode<10;++mode) {cJSON_SetNumberValue(cJSON_GetObjectItem(json,"mode"),mode);assert(parse_light_command(json,2,parsed)&&parsed.mode==mode);}
    cJSON_SetNumberValue(cJSON_GetObjectItem(json,"mode"),10);assert(!parse_light_command(json,2,parsed));
    cJSON_SetNumberValue(cJSON_GetObjectItem(json,"mode"),0);
    cJSON_DeleteItemFromObject(json,"hue");cJSON_DeleteItemFromObject(json,"saturation");
    int rgb[]={255,0,0};cJSON_AddItemToObject(json,"rgb",cJSON_CreateIntArray(rgb,3));
    assert(parse_light_command(json,2,parsed)&&parsed.hue==0&&parsed.saturation==1);
    cJSON_AddStringToObject(json,"admin_operation","erase");assert(!parse_light_command(json,2,parsed));cJSON_Delete(json);
    json=cJSON_Parse("{\"request_id\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\"boot_id\":42,\"valid_until_ms\":31000,\"on\":true,\"hue\":240,\"saturation\":1,\"brightness\":0.16,\"transition_s\":0,\"duration_s\":5,\"priority\":1,\"pattern\":\"solid\",\"bypass_quiet\":false}");
    assert(parse_light_command(json,0,parsed) && parsed.duration_us==5000000 && parsed.brightness==.02);
    cJSON_SetNumberValue(cJSON_GetObjectItem(json,"duration_s"),86401);assert(!parse_light_command(json,0,parsed));cJSON_Delete(json);
    SmartHome home;
    auto* config=cJSON_Parse("{\"enabled\":true,\"allow_persistent\":false,\"rotate_credential\":true,\"schedule\":{\"enabled\":false,\"allow_alerts\":false,\"allow_urgent\":false,\"start_minute\":1320,\"end_minute\":420,\"days\":127,\"timezone\":\"UTC0\"}}");
    cJSON_AddBoolToObject(cJSON_GetObjectItem(config,"schedule"),"allow_manual",false);
    assert(home.configure(config,false)==nullptr && !home.light.enabled);
    auto* saved=home.configure(config);assert(saved);char bearer[80];
    std::snprintf(bearer,sizeof(bearer),"Bearer %s",cJSON_GetObjectItem(saved,"new_credential")->valuestring);cJSON_Delete(saved);
    assert(home.authorized(bearer));SmartHome loaded;loaded.init();assert(loaded.authorized(bearer));
    auto* status=home.configuration();assert(!cJSON_HasObjectItem(status,"credential")&&!cJSON_HasObjectItem(status,"new_credential"));cJSON_Delete(status);
    saved=home.configure(config);assert(saved);cJSON_Delete(saved);assert(!home.authorized(bearer));
    fail_commit=true;assert(home.configure(config)==nullptr);fail_commit=false;cJSON_Delete(config);
    SmartLight s;s.enabled=true;s.boot=42;Settings settings;Walk walk;walk.reset(180);
    auto c=command(1,0);assert(s.submit(c,0,.08)==CommandResult::Applied);
    assert(s.submit(c,1,.08)==CommandResult::Duplicate);
    c.hue=10;assert(s.submit(c,2,.08)==CommandResult::Conflict);
    auto a=s.select(2,false,true,false,false);assert(a.layer==OutputLayer::Manual);
    auto urgent=command(2,2,2);urgent.hue=120;
    assert(s.submit(urgent,2,.04)==CommandResult::Applied);
    assert(s.select(3,false,true,false,false).layer==OutputLayer::Urgent);
    assert(s.select(3,false,true,true,false).layer==OutputLayer::Calibration);
    assert(s.select(3,false,false,true,false).layer==OutputLayer::Protection);
    assert(s.select(3,false,true,false,true).layer==OutputLayer::Duo);
    assert(s.select(3,true,true,false,false).layer==OutputLayer::Quiet);
    urgent=command(3,4,2);urgent.bypass_quiet=true;
    assert(s.submit(urgent,4,.04)==CommandResult::Forbidden);
    s.quiet.allow_urgent=true;assert(s.submit(urgent,4,.04)==CommandResult::Applied);
    assert(s.select(5,true,true,false,false).layer==OutputLayer::Urgent);
    // Rendering does not mutate walk/health/sample state or depend on previous colors.
    for(unsigned i=0;i<10000;++i) {walk.sample(i);if(i%20==0)walk.commit(.2);}
    const double target=walk.target();const auto before=walk.render(1000,1500);
    auto base=color_frame(settings,before.after,10,0,true);
    a=s.select(5000000,false,true,false,false);auto frame=override_frame(base,settings,a,5000000);
    assert(frame.commanded_rgb.r<=32 && frame.commanded_rgb.g<=32 && frame.commanded_rgb.b<=32);
    Matrix matrix;matrix.init();assert(matrix.show(frame));
    auto wire=wire_bytes(frame.commanded_rgb,frame.rgb_order);
    assert(transmitted_bytes[0].r==wire.r && transmitted_bytes[0].g==wire.g && transmitted_bytes[0].b==wire.b);
    fail_refresh=true;assert(!matrix.show(frame));fail_refresh=false;
    assert(walk.target()==target);
    a=s.select(20000000,false,true,false,false);assert(a.layer==OutputLayer::Ambient);
    frame=override_frame(base,settings,a,20000000);assert(frame.commanded_rgb.r==base.commanded_rgb.r);
    assert(frame.logical_hue==base.logical_hue);
    c=command(9,20000000);c.pattern=AlertPattern::Flash;c.priority=1;
    assert(s.submit(c,20000000,.04)==CommandResult::Applied);
    a=s.select(20000000,false,true,false,false);
    assert(override_frame(base,settings,a,21000000).lit_mask==0);
    assert(override_frame(base,settings,a,22000000).lit_mask!=0);
    c=command(10,20000000);assert(s.submit(c,20000000,0,true)==CommandResult::Applied);
    assert(s.active_count(20000000)==0);
    assert(s.submit(c,20000001,0,true)==CommandResult::Duplicate);
    auto later=command(19,20000002,1);assert(s.submit(later,20000002,.04)==CommandResult::Applied);
    assert(s.submit(c,20000003,0,true)==CommandResult::Duplicate && s.active_count(20000003)==1);
    auto another=command(21,20000004,1);assert(s.submit(another,20000004,.04)==CommandResult::Applied);
    auto targeted=command(22,20000005);std::strcpy(targeted.cancel_target,later.id);
    assert(s.submit(targeted,20000005,0,true)==CommandResult::Applied && s.active_count(20000005)==1);
    assert(s.submit(targeted,20000006,0,true)==CommandResult::Duplicate && s.active_count(20000006)==1);
    SmartLight reboot;reboot.enabled=true;reboot.boot=43;
    assert(reboot.active_count(0)==0 && reboot.submit(c,0,0)==CommandResult::Invalid);
    c=command(11,0);c.brightness=1;assert(s.submit(c,0,0)==CommandResult::Invalid);
    c=command(12,0);assert(s.submit(c,30000001,0)==CommandResult::Invalid);
    SmartLight transition;transition.enabled=true;transition.boot=42;
    auto fade=command(20,0);fade.action=2;fade.transition_us=1000000;fade.hue=10;fade.brightness=.08;
    assert(transition.submit(fade,0,.04,false,false,350,1)==CommandResult::Applied);
    auto fa=transition.select(500000,false,true,false,false);
    Settings target_settings;target_settings.mode=Mode::Ambient;target_settings.starting_hue=10;target_settings.saturation=1;
    auto target_frame=color_frame(target_settings,180,.5,0,false);
    auto halfway=override_frame(target_frame,target_settings,fa,500000);
    assert(std::abs(halfway.logical_hue)<.001 && std::abs(halfway.brightness-.06)<.001);
    assert(transition.select(1000000,false,true,false,false).layer==OutputLayer::Ambient);
    // Fail closed rather than evict a live idempotency entry.
    SmartLight capacity;capacity.enabled=true;capacity.boot=42;
    for(unsigned i=0;i<32;++i) assert(capacity.submit(command(i+100,0),0,0)==CommandResult::Applied);
    assert(capacity.submit(command(999,0),0,0)==CommandResult::Full);
    for(unsigned i=1;i<100000;++i) {
        const int64_t now=static_cast<int64_t>(i)*31000000;
        assert(capacity.submit(command(i,now),now,0)==CommandResult::Applied);
        assert(capacity.active_count(now)==1);
    }
    // DST spring skips 02:xx; fall repeat evaluates the same quiet interval twice.
    QuietHours q;q.enabled=true;q.start_minute=60;q.end_minute=180;
    std::strcpy(q.timezone,"EST5EDT,M3.2.0/2,M11.1.0/2");assert(valid_quiet(q));
    setenv("TZ",q.timezone,1);tzset();
    for(const auto epoch:{1772951400LL,1793511000LL,1793514600LL}) {
        time_t t=epoch;tm local{};localtime_r(&t,&local);assert(quiet_at(q,local,true));
    }
    {time_t t=1772955000;tm local{};localtime_r(&t,&local);assert(local.tm_hour==3 && !quiet_at(q,local,true));}
    tm midnight{};midnight.tm_wday=1;midnight.tm_hour=1;q.start_minute=1320;q.end_minute=420;q.days=1;
    assert(quiet_at(q,midnight,true));midnight.tm_wday=2;assert(!quiet_at(q,midnight,true));
    assert(quiet_at(q,midnight,false));q.enabled=false;assert(!quiet_at(q,midnight,false));
    std::cout<<"smart-light bounds, precedence, retry, expiry, reboot, rendering and DST passed; RAM state "<<sizeof(SmartLight)<<" bytes; 100000 lifecycle iterations\n";
}
