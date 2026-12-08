#include "experiments/session.hpp"
#include "entropy/interface.hpp"
#include "esp_partition.h"
#include "esp_spiffs.h"
#include "esp_timer.h"
#include "esp_random.h"
#include "esp_app_desc.h"
#include <cassert>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <unistd.h>

namespace {
int64_t now_us=1000;
uint32_t random_word=10;
const esp_partition_t partition{256};
const esp_app_desc_t app_description{"0.2.1","v6.1"};
enum class IoFailure { None, Open, HeaderWrite, HeaderFlush, HeaderSync, SampleWrite,
                       FooterWrite, FooterFlush, FooterSync, Close, Rename };
IoFailure io_failure=IoFailure::None;
unsigned write_calls=0,flush_calls=0,sync_calls=0;
}
const esp_partition_t* esp_partition_find_first(int,int,const char*) { return &partition; }
esp_err_t esp_partition_read(const esp_partition_t*,size_t,void* data,size_t size) {
    std::memset(data,0xff,size); return ESP_OK;
}
esp_err_t esp_vfs_spiffs_register(const esp_vfs_spiffs_conf_t*) { return ESP_OK; }
esp_err_t esp_spiffs_info(const char*,size_t* total,size_t* used) {
    *total=1024*1024; *used=0; return ESP_OK;
}
int64_t esp_timer_get_time() { return now_us; }
uint32_t esp_random() { return random_word++; }
const esp_app_desc_t* esp_app_get_description() { return &app_description; }
namespace {
FILE* io_open(const char* path,const char* mode) {
    if(io_failure==IoFailure::Open) return nullptr;
    return std::fopen(path,mode);
}
size_t io_write(const void* data,size_t size,size_t count,FILE* file) {
    ++write_calls;
    const bool short_write=(io_failure==IoFailure::HeaderWrite && write_calls==1) ||
        (io_failure==IoFailure::SampleWrite && write_calls==2) ||
        (io_failure==IoFailure::FooterWrite && write_calls==2);
    const size_t actual=std::fwrite(data,size,count,file);
    return short_write && actual ? actual-1 : actual;
}
int io_putc(int value,FILE* file) { return std::fputc(value,file); }
int io_flush(FILE* file) {
    ++flush_calls;
    if((io_failure==IoFailure::HeaderFlush && flush_calls==1) ||
       (io_failure==IoFailure::FooterFlush && flush_calls==2)) return EOF;
    return std::fflush(file);
}
int io_sync(int fd) {
    ++sync_calls;
    if((io_failure==IoFailure::HeaderSync && sync_calls==1) ||
       (io_failure==IoFailure::FooterSync && sync_calls==2)) return -1;
    return fsync(fd);
}
int io_close(FILE* file) {
    const int result=std::fclose(file);
    return io_failure==IoFailure::Close ? EOF : result;
}
int io_rename(const char* from,const char* to) {
    if(io_failure==IoFailure::Rename) return -1;
    return std::rename(from,to);
}
int io_remove(const char* path) { return std::remove(path); }
const oml::SessionFileOps failing_ops={io_open,io_write,io_putc,io_flush,io_sync,io_close,io_rename,io_remove};
}

namespace oml {
cJSON* settings_json(const Settings& s) {
    cJSON* j=cJSON_CreateObject();
    cJSON_AddNumberToObject(j,"brightness",s.brightness); cJSON_AddNumberToObject(j,"saturation",s.saturation);
    cJSON_AddNumberToObject(j,"sensitivity",s.sensitivity); cJSON_AddNumberToObject(j,"smoothing_ms",s.smoothing_ms);
    cJSON_AddNumberToObject(j,"starting_hue",s.starting_hue); cJSON_AddNumberToObject(j,"sample_hz",s.sample_hz);
    cJSON_AddNumberToObject(j,"accumulation_ms",s.accumulation_ms); cJSON_AddNumberToObject(j,"frame_hz",s.frame_hz);
    cJSON_AddNumberToObject(j,"pixel",s.pixel); cJSON_AddNumberToObject(j,"gain_red",s.gain_red);
    cJSON_AddNumberToObject(j,"gain_green",s.gain_green); cJSON_AddNumberToObject(j,"gain_blue",s.gain_blue);
    cJSON_AddNumberToObject(j,"mode",static_cast<int>(s.mode)); cJSON_AddBoolToObject(j,"enabled",s.enabled);
    cJSON_AddBoolToObject(j,"rgb_order",s.rgb_order); cJSON_AddBoolToObject(j,"channel_order_confirmed",s.channel_order_confirmed);
    return j;
}
}

int main(int argc,char** argv) {
    assert(argc==4);
    std::filesystem::create_directories(OML_SESSION_BASE);
    std::filesystem::remove(oml::Session::path);
    std::filesystem::remove(oml::Session::partial_path);
    oml::Session session; session.init();
    oml::Settings settings;
    cJSON* request=cJSON_CreateObject();
    cJSON_AddNumberToObject(request,"samples",32); cJSON_AddStringToObject(request,"condition","control");
    cJSON_AddStringToObject(request,"direction","high"); cJSON_AddStringToObject(request,"protocol","synthetic host session integration");
    cJSON_AddStringToObject(request,"client_utc","2026-12-08T00:00:00Z");
    cJSON* study=cJSON_CreateObject(); cJSON_AddStringToObject(study,"status","locked_pilot");
    cJSON_AddStringToObject(study,"study_id","synthetic-session-test");
    cJSON_AddStringToObject(study,"plan_sha256","aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");
    cJSON_AddStringToObject(study,"allocation_id","B0001-S1");
    cJSON_AddStringToObject(study,"allocation_sha256","bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb");
    cJSON_AddItemToObject(request,"study",study);
    oml::SessionProvenance provenance;
    provenance.source_commit="0123456789abcdef0123456789abcdef01234567";
    provenance.sdk_commit="89abcdef0123456789abcdef0123456789abcdef";
    provenance.source_dirty=false;
    provenance.synthetic_data=true;
    provenance.dependency_sha256="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    provenance.config_sha256="cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
    std::snprintf(provenance.device_id,sizeof(provenance.device_id),"%064d",1);
    std::snprintf(provenance.firmware_image_sha256,sizeof(provenance.firmware_image_sha256),"%064d",2);
    provenance.firmware_image_hash_chars=64;
    oml::HealthState initial_health;
    if (!session.start(request,settings,oml::hardware_source_name,settings.starting_hue,
                       initial_health,provenance,false,0x1234abcd,1)) {
        cJSON* failed=session.status(); char* status=cJSON_PrintUnformatted(failed);
        std::fprintf(stderr,"session start failed: %s\n",status?status:"<allocation failure>");
        cJSON_free(status); cJSON_Delete(failed); cJSON_Delete(request); return 1;
    }
    cJSON_Delete(request);
    now_us=50000;
    session.sample(0xaaaaaaaa,50000,0,true,0);
    now_us=75000;
    session.rejected_read(75000,1);
    cJSON* after_status=session.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(after_status,"acquisition_fault")));
    assert(cJSON_GetObjectItemCaseSensitive(after_status,"rejected_reads")->valueint==1);
    cJSON_Delete(after_status); // Status polling reads but cannot clear the saved session fault.
    for (int i=1;i<32;++i) {
        now_us=100000+(i-1)*50000;
        session.sample(0xaaaaaaaa,now_us,0,true,0);
    }
    cJSON* final=session.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"committed")));
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"acquisition_fault")));
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"acquisition_recovered")));
    assert(cJSON_GetObjectItemCaseSensitive(final,"count")->valueint==32);
    cJSON_Delete(final);
    std::ifstream saved(oml::Session::path);
    std::string bytes((std::istreambuf_iterator<char>(saved)),std::istreambuf_iterator<char>());
    assert(!bytes.empty());
    std::ofstream exported(argv[1],std::ios::binary|std::ios::out|std::ios::trunc);
    exported<<bytes<<"{\"type\":\"finalization\",\"state\":\"committed\",\"algorithm\":\"close-then-rename-v1\"}\n";
    exported.close(); assert(exported.good());

    for (IoFailure failure:{IoFailure::Open,IoFailure::HeaderWrite,IoFailure::HeaderFlush,
                            IoFailure::HeaderSync,IoFailure::SampleWrite,IoFailure::FooterWrite,
                            IoFailure::FooterFlush,IoFailure::FooterSync,IoFailure::Close,IoFailure::Rename}) {
        std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
        io_failure=failure; write_calls=flush_calls=sync_calls=0;
        oml::Session injected(failing_ops); injected.init();
        cJSON* failed_request=cJSON_CreateObject();
        cJSON_AddNumberToObject(failed_request,"samples",32); cJSON_AddStringToObject(failed_request,"condition","control");
        cJSON_AddStringToObject(failed_request,"direction","high"); cJSON_AddStringToObject(failed_request,"protocol","synthetic I/O failure injection");
        cJSON_AddStringToObject(failed_request,"client_utc","2026-12-08T00:00:00Z");
        const bool started=injected.start(failed_request,settings,oml::hardware_source_name,settings.starting_hue,
                                           initial_health,provenance,false,0x1234abcd);
        cJSON_Delete(failed_request);
        if (failure==IoFailure::Open || failure==IoFailure::HeaderWrite ||
            failure==IoFailure::HeaderFlush || failure==IoFailure::HeaderSync) {
            assert(!started);
        } else {
            assert(started);
            if(failure==IoFailure::SampleWrite) injected.sample(0xaaaaaaaa,50000,0,true,0);
            else injected.stop("user_stopped");
        }
        cJSON* failed_status=injected.status();
        assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(failed_status,"io_failed")));
        assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(failed_status,"committed")));
        cJSON_Delete(failed_status);
        if (failure!=IoFailure::Open) {
            oml::Session rebooted; rebooted.init();
            cJSON* retained=rebooted.status();
            assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(retained,"available")));
            assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(retained,"committed")));
            assert(!std::strcmp(cJSON_GetObjectItemCaseSensitive(retained,"reason")->valuestring,"retained_incomplete"));
            cJSON_Delete(retained);
        }
        io_failure=IoFailure::None;
    }
    std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
    now_us=1000;
    oml::Session color_session; color_session.init();
    oml::Settings color_settings=settings; color_settings.mode=oml::Mode::ColorOutcome;
    cJSON* color_request=cJSON_CreateObject();
    cJSON_AddNumberToObject(color_request,"samples",32); cJSON_AddStringToObject(color_request,"condition","baseline");
    cJSON_AddStringToObject(color_request,"direction","high"); cJSON_AddStringToObject(color_request,"protocol","synthetic fixed color writer test");
    cJSON_AddStringToObject(color_request,"client_utc","2026-12-08T00:00:00Z");
    cJSON* color=cJSON_CreateObject();
    cJSON_AddStringToObject(color,"schema","fixed-eight-way-color-v1");
    cJSON_AddNumberToObject(color,"blocks",2); cJSON_AddNumberToObject(color,"words_per_block",16);
    cJSON_AddNumberToObject(color,"target_index",7); cJSON_AddStringToObject(color,"palette_version","open-mind-lamp-palette-v1");
    cJSON_AddStringToObject(color,"mapping","word-low-3-bits-v1"); cJSON_AddStringToObject(color,"sidedness","greater");
    cJSON_AddItemToObject(color_request,"color_outcome",color);
    assert(color_session.start(color_request,color_settings,oml::hardware_source_name,color_settings.starting_hue,
                               initial_health,provenance,false,0x1234abcd,2));
    cJSON_Delete(color_request);
    for (uint32_t attempt=0;attempt<32;++attempt) {
        const bool scored=attempt%16==0;
        assert(color_session.scored_color_attempt()==scored);
        const uint32_t word=scored?7u:0xaaaaaaaa;
        now_us=1000000+static_cast<int64_t>(attempt+1)*50000;
        const int chosen=color_session.sample(word,now_us,0,true,0);
        if(scored) assert(chosen==7); else assert(chosen==-1);
    }
    cJSON* color_status=color_session.status();
    assert(cJSON_GetObjectItemCaseSensitive(color_status,"color_choices_recorded")->valueint==2);
    assert(cJSON_GetObjectItemCaseSensitive(color_status,"color_hits")->valueint==2);
    cJSON_Delete(color_status);
    std::ifstream color_saved(oml::Session::path);
    std::string color_bytes((std::istreambuf_iterator<char>(color_saved)),std::istreambuf_iterator<char>());
    std::ofstream color_export(argv[2],std::ios::binary|std::ios::out|std::ios::trunc);
    color_export<<color_bytes<<"{\"type\":\"finalization\",\"state\":\"committed\",\"algorithm\":\"close-then-rename-v1\"}\n";
    color_export.close(); assert(color_export.good());
    std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
    oml::Session interrupted; interrupted.init();
    cJSON* interrupted_request=cJSON_CreateObject();
    cJSON_AddNumberToObject(interrupted_request,"samples",32); cJSON_AddStringToObject(interrupted_request,"condition","baseline");
    cJSON_AddStringToObject(interrupted_request,"direction","high"); cJSON_AddStringToObject(interrupted_request,"protocol","synthetic interrupted color test");
    cJSON_AddStringToObject(interrupted_request,"client_utc","2026-12-08T00:00:00Z");
    cJSON* interrupted_color=cJSON_CreateObject();
    cJSON_AddStringToObject(interrupted_color,"schema","fixed-eight-way-color-v1");
    cJSON_AddNumberToObject(interrupted_color,"blocks",2); cJSON_AddNumberToObject(interrupted_color,"words_per_block",16);
    cJSON_AddNumberToObject(interrupted_color,"target_index",7); cJSON_AddStringToObject(interrupted_color,"palette_version","open-mind-lamp-palette-v1");
    cJSON_AddStringToObject(interrupted_color,"mapping","word-low-3-bits-v1"); cJSON_AddStringToObject(interrupted_color,"sidedness","greater");
    cJSON_AddItemToObject(interrupted_request,"color_outcome",interrupted_color);
    assert(interrupted.start(interrupted_request,color_settings,oml::hardware_source_name,color_settings.starting_hue,
                             initial_health,provenance,false,0x1234abcd,3));
    cJSON_Delete(interrupted_request);
    for(uint32_t attempt=0;attempt<5;++attempt) {
        now_us+=50000;
        interrupted.sample(attempt==0?7u:0xaaaaaaaa,now_us,0,true,0);
    }
    interrupted.stop("user_stopped");
    std::ifstream interrupted_saved(oml::Session::path);
    std::string interrupted_bytes((std::istreambuf_iterator<char>(interrupted_saved)),std::istreambuf_iterator<char>());
    std::ofstream interrupted_export(argv[3],std::ios::binary|std::ios::out|std::ios::trunc);
    interrupted_export<<interrupted_bytes<<"{\"type\":\"finalization\",\"state\":\"committed\",\"algorithm\":\"close-then-rename-v1\"}\n";
    interrupted_export.close(); assert(interrupted_export.good());
    return 0;
}
