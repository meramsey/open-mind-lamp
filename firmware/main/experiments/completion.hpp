#pragma once
#include <cstdint>
namespace oml {
class AcquisitionIntegrity {
public:
    uint64_t rejected_reads=0, missed_slots=0;
    bool fault=false, recovered=false, recovery_pending=false;
    void reject(uint64_t missed) {
        ++rejected_reads; missed_slots+=missed; fault=true; recovery_pending=true;
    }
    void source_unready() { fault=true; recovery_pending=true; }
    void add_missed(uint64_t missed) { missed_slots+=missed; }
    void recovery_recorded() { recovered=true; recovery_pending=false; }
    bool fixed_n_integrity() const { return !fault; }
};

class DurableCompletion {
    enum class State { Fresh, Writing, Failed, Committed };
    State state_=State::Fresh;
public:
    void begin(bool opened, bool header_written, bool header_synced) {
        state_=(opened && header_written && header_synced) ? State::Writing : State::Failed;
    }
    void write_result(bool complete_write) {
        if (state_==State::Writing && !complete_write) state_=State::Failed;
    }
    void sync_result(bool synced) {
        if (state_==State::Writing && !synced) state_=State::Failed;
    }
    bool finish(bool footer_written, bool footer_synced, bool closed, bool renamed) {
        if (state_!=State::Writing || !footer_written || !footer_synced || !closed || !renamed) {
            state_=State::Failed;
            return false;
        }
        state_=State::Committed;
        return true;
    }
    bool writing() const { return state_==State::Writing; }
    bool committed() const { return state_==State::Committed; }
    bool uncertain() const { return state_!=State::Committed; }
};
}
