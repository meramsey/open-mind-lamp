#include "../main/duo/protocol.hpp"
#include <cassert>
#include <cstdint>
using namespace oml;

int main() {
    const uint8_t peer[6]={2,3,4,5,6,7}, wrong[6]={2,3,4,5,6,8};
    const uint8_t id[8]={1,1,2,3,5,8,13,21};
    DuoSequence sender; sender.begin(0x11223344,0x0102030405060708ULL);
    DuoReceiver receiver; receiver.pair(peer,id);
    auto heartbeat=sender.make(DuoKind::Heartbeat,0,0,0,100,id);
    assert(sizeof(heartbeat)==64);
    assert(receiver.accept(wrong,heartbeat,true,1000)==DuoFreshness::WrongPeer);
    assert(receiver.accept(peer,heartbeat,false,1000)==DuoFreshness::BadAuthentication);
    auto incompatible=heartbeat; incompatible.version=2;
    assert(receiver.accept(peer,incompatible,true,1000)==DuoFreshness::WrongVersion);
    auto wrong_role=heartbeat; wrong_role.role=static_cast<uint8_t>(DuoRole::DetailsDisplay);
    assert(receiver.accept(peer,wrong_role,true,1000)==DuoFreshness::Invalid);
    auto wrong_id=heartbeat; wrong_id.peer_id[0]^=1;
    assert(receiver.accept(peer,wrong_id,true,1000)==DuoFreshness::Invalid);
    assert(receiver.accept(peer,heartbeat,true,1000)==DuoFreshness::Accepted);
    assert(receiver.fresh(1000));
    assert(receiver.accept(peer,heartbeat,true,1001)==DuoFreshness::Duplicate);
    assert(receiver.last_received_us()==1000);
    auto invalid=heartbeat; invalid.sequence=0;
    assert(receiver.accept(peer,invalid,true,1001)==DuoFreshness::Invalid);
    auto newer=sender.make(DuoKind::Session,1,64,7,200,id);
    assert(receiver.accept(peer,newer,true,1100)==DuoFreshness::Accepted);
    assert(receiver.last_sequence()==2 && receiver.session_id()==newer.session_id);
    assert(receiver.accept(peer,heartbeat,true,1200)==DuoFreshness::OutOfOrder);
    auto new_boot=newer; new_boot.boot_id++;
    assert(receiver.accept(peer,new_boot,true,1300)==DuoFreshness::WrongBoot);
    auto after_boot=sender.make(DuoKind::Heartbeat,0,65,0,300,id);
    after_boot.boot_id=new_boot.boot_id; after_boot.session_id=newer.session_id+1;
    assert(receiver.accept(peer,after_boot,true,1400)==DuoFreshness::Accepted);
    auto skipped=sender.make(DuoKind::Heartbeat,0,66,0,350,id);
    skipped.boot_id=new_boot.boot_id; skipped.session_id=newer.session_id+1;
    skipped.sequence=after_boot.sequence+2;
    assert(receiver.accept(peer,skipped,true,1500)==DuoFreshness::Gap);
    assert(receiver.fresh(3'001'500));
    assert(!receiver.fresh(3'001'501));
    auto next_trial=sender.make(DuoKind::Session,1,100,20,400,id);
    next_trial.boot_id=new_boot.boot_id; next_trial.session_id=newer.session_id+2;
    next_trial.sequence=1;
    assert(receiver.accept(peer,next_trial,true,3'002'000)==DuoFreshness::Accepted);
    assert(receiver.session_id()==next_trial.session_id && receiver.last_sequence()==1);
    const size_t receiver_size=sizeof(receiver);
    for(uint64_t i=2;i<100002;++i) {
        auto message=sender.make(DuoKind::Heartbeat,0,static_cast<uint32_t>(i),0,400+i,id);
        message.boot_id=new_boot.boot_id; message.session_id=next_trial.session_id;
        message.sequence=i;
        const auto accepted=receiver.accept(peer,message,true,3'002'000+i);
        assert(accepted==DuoFreshness::Accepted);
    }
    assert(receiver.last_sequence()==100001 && sizeof(receiver)==receiver_size);
    receiver.unpair();
    assert(!receiver.fresh(3'000'002));
    assert(receiver.accept(peer,after_boot,true,3'000'002)==DuoFreshness::WrongPeer);
    return 0;
}
