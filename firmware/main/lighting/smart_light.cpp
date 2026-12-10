#include "smart_light.hpp"
#include <algorithm>
#include <cstring>
namespace oml {
bool valid_quiet(const QuietHours& q) {
    // Explicit supported POSIX zones, not filesystem/IANA names. No network required.
    static const char* zones[]={"UTC0","EST5EDT,M3.2.0/2,M11.1.0/2","CST6CDT,M3.2.0/2,M11.1.0/2",
        "MST7MDT,M3.2.0/2,M11.1.0/2","PST8PDT,M3.2.0/2,M11.1.0/2","CET-1CEST,M3.5.0/2,M10.5.0/3","GMT0BST,M3.5.0/1,M10.5.0/2"};
    bool zone=false;for(const auto* z:zones) zone|=!std::strcmp(q.timezone,z);
    return zone && q.start_minute<1440 && q.end_minute<1440 && q.start_minute!=q.end_minute && q.days>0 && q.days<128;
}
bool quiet_at(const QuietHours& q,const tm& local,bool clock_valid) {
    if(!q.enabled) return false;
    if(!clock_valid) return true; // fail quiet until an operator supplies a trusted clock
    const int minute=local.tm_hour*60+local.tm_min;
    if(local.tm_wday<0 || local.tm_wday>6 || minute<0 || minute>=1440) return true;
    if(q.start_minute<q.end_minute) return (q.days&(1u<<local.tm_wday)) && minute>=q.start_minute && minute<q.end_minute;
    const int start_day=minute<q.end_minute?(local.tm_wday+6)%7:local.tm_wday;
    return (q.days&(1u<<start_day)) && (minute>=q.start_minute || minute<q.end_minute);
}
const char* layer_name(OutputLayer s) {
    static const char* names[]={"ambient","quiet","manual","alert","urgent","calibration","protection","duo"};
    return names[static_cast<unsigned>(s)];
}
const char* pattern_name(AlertPattern p) {
    static const char* names[]={"solid","pulse","flash"};return names[static_cast<unsigned>(p)];
}
bool same_audit(const OutputAudit& a,const OutputAudit& b) {
    return a.layer==b.layer && a.pattern==b.pattern && !std::strcmp(a.id,b.id) && a.start_us==b.start_us &&
        a.end_us==b.end_us && a.transition_us==b.transition_us && a.hue==b.hue && a.saturation==b.saturation &&
        a.brightness==b.brightness && a.start_brightness==b.start_brightness && a.enabled==b.enabled &&
        a.start_hue==b.start_hue && a.start_saturation==b.start_saturation && a.follow_ambient==b.follow_ambient;
}
ColorFrame override_frame(const ColorFrame& base,const Settings& settings,const OutputAudit& a,int64_t now) {
    if(a.layer==OutputLayer::Ambient || a.layer==OutputLayer::Calibration || a.layer==OutputLayer::Duo) return base;
    Settings output=settings;output.mode=Mode::Ambient;
    double brightness=a.follow_ambient?base.brightness:a.enabled?a.brightness:0;
    const double progress=a.transition_us?std::clamp(double(now-a.start_us)/a.transition_us,0.,1.):1.;
    const double target_hue=a.follow_ambient?base.logical_hue:a.hue;
    output.starting_hue=wrap(a.start_hue+(wrap(target_hue-a.start_hue+180)-180)*progress);
    output.saturation=a.start_saturation+((a.follow_ambient?base.saturation:a.saturation)-a.start_saturation)*progress;
    brightness=a.start_brightness+(brightness-a.start_brightness)*progress;
    const double elapsed=std::max<int64_t>(0,now-a.start_us)/1e6;
    if(a.pattern==AlertPattern::Pulse) brightness*=.5-.5*std::cos(elapsed*3.141592653589793); // 2 s cycle
    if(a.pattern==AlertPattern::Flash) brightness*=std::fmod(elapsed,2.)<1?1:0; // at most .5 Hz
    output.brightness=std::clamp(brightness,0.,.125);
    output.enabled=a.layer!=OutputLayer::Quiet && a.layer!=OutputLayer::Protection && (a.enabled || progress<1);
    auto result=color_frame(output,base.walk_hue,now/1e6,0,false);result.walk_hue=base.walk_hue;
    return result;
}
bool SmartLight::same_command(const LightCommand& a,const LightCommand& b) const {
    return !std::strcmp(a.id,b.id) && !std::strcmp(a.cancel_target,b.cancel_target) && a.boot==b.boot && a.valid_until_us==b.valid_until_us && a.duration_us==b.duration_us &&
        a.transition_us==b.transition_us && a.hue==b.hue && a.saturation==b.saturation && a.brightness==b.brightness &&
        a.enabled==b.enabled && a.bypass_quiet==b.bypass_quiet && a.priority==b.priority && a.pattern==b.pattern &&
        a.mode==b.mode && a.action==b.action && a.persist==b.persist;
}
void SmartLight::expire(int64_t now) {
    for(auto& s:slots_) if(s.occupied && now>=s.start_us+s.command.duration_us) s.occupied=false;
    for(auto& s:seen_) if(s.occupied && now>s.command.valid_until_us) s.occupied=false;
}
void SmartLight::clear() {for(auto& s:slots_)s.occupied=false;}
CommandResult SmartLight::submit(const LightCommand& c,int64_t now,double current,bool cancel,bool dry_run,double hue,double saturation) {
    if(!enabled) return CommandResult::Forbidden;
    if(now<0 || now>9007199254740000LL || !std::isfinite(current) || !std::isfinite(hue) || !std::isfinite(saturation))return CommandResult::Invalid;
    if(c.boot!=boot || std::strlen(c.id)!=32 || std::strspn(c.id,"0123456789abcdef")!=32 ||
       c.valid_until_us<now || c.valid_until_us-now>30000000 || c.duration_us<100000 || c.duration_us>86400000000LL ||
       c.transition_us<0 || c.transition_us>30000000 || c.transition_us>c.duration_us ||
       !std::isfinite(c.hue) || c.hue<0 || c.hue>=360 || !std::isfinite(c.saturation) || c.saturation<0 || c.saturation>1 ||
       !std::isfinite(c.brightness) || c.brightness<0 || c.brightness>.125 || c.priority>2 || c.mode>9 || c.action>2 || static_cast<unsigned>(c.pattern)>2)
        return CommandResult::Invalid;
    if(c.bypass_quiet && (c.priority==0?!quiet.allow_manual:c.priority==1?!quiet.allow_alerts:!quiet.allow_urgent)) return CommandResult::Forbidden;
    expire(now);
    Seen* free_seen=nullptr;
    for(auto& s:seen_) {
        if(s.occupied && !std::strcmp(s.command.id,c.id)) return same_command(c,s.command)&&s.cancel==cancel?CommandResult::Duplicate:CommandResult::Conflict;
        if(!s.occupied && !free_seen) free_seen=&s;
    }
    if(!free_seen) return CommandResult::Full;
    if(c.persist && !allow_persistent) return CommandResult::Forbidden;
    if(cancel || c.action==2) {
        if(!dry_run) {
            if(cancel) {if(!c.cancel_target[0])clear();else for(auto& s:slots_)if(s.occupied&&!std::strcmp(s.command.id,c.cancel_target))s.occupied=false;}
            else {slots_[0].occupied=false;if(c.transition_us>0) {slots_[0]={true,c,std::clamp(current,0.,.125),now,wrap(hue),std::clamp(saturation,0.,1.)};slots_[0].command.duration_us=std::max<int64_t>(100000,c.transition_us);}}
            *free_seen={true,cancel,c};
        }
        return CommandResult::Applied;
    }
    Slot* slot=c.priority?nullptr:&slots_[0];
    for(size_t i=1;c.priority && i<5;++i) if(!slots_[i].occupied) {slot=&slots_[i];break;}
    if(!slot) return CommandResult::Full;
    if(!dry_run) {*slot={true,c,std::clamp(current,0.,.125),now,wrap(hue),std::clamp(saturation,0.,1.)};*free_seen={true,false,c};}
    return CommandResult::Applied;
}
OutputAudit SmartLight::select(int64_t now,bool suppressed,bool safe,bool calibration,bool duo) {
    expire(now);OutputAudit a;
    if(!safe) {a.layer=OutputLayer::Protection;return a;}
    if(duo) {a.layer=OutputLayer::Duo;return a;} // status-display board is never an automation lamp
    if(calibration) {a.layer=OutputLayer::Calibration;return a;}
    const Slot* chosen=nullptr;
    if(enabled) for(const auto& s:slots_) if(s.occupied && (!suppressed || (s.command.bypass_quiet &&
        (s.command.priority==2?quiet.allow_urgent:s.command.priority==1?quiet.allow_alerts:quiet.allow_manual)))) {
        if(!chosen || s.command.priority>chosen->command.priority ||
           (s.command.priority==chosen->command.priority && s.start_us>chosen->start_us)) chosen=&s;
    }
    if(chosen) {
        const auto& c=chosen->command;a.layer=c.priority==2?OutputLayer::Urgent:c.priority==1?OutputLayer::Alert:OutputLayer::Manual;
        a.pattern=c.pattern;std::strcpy(a.id,c.id);a.start_us=chosen->start_us;a.end_us=chosen->start_us+c.duration_us;
        a.transition_us=c.transition_us;a.start_brightness=chosen->start_brightness;a.hue=c.hue;a.saturation=c.saturation;
        a.brightness=c.brightness;a.enabled=c.enabled;
        a.start_hue=chosen->start_hue;a.start_saturation=chosen->start_saturation;a.follow_ambient=c.action==2;
    } else if(suppressed) a.layer=OutputLayer::Quiet;
    return a;
}
size_t SmartLight::active_count(int64_t now) {expire(now);size_t n=0;for(const auto& s:slots_)n+=s.occupied;return n;}
bool SmartLight::active_command(size_t index,int64_t now,LightCommand& command,int64_t& started) {
    expire(now);if(index>=5||!slots_[index].occupied)return false;
    command=slots_[index].command;started=slots_[index].start_us;return true;
}
}
