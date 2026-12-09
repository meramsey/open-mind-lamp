#include "../main/duo/protocol.hpp"
#include <array>
#include <cassert>
#include <cstdint>
using namespace oml;

// Host transport double: models bounded ESP-NOW callback delivery separately
// from the sender's MAC-send completion. Application acceptance only occurs
// when a queued frame reaches the production DuoReceiver.
class LinkDouble {
    std::array<DuoMessage,8> queue_{};
    size_t read_=0,write_=0,count_=0;
public:
    uint64_t dropped=0,send_completions=0;
    bool enqueue(const DuoMessage& frame) {
        if(count_==queue_.size()) { ++dropped; return false; }
        queue_[write_]=frame; write_=(write_+1)%queue_.size(); ++count_;
        return true;
    }
    bool deliver(const uint8_t* peer,DuoReceiver& receiver,uint64_t now,
                 DuoFreshness* result=nullptr) {
        if(!count_) return false;
        const auto frame=queue_[read_]; read_=(read_+1)%queue_.size(); --count_;
        if(result) *result=receiver.accept(peer,frame,true,now);
        return true;
    }
    size_t size() const { return count_; }
    bool drop_one() {
        if(!count_) return false;
        read_=(read_+1)%queue_.size(); --count_; ++dropped; return true;
    }
    void send_callback_complete() { ++send_completions; }
};

int main() {
    const uint8_t peer[6]={2,3,4,5,6,7},wrong[6]={2,3,4,5,6,8};
    const uint8_t id[8]={1,1,2,3,5,8,13,21};
    DuoSequence sender; sender.begin(0x11223344);
    DuoReceiver receiver; receiver.pair(peer,id); LinkDouble radio;

    auto first=sender.make(DuoKind::Heartbeat,0,10,5,100,id);
    assert(sizeof(first)==72 && first.version==2);
    assert(receiver.accept(wrong,first,true,1000)==DuoFreshness::WrongPeer);
    assert(receiver.accept(peer,first,false,1000)==DuoFreshness::BadAuthentication);
    auto bad_version=first; bad_version.version=1;
    assert(receiver.accept(peer,bad_version,true,1000)==DuoFreshness::WrongVersion);
    auto bad_role=first; bad_role.role=static_cast<uint8_t>(DuoRole::DetailsDisplay);
    assert(receiver.accept(peer,bad_role,true,1000)==DuoFreshness::Invalid);
    auto bad_identity=first; bad_identity.peer_id[0]^=1;
    assert(receiver.accept(peer,bad_identity,true,1000)==DuoFreshness::Invalid);
    assert(receiver.accept(peer,first,true,1000)==DuoFreshness::Accepted);
    assert(receiver.fresh(1000) && receiver.last_sequence()==1);
    assert(receiver.accept(peer,first,true,1100)==DuoFreshness::Duplicate);
    assert(receiver.last_received_us()==1000); // duplicate cannot make stale data fresh

    // A session sequence is global within the boot, never reset to one.
    assert(sender.begin_session(10));
    const auto session10=sender.make(DuoKind::Session,1,100,10,200,id);
    assert(session10.sequence==2 && session10.session_epoch==1);
    assert(receiver.accept(peer,session10,true,1200)==DuoFreshness::Accepted);
    assert(receiver.session_id()==10 && receiver.session_epoch()==1);
    const auto inactive10=sender.make(DuoKind::Heartbeat,0,120,11,300,id);
    assert(receiver.accept(peer,inactive10,true,1300)==DuoFreshness::Accepted);
    assert(!receiver.flags() && receiver.kind()==static_cast<uint8_t>(DuoKind::Heartbeat));

    // Drop session 20's first active message and overflow the bounded callback
    // queue at the boundary. A later same-epoch update must recover directly.
    assert(sender.begin_session(20));
    const auto lost_start=sender.make(DuoKind::Session,1,1,0,400,id);
    assert(lost_start.sequence==4 && lost_start.session_epoch==2);
    for(unsigned i=0;i<8;++i) assert(radio.enqueue(inactive10));
    assert(!radio.enqueue(lost_start) && radio.dropped==1);
    uint64_t receive_now=1400; DuoFreshness queued_result{};
    while(radio.deliver(peer,receiver,receive_now++,&queued_result))
        assert(queued_result==DuoFreshness::Duplicate);
    const auto recovered=sender.make(DuoKind::Session,1,3,1,500,id);
    assert(recovered.sequence==5 && recovered.session_epoch==2);
    assert(receiver.accept(peer,recovered,true,2000)==DuoFreshness::Gap);
    assert(receiver.session_id()==20 && receiver.sample_count()==3 && receiver.flags()==1);
    const auto inactive20=sender.make(DuoKind::Heartbeat,0,4,2,600,id);
    assert(receiver.accept(peer,inactive20,true,2100)==DuoFreshness::Accepted);
    assert(receiver.session_id()==20 && receiver.flags()==0 && receiver.fresh(2100));

    // A delayed old start is rejected by the boot-global sequence. Even a
    // synthetic high sequence cannot move the session epoch backwards.
    assert(receiver.accept(peer,session10,true,2200)==DuoFreshness::OutOfOrder);
    auto forged_old_epoch=recovered; forged_old_epoch.sequence=15;
    forged_old_epoch.session_epoch=1; forged_old_epoch.session_id=10;
    forged_old_epoch.monotonic_us=700;
    assert(receiver.accept(peer,forged_old_epoch,true,2200)==DuoFreshness::WrongSession);
    assert(receiver.session_id()==20 && receiver.last_received_us()==2100);

    // Retransmitting a frame after a positive ESP-NOW send callback does not
    // duplicate an application update; duplicate sequence rejection is stable.
    const auto retry_frame=sender.make(DuoKind::Heartbeat,0,5,2,800,id);
    assert(radio.enqueue(retry_frame)); radio.send_callback_complete();
    assert(receiver.last_sequence()==6); // transport completion is not app acceptance
    assert(radio.drop_one()); // successful transport completion, packet lost before app delivery
    assert(radio.enqueue(retry_frame)); radio.send_callback_complete(); // retry the same sequence
    DuoFreshness delivered{}; assert(radio.deliver(peer,receiver,2300,&delivered));
    assert(delivered==DuoFreshness::Accepted && radio.send_completions==2);
    assert(radio.enqueue(retry_frame)); // delayed original arrives after the retry
    assert(radio.deliver(peer,receiver,2350,&delivered));
    assert(delivered==DuoFreshness::Duplicate && receiver.last_received_us()==2300);

    // Stale timeout and a real sender reboot. New boot sequence can recover
    // from a missed first packet; the retired boot cannot roll state back.
    assert(!receiver.fresh(3'002'301));
    DuoSequence rebooted_sender; rebooted_sender.begin(0x55667788);
    const auto reboot_frame=rebooted_sender.make(DuoKind::Heartbeat,0,1,0,50,id);
    assert(receiver.accept(peer,reboot_frame,true,3'003'000)==DuoFreshness::Accepted);
    assert(receiver.boot_id()==0x55667788 && receiver.last_sequence()==1);
    assert(receiver.accept(peer,retry_frame,true,3'004'000)==DuoFreshness::WrongBoot);
    assert(receiver.boot_id()==0x55667788);

    // Joining mid-session starts from the first observed state, then continues
    // with the same epoch/identity; all receiver state remains fixed-size.
    DuoReceiver joining; joining.pair(peer,id);
    assert(joining.accept(peer,recovered,true,5000)==DuoFreshness::Gap);
    assert(joining.session_id()==20 && joining.session_epoch()==2);
    auto next_join_update=recovered; next_join_update.sequence++;
    next_join_update.monotonic_us++;
    assert(joining.accept(peer,next_join_update,true,5100)==DuoFreshness::Accepted);
    const size_t fixed_state=sizeof(joining);
    DuoSequence long_sender; long_sender.begin(0x99aabbcc);
    uint64_t time=1;
    for(uint64_t i=0;i<100000;++i) {
        auto message=long_sender.make(DuoKind::Heartbeat,0,static_cast<uint32_t>(i),0,++time,id);
        const auto result=receiver.accept(peer,message,true,3'005'000+i);
        assert(result==DuoFreshness::Accepted);
    }
    assert(sizeof(joining)==fixed_state && receiver.last_sequence()==100000);
    receiver.unpair();
    assert(!receiver.fresh(4'000'000));
    assert(receiver.accept(peer,reboot_frame,true,4'000'000)==DuoFreshness::WrongPeer);
    return 0;
}
