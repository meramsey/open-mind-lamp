#include "smart_home.hpp"
#include "storage/settings.hpp"
#include "storage/bounded_json.hpp"
#include "esp_random.h"
#include <cstdlib>
#include <cstring>
#include <sys/time.h>
namespace oml {
bool integration_route(const char* path) {
    return !std::strcmp(path,"/api/light/v1/state") || !std::strcmp(path,"/api/light/v1/control") ||
        !std::strcmp(path,"/api/light/v1/alert") || !std::strcmp(path,"/api/light/v1/cancel");
}
bool light_action_allowed(uint8_t action,bool details,bool recording,bool audited,bool calibration) {
    return action<=2 && !details && !(recording && (action==2 || !audited)) && !(action==2 && calibration);
}
bool token_matches(const char* auth,const char* token) {
    if(!auth || !token || std::strlen(auth)!=71 || std::strlen(token)!=64)return false;
    unsigned difference=0;for(unsigned i=0;i<7;++i)difference|=static_cast<unsigned char>(auth[i]^"Bearer "[i]);
    for(unsigned i=0;i<64;++i)difference|=static_cast<unsigned char>(auth[i+7]^token[i]);
    return difference==0;
}
static bool number(const cJSON* j,const char* key,double& value,double low,double high) {
    const auto* v=cJSON_GetObjectItemCaseSensitive(j,key);
    if(!cJSON_IsNumber(v) || !std::isfinite(v->valuedouble) || v->valuedouble<low || v->valuedouble>high)return false;
    value=v->valuedouble;return true;
}
static bool boolean(const cJSON* j,const char* key,bool& value) {
    const auto* v=cJSON_GetObjectItemCaseSensitive(j,key);if(!cJSON_IsBool(v))return false;value=cJSON_IsTrue(v);return true;
}
bool parse_light_command(const cJSON* j,uint8_t action,LightCommand& out) {
    if(!cJSON_IsObject(j))return false;
    const auto* id=cJSON_GetObjectItemCaseSensitive(j,"request_id");
    double boot,deadline,duration,transition,mode,priority;
    LightCommand c;c.action=action;
    if(!cJSON_IsString(id)||std::strlen(id->valuestring)!=32||std::strspn(id->valuestring,"0123456789abcdef")!=32 ||
       !number(j,"boot_id",boot,0,UINT32_MAX)||boot!=std::floor(boot)||
       !number(j,"valid_until_ms",deadline,0,9007199254740.)||deadline!=std::floor(deadline))return false;
    std::strcpy(c.id,id->valuestring);c.boot=static_cast<uint32_t>(boot);c.valid_until_us=static_cast<int64_t>(deadline)*1000;
    if(action==1) {
        const auto* target=cJSON_GetObjectItemCaseSensitive(j,"target_id");
        if(cJSON_GetArraySize(j)!=(target?4:3))return false;
        if(target) {if(!cJSON_IsString(target)||std::strlen(target->valuestring)!=32||std::strspn(target->valuestring,"0123456789abcdef")!=32)return false;std::strcpy(c.cancel_target,target->valuestring);}
        c.duration_us=100000;out=c;return true;
    }
    const bool rgb=cJSON_HasObjectItem(j,"rgb");
    const int fields=action==2?10:12;
    if(cJSON_GetArraySize(j)!=(rgb?fields-1:fields) || !boolean(j,"on",c.enabled) ||
       !number(j,"brightness",c.brightness,0,1)||!number(j,"transition_s",transition,0,30))return false;
    c.brightness*=.125;c.transition_us=static_cast<int64_t>(transition*1000000);
    if(rgb) {
        const auto* values=cJSON_GetObjectItemCaseSensitive(j,"rgb");
        if(!cJSON_IsArray(values)||cJSON_GetArraySize(values)!=3)return false;
        double colors[3];for(int i=0;i<3;++i) {const auto* v=cJSON_GetArrayItem(values,i);if(!cJSON_IsNumber(v)||!std::isfinite(v->valuedouble)||v->valuedouble<0||v->valuedouble>255||std::floor(v->valuedouble)!=v->valuedouble)return false;colors[i]=v->valuedouble/255;}
        const double high=std::fmax(colors[0],std::fmax(colors[1],colors[2])),low=std::fmin(colors[0],std::fmin(colors[1],colors[2])),delta=high-low;
        c.saturation=high?delta/high:0;c.brightness*=high;c.hue=0;
        if(delta) {if(high==colors[0])c.hue=60*std::fmod((colors[1]-colors[2])/delta,6.);else if(high==colors[1])c.hue=60*((colors[2]-colors[0])/delta+2);else c.hue=60*((colors[0]-colors[1])/delta+4);c.hue=wrap(c.hue);}
    } else if(!number(j,"hue",c.hue,0,359.999999)||!number(j,"saturation",c.saturation,0,1))return false;
    if(action==2) {
        if(!number(j,"mode",mode,0,9)||mode!=std::floor(mode)||!boolean(j,"persist",c.persist))return false;
        c.mode=static_cast<uint8_t>(mode);c.duration_us=86400000000LL;
    } else {
        const auto* pattern=cJSON_GetObjectItemCaseSensitive(j,"pattern");
        if(!number(j,"duration_s",duration,.1,86400)||!number(j,"priority",priority,0,2)||priority!=std::floor(priority)||
            !boolean(j,"bypass_quiet",c.bypass_quiet)||!cJSON_IsString(pattern))return false;
        if(!std::strcmp(pattern->valuestring,"solid"))c.pattern=AlertPattern::Solid;
        else if(!std::strcmp(pattern->valuestring,"pulse"))c.pattern=AlertPattern::Pulse;
        else if(!std::strcmp(pattern->valuestring,"flash"))c.pattern=AlertPattern::Flash;
        else return false;
        c.priority=static_cast<uint8_t>(priority);c.duration_us=static_cast<int64_t>(duration*1000000);
        if(c.transition_us>c.duration_us)return false;
    }
    out=c;return true;
}
cJSON* output_audit_json(const OutputAudit& a) {
    auto* j=cJSON_CreateObject();if(!j)return nullptr;
    cJSON_AddStringToObject(j,"layer",layer_name(a.layer));cJSON_AddStringToObject(j,"pattern",pattern_name(a.pattern));
    cJSON_AddStringToObject(j,"request_id",a.id);cJSON_AddNumberToObject(j,"start_us",a.start_us);cJSON_AddNumberToObject(j,"end_us",a.end_us);
    cJSON_AddNumberToObject(j,"start_hue",a.start_hue);cJSON_AddNumberToObject(j,"start_saturation",a.start_saturation);cJSON_AddBoolToObject(j,"follow_ambient",a.follow_ambient);
    cJSON_AddNumberToObject(j,"transition_us",a.transition_us);cJSON_AddNumberToObject(j,"hue",a.hue);cJSON_AddNumberToObject(j,"saturation",a.saturation);
    cJSON_AddNumberToObject(j,"brightness",a.brightness);cJSON_AddNumberToObject(j,"start_brightness",a.start_brightness);cJSON_AddBoolToObject(j,"enabled",a.enabled);
    if(cJSON_GetArraySize(j)!=14){cJSON_Delete(j);return nullptr;}return j;
}
cJSON* SmartHome::configuration() const {
    auto* j=cJSON_CreateObject();if(!j)return nullptr;
    cJSON_AddBoolToObject(j,"enabled",light.enabled);cJSON_AddBoolToObject(j,"allow_persistent",light.allow_persistent);
    cJSON_AddBoolToObject(j,"credential_set",credential_[0]);
    auto* q=cJSON_AddObjectToObject(j,"schedule");
    cJSON_AddBoolToObject(q,"enabled",light.quiet.enabled);cJSON_AddBoolToObject(q,"allow_alerts",light.quiet.allow_alerts);
    cJSON_AddBoolToObject(q,"allow_urgent",light.quiet.allow_urgent);cJSON_AddNumberToObject(q,"start_minute",light.quiet.start_minute);
    cJSON_AddBoolToObject(q,"allow_manual",light.quiet.allow_manual);
    cJSON_AddNumberToObject(q,"end_minute",light.quiet.end_minute);cJSON_AddNumberToObject(q,"days",light.quiet.days);
    cJSON_AddStringToObject(q,"timezone",light.quiet.timezone);
    if(cJSON_GetArraySize(j)!=4 || cJSON_GetArraySize(q)!=8){cJSON_Delete(j);return nullptr;}return j;
}
static bool read_configuration(const cJSON* j,SmartLight& l) {
    const auto* q=cJSON_GetObjectItemCaseSensitive(j,"schedule");double start,end,days;
    const auto* timezone=cJSON_GetObjectItemCaseSensitive(q,"timezone");
    if(!boolean(j,"enabled",l.enabled)||!boolean(j,"allow_persistent",l.allow_persistent)||!cJSON_IsObject(q)||cJSON_GetArraySize(q)!=8||
       !boolean(q,"enabled",l.quiet.enabled)||!boolean(q,"allow_alerts",l.quiet.allow_alerts)||!boolean(q,"allow_urgent",l.quiet.allow_urgent)||
       !boolean(q,"allow_manual",l.quiet.allow_manual)||!number(q,"start_minute",start,0,1439)||start!=std::floor(start)||!number(q,"end_minute",end,0,1439)||end!=std::floor(end)||
       !number(q,"days",days,1,127)||days!=std::floor(days)||!cJSON_IsString(timezone)||std::strlen(timezone->valuestring)>=sizeof(l.quiet.timezone))return false;
    l.quiet.start_minute=static_cast<uint16_t>(start);l.quiet.end_minute=static_cast<uint16_t>(end);l.quiet.days=static_cast<uint8_t>(days);
    std::strcpy(l.quiet.timezone,timezone->valuestring);return valid_quiet(l.quiet);
}
void SmartHome::init() {
    char buffer[1024]{};if(!read_secret("smart_v1",buffer,sizeof(buffer)))return;
    cJSON* j=parse_bounded_json(buffer,std::strlen(buffer));
    // Avoid a second full SmartLight history on the startup task stack.
    const auto* token=cJSON_GetObjectItemCaseSensitive(j,"credential");
    if(read_configuration(j,light)&&cJSON_IsString(token)&&
        ((!light.enabled && !token->valuestring[0]) || (std::strlen(token->valuestring)==64&&std::strspn(token->valuestring,"0123456789abcdef")==64))) std::strcpy(credential_,token->valuestring);
    else {light.enabled=false;light.quiet.enabled=false;}
    cJSON_Delete(j);std::memset(buffer,0,sizeof(buffer));setenv("TZ",light.quiet.timezone,1);tzset();
}
bool SmartHome::authorized(const char* bearer) const {return light.enabled&&token_matches(bearer,credential_);}
cJSON* SmartHome::configure(const cJSON* j,bool random_ready) {
    // This is admin-only, never called by HA polling/reconnection.
    bool rotate=false;if(cJSON_GetArraySize(j)!=4||!boolean(j,"rotate_credential",rotate))return nullptr;
    const bool old_enabled=light.enabled,old_persist=light.allow_persistent;const auto old_quiet=light.quiet;
    if(!read_configuration(j,light)) {light.enabled=old_enabled;light.allow_persistent=old_persist;light.quiet=old_quiet;return nullptr;}
    char next[65];std::strcpy(next,credential_);
    if((rotate || (light.enabled && !next[0])) && !random_ready) {light.enabled=old_enabled;light.allow_persistent=old_persist;light.quiet=old_quiet;std::memset(next,0,sizeof(next));return nullptr;}
    if(rotate || (light.enabled && !next[0])) {for(unsigned i=0;i<8;++i)std::snprintf(next+8*i,9,"%08x",static_cast<unsigned>(esp_random()));}
    cJSON* saved=configuration();cJSON_DeleteItemFromObject(saved,"credential_set");cJSON_AddStringToObject(saved,"credential",next);
    char* text=cJSON_GetArraySize(saved)==4 && cJSON_IsString(cJSON_GetObjectItemCaseSensitive(saved,"credential"))?cJSON_PrintUnformatted(saved):nullptr;cJSON_Delete(saved);
    const bool ok=text&&write_secret("smart_v1",text);
    if(text) {std::memset(text,0,std::strlen(text));cJSON_free(text);}
    if(!ok) {light.enabled=old_enabled;light.allow_persistent=old_persist;light.quiet=old_quiet;std::memset(next,0,sizeof(next));return nullptr;}
    if(rotate || !light.enabled)light.clear();
    const bool reveal=next[0]&&(rotate||!credential_[0]);std::strcpy(credential_,next);std::memset(next,0,sizeof(next));
    setenv("TZ",light.quiet.timezone,1);tzset();update_clock();
    auto* response=configuration();
    if(reveal && !cJSON_AddStringToObject(response,"new_credential",credential_)){cJSON_Delete(response);return nullptr;}
    return response;
}
void SmartHome::update_clock() {
    time_t now=time(nullptr);clock_valid=now>=1704067200 && now<4102444800LL;
    tm local{};if(clock_valid)localtime_r(&now,&local);suppressed=quiet_at(light.quiet,local,clock_valid);
}
bool SmartHome::set_clock(const cJSON* j) {
    double utc;if(cJSON_GetArraySize(j)!=1||!number(j,"utc_seconds",utc,1704067200,4102444799)||utc!=std::floor(utc))return false;
    timeval value{static_cast<time_t>(utc),0};if(settimeofday(&value,nullptr)!=0)return false;update_clock();return true;
}
}
