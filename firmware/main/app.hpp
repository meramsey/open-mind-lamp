#pragma once
#include "lighting/core.hpp"
#include "lighting/color_modes.hpp"
#include "lighting/calibration.hpp"
#include "entropy/diagnostics.hpp"
#include "experiments/session.hpp"
#include "experiments/provenance.hpp"
#include "api/app_lock.hpp"
#include "api/smart_home.hpp"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include <cstdio>
namespace oml {
struct App {
    Settings settings;
    Walk walk;
    ColorModes color_modes;
    RenderedColor color;
    Calibration calibration;
    SmartHome smart;
    Health health;
    RngDiagnostics rng;
    Session session;
    SessionProvenance provenance;
    bool provenance_valid=false;
    SemaphoreHandle_t mutex = nullptr;
    uint32_t last_word = 0;
    uint64_t missed_slots = 0;
    uint32_t revision = 0;
    uint32_t sampling_revision = 0, frame_revision = 0;
    uint64_t walk_reset_count = 0;
    int64_t walk_started_us = 0, last_walk_reset_us = 0;
    char last_walk_reset_reason[32] = "boot";
    char last_walk_reset_id[33]{};
    RequestIdCache reset_requests;
    bool led_ok = true;
    void reset_walk(double hue, const char* reason, int64_t now, const char* request_id = nullptr) {
        walk.reset(hue);
        color_modes.reset(settings.mode,settings);
        ++walk_reset_count;
        walk_started_us = last_walk_reset_us = now;
        std::snprintf(last_walk_reset_reason, sizeof(last_walk_reset_reason), "%s", reason);
        std::snprintf(last_walk_reset_id, sizeof(last_walk_reset_id), "%s", request_id ? request_id : "");
        if (request_id) {
            reset_requests.remember(request_id);
        }
        rng.reset(walk,health.words,settings,health.state(),color_modes,now,reason,
                  walk_reset_count,revision,request_id);
    }
};
class Lock : public AppLock {
public:
    explicit Lock(App& app): AppLock(app.mutex) {}
};
void server_start(App&);
uint32_t main_stack_free_bytes();
}
