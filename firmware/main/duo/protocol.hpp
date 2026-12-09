#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace oml {
enum class DuoRole : uint8_t { Disabled=0, MeasurementLight=1, DetailsDisplay=2 };
enum class DuoKind : uint8_t { Heartbeat=1, Session=2, Outcome=3 };
enum class DuoFreshness : uint8_t { Accepted, Duplicate, OutOfOrder, WrongPeer, WrongVersion,
                                    WrongBoot, WrongSession, BadAuthentication, Invalid, Gap };

// Fixed-size wire frame: no allocations, implicit padding or unbounded peer data.
// v2 uses a boot-global sequence plus a monotonic per-boot session epoch.
// HMAC-SHA256 covers all bytes before `mac`; truncate to 16 bytes on the wire.
struct DuoMessage {
    uint8_t version=2, role=0, kind=0, flags=0;
    uint8_t peer_id[8]{};
    uint32_t boot_id=0;
    uint32_t session_epoch=0, reserved=0;
    uint64_t session_id=0, sequence=0;
    uint64_t monotonic_us=0;
    uint32_t sample_count=0, outcome_value=0;
    uint8_t mac[16]{};
};
static_assert(sizeof(DuoMessage)==72,"Duo v2 wire frame must remain exactly 72 bytes");
static_assert(offsetof(DuoMessage,session_id)==24,"Duo v2 explicit reserved word changed");
static_assert(offsetof(DuoMessage,mac)==56,"Duo v2 HMAC coverage boundary changed");
#if !defined(__BYTE_ORDER__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "Duo v2 wire representation is little-endian"
#endif

class DuoReceiver {
    uint8_t peer_[6]{};
    uint8_t peer_id_[8]{};
    static constexpr size_t retired_boot_capacity=8;
    uint32_t retired_boots_[retired_boot_capacity]{};
    size_t retired_boot_cursor_=0,retired_boot_count_=0;
    uint32_t boot_=0,session_epoch_=0;
    uint64_t session_=0, sequence_=0, last_received_us_=0, last_message_us_=0;
    uint32_t sample_count_=0,outcome_value_=0;
    uint8_t kind_=0,flags_=0;
    bool paired_=false, boot_seen_=false, session_seen_=false, sequence_seen_=false;
public:
    void pair(const uint8_t peer[6],const uint8_t id[8]) {
        std::memcpy(peer_,peer,6); std::memcpy(peer_id_,id,8);
        paired_=true; boot_seen_=session_seen_=sequence_seen_=false;
        retired_boot_cursor_=retired_boot_count_=0;
    }
    void unpair() {
        paired_=false; boot_seen_=session_seen_=sequence_seen_=false;
        retired_boot_cursor_=retired_boot_count_=0;
    }
    DuoFreshness accept(const uint8_t source[6],const DuoMessage& message,
                        bool mac_valid,uint64_t now_us) {
        if (!paired_) return DuoFreshness::WrongPeer;
        if (std::memcmp(peer_,source,6)!=0) return DuoFreshness::WrongPeer;
        if (!mac_valid) return DuoFreshness::BadAuthentication;
        if (message.version!=2) return DuoFreshness::WrongVersion;
        if (message.role!=static_cast<uint8_t>(DuoRole::MeasurementLight) ||
            message.kind<static_cast<uint8_t>(DuoKind::Heartbeat) ||
            message.kind>static_cast<uint8_t>(DuoKind::Outcome) ||
            std::memcmp(peer_id_,message.peer_id,8)!=0 || message.reserved!=0 || message.sequence==0 ||
            message.monotonic_us==0) return DuoFreshness::Invalid;
        if(!boot_seen_) { boot_=message.boot_id; boot_seen_=true; }
        if (boot_seen_ && message.boot_id!=boot_) {
            for(size_t i=0;i<retired_boot_count_;++i)
                if(retired_boots_[i]==message.boot_id) return DuoFreshness::WrongBoot;
            retired_boots_[retired_boot_cursor_]=boot_;
            retired_boot_cursor_=(retired_boot_cursor_+1)%retired_boot_capacity;
            if(retired_boot_count_<retired_boot_capacity) ++retired_boot_count_;
            boot_=message.boot_id; sequence_seen_=false; session_seen_=false; last_message_us_=0;
        }
        // Sequence is monotonic for the entire sender boot, not reset at sessions.
        if (sequence_seen_ && message.sequence==sequence_) return DuoFreshness::Duplicate;
        if (sequence_seen_ && message.sequence<sequence_) return DuoFreshness::OutOfOrder;
        if(session_seen_) {
            if(message.session_epoch<session_epoch_) return DuoFreshness::WrongSession;
            if(message.session_epoch==session_epoch_ && message.session_id!=session_)
                return DuoFreshness::WrongSession;
        }
        // Any later authenticated frame can establish a newer session epoch.
        // This recovers if the boundary packet itself was dropped, while the
        // boot-global sequence and monotonic epoch prevent delayed old starts.
        if(!session_seen_ || message.session_epoch>session_epoch_) {
            session_epoch_=message.session_epoch; session_=message.session_id;
            session_seen_=true;
        }
        if(sequence_seen_ && message.monotonic_us<=last_message_us_) return DuoFreshness::Invalid;
        const bool gap=(!sequence_seen_ && message.sequence>1) ||
            (sequence_seen_ && message.sequence>sequence_+1);
        sequence_=message.sequence; sequence_seen_=true; last_received_us_=now_us;
        last_message_us_=message.monotonic_us;
        sample_count_=message.sample_count; outcome_value_=message.outcome_value;
        kind_=message.kind; flags_=message.flags;
        return gap?DuoFreshness::Gap:DuoFreshness::Accepted;
    }
    bool paired() const { return paired_; }
    bool fresh(uint64_t now_us,uint64_t timeout_us=3000000) const {
        return paired_ && sequence_seen_ && now_us>=last_received_us_ &&
            now_us-last_received_us_<=timeout_us;
    }
    uint64_t last_sequence() const { return sequence_; }
    uint32_t boot_id() const { return boot_; }
    uint64_t session_id() const { return session_; }
    uint32_t session_epoch() const { return session_epoch_; }
    uint32_t sample_count() const { return sample_count_; }
    uint32_t outcome_value() const { return outcome_value_; }
    uint8_t kind() const { return kind_; }
    uint8_t flags() const { return flags_; }
    uint64_t last_received_us() const { return last_received_us_; }
};

class DuoSequence {
    uint64_t next_=1, session_=0;
    uint32_t boot_=0,session_epoch_=0;
public:
    void begin(uint32_t boot) { boot_=boot; session_=0; session_epoch_=0; next_=1; }
    bool begin_session(uint64_t session) {
        if(session_epoch_==UINT32_MAX) return false;
        session_=session; ++session_epoch_; return true;
    }
    DuoMessage make(DuoKind kind,uint8_t flags,uint32_t samples,uint32_t outcome,
                    uint64_t monotonic_us,const uint8_t peer_id[8]) {
        DuoMessage message; message.role=static_cast<uint8_t>(DuoRole::MeasurementLight);
        message.kind=static_cast<uint8_t>(kind); message.flags=flags;
        std::memcpy(message.peer_id,peer_id,8); message.boot_id=boot_;
        message.session_id=session_; message.session_epoch=session_epoch_;
        message.sequence=next_++;
        message.monotonic_us=monotonic_us; message.sample_count=samples;
        message.outcome_value=outcome; return message;
    }
};
}
