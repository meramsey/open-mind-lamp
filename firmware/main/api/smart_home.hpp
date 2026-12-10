#pragma once
#include "lighting/smart_light.hpp"
#include "cJSON.h"
namespace oml {
bool integration_route(const char*);
bool light_action_allowed(uint8_t action,bool details_display,bool recording,bool audited,bool calibration);
bool token_matches(const char* authorization,const char* token);
bool parse_light_command(const cJSON*,uint8_t action,LightCommand&);
cJSON* output_audit_json(const OutputAudit&);
class SmartHome {
    char credential_[65]{};
public:
    SmartLight light;
    OutputAudit output;
    ColorFrame underlying;
    bool clock_valid=false,suppressed=false;
    bool volatile_lighting=false;
    void init();
    bool authorized(const char* bearer) const;
    // Admin-only, complete validated configuration. Returns a new secret ONLY on rotation.
    cJSON* configure(const cJSON*,bool random_ready=true);
    cJSON* configuration() const;
    void update_clock();
    bool set_clock(const cJSON*);
};
}
