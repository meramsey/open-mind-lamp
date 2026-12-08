#include "app.hpp"
#include "lighting/matrix.hpp"
#include "entropy/source.hpp"
#include "networking/network.hpp"
#include "storage/settings.hpp"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "esp_system.h"
#include "driver/gpio.h"
#include "sdkconfig.h"
#include <algorithm>
#include <cstring>
#if defined(CONFIG_ESP_BRINGUP_BYPASS_RANDOM_SETTING)
#error "Bring-up fixed-pattern RNG output is not a hardware entropy source"
#endif
namespace oml {
static App app;
}
extern "C" void app_main() {
    using namespace oml;
    esp_chip_info_t chip; esp_chip_info(&chip);
    uint32_t size=0; ESP_ERROR_CHECK(esp_flash_get_size(nullptr,&size));
    if (chip.model!=CHIP_ESP32S3 || size!=4*1024*1024) {
        ESP_LOGE("boot","Unexpected chip/flash; refusing GPIO initialization"); return;
    }
    ESP_LOGI("boot","ESP32-S3 revision %d, flash %lu, reset reason %d; PCB revision requires visual confirmation",
             chip.revision,static_cast<unsigned long>(size),esp_reset_reason());
    storage_init(); app.settings=load_settings();
    app.mutex=xSemaphoreCreateMutex(); ESP_ERROR_CHECK(app.mutex?ESP_OK:ESP_ERR_NO_MEM);
    app.session.init(); network_init();
    Matrix matrix; matrix.init();
    gpio_config_t button={}; button.pin_bit_mask=1ULL<<0; button.mode=GPIO_MODE_INPUT; button.pull_up_en=GPIO_PULLUP_ENABLE;
    ESP_ERROR_CHECK(gpio_config(&button));
    HardwareSource rng(entropy_ready_checked);
    app.rng.boot_id=esp_random(); // identity only, not a measurement sample
    app.provenance_valid=initialize_provenance(app.provenance) &&
        app.provenance.firmware_image_hash_chars==64 && !app.provenance.source_dirty &&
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
            if (now>=next_sample) {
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
                    if (healthy && !scored_color) { app.walk.sample(word); app.color_modes.sample(word); }
                    const int color_index=app.session.sample(word,acquired_at,late+static_cast<uint64_t>(acquired_at-now),healthy,
                                       static_cast<uint64_t>(late/period));
                    if (color_index>=0) app.color_modes.choose_color(static_cast<unsigned>(color_index));
                    app.rng.sample(app.walk,app.health.words,word,healthy,healthy && !scored_color,acquired_at);
                } else if (!app.health.failed()) {
                    ++app.rng.rejected_reads;
                    app.session.rejected_read(esp_timer_get_time(),static_cast<uint64_t>(late/period+1));
                }
            }
            if (now>=next_commit) {
                const auto committed=app.walk.commit(app.settings.sensitivity);
                app.rng.commit(committed,app.health.words,esp_timer_get_time());
                next_commit=now+app.settings.accumulation_ms*1000LL;
            }
            if (now>=next_frame) {
                const double elapsed_ms=(now-last_frame)/1000.0;
                const auto render_step=app.walk.render(elapsed_ms,app.settings.smoothing_ms);
                last_frame=now; next_frame=now+1000000/app.settings.frame_hz;
                Settings display=app.settings;
                double display_hue=render_step.after;
                if (display.mode==Mode::WhiteToColor || display.mode==Mode::Rainbow) {
                    display_hue=app.color_modes.render(elapsed_ms,display.smoothing_ms);
                    display.saturation*=app.color_modes.saturation();
                }
                const bool safe=!app.health.failed() && entropy_ready();
                if (!safe) { display.enabled=false; app.calibration.interrupt(); }
                const auto frame=app.calibration.active() ? app.calibration.frame(safe) :
                    color_frame(display,display_hue,now/1e6,app.last_word,app.session.active());
                app.led_ok=matrix.show(frame);
                app.color.transmitted(frame,esp_timer_get_time(),app.led_ok,&render_step);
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
