#pragma once
#include <cstdio>
#include "storage/settings.hpp"
#include "experiments/provenance.hpp"
#include "experiments/completion.hpp"
#include "lighting/smart_light.hpp"
namespace oml {
#ifndef OML_SESSION_BASE
#define OML_SESSION_BASE "/sessions"
#endif
struct SessionFileOps {
    FILE* (*open)(const char*,const char*);
    size_t (*write)(const void*,size_t,size_t,FILE*);
    int (*put_character)(int,FILE*);
    int (*flush)(FILE*);
    int (*sync)(int);
    int (*close)(FILE*);
    int (*rename_file)(const char*,const char*);
    int (*remove_file)(const char*);
};
class Session {
    SessionFileOps file_ops_;
    FILE* file_ = nullptr;
    DurableCompletion completion_;
    bool ready_ = false, io_failed_ = false;
    bool committed_ = false, export_final_path_ = false, color_protocol_ = false, stopping_ = false;
    uint32_t count_ = 0, planned_ = 0, event_sequence_ = 0, schema_version_ = 0;
    uint32_t color_blocks_=0,color_words_per_block_=0,color_target_=0;
    uint32_t color_choices_logged_=0,color_choices_recorded_=0,color_choices_missed_=0,color_hits_=0;
    char color_sidedness_[16]="none";
    uint64_t attempts_ = 0, ones_ = 0;
    AcquisitionIntegrity integrity_;
    int64_t start_ = 0;
    char id_[33] = {};
    char reason_[32] = "none";
    bool visual_audit_=false,visual_seen_=false;
    uint32_t visual_count_=0;
    OutputAudit last_visual_;
    bool sync();
    bool write_line(const char* text);
    bool event(const char* kind, int64_t now, uint64_t missed, int64_t attempt_index=-1);
    bool color_choice(uint32_t block,uint64_t attempt,int64_t now,int index,const char* reason);
    bool finish_missing_color_choices(int64_t now,const char* reason);
public:
    Session();
    explicit Session(const SessionFileOps& ops): file_ops_(ops) {}
    void init();
    bool start(const cJSON* request, const Settings&, const char* source, double starting_hue,
               const HealthState&, const SessionProvenance&, bool provenance_valid, uint32_t boot_id,
                uint64_t next_walk_reset_count=0,bool visual_audit=false);
    bool visual_audited() const {return visual_audit_;}
    void visual_output(const OutputAudit&,int64_t now,bool transmitted);
    void rejected_read(int64_t now, uint64_t missed_slots);
    void source_unready(int64_t now);
    int sample(uint32_t word, int64_t now, uint64_t late_us, bool healthy, uint64_t missed_slots=0);
    bool scored_color_attempt() const;
    bool color_protocol() const { return color_protocol_; }
    const char* id() const { return id_; }
    void stop(const char* reason);
    bool clear();
    bool active() const { return file_ != nullptr; }
    bool available() const;
    bool committed() const { return committed_; }
    uint32_t schema_version() const { return schema_version_; }
    const char* export_path() const { return export_final_path_ ? path : partial_path; }
    const char* export_finalization_marker() const {
        return schema_version_==2 && committed_
            ? "{\"type\":\"finalization\",\"state\":\"committed\",\"algorithm\":\"close-then-rename-v1\"}\n"
            : nullptr;
    }
    cJSON* status() const;
    static constexpr const char* path = OML_SESSION_BASE "/trial.ndjson";
    static constexpr const char* partial_path = OML_SESSION_BASE "/trial.ndjson.part";
};
}
