#include "session.hpp"
#include "api/smart_home.hpp"
#include "lighting/color_modes.hpp"
#include "esp_spiffs.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "esp_random.h"
#include "esp_app_desc.h"
#include "esp_log.h"
#include "storage/bounded_json.hpp"
#include <cinttypes>
#include <cmath>
#include <cctype>
#include <cstring>
#include <initializer_list>
#include <memory>
#include <new>
#include <unistd.h>
#include <sys/stat.h>
namespace oml {
Session::Session(): file_ops_{std::fopen,std::fwrite,std::fputc,std::fflush,fsync,
                              std::fclose,std::rename,std::remove} {}
static bool utc_timestamp(const char* value) {
    const size_t n=std::strlen(value);
    if (n<20 || n>32 || value[4]!='-' || value[7]!='-' || value[10]!='T' || value[13]!=':' || value[16]!=':') return false;
    for (unsigned i : {0u,1u,2u,3u,5u,6u,8u,9u,11u,12u,14u,15u,17u,18u})
        if (value[i]<'0' || value[i]>'9') return false;
    auto pair=[&](size_t i){ return (value[i]-'0')*10+(value[i+1]-'0'); };
    const int year=(value[0]-'0')*1000+(value[1]-'0')*100+(value[2]-'0')*10+(value[3]-'0');
    const int month=pair(5), day=pair(8), hour=pair(11), minute=pair(14), second=pair(17);
    if (year<1 || month<1 || month>12 || hour>23 || minute>59 || second>59) return false;
    static constexpr unsigned days_per_month[12]={31,28,31,30,31,30,31,31,30,31,30,31};
    const bool leap=(year%4==0 && year%100!=0) || year%400==0;
    const unsigned days=days_per_month[month-1]+(month==2 && leap);
    if (day<1 || static_cast<unsigned>(day)>days) return false;
    size_t zone=19;
    if (value[zone]=='.') {
        ++zone; const size_t fraction_start=zone;
        while (zone<n && value[zone]>='0' && value[zone]<='9') ++zone;
        if (zone==fraction_start || zone-fraction_start>6) return false;
    }
    if (zone<n && value[zone]=='Z') return zone+1==n;
    if (zone+6!=n || (value[zone]!='+' && value[zone]!='-') || value[zone+3]!=':') return false;
    for (size_t i : {zone+1,zone+2,zone+4,zone+5}) if (value[i]<'0' || value[i]>'9') return false;
    return pair(zone+1)<=23 && pair(zone+4)<=59;
}
static bool valid_study_id(const char* value) {
    const size_t n=std::strlen(value);
    if (!n || n>64 || !std::isalnum(static_cast<unsigned char>(value[0]))) return false;
    for (size_t i=0;i<n;++i) {
        const unsigned char c=static_cast<unsigned char>(value[i]);
        if (!std::isalnum(c) && c!='.' && c!='_' && c!='-') return false;
    }
    return true;
}
static bool lower_hex(const char* value, size_t length) {
    return std::strlen(value)==length && std::strspn(value,"0123456789abcdef")==length;
}
bool Session::write_line(const char* text) {
    if (!file_) return false;
    const size_t length=std::strlen(text);
    return file_ops_.write(text,1,length,file_)==length && file_ops_.put_character('\n',file_)=='\n';
}
static bool unique_recovered_keys(const cJSON* item) {
    if (cJSON_IsObject(item)) {
        for (const cJSON* a=item->child;a;a=a->next) {
            if (!a->string) return false;
            for (const cJSON* b=a->next;b;b=b->next)
                if (!b->string || std::strcmp(a->string,b->string)==0) return false;
        }
    }
    if (cJSON_IsObject(item) || cJSON_IsArray(item))
        for (const cJSON* child=item->child;child;child=child->next)
            if (!unique_recovered_keys(child)) return false;
    return true;
}
static constexpr size_t recovery_line_size=4096;
static uint32_t recover_header_schema(const char* filename,char* line) {
    FILE* file=std::fopen(filename,"rb");
    if (!file) return 0;
    size_t used=0; bool complete=false,bad=false;
    while (used<recovery_line_size-1) {
        const int ch=std::fgetc(file);
        if (ch==EOF) break;
        if (ch==0) { bad=true; break; }
        line[used++]=static_cast<char>(ch);
        if (ch=='\n') { complete=true; break; }
    }
    std::fclose(file);
    if (!complete || bad || !used) return 0;
    line[used-1]=0;
    cJSON* header=parse_bounded_json(line,used-1);
    const auto* type=header ? cJSON_GetObjectItemCaseSensitive(header,"type") : nullptr;
    const auto* schema=header ? cJSON_GetObjectItemCaseSensitive(header,"schema") : nullptr;
    uint32_t result=0;
    if (cJSON_IsObject(header) && unique_recovered_keys(header) &&
        cJSON_IsString(type) && std::strcmp(type->valuestring,"header")==0 &&
        cJSON_IsNumber(schema) && std::isfinite(schema->valuedouble) &&
        std::floor(schema->valuedouble)==schema->valuedouble &&
        (schema->valueint==1 || schema->valueint==2)) {
        static constexpr const char* schema1_keys[]={"type","schema","id","firmware","idf","source",
            "entropy_config","algorithm","condition","direction","protocol","client_utc","clock",
            "planned_samples","start_us","initial_hue","settings"};
        static constexpr const char* schema2_keys[]={"type","schema","id","firmware","idf","source",
            "entropy_config","algorithm","condition","direction","protocol","client_utc","clock",
            "planned_samples","start_us","initial_hue","settings","health_initial_state","provenance",
            "study","walk_initial_state","walk_reset","display_replay","display_algorithm",
            "planned_attempts","color_outcome","color_mode_initial_state"};
        const char* const* keys=schema->valueint==1?schema1_keys:schema2_keys;
        const size_t key_count=schema->valueint==1
            ? sizeof(schema1_keys)/sizeof(schema1_keys[0])
            : sizeof(schema2_keys)/sizeof(schema2_keys[0]);
        const auto* audit=cJSON_GetObjectItemCaseSensitive(header,"visual_policy");
        const bool audited=schema->valueint==2 && cJSON_IsString(audit) && !std::strcmp(audit->valuestring,"output-layer-intervals-v1");
        bool exact=cJSON_GetArraySize(header)==static_cast<int>(key_count+(audited?1:0));
        for (const cJSON* a=header->child;exact && a;a=a->next) {
            if (!a->string) { exact=false; break; }
            for (const cJSON* b=a->next;b;b=b->next)
                if (!b->string || std::strcmp(a->string,b->string)==0) { exact=false; break; }
        }
        for (size_t i=0;i<key_count;++i)
            if (!cJSON_GetObjectItemCaseSensitive(header,keys[i])) exact=false;
        const auto* id=cJSON_GetObjectItemCaseSensitive(header,"id");
        const auto* firmware=cJSON_GetObjectItemCaseSensitive(header,"firmware");
        const auto* idf=cJSON_GetObjectItemCaseSensitive(header,"idf");
        const auto* settings=cJSON_GetObjectItemCaseSensitive(header,"settings");
        if (!cJSON_IsString(id) || std::strlen(id->valuestring)!=16 ||
            std::strspn(id->valuestring,"0123456789abcdefABCDEF")!=16 ||
            !cJSON_IsString(firmware) || !firmware->valuestring[0] ||
            !cJSON_IsString(idf) || !idf->valuestring[0] || !cJSON_IsObject(settings)) exact=false;
        if (exact) result=static_cast<uint32_t>(schema->valueint);
    }
    cJSON_Delete(header);
    return result;
}
struct RecoveredSession {
    uint32_t count=0, planned=0;
    uint64_t ones=0, attempts=0;
    char id[33]{}, reason[32]{};
};
static bool recovered_integer(const cJSON* value,double maximum=9007199254740991.0) {
    return cJSON_IsNumber(value) && std::isfinite(value->valuedouble) &&
        value->valuedouble>=0 && value->valuedouble<=maximum &&
        std::floor(value->valuedouble)==value->valuedouble;
}
static bool recover_terminal_footer(const char* filename,uint32_t schema,RecoveredSession& recovered,char* line) {
    FILE* file=std::fopen(filename,"rb");
    if(!file) return false;
    bool valid=true, header=false, footer=false, unhealthy=false, color=false,visual=false;
    double start_us=0,last_us=0;
    RecoveredSession result;
    // Validate the bounded stream, not just its last line: a valid footer cannot
    // turn missing/corrupt samples into a completed recording. Never rewrite it.
    while (valid) {
        size_t used=0; int ch=EOF;
        while (used<recovery_line_size-1 && (ch=std::fgetc(file))!=EOF && ch!='\n') {
            if (!ch) { valid=false; break; }
            line[used++]=static_cast<char>(ch);
        }
        if (ch==EOF && !used) break;
        if (!valid || ch!='\n' || footer) { valid=false; break; }
        line[used]=0;
        cJSON* record=parse_bounded_json(line,used);
        const auto get=[&](const char* key){ return cJSON_GetObjectItemCaseSensitive(record,key); };
        const auto* type=get("type");
        valid=cJSON_IsObject(record) && unique_recovered_keys(record) && cJSON_IsString(type);
        if (valid && !header) {
            const auto* planned=get("planned_samples"); const auto* id=get("id");
            valid=!std::strcmp(type->valuestring,"header") && recovered_integer(planned,UINT32_MAX) &&
                planned->valuedouble>0 && recovered_integer(get("start_us")) &&
                cJSON_IsString(id) && std::strlen(id->valuestring)==16;
            if (valid) {
                result.planned=static_cast<uint32_t>(planned->valuedouble);
                std::strcpy(result.id,id->valuestring); start_us=get("start_us")->valuedouble;
                color=schema==2 && cJSON_IsObject(get("color_outcome")); header=true;
                visual=schema==2 && cJSON_IsString(get("visual_policy")) && !std::strcmp(get("visual_policy")->valuestring,"output-layer-intervals-v1");
            }
        } else if (valid && !std::strcmp(type->valuestring,"sample")) {
            const auto* word=get("word"); const auto* time=get("t_us");
            valid=!unhealthy && result.count<result.planned && recovered_integer(get("i"),UINT32_MAX) &&
                get("i")->valuedouble==result.count && recovered_integer(word,UINT32_MAX) &&
                recovered_integer(time) && time->valuedouble>=last_us &&
                recovered_integer(get("late_us")) && cJSON_IsBool(get("healthy")) &&
                cJSON_GetArraySize(record)==(schema==1?6:8);
            if (valid && schema==2) valid=recovered_integer(get("attempt_i")) &&
                get("attempt_i")->valuedouble>=result.count && recovered_integer(get("missed_slots"));
            if (valid) {
                ++result.count; result.ones+=__builtin_popcount(static_cast<uint32_t>(word->valuedouble));
                last_us=time->valuedouble; unhealthy=cJSON_IsFalse(get("healthy"));
            }
        } else if (valid && !std::strcmp(type->valuestring,"footer")) {
            const auto* reason=get("reason");
            valid=recovered_integer(get("count"),UINT32_MAX) && get("count")->valuedouble==result.count &&
                recovered_integer(get("ones")) && get("ones")->valuedouble==result.ones &&
                cJSON_IsString(reason) && std::strlen(reason->valuestring)<sizeof(result.reason);
            if (valid) valid=!std::strcmp(reason->valuestring,"completed") ||
                !std::strcmp(reason->valuestring,"user_stopped") ||
                !std::strcmp(reason->valuestring,"health_failure") ||
                !std::strcmp(reason->valuestring,"entropy_unavailable");
            // Schema 1 never recorded end_us, attempts, or durable-finalization metadata.
            if (valid && schema==1) valid=cJSON_GetArraySize(record)==4;
            if (valid && schema==2) valid=recovered_integer(get("end_us")) &&
                get("end_us")->valuedouble>=start_us+last_us && recovered_integer(get("attempts")) &&
                get("attempts")->valuedouble>=result.count && cJSON_IsFalse(get("io_failed"));
            if (valid) {
                result.attempts=schema==2?static_cast<uint64_t>(get("attempts")->valuedouble):0;
                valid=std::strcmp(reason->valuestring,"completed") ||
                    (!unhealthy && (color?result.attempts:result.count)==result.planned);
                if (schema==1) valid=valid && (unhealthy==!std::strcmp(reason->valuestring,"health_failure"));
                std::strcpy(result.reason,reason->valuestring); footer=true;
            }
        } else if (valid) {
            valid=schema==2 && (!std::strcmp(type->valuestring,"event") ||
                !std::strcmp(type->valuestring,"color_choice") || (visual && !std::strcmp(type->valuestring,"visual_output")));
        }
        cJSON_Delete(record);
    }
    valid=valid && header && footer && !std::ferror(file);
    std::fclose(file);
    if (valid) recovered=result;
    return valid;
}
void Session::init() {
    esp_vfs_spiffs_conf_t config = {};
    config.base_path="/sessions"; config.partition_label="sessions"; config.max_files=3;
    // Format only an entirely erased partition. Corruption must not erase trials.
    const auto* p=esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, "sessions");
    if (!p) return;
    bool erased=true;
    uint8_t block[256];
    for (size_t offset=0; offset<p->size && erased; offset+=sizeof(block)) {
        if (esp_partition_read(p,offset,block,sizeof(block))!=ESP_OK) return;
        for (uint8_t byte:block) if (byte!=0xff) { erased=false; break; }
    }
    config.format_if_mount_failed=erased;
    ready_=esp_vfs_spiffs_register(&config)==ESP_OK;
    if (!ready_) { ESP_LOGE("session", "Session filesystem unavailable; preserving data"); return; }
    struct stat final_file{}, partial_file{};
    const bool have_final=stat(path,&final_file)==0;
    const bool have_partial=stat(partial_path,&partial_file)==0;
    if(!have_final && !have_partial) return;
    // One owned workspace, reused across both files and all records. Inlining must
    // never put two 4 KiB parsing buffers on the small ESP32 main-task stack.
    std::unique_ptr<char[]> line(new (std::nothrow) char[recovery_line_size]);
    if(!line) {
        io_failed_=true; export_final_path_=have_final;
        std::strcpy(reason_,"recovery_unavailable");
        ESP_LOGE("session", "Recovery workspace unavailable; preserving raw export");
        return;
    }
    const uint32_t final_schema=have_final ? recover_header_schema(path,line.get()) : 0;
    const uint32_t partial_schema=have_partial ? recover_header_schema(partial_path,line.get()) : 0;
    RecoveredSession recovered;
    const bool complete_final=final_schema && recover_terminal_footer(path,final_schema,recovered,line.get());
    if (complete_final) {
        schema_version_=final_schema; committed_=true; export_final_path_=true;
        count_=recovered.count; planned_=recovered.planned; ones_=recovered.ones;
        attempts_=recovered.attempts;
        std::strcpy(id_,recovered.id); std::strcpy(reason_,recovered.reason);
    } else if (final_schema) {
        schema_version_=final_schema; committed_=false; export_final_path_=true;
        std::strcpy(reason_,"retained_incomplete");
    } else if (partial_schema) {
        schema_version_=partial_schema; committed_=false; export_final_path_=false;
        std::strcpy(reason_,"retained_incomplete");
    } else if (have_final || have_partial) {
        schema_version_=0; committed_=false; export_final_path_=have_final;
        std::strcpy(reason_,have_final ? "retained_invalid_header" : "retained_incomplete_header");
    }
}
bool Session::available() const {
    struct stat s;
    return ready_ && (stat(path,&s)==0 || stat(partial_path,&s)==0);
}
bool Session::sync() { return file_ && file_ops_.flush(file_)==0 && file_ops_.sync(fileno(file_))==0; }

bool Session::start(const cJSON* r, const Settings& settings, const char* source, double hue,
                    const HealthState& health, const SessionProvenance& provenance,
                    bool provenance_valid, uint32_t boot_id, uint64_t next_walk_reset_count,bool visual_audit) {
    if (!ready_ || active() || available() || !cJSON_IsObject(r)) return false;
    if(visual_audit && cJSON_HasObjectItem(r,"study"))return false;
    const auto* n=cJSON_GetObjectItemCaseSensitive(r,"samples");
    const auto* label=cJSON_GetObjectItemCaseSensitive(r,"condition");
    const auto* direction=cJSON_GetObjectItemCaseSensitive(r,"direction");
    const auto* protocol=cJSON_GetObjectItemCaseSensitive(r,"protocol");
    const auto* utc=cJSON_GetObjectItemCaseSensitive(r,"client_utc");
    const auto* study_request=cJSON_GetObjectItemCaseSensitive(r,"study");
    const auto* color_request=cJSON_GetObjectItemCaseSensitive(r,"color_outcome");
    if (!cJSON_IsNumber(n) || n->valuedouble<32 || n->valuedouble>4096 || std::floor(n->valuedouble)!=n->valuedouble ||
        !cJSON_IsString(label) || (std::strcmp(label->valuestring,"control") && std::strcmp(label->valuestring,"intention") && std::strcmp(label->valuestring,"baseline")) ||
        !cJSON_IsString(direction) || (std::strcmp(direction->valuestring,"high") && std::strcmp(direction->valuestring,"low")) ||
        !cJSON_IsString(protocol) || !protocol->valuestring[0] || std::strlen(protocol->valuestring)>160 ||
        !cJSON_IsString(utc) || !utc_timestamp(utc->valuestring)) return false;
    color_protocol_=color_request!=nullptr;
    const auto integer_field=[](const cJSON* item,int low,int high) {
        return cJSON_IsNumber(item) && item->valuedouble>=low && item->valuedouble<=high &&
            std::floor(item->valuedouble)==item->valuedouble;
    };
    if ((settings.mode==Mode::ColorOutcome)!=color_protocol_) return false;
    if (color_protocol_) {
        const auto* schema=cJSON_GetObjectItemCaseSensitive(color_request,"schema");
        const auto* blocks=cJSON_GetObjectItemCaseSensitive(color_request,"blocks");
        const auto* words=cJSON_GetObjectItemCaseSensitive(color_request,"words_per_block");
        const auto* target=cJSON_GetObjectItemCaseSensitive(color_request,"target_index");
        const auto* palette=cJSON_GetObjectItemCaseSensitive(color_request,"palette_version");
        const auto* mapping=cJSON_GetObjectItemCaseSensitive(color_request,"mapping");
        const auto* sidedness=cJSON_GetObjectItemCaseSensitive(color_request,"sidedness");
        if (!cJSON_IsObject(color_request) || cJSON_GetArraySize(color_request)!=7 ||
            !cJSON_IsString(schema) || std::strcmp(schema->valuestring,"fixed-eight-way-color-v1") ||
            !integer_field(blocks,1,4096) || !integer_field(words,1,4096) ||
            !integer_field(target,0,7) || !cJSON_IsString(palette) || std::strcmp(palette->valuestring,"open-mind-lamp-palette-v1") ||
            !cJSON_IsString(mapping) || std::strcmp(mapping->valuestring,"word-low-3-bits-v1") ||
            !cJSON_IsString(sidedness) || (std::strcmp(sidedness->valuestring,"greater") &&
                std::strcmp(sidedness->valuestring,"less") && std::strcmp(sidedness->valuestring,"two-sided")) ||
            static_cast<uint64_t>(blocks->valueint)*static_cast<uint64_t>(words->valueint)!=static_cast<uint64_t>(n->valueint)) return false;
        color_blocks_=blocks->valueint; color_words_per_block_=words->valueint; color_target_=target->valueint;
        std::snprintf(color_sidedness_,sizeof(color_sidedness_),"%s",sidedness->valuestring);
    } else { color_blocks_=color_words_per_block_=color_target_=0; std::strcpy(color_sidedness_,"none"); }
    if (color_protocol_!=(settings.mode==Mode::ColorOutcome)) return false;
    const bool locked_study=study_request!=nullptr;
    const char* study_id=nullptr; const char* plan_sha=nullptr;
    const char* allocation_id=nullptr; const char* allocation_sha=nullptr; const char* study_status="exploratory_unplanned";
    if (locked_study) {
        const auto* status=cJSON_GetObjectItemCaseSensitive(study_request,"status");
        const auto* id=cJSON_GetObjectItemCaseSensitive(study_request,"study_id");
        const auto* plan=cJSON_GetObjectItemCaseSensitive(study_request,"plan_sha256");
        const auto* slot=cJSON_GetObjectItemCaseSensitive(study_request,"allocation_id");
        const auto* allocation=cJSON_GetObjectItemCaseSensitive(study_request,"allocation_sha256");
        if (!cJSON_IsObject(study_request) || cJSON_GetArraySize(study_request)!=5 ||
            !cJSON_IsString(status) || (std::strcmp(status->valuestring,"locked_pilot") && std::strcmp(status->valuestring,"locked_confirmatory")) ||
            !cJSON_IsString(id) || !valid_study_id(id->valuestring) ||
            !cJSON_IsString(plan) || !lower_hex(plan->valuestring,64) ||
            !cJSON_IsString(slot) || !valid_study_id(slot->valuestring) ||
            !cJSON_IsString(allocation) || !lower_hex(allocation->valuestring,64))
            return false;
        study_status=status->valuestring; study_id=id->valuestring; plan_sha=plan->valuestring;
        allocation_id=slot->valuestring; allocation_sha=allocation->valuestring;
    }
    size_t total=0,used=0;
    const uint64_t color_event_reserve=color_protocol_?static_cast<uint64_t>(color_blocks_)*160:0;
    const uint64_t required=static_cast<uint64_t>(n->valueint)*192+color_event_reserve+16384+(visual_audit?65536:0);
    if (esp_spiffs_info("sessions",&total,&used)!=ESP_OK || total<used || total-used<required) {
        io_failed_=true; std::strcpy(reason_,"storage_preflight_failed"); return false;
    }
    count_=0; attempts_=0; ones_=0; integrity_=AcquisitionIntegrity{}; event_sequence_=0;
    visual_audit_=visual_audit;visual_seen_=false;visual_count_=0;
    color_choices_logged_=color_choices_recorded_=color_choices_missed_=color_hits_=0;
    stopping_=false; io_failed_=false; committed_=false; export_final_path_=false; schema_version_=2;
    completion_=DurableCompletion{};
    planned_=n->valueint; start_=esp_timer_get_time();
    std::snprintf(id_,sizeof(id_),"%08" PRIx32 "%08" PRIx32,esp_random(),esp_random());
    cJSON* header=cJSON_CreateObject();
    if(visual_audit_)cJSON_AddStringToObject(header,"visual_policy","output-layer-intervals-v1");
    cJSON_AddStringToObject(header,"type","header");
    cJSON_AddNumberToObject(header,"schema",2);
    cJSON_AddStringToObject(header,"id",id_);
    cJSON_AddStringToObject(header,"firmware",esp_app_get_description()->version);
    cJSON_AddStringToObject(header,"idf",esp_app_get_description()->idf_ver);
    cJSON_AddStringToObject(header,"source",source);
    cJSON_AddStringToObject(header,"entropy_config","Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; 32-bit unmodified SDK RNG words (application output, not direct physical-noise measurements)");
    cJSON_AddStringToObject(header,"algorithm","net-bits-v1-lsb-first");
    cJSON_AddStringToObject(header,"display_algorithm",
        (settings.mode==Mode::WhiteToColor || settings.mode==Mode::Rainbow)
        ? "window-deviation-palette-v2" : settings.mode==Mode::ColorOutcome?"color-modes-v1":"walk-render-v1");
    cJSON_AddStringToObject(header,"display_replay",color_protocol_
        ? "fixed_color_choices_and_raw_bits; complete LED rendering trace not recorded"
        : "raw_bits_only; jitter-dependent LED events are not recorded");
    cJSON_AddStringToObject(header,"condition",label->valuestring);
    cJSON_AddStringToObject(header,"direction",direction->valuestring);
    cJSON_AddStringToObject(header,"protocol",protocol->valuestring);
    cJSON_AddStringToObject(header,"client_utc",utc->valuestring);
    cJSON_AddStringToObject(header,"clock","monotonic microseconds; client UTC is unverified");
    cJSON_AddNumberToObject(header,"planned_samples",planned_);
    if (color_protocol_) cJSON_AddNumberToObject(header,"planned_attempts",planned_);
    else cJSON_AddNullToObject(header,"planned_attempts");
    if (color_protocol_) {
        cJSON* color=cJSON_CreateObject();
        cJSON_AddStringToObject(color,"schema","fixed-eight-way-color-v1");
        cJSON_AddNumberToObject(color,"blocks",color_blocks_);
        cJSON_AddNumberToObject(color,"words_per_block",color_words_per_block_);
        cJSON_AddNumberToObject(color,"target_index",color_target_);
        cJSON_AddStringToObject(color,"palette_version","open-mind-lamp-palette-v1");
        cJSON_AddStringToObject(color,"mapping","word-low-3-bits-v1");
        cJSON_AddStringToObject(color,"sidedness",color_sidedness_);
        cJSON_AddStringToObject(color,"choice_attempt_position","first_attempt_per_block");
        cJSON_AddItemToObject(header,"color_outcome",color);
    } else cJSON_AddNullToObject(header,"color_outcome");
    cJSON_AddNumberToObject(header,"start_us",static_cast<double>(start_));
    cJSON_AddNumberToObject(header,"initial_hue",hue);
    cJSON_AddItemToObject(header,"settings",settings_json(settings));
    if (settings.mode==Mode::WhiteToColor || settings.mode==Mode::Rainbow || settings.mode==Mode::ColorOutcome) {
        cJSON* color_state=cJSON_CreateObject();
        cJSON_AddNumberToObject(color_state,"mode",static_cast<int>(settings.mode));
        cJSON_AddStringToObject(color_state,"palette_version","open-mind-lamp-palette-v1");
        if(settings.mode!=Mode::ColorOutcome)
            cJSON_AddStringToObject(color_state,"algorithm","window-deviation-palette-v2");
        cJSON_AddStringToObject(color_state,"state",settings.mode==Mode::WhiteToColor?"await_color_choice":
            (settings.mode==Mode::Rainbow?"await_random_initial_choice":"await_fixed_scored_choice"));
        cJSON_AddNullToObject(color_state,"palette_index"); cJSON_AddNumberToObject(color_state,"saturation",0);
        cJSON_AddNumberToObject(color_state,"level",0); cJSON_AddNumberToObject(color_state,"words_in_step",0);
        cJSON_AddNumberToObject(color_state,"pending_net",0); cJSON_AddItemToObject(header,"color_mode_initial_state",color_state);
    } else cJSON_AddNullToObject(header,"color_mode_initial_state");
    cJSON* health_state=cJSON_CreateObject();
    cJSON_AddStringToObject(health_state,"algorithm","health-v1-lsb-window-1024-run-64-balance-384-640");
    cJSON_AddNumberToObject(health_state,"words",static_cast<double>(health.words));
    cJSON_AddNumberToObject(health_state,"ones",static_cast<double>(health.ones));
    cJSON_AddNumberToObject(health_state,"run",health.run);
    cJSON_AddNumberToObject(health_state,"window_bits",health.window_bits);
    cJSON_AddNumberToObject(health_state,"window_ones",health.window_ones);
    cJSON_AddBoolToObject(health_state,"last_valid",health.last_valid);
    cJSON_AddBoolToObject(health_state,"last_bit",health.last_bit);
    cJSON_AddBoolToObject(health_state,"failed",health.failed);
    cJSON_AddItemToObject(header,"health_initial_state",health_state);
    cJSON* provenance_json=cJSON_CreateObject();
    cJSON_AddBoolToObject(provenance_json,"complete_at_acquisition",provenance_valid && !provenance.synthetic_data);
    cJSON_AddBoolToObject(provenance_json,"synthetic_data",provenance.synthetic_data);
    cJSON_AddStringToObject(provenance_json,"source_commit",provenance.source_commit);
    cJSON_AddStringToObject(provenance_json,"sdk_commit",provenance.sdk_commit);
    cJSON_AddBoolToObject(provenance_json,"source_dirty",provenance.source_dirty);
    cJSON_AddStringToObject(provenance_json,"firmware_elf_sha256",provenance.firmware_elf_sha256);
    cJSON_AddNumberToObject(provenance_json,"firmware_elf_hash_chars",provenance.firmware_elf_hash_chars);
    cJSON_AddStringToObject(provenance_json,"dependency_lock_sha256",provenance.dependency_sha256);
    cJSON_AddStringToObject(provenance_json,"build_config_sha256",provenance.config_sha256);
    cJSON_AddStringToObject(provenance_json,"device_id",provenance.device_id);
    char boot[9]; std::snprintf(boot,sizeof(boot),"%08" PRIx32,boot_id);
    cJSON_AddStringToObject(provenance_json,"boot_id",boot);
    cJSON_AddStringToObject(provenance_json,"physical_model","Waveshare ESP32-S3-Matrix");
    cJSON_AddStringToObject(provenance_json,"pcb_revision_observed","unmarked");
    cJSON_AddStringToObject(provenance_json,"raw_word_definition","unmodified SDK RNG words returned by application; not direct physical-noise measurements");
    cJSON_AddItemToObject(header,"provenance",provenance_json);
    cJSON* study=cJSON_CreateObject();
    if (provenance.synthetic_data && !locked_study) study_status="synthetic_test";
    cJSON_AddStringToObject(study,"status",study_status);
    if (locked_study) {
        cJSON_AddStringToObject(study,"study_id",study_id); cJSON_AddStringToObject(study,"plan_sha256",plan_sha);
        cJSON_AddStringToObject(study,"allocation_id",allocation_id); cJSON_AddStringToObject(study,"allocation_sha256",allocation_sha);
    } else {
        cJSON_AddNullToObject(study,"study_id"); cJSON_AddNullToObject(study,"plan_sha256");
        cJSON_AddNullToObject(study,"allocation_id"); cJSON_AddNullToObject(study,"allocation_sha256");
    }
    cJSON_AddItemToObject(header,"study",study);
    cJSON* initial=cJSON_CreateObject();
    cJSON_AddNumberToObject(initial,"target_hue",hue); cJSON_AddNumberToObject(initial,"rendered_hue",hue);
    cJSON_AddNumberToObject(initial,"pending_net",0); cJSON_AddNumberToObject(initial,"pending_samples",0);
    cJSON_AddNumberToObject(initial,"window_id",0);
    cJSON_AddItemToObject(header,"walk_initial_state",initial);
    cJSON* reset=cJSON_CreateObject();
    cJSON_AddStringToObject(reset,"reason","trial_start");
    cJSON_AddNumberToObject(reset,"reset_count",static_cast<double>(next_walk_reset_count));
    char reset_boot[9]; std::snprintf(reset_boot,sizeof(reset_boot),"%08" PRIx32,boot_id);
    cJSON_AddStringToObject(reset,"boot_id",reset_boot);
    cJSON_AddItemToObject(header,"walk_reset",reset);
    char* text=cJSON_PrintUnformatted(header);
    file_=file_ops_.open(partial_path,"wx");
    const bool header_written=text && file_ && write_line(text);
    const bool header_synced=header_written && sync();
    completion_.begin(file_!=nullptr,header_written,header_synced);
    const bool ok=completion_.writing();
    cJSON_free(text); cJSON_Delete(header);
    if (!ok) {
        io_failed_=true;
        if(file_ && file_ops_.close(file_)!=0) io_failed_=true;
        file_=nullptr; schema_version_=0; committed_=false; export_final_path_=false;
        std::strcpy(reason_,"storage_error"); return false;
    }
    std::strcpy(reason_,"running"); return true;
}

void Session::visual_output(const OutputAudit& output,int64_t now,bool transmitted) {
    if(!active() || !visual_audit_ || (visual_seen_ && same_audit(last_visual_,output) && transmitted))return;
    if(visual_count_>=64) {completion_.write_result(false);io_failed_=true;stop("storage_error");return;}
    auto* record=output_audit_json(output);
    if(record) {
        cJSON_AddStringToObject(record,"type","visual_output");cJSON_AddNumberToObject(record,"seq",visual_count_);
        cJSON_AddNumberToObject(record,"t_us",now-start_);cJSON_AddBoolToObject(record,"transmitted",transmitted);
    }
    char* text=record && cJSON_GetArraySize(record)==18?cJSON_PrintUnformatted(record):nullptr;cJSON_Delete(record);
    const bool ok=text && std::strlen(text)<1024 && write_line(text) && sync();
    cJSON_free(text);
    if(!ok){completion_.write_result(false);io_failed_=true;stop("storage_error");return;}
    ++visual_count_;visual_seen_=true;last_visual_=output;
}
bool Session::event(const char* kind, int64_t now, uint64_t missed, int64_t attempt_index) {
    if (!file_ || io_failed_) return false;
    char record[256], attempt[24];
    if (attempt_index<0) std::strcpy(attempt,"null");
    else std::snprintf(attempt,sizeof(attempt),"%" PRId64,attempt_index);
    const int length=std::snprintf(record,sizeof(record),
        "{\"type\":\"event\",\"seq\":%" PRIu32 ",\"kind\":\"%s\",\"t_us\":%" PRId64 ",\"attempt_i\":%s,\"rejected_reads\":%" PRIu64 ",\"missed_slots\":%" PRIu64 "}",
        event_sequence_,kind,now-start_,attempt,integrity_.rejected_reads,integrity_.missed_slots+missed);
    const bool written=length>=0 && static_cast<size_t>(length)<sizeof(record) && write_line(record);
    completion_.write_result(written);
    const bool synced=written && sync(); completion_.sync_result(synced);
    if (!written || !synced) {
        io_failed_=true; stop("storage_error"); return false;
    }
    ++event_sequence_; integrity_.add_missed(missed); return true;
}
void Session::rejected_read(int64_t now, uint64_t missed) {
    if (!file_) return;
    const auto attempt=attempts_++;
    integrity_.reject(missed);
    event("acquisition_rejected",now,0,static_cast<int64_t>(attempt));
    if (color_protocol_ && attempt%color_words_per_block_==0 && file_)
        color_choice(static_cast<uint32_t>(attempt/color_words_per_block_),attempt,now,-1,"acquisition_rejected");
    if (color_protocol_ && attempts_>=planned_ && file_) stop("completed");
}
void Session::source_unready(int64_t now) {
    if (!file_) return;
    integrity_.source_unready();
    event("source_unready",now,0);
}
bool Session::scored_color_attempt() const {
    return color_protocol_ && attempts_<planned_ && attempts_%color_words_per_block_==0;
}
bool Session::color_choice(uint32_t block,uint64_t attempt,int64_t now,int index,const char* reason) {
    if (!file_ || !color_protocol_ || block!=color_choices_logged_ || block>=color_blocks_) return false;
    const bool recorded=index>=0;
    if (recorded) { ++color_choices_recorded_; if (static_cast<uint32_t>(index)==color_target_) ++color_hits_; }
    else ++color_choices_missed_;
    char record[256];
    int length;
    if (recorded) {
        length=std::snprintf(record,sizeof(record),
            "{\"type\":\"color_choice\",\"seq\":%" PRIu32 ",\"block\":%" PRIu32 ",\"attempt_i\":%" PRIu64 ",\"t_us\":%" PRId64 ",\"status\":\"recorded\",\"color_index\":%d,\"hit\":%s,\"reason\":null}",
            event_sequence_,block,attempt,now-start_,index,static_cast<uint32_t>(index)==color_target_?"true":"false");
    } else {
        length=std::snprintf(record,sizeof(record),
            "{\"type\":\"color_choice\",\"seq\":%" PRIu32 ",\"block\":%" PRIu32 ",\"attempt_i\":%" PRIu64 ",\"t_us\":%" PRId64 ",\"status\":\"missed\",\"color_index\":null,\"hit\":null,\"reason\":\"%s\"}",
            event_sequence_,block,attempt,now-start_,reason?reason:"session_interrupted");
    }
    const bool written=length>=0 && static_cast<size_t>(length)<sizeof(record) && completion_.writing() && write_line(record);
    completion_.write_result(written);
    const bool synced=written && sync(); completion_.sync_result(synced);
    if (!written || !synced) {
        io_failed_=true;
        if (!stopping_) stop("storage_error");
        return false;
    }
    ++event_sequence_; ++color_choices_logged_; return true;
}
bool Session::finish_missing_color_choices(int64_t now,const char* reason) {
    while (color_protocol_ && color_choices_logged_<color_blocks_) {
        const uint32_t block=color_choices_logged_;
        if (!color_choice(block,static_cast<uint64_t>(block)*color_words_per_block_,now,-1,reason)) return false;
    }
    return true;
}
int Session::sample(uint32_t word, int64_t now, uint64_t late, bool healthy, uint64_t missed) {
    if (!file_ || io_failed_) return -1;
    const bool scored_attempt=scored_color_attempt();
    const auto attempt=attempts_++;
    if (integrity_.recovery_pending) {
        if (!event("acquisition_recovered",now,0,static_cast<int64_t>(attempt))) return -1;
        integrity_.recovery_recorded();
    }
    integrity_.add_missed(missed);
    int color_index=-1;
    if (scored_attempt) {
        color_index=static_cast<int>(unbiased_palette_index(word));
        if (!color_choice(static_cast<uint32_t>(attempt/color_words_per_block_),attempt,now,color_index,nullptr)) return -1;
    }
    char record[256];
    const int length=std::snprintf(record,sizeof(record),
        "{\"type\":\"sample\",\"i\":%" PRIu32 ",\"attempt_i\":%" PRIu64 ",\"t_us\":%" PRId64 ",\"word\":%" PRIu32 ",\"late_us\":%" PRIu64 ",\"missed_slots\":%" PRIu64 ",\"healthy\":%s}",
        count_,attempt,now-start_,word,late,missed,healthy?"true":"false");
    const bool written=length>=0 && static_cast<size_t>(length)<sizeof(record) && write_line(record);
    completion_.write_result(written);
    if (!written) {
        io_failed_=true; stop("storage_error"); return -1;
    }
    ++count_; ones_+=__builtin_popcount(word);
    if (count_%32==0) {
        const bool synced=sync(); completion_.sync_result(synced);
        if (!synced) { io_failed_=true; stop("storage_error"); return -1; }
    }
    if (!healthy) stop("health_failure");
    else if ((color_protocol_ && attempts_>=planned_) || (!color_protocol_ && count_>=planned_)) stop("completed");
    return color_index;
}
void Session::stop(const char* reason) {
    if (!file_ || stopping_) return;
    stopping_=true;
    std::snprintf(reason_,sizeof(reason_),"%s",reason);
    const int64_t end_us=esp_timer_get_time();
    if (!finish_missing_color_choices(end_us,"session_interrupted")) io_failed_=true;
    const uint32_t choices_scheduled=color_protocol_?color_blocks_:0;
    const char* outcome_status=!color_protocol_?"not_configured":
        (attempts_>=planned_?"scheduled_attempt_budget_reached":"interrupted_before_budget");
    char record[512];
    const int length=std::snprintf(record,sizeof(record),
        "{\"type\":\"footer\",\"count\":%" PRIu32 ",\"ones\":%" PRIu64 ",\"reason\":\"%s\",\"end_us\":%" PRId64 ",\"attempts\":%" PRIu64 ",\"rejected_reads\":%" PRIu64 ",\"missed_slots\":%" PRIu64 ",\"acquisition_fault\":%s,\"acquisition_recovered\":%s,\"io_failed\":%s,\"color_choices_scheduled\":%" PRIu32 ",\"color_choices_recorded\":%" PRIu32 ",\"color_choices_missed\":%" PRIu32 ",\"color_hits\":%" PRIu32 ",\"color_outcome_status\":\"%s\"}",
        count_,ones_,reason_,end_us,attempts_,integrity_.rejected_reads,integrity_.missed_slots,
        integrity_.fault?"true":"false",integrity_.recovered?"true":"false",io_failed_?"true":"false",
        choices_scheduled,color_choices_recorded_,color_choices_missed_,color_hits_,outcome_status);
    const bool footer_written=length>=0 && static_cast<size_t>(length)<sizeof(record) && write_line(record);
    completion_.write_result(footer_written);
    const bool footer_synced=footer_written && sync(); completion_.sync_result(footer_synced);
    const bool closed=file_ops_.close(file_)==0;
    if (!closed) completion_.write_result(false);
    file_=nullptr;
    bool renamed=false;
    if (closed && completion_.writing()) {
        struct stat existing{};
        renamed=stat(path,&existing)!=0 && file_ops_.rename_file(partial_path,path)==0;
    }
    committed_=completion_.finish(footer_written,footer_synced,closed,renamed);
    export_final_path_=committed_;
    io_failed_=!committed_;
    if (io_failed_) std::strcpy(reason_,"storage_error");
    stopping_=false;
}
bool Session::clear() {
    if (!ready_ || active()) return false;
    bool ok=true;
    struct stat s;
    if (stat(path,&s)==0 && file_ops_.remove_file(path)!=0) ok=false;
    if (stat(partial_path,&s)==0 && file_ops_.remove_file(partial_path)!=0) ok=false;
    if (ok) {
        committed_=false; export_final_path_=false; schema_version_=0; io_failed_=false; count_=planned_=event_sequence_=0; attempts_=0;
        ones_=0; integrity_=AcquisitionIntegrity{};
        completion_=DurableCompletion{};
        std::strcpy(id_,""); std::strcpy(reason_,"none");
    }
    return ok;
}
cJSON* Session::status() const {
    cJSON* j=cJSON_CreateObject();
    cJSON_AddBoolToObject(j,"active",active()); cJSON_AddBoolToObject(j,"available",available());
    cJSON_AddBoolToObject(j,"committed",committed_);
    cJSON_AddBoolToObject(j,"header_valid",schema_version_==1 || schema_version_==2);
    cJSON_AddBoolToObject(j,"storage_ready",ready_); cJSON_AddBoolToObject(j,"io_failed",io_failed_);
    cJSON_AddBoolToObject(j,"acquisition_fault",integrity_.fault);
    cJSON_AddBoolToObject(j,"acquisition_recovered",integrity_.recovered);
    cJSON_AddNumberToObject(j,"rejected_reads",static_cast<double>(integrity_.rejected_reads));
    cJSON_AddNumberToObject(j,"missed_slots",static_cast<double>(integrity_.missed_slots));
    cJSON_AddNumberToObject(j,"schema",schema_version_);
    cJSON_AddStringToObject(j,"id",id_); cJSON_AddStringToObject(j,"reason",reason_);
    cJSON_AddNumberToObject(j,"count",count_); cJSON_AddNumberToObject(j,"planned",planned_);
    cJSON_AddNumberToObject(j,"ones",static_cast<double>(ones_));
    cJSON_AddNumberToObject(j,"attempts",static_cast<double>(attempts_));
    cJSON_AddBoolToObject(j,"color_outcome",color_protocol_);
    cJSON_AddNumberToObject(j,"color_choices_scheduled",color_protocol_?color_blocks_:0);
    cJSON_AddNumberToObject(j,"color_choices_recorded",color_choices_recorded_);
    cJSON_AddNumberToObject(j,"color_choices_missed",color_choices_missed_);
    cJSON_AddNumberToObject(j,"color_hits",color_hits_);
    cJSON_AddNumberToObject(j,"color_target_index",color_protocol_?color_target_:-1);
    cJSON_AddStringToObject(j,"color_sidedness",color_protocol_?color_sidedness_:"none");
    return j;
}
}
