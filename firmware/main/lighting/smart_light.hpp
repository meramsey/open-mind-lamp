#pragma once
#include "color.hpp"
#include <ctime>

namespace oml {
// All transient state is bounded RAM. Deadlines use monotonic microseconds.
enum class OutputLayer : uint8_t { Ambient, Quiet, Manual, Alert, Urgent, Calibration, Protection, Duo };
enum class AlertPattern : uint8_t { Solid, Pulse, Flash };
struct QuietHours {
    bool enabled=false, allow_alerts=false, allow_urgent=false,allow_manual=false;
    uint16_t start_minute=1320,end_minute=420;
    uint8_t days=127; // Sunday bit zero; overnight windows belong to start day.
    char timezone[64]="UTC0";
};
bool valid_quiet(const QuietHours&);
bool quiet_at(const QuietHours&, const tm&, bool clock_valid);
struct LightCommand {
    char id[33]{};
    char cancel_target[33]{};
    uint32_t boot=0;
    int64_t valid_until_us=0,duration_us=0,transition_us=0;
    double hue=0,saturation=1,brightness=.04;
    bool enabled=true,bypass_quiet=false;
    uint8_t priority=0; // 0 manual; 1 ordinary alert; 2 urgent alert
    uint8_t mode=0,action=0; // action: 0 overlay, 1 cancel all, 2 underlying lighting
    bool persist=false;
    AlertPattern pattern=AlertPattern::Solid;
};
struct OutputAudit {
    OutputLayer layer=OutputLayer::Ambient;
    AlertPattern pattern=AlertPattern::Solid;
    char id[33]{};
    int64_t start_us=0,end_us=0,transition_us=0;
    double hue=0,saturation=0,brightness=0,start_brightness=0,start_hue=0,start_saturation=0;
    bool follow_ambient=false;
    bool enabled=true;
};
bool same_audit(const OutputAudit&,const OutputAudit&);
const char* layer_name(OutputLayer);
const char* pattern_name(AlertPattern);
ColorFrame override_frame(const ColorFrame&,const Settings&,const OutputAudit&,int64_t now);
enum class CommandResult { Applied, Duplicate, Invalid, Conflict, Full, Forbidden };
class SmartLight {
    struct Slot { bool occupied=false; LightCommand command; double start_brightness=0; int64_t start_us=0; double start_hue=0,start_saturation=0; };
    struct Seen { bool occupied=false,cancel=false; LightCommand command; };
    Slot slots_[5]{}; // one manual override, four alerts; no deferred queue
    Seen seen_[32]{};
    bool same_command(const LightCommand&,const LightCommand&) const;
public:
    QuietHours quiet;
    bool enabled=false,allow_persistent=false;
    uint32_t boot=0;
    CommandResult submit(const LightCommand&,int64_t now,double current_brightness,bool cancel=false,bool dry_run=false,double hue=0,double saturation=0);
    void clear(); // disable/revoke/reboot cancels every volatile command
    void expire(int64_t now);
    OutputAudit select(int64_t now,bool suppressed,bool safe,bool calibration,bool duo);
    size_t active_count(int64_t now);
    bool active_command(size_t index,int64_t now,LightCommand& command,int64_t& started);
};
}
