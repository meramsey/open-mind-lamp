#include "app.hpp"
#include "lighting/matrix.hpp"
#include "entropy/source.hpp"
#include "networking/network.hpp"
#include "duo/service.hpp"
#include "storage/settings.hpp"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "esp_system.h"
#include "driver/gpio.h"
#include "freertos/task.h"
#include "sdkconfig.h"
#include <algorithm>
#include <cstdlib>
#include <cstring>
#if defined(CONFIG_ESP_BRINGUP_BYPASS_RANDOM_SETTING)
#error "Bring-up fixed-pattern RNG output is not a hardware entropy source"
#endif
namespace oml {
static App app;
static TaskHandle_t main_task=nullptr;
uint32_t main_stack_free_bytes() {
    return main_task ? uxTaskGetStackHighWaterMark(main_task) : 0;
}
static uint64_t local_session_id(const char* id) {
    if(!id || std::strlen(id)!=16 || std::strspn(id,"0123456789abcdefABCDEF")!=16) return 0;
    return std::strtoull(id,nullptr,16);
}
// Keep loop/render temporaries off the startup/recovery call stack even under -Os.
[[gnu::noinline]] static void run_lamp() {
    Matrix matrix; matrix.init();
    gpio_config_t button={}; button.pin_bit_mask=1ULL<<0; button.mode=GPIO_MODE_INPUT; button.pull_up_en=GPIO_PULLUP_ENABLE;
    ESP_ERROR_CHECK(gpio_config(&button));
    HardwareSource rng(entropy_ready_checked);
    app.rng.boot_id=esp_random(); // identity only, not a measurement sample
    app.smart.light.boot=app.rng.boot_id;
    app.provenance_valid=initialize_provenance(app.provenance) &&
        app.provenance.firmware_elf_hash_chars==64 && !app.provenance.source_dirty &&
        std::strcmp(app.provenance.source_commit,"unknown")!=0 &&
        std::strcmp(app.provenance.sdk_commit,"unknown")!=0;
    if (!app.provenance_valid) ESP_LOGW("provenance","Build provenance incomplete or dirty; records remain descriptive");
    app.reset_walk(app.settings.starting_hue,"boot",esp_timer_get_time());
    int64_t next_sample=esp_timer_get_time(), next_commit=next_sample+app.settings.accumulation_ms*1000LL;
    int64_t last_frame=next_sample, next_frame=next_sample, pressed=0;
    uint32_t sampling_revision=app.sampling_revision, frame_revision=app.frame_revision;
    server_start(app);
    while (true) {
        int64_t now;
        {
            Lock lock(app);
            now=esp_timer_get_time(); // do not timestamp before waiting for the API mutex
            duo_poll(now);
            uint64_t session_id=local_session_id(app.session.id());
            duo_tick(now,static_cast<uint32_t>(app.health.words),
                     static_cast<uint32_t>(app.health.ones),app.session.active(),session_id);
            const bool details_display=duo_role()==DuoRole::DetailsDisplay;
            app.calibration.expire(now);
            if (sampling_revision!=app.sampling_revision) {
                sampling_revision=app.sampling_revision;
                next_sample=now; next_commit=now+app.settings.accumulation_ms*1000LL;
            }
            if (frame_revision!=app.frame_revision) {
                frame_revision=app.frame_revision; next_frame=now;
            }
            if (!entropy_ready() && app.session.active()) {
                app.session.source_unready(now);
                app.session.stop("entropy_unavailable");
            }
            if (!details_display && now>=next_sample) {
                const int64_t period=1000000/app.settings.sample_hz;
                const uint64_t late=now-next_sample;
                app.missed_slots+=late/period;
                next_sample+=static_cast<int64_t>(late/period+1)*period; // never fabricate catch-up words
                uint32_t word;
                if (!app.health.failed() && rng.read(word)) {
                    const auto acquired_at=esp_timer_get_time();
                    app.last_word=word;
                    const bool healthy=app.health.observe(word);
                    const bool scored_color=app.session.scored_color_attempt();
                    if (healthy && !scored_color) { app.walk.sample(word); app.color_modes.sample(word,acquired_at); }
                    const int color_index=app.session.sample(word,acquired_at,late+static_cast<uint64_t>(acquired_at-now),healthy,
                                       static_cast<uint64_t>(late/period));
                    if (color_index>=0) app.color_modes.choose_color(static_cast<unsigned>(color_index));
                    app.rng.sample(app.walk,app.health.words,word,healthy,healthy && !scored_color,
                                   acquired_at,app.settings,app.revision,
                                   late+static_cast<uint64_t>(acquired_at-now),
                                   static_cast<uint32_t>(late/period),app.color_modes,
                                   !healthy?"health_failure":scored_color?"fixed_color_scored_word":nullptr,
                                   color_index>=0,color_index);
                } else if (!app.health.failed()) {
                    ++app.rng.rejected_reads;
                    const auto rejected_at=esp_timer_get_time();
                    const bool ready=!rng.readiness_failed();
                    app.rng.rejected(app.walk,app.health.words,rejected_at,
                        static_cast<uint32_t>(late/period+1),ready,app.settings,app.revision,app.color_modes);
                    app.session.rejected_read(rejected_at,static_cast<uint64_t>(late/period+1));
                    if (!ready) {
                        app.session.source_unready(rejected_at);
                        app.session.stop("entropy_unavailable");
                    }
                }
            }
            if (!details_display && now>=next_commit) {
                const auto committed=app.walk.commit(app.settings.sensitivity);
                app.rng.commit(committed,app.health.words,app.settings.sensitivity,
                               esp_timer_get_time(),app.settings,app.revision);
                next_commit=now+app.settings.accumulation_ms*1000LL;
            }
            if (now>=next_frame) {
                const double elapsed_ms=(now-last_frame)/1000.0;
                const auto render_step=app.walk.render(elapsed_ms,app.settings.smoothing_ms);
                last_frame=now; next_frame=now+1000000/app.settings.frame_hz;
                Settings display=app.settings;
                const bool safe=!app.health.failed() && entropy_ready();
                if (!safe) { display.enabled=false; app.calibration.interrupt(); }
                Settings render_settings=display;
                ColorFrame frame;
                if (details_display) {
                    const bool fresh=duo_fresh();
                    const bool paired=duo_paired();
                    render_settings.mode=Mode::Ambient; render_settings.enabled=true;
                    render_settings.brightness=std::min(app.settings.brightness,.04);
                    render_settings.saturation=1;
                    render_settings.starting_hue=fresh?(duo_remote_session_active()?120:220):(paired?35:0);
                    frame=color_frame(render_settings,render_settings.starting_hue,now/1e6,0,false);
                } else if (app.calibration.active()) {
                    frame=app.calibration.frame(safe);
                    render_settings.mode=Mode::Calibration; render_settings.enabled=safe;
                    render_settings.brightness=frame.brightness; render_settings.saturation=frame.saturation;
                    render_settings.starting_hue=frame.logical_hue; render_settings.rgb_order=frame.rgb_order;
                    render_settings.gain_red=render_settings.gain_green=render_settings.gain_blue=1;
                } else {
                    frame=color_mode_frame(display,app.color_modes,render_step.after,elapsed_ms,now/1e6,
                                            app.last_word,app.session.active());
                }
                app.smart.update_clock();
                app.smart.underlying=frame;
                const bool test_output=app.calibration.active(); // privileged guided test, not a mode-number bypass
                app.smart.output=app.smart.light.select(now,app.smart.suppressed,safe && app.led_ok,test_output,details_display);
                frame=override_frame(frame,display,app.smart.output,now);
                app.led_ok=matrix.show(frame);
                app.color.transmitted(frame,esp_timer_get_time(),app.led_ok,&render_step);
                app.rng.rendered(app.settings,render_settings,app.color_modes,render_step,app.smart.underlying,
                    wire_bytes(app.smart.underlying.commanded_rgb,app.smart.underlying.rgb_order),app.led_ok,app.color.frame_id,
                    app.last_word,app.health.words,app.walk.window_id(),esp_timer_get_time(),app.revision,safe,
                    app.session.active(),now/1e6);
                auto& trace=app.rng.events[(app.rng.sequence-1)%RngDiagnostics::capacity];
                trace.output_tracked=true;trace.effective_frame=frame;trace.output_audit=app.smart.output;
                app.session.visual_output(app.smart.output,esp_timer_get_time(),app.led_ok);
                if (app.led_ok) app.calibration.presented(frame.calibration_run,frame.calibration_step);
                else app.calibration.interrupt();
                if (!app.led_ok) { app.session.stop("led_failure"); ESP_LOGE("led","RMT refresh failed"); }
            }
        }
        if (!gpio_get_level(GPIO_NUM_0)) {
            if (!pressed) pressed=now;
            if (pressed>0 && now-pressed>=5000000) {
                Lock lock(app); app.session.stop("network_recovery"); app.calibration.interrupt(); network_recover(); pressed=-1;
                ESP_LOGI("recovery","Home Wi-Fi cleared; AP and data retained");
            }
        } else pressed=0;
        vTaskDelay(pdMS_TO_TICKS(1));
    }
}
}
extern "C" void app_main() {
    using namespace oml;
    main_task=xTaskGetCurrentTaskHandle();
    esp_chip_info_t chip; esp_chip_info(&chip);
    uint32_t size=0; ESP_ERROR_CHECK(esp_flash_get_size(nullptr,&size));
    if (chip.model!=CHIP_ESP32S3 || size!=4*1024*1024) {
        ESP_LOGE("boot","Unexpected chip/flash; refusing GPIO initialization"); return;
    }
    ESP_LOGI("boot","ESP32-S3 revision %d, flash %lu, reset reason %d; PCB revision requires visual confirmation",
             chip.revision,static_cast<unsigned long>(size),esp_reset_reason());
    storage_init(); app.settings=load_settings();
    app.mutex=xSemaphoreCreateMutex(); ESP_ERROR_CHECK(app.mutex?ESP_OK:ESP_ERR_NO_MEM);
    app.session.init(); app.smart.init(); network_init();
    run_lamp();
}
