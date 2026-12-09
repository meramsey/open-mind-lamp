#include "lighting/core.hpp"
#include "lighting/color_modes.hpp"
#include "entropy/deterministic.hpp"
#include "experiments/completion.hpp"
#include <cassert>
#include <limits>
#include <cstdio>
using namespace oml;
int main() {
    Settings s; assert(valid(s)); s.brightness=1; assert(!valid(s));
    s=Settings{}; s.sensitivity=std::numeric_limits<double>::quiet_NaN(); assert(!valid(s));
    s=Settings{}; s.mode=Mode::Rainbow; assert(valid(s)); s.mode=Mode::ColorOutcome; assert(valid(s));
    s.mode=static_cast<Mode>(10); assert(!valid(s));
    assert(net_bits(0)==-32 && net_bits(0xffffffff)==32 && net_bits(0xaaaaaaaa)==0);
    const RGB red=hsv(0,1,.125), green=hsv(120,1,.125), blue=hsv(240,1,.125);
    assert(red.r==32 && red.g==0 && red.b==0); assert(green.g==32 && blue.b==32);
    for(int h=-720;h<720;++h) { auto p=hsv(h,.7,1); assert(p.r<=32 && p.g<=32 && p.b<=32); }
    Walk a,b; a.reset(359); b.reset(359);
    a.sample(0xffffffff); b.sample(0xffffffff); a.commit(.2); b.commit(.2);
    assert(std::abs(a.target()-5.4)<1e-9);
    for(int i=0;i<30;++i) a.render(1000.0/30,1500);
    for(int i=0;i<60;++i) b.render(1000.0/60,1500);
    assert(std::abs(a.hue()-b.hue())<1e-9);
    Settings old_settings, next_settings; Walk applied; applied.reset(180);
    applied.sample(0xffffffff); applied.sample(0xffffffff);
    const double starting_target=applied.target(), starting_hue=applied.hue();
    next_settings.brightness=.05;
    WalkCommit boundary;
    assert(!applied.commit_pending_before_sampling_change(old_settings,next_settings,boundary));
    assert(applied.pending_samples()==2 && applied.target()==180);
    const auto display_apply=apply_settings_preserving_walk(applied,old_settings,next_settings,true);
    assert(display_apply.applied && !display_apply.committed_pending);
    assert(applied.pending_samples()==2 && applied.target()==starting_target && applied.hue()==starting_hue);
    next_settings.saturation=.4; next_settings.enabled=false;
    const auto display_apply_2=apply_settings_preserving_walk(applied,old_settings,next_settings,true);
    assert(display_apply_2.applied && !display_apply_2.committed_pending);
    assert(applied.pending_samples()==2 && applied.target()==starting_target && applied.hue()==starting_hue);
    next_settings.sensitivity=.4;
    auto failed_apply=apply_settings_preserving_walk(applied,old_settings,next_settings,false);
    assert(!failed_apply.applied && applied.pending_samples()==2 && applied.target()==180);
    auto successful_apply=apply_settings_preserving_walk(applied,old_settings,next_settings,true);
    assert(successful_apply.applied && successful_apply.committed_pending);
    boundary=successful_apply.commit;
    assert(boundary.samples==2 && std::abs(boundary.movement_deg-12.8)<1e-9);
    assert(applied.pending_samples()==0 && std::abs(applied.target()-192.8)<1e-9);
    applied.reset(0); assert(applied.target()==0 && applied.hue()==0);
    applied.reset(180); assert(applied.target()==180 && applied.hue()==180);
    RequestIdCache requests; requests.remember("repeatable-request");
    assert(requests.contains("repeatable-request") && !requests.contains("other-request"));
    unsigned palette_counts[8]{};
    for (uint32_t word=0;word<256;++word) ++palette_counts[unbiased_palette_index(word)];
    for (unsigned count:palette_counts) assert(count==32);
    ColorModes white; white.reset(Mode::WhiteToColor); assert(white.index()==-1 && white.saturation()==0);
    for(unsigned i=0;i<16;++i) white.sample(0x000fffff);
    white.sample(3); white.render(1,0);
    assert(white.index()==3 && white.level()==1 && white.saturation()==.25);
    for(unsigned level=2;level<=4;++level) {
        for(unsigned i=0;i<16;++i) white.sample(0x000fffff);
        white.render(1,0);
        assert(white.level()==level && std::abs(white.saturation()-.25*level)<1e-12);
    }
    for(unsigned i=0;i<64;++i) white.sample(0xaaaaaaaa);
    white.render(1,0);
    assert(white.index()==-1 && white.saturation()==0);
    for(unsigned i=0;i<16;++i) white.sample(0x000fffff);
    white.sample(7); assert(white.index()==7);
    ColorModes rainbow; rainbow.reset(Mode::Rainbow); rainbow.sample(7); assert(rainbow.index()==7);
    for(unsigned i=0;i<16;++i) rainbow.sample(0x00003fff);
    assert(rainbow.index()==0); // low: clockwise magenta -> red
    for(unsigned i=0;i<16;++i) rainbow.sample(0xaaaaaaaa);
    assert(rainbow.index()==0); // tie: hold the current palette position
    for(unsigned i=0;i<16;++i) rainbow.sample(0x0003ffff);
    assert(rainbow.index()==7); // high: counterclockwise red -> magenta
    ColorModes outcome; outcome.reset(Mode::ColorOutcome); outcome.sample(0xffffffff);
    assert(outcome.index()==-1 && outcome.saturation()==0);
    outcome.choose_color(7); assert(outcome.index()==7 && outcome.saturation()==.25);
    for(unsigned i=0;i<16;++i) outcome.sample(0xaaaaaaaa);
    assert(outcome.level()==2 && outcome.saturation()==.5); // score word is not part of decorative step budget
    DurableCompletion completed; completed.begin(true,true,true);
    completed.write_result(true); completed.sync_result(true);
    assert(completed.finish(true,true,true,true) && completed.committed());
    DurableCompletion short_write; short_write.begin(true,true,true); short_write.write_result(false);
    assert(!short_write.finish(true,true,true,true) && short_write.uncertain());
    for (unsigned failed_stage=0;failed_stage<7;++failed_stage) {
        DurableCompletion state;
        state.begin(failed_stage!=0,failed_stage!=1,failed_stage!=2);
        if (failed_stage>2) state.begin(true,true,true);
        const bool footer_written=failed_stage!=3;
        const bool footer_synced=failed_stage!=4;
        const bool closed=failed_stage!=5;
        const bool renamed=failed_stage!=6;
        assert(!state.finish(footer_written,footer_synced,closed,renamed));
        assert(!state.committed());
    }
    AcquisitionIntegrity session_integrity;
    session_integrity.reject(1); // A status GET between loops cannot clear the session fault.
    assert(session_integrity.rejected_reads==1 && session_integrity.missed_slots==1);
    assert(!session_integrity.fixed_n_integrity());
    const auto rejected_before_poll=session_integrity.rejected_reads;
    assert(session_integrity.rejected_reads==rejected_before_poll);
    session_integrity.add_missed(2); session_integrity.recovery_recorded();
    assert(session_integrity.fault && session_integrity.recovered && session_integrity.fixed_n_integrity()==false);
    session_integrity.reject(0); session_integrity.recovery_recorded();
    assert(session_integrity.rejected_reads==2 && session_integrity.fault && session_integrity.recovered);
    // Same raw stream, differing animation rates: identical targets and sample totals.
    DeterministicTestSource rng(42), duplicate(42); Walk slow, fast;
    EntropySource& test_source=rng; assert(!test_source.experimental());
    Health health; int64_t sum=0;
    for(int i=0;i<100000;++i) {
        uint32_t word; assert(test_source.read(word)); assert(word==duplicate.next()); sum+=net_bits(word);
        assert(health.observe(word)); slow.sample(word); fast.sample(word);
        fast.render(1,1500); if(i%10==0) slow.render(10,1500);
        if(i%20==19) {slow.commit(.2);fast.commit(.2);}
    }
    assert(slow.target()==fast.target()); assert(health.words==100000);
    assert(sum==2*static_cast<int64_t>(health.ones)-32*100000);
    Health stuck; assert(stuck.observe(0)); assert(!stuck.observe(0)); assert(!stuck.observe(0xaaaaaaaa));
    Health biased; for(int i=0;i<32;++i) biased.observe(0xeeeeeeee); assert(biased.failed());
    std::puts("Core invariants passed: frame independence, power ceiling, hue wrap, raw accounting, health alarms");
}
