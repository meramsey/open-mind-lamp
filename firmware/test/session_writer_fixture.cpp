#include "experiments/session.hpp"
#include "entropy/interface.hpp"
#include "esp_partition.h"
#include "esp_spiffs.h"
#include "esp_timer.h"
#include "esp_random.h"
#include "esp_app_desc.h"
#include <cassert>
#include <cstdlib>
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

int main(int argc,char** argv) {
    assert(argc==5);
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
    std::snprintf(provenance.firmware_elf_sha256,sizeof(provenance.firmware_elf_sha256),"%064d",2);
    provenance.firmware_elf_hash_chars=64;
    oml::HealthState initial_health;
    assert(!session.start(request,settings,oml::hardware_source_name,settings.starting_hue,
                         initial_health,provenance,false,0x1234abcd,1,true)); // locked plan cannot opt into overlays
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
    now_us=100000;
    session.sample(0xaaaaaaaa,now_us,0,true,2);
    now_us=125000;
    session.rejected_read(now_us,0);
    cJSON* after_second_rejection=session.status();
    assert(cJSON_GetObjectItemCaseSensitive(after_second_rejection,"rejected_reads")->valueint==2);
    cJSON_Delete(after_second_rejection);
    now_us=150000;
    session.sample(0xaaaaaaaa,now_us,0,true,1);
    for (int i=3;i<32;++i) {
        now_us=150000+(i-2)*50000;
        session.sample(0xaaaaaaaa,now_us,0,true,0);
    }
    cJSON* final=session.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"committed")));
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"acquisition_fault")));
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(final,"acquisition_recovered")));
    assert(cJSON_GetObjectItemCaseSensitive(final,"count")->valueint==32);
    assert(cJSON_GetObjectItemCaseSensitive(final,"attempts")->valueint==34);
    assert(cJSON_GetObjectItemCaseSensitive(final,"missed_slots")->valueint==4);
    cJSON_Delete(final);
    oml::Session rebooted; rebooted.init();
    assert(rebooted.schema_version()==2 && rebooted.committed());
    assert(rebooted.export_finalization_marker()!=nullptr);
    std::ifstream saved(rebooted.export_path());
    std::string bytes((std::istreambuf_iterator<char>(saved)),std::istreambuf_iterator<char>());
    assert(!bytes.empty());
    std::ofstream exported(argv[1],std::ios::binary|std::ios::out|std::ios::trunc);
    exported<<bytes<<rebooted.export_finalization_marker();
    exported.close(); assert(exported.good());

    std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
    { std::ofstream oversized(oml::Session::partial_path,std::ios::binary); oversized<<std::string(5000,'x'); }
    oml::Session oversized_recovery; oversized_recovery.init();
    cJSON* oversized_state=oversized_recovery.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(oversized_state,"available")));
    assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(oversized_state,"committed")));
    assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(oversized_state,"header_valid")));
    assert(oversized_recovery.schema_version()==0 && oversized_recovery.export_finalization_marker()==nullptr);
    cJSON_Delete(oversized_state);
    std::remove(oml::Session::partial_path);
    const auto header_end=bytes.find('\n'); assert(header_end!=std::string::npos);
    { std::ofstream header_only(oml::Session::path,std::ios::binary);
      header_only.write(bytes.data(),static_cast<std::streamsize>(header_end+1)); }
    oml::Session header_only_recovery; header_only_recovery.init();
    cJSON* header_only_state=header_only_recovery.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(header_only_state,"available")));
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(header_only_state,"header_valid")));
    assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(header_only_state,"committed")));
    assert(header_only_recovery.schema_version()==2 && header_only_recovery.export_path()==oml::Session::path);
    assert(header_only_recovery.export_finalization_marker()==nullptr);
    cJSON_Delete(header_only_state);
    std::remove(oml::Session::path);
    { std::ofstream corrupt_final(oml::Session::path,std::ios::binary); corrupt_final<<"{\"type\":\"header\",\"schema\":2}"; }
    oml::Session corrupt_recovery; corrupt_recovery.init();
    cJSON* corrupt_state=corrupt_recovery.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(corrupt_state,"available")));
    assert(!cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(corrupt_state,"committed")));
    assert(corrupt_recovery.export_path()==oml::Session::path);
    assert(corrupt_recovery.export_finalization_marker()==nullptr);
    cJSON_Delete(corrupt_state);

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
            const char* expected_reason=failure==IoFailure::HeaderWrite
                ? "retained_incomplete_header" : "retained_incomplete";
            assert(!std::strcmp(cJSON_GetObjectItemCaseSensitive(retained,"reason")->valuestring,expected_reason));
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
    std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
    now_us=1000;
    oml::Session health_failure; health_failure.init(); oml::Health production_health;
    cJSON* health_request=cJSON_CreateObject();
    cJSON_AddNumberToObject(health_request,"samples",32); cJSON_AddStringToObject(health_request,"condition","control");
    cJSON_AddStringToObject(health_request,"direction","high"); cJSON_AddStringToObject(health_request,"protocol","synthetic recorded health failure");
    cJSON_AddStringToObject(health_request,"client_utc","2026-12-08T00:00:00Z");
    assert(health_failure.start(health_request,settings,oml::hardware_source_name,settings.starting_hue,
        production_health.state(),provenance,false,0x1234abcd,4));
    cJSON_Delete(health_request);
    now_us=50000; const uint32_t repeated=0xffffffff;
    assert(production_health.observe(repeated));
    health_failure.sample(repeated,now_us,0,true,0);
    now_us=100000; const bool second_healthy=production_health.observe(repeated);
    assert(!second_healthy);
    health_failure.sample(repeated,now_us,0,second_healthy,0);
    cJSON* health_status=health_failure.status();
    assert(cJSON_IsTrue(cJSON_GetObjectItemCaseSensitive(health_status,"committed")));
    assert(std::strcmp(cJSON_GetObjectItemCaseSensitive(health_status,"reason")->valuestring,"health_failure")==0);
    cJSON_Delete(health_status);
    std::ifstream health_saved(oml::Session::path);
    std::string health_bytes((std::istreambuf_iterator<char>(health_saved)),std::istreambuf_iterator<char>());
    std::ofstream health_export(argv[4],std::ios::binary|std::ios::out|std::ios::trunc);
    health_export<<health_bytes<<health_failure.export_finalization_marker();
    health_export.close(); assert(health_export.good());
    for(unsigned mode:{7u,8u}) {
        health_failure.clear();
        oml::Session palette_session; palette_session.init();
        oml::Settings palette_settings; palette_settings.mode=static_cast<oml::Mode>(mode);
        cJSON* palette_request=cJSON_CreateObject();
        cJSON_AddNumberToObject(palette_request,"samples",128);
        cJSON_AddStringToObject(palette_request,"condition","control");
        cJSON_AddStringToObject(palette_request,"direction","high");
        cJSON_AddStringToObject(palette_request,"protocol","synthetic palette integration");
        cJSON_AddStringToObject(palette_request,"client_utc","2026-12-09T00:00:00Z");
        oml::Health palette_health;
        now_us=1000;
        assert(palette_session.start(palette_request,palette_settings,oml::hardware_source_name,
            palette_settings.starting_hue,palette_health.state(),provenance,false,0x1234abcd,1));
        cJSON_Delete(palette_request);
        for(unsigned i=0;i<128;++i) {
            now_us=50000*(i+1);
            const uint32_t word=i==16?0:i<65?0x000fffff:0xaaaaaaaa;
            const bool healthy=palette_health.observe(word); assert(healthy);
            palette_session.sample(word,now_us,0,healthy,0);
        }
        assert(palette_session.committed());
        std::ifstream source(oml::Session::path);
        std::ofstream target(std::string(argv[1])+".palette"+std::to_string(mode));
        target<<source.rdbuf()<<palette_session.export_finalization_marker();
        target.close(); assert(target.good());
        palette_session.clear();
    }
    for(unsigned mode:{1u,9u}) for(const auto layer:{oml::OutputLayer::Quiet,oml::OutputLayer::Alert}) {
        oml::Session visual;visual.init();oml::Health health;now_us=1000;
        auto visual_settings=settings;visual_settings.mode=static_cast<oml::Mode>(mode);
        cJSON* plan=cJSON_Parse("{\"samples\":32,\"condition\":\"baseline\",\"direction\":\"high\",\"protocol\":\"synthetic visual audit\",\"client_utc\":\"2026-12-09T00:00:00Z\"}");
        if(mode==9)cJSON_AddItemToObject(plan,"color_outcome",cJSON_Parse("{\"schema\":\"fixed-eight-way-color-v1\",\"blocks\":2,\"words_per_block\":16,\"target_index\":2,\"palette_version\":\"open-mind-lamp-palette-v1\",\"mapping\":\"word-low-3-bits-v1\",\"sidedness\":\"greater\"}"));
        assert(visual.start(plan,visual_settings,oml::hardware_source_name,settings.starting_hue,health.state(),provenance,false,42,1,true));cJSON_Delete(plan);
        oml::OutputAudit audit;audit.layer=layer;
        if(layer==oml::OutputLayer::Alert) {std::snprintf(audit.id,sizeof(audit.id),"%032x",1);audit.start_us=1000;audit.end_us=2000000;audit.hue=240;audit.saturation=1;audit.brightness=.04;}
        visual.visual_output(audit,now_us,true);
        for(unsigned i=0;i<32;++i){now_us+=50000;assert(health.observe(0xaaaaaaaa));visual.sample(0xaaaaaaaa,now_us,0,true,0);}
        assert(visual.committed());oml::Session recovered;recovered.init();assert(recovered.committed());
        std::ifstream source(visual.export_path());std::ofstream target(std::string(argv[1])+".visual-"+oml::layer_name(layer)+(mode==9?"-color":""));
        target<<source.rdbuf()<<visual.export_finalization_marker();target.close();assert(target.good());visual.clear();
    }
    for(bool oom:{false,true}) {
        oml::Session visual;visual.init();oml::Health health;now_us=1000;
        auto* plan=cJSON_Parse("{\"samples\":32,\"condition\":\"baseline\",\"direction\":\"high\",\"protocol\":\"synthetic audit failure\",\"client_utc\":\"2026-12-09T00:00:00Z\"}");
        assert(visual.start(plan,settings,oml::hardware_source_name,settings.starting_hue,health.state(),provenance,false,42,1,true));cJSON_Delete(plan);
        oml::OutputAudit audit;visual.visual_output(audit,now_us,true);
        if(oom) {
            cJSON_Hooks hooks;hooks.malloc_fn=[](size_t)->void*{return nullptr;};hooks.free_fn=std::free;cJSON_InitHooks(&hooks);
            audit.layer=oml::OutputLayer::Quiet;visual.visual_output(audit,++now_us,true);cJSON_InitHooks(nullptr);
        } else for(unsigned i=0;i<64;++i) {audit.layer=i%2?oml::OutputLayer::Ambient:oml::OutputLayer::Quiet;visual.visual_output(audit,++now_us,true);}
        assert(!visual.active() && !visual.committed());auto* status=visual.status();
        assert(cJSON_IsTrue(cJSON_GetObjectItem(status,"io_failed")));cJSON_Delete(status);visual.clear();
    }
    return 0;
}
