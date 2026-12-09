#pragma once
#include "core.hpp"

namespace oml {
// Open algorithm, not a reconstruction of undisclosed Psyleron parameters.
// A window contains disjoint raw words; net/sqrt(32*words) is its standardized
// fair-bit deviation. Selection words are separate from threshold-test words.
struct PaletteProtocol {
    uint32_t window_words=16;
    uint32_t stage_net=48; // stage thresholds: 48, 64, 80, 96 net bits
    uint32_t stage_increment=16;
    uint32_t leap_net=96;
    uint32_t white_words=16;
    uint32_t target_index=0;
};
inline PaletteProtocol palette_protocol(const Settings& s) {
    return {s.palette_window_words,s.palette_stage_net,s.palette_stage_increment,
            s.palette_leap_net,s.palette_white_words,s.palette_target};
}
inline bool palette_changed(const Settings& a,const Settings& b) {
    return a.mode!=b.mode || a.palette_window_words!=b.palette_window_words ||
        a.palette_stage_net!=b.palette_stage_net || a.palette_stage_increment!=b.palette_stage_increment ||
        a.palette_leap_net!=b.palette_leap_net || a.palette_white_words!=b.palette_white_words ||
        a.palette_target!=b.palette_target;
}
inline bool valid_palette_protocol(const PaletteProtocol& p) {
    return p.window_words>=1 && p.window_words<=1024 && p.stage_net>=2 &&
        p.stage_net%2==0 && p.stage_increment%2==0 &&
        p.stage_increment<=p.window_words*8 &&
        p.stage_net+3*p.stage_increment<=p.window_words*32 &&
        p.leap_net>p.stage_net && p.leap_net%2==0 && p.leap_net<=p.window_words*32 &&
        p.white_words>=1 && p.white_words<=1024 && p.target_index<8;
}
enum class PaletteTransition : uint8_t {
    None, InitialColor, Activated, StageUp, StageDown, FullColor,
    ReturnedWhite, Clockwise, Counterclockwise, LeapWhite, LeapArrival
};
struct PaletteDynamicsState {
    int32_t index=-1, net=0, last_window_net=0;
    uint32_t words=0, stage=0, white_remaining=0;
    bool selection_pending=false, completed_excursion=false;
    uint64_t samples=0, selections=0, completed=0, target_selections=0,
        target_completed=0, returns=0, steps=0, leaps=0, transitions=0;
    int64_t displacement_steps=0;
    uint64_t last_transition_sample=0, first_activation_sample=0, first_target_sample=0;
    uint32_t maximum_stage=0;
    PaletteTransition transition=PaletteTransition::None;
};
class PaletteDynamics {
    PaletteProtocol protocol_{};
    PaletteDynamicsState s_{};
    Mode mode_=Mode::WhiteToColor;
    void transition(PaletteTransition kind) {
        s_.transition=kind; ++s_.transitions; s_.last_transition_sample=s_.samples;
    }
    void select(uint32_t word,PaletteTransition kind) {
        s_.index=static_cast<int32_t>(word&7u); ++s_.selections;
        if(static_cast<uint32_t>(s_.index)==protocol_.target_index) {
            ++s_.target_selections;
            if(!s_.first_target_sample) s_.first_target_sample=s_.samples;
        }
        s_.selection_pending=false; s_.completed_excursion=false;
        if(mode_==Mode::WhiteToColor) {
            s_.stage=1; if(s_.maximum_stage<1) s_.maximum_stage=1;
            if(!s_.first_activation_sample) s_.first_activation_sample=s_.samples;
        }
        transition(kind);
    }
public:
    bool reset(Mode mode,const PaletteProtocol& protocol) {
        if((mode!=Mode::WhiteToColor && mode!=Mode::Rainbow) || !valid_palette_protocol(protocol)) return false;
        protocol_=protocol; mode_=mode; s_={};
        return true;
    }
    const PaletteDynamicsState& state() const { return s_; }
    const PaletteProtocol& protocol() const { return protocol_; }
    // Only accepted, healthy measurement words may be passed here. No clocks or
    // rendering calls mutate the statistical state; rejected attempts stay in
    // the session fault ledger and do not become substitute random observations.
    void sample(uint32_t word) {
        ++s_.samples; s_.transition=PaletteTransition::None;
        if(mode_==Mode::Rainbow && s_.white_remaining) {
            --s_.white_remaining;
            if(!s_.white_remaining) s_.selection_pending=true;
            return;
        }
        if(s_.selection_pending) {
            select(word,mode_==Mode::WhiteToColor?PaletteTransition::Activated:PaletteTransition::LeapArrival);
            return;
        }
        if(mode_==Mode::Rainbow && s_.index<0) {
            select(word,PaletteTransition::InitialColor); return;
        }
        s_.net+=net_bits(word);
        if(++s_.words<protocol_.window_words) return;
        const int32_t net=s_.net;
        const uint32_t magnitude=static_cast<uint32_t>(net<0?-net:net);
        s_.last_window_net=net; s_.net=0; s_.words=0;
        if(mode_==Mode::WhiteToColor) {
            if(s_.stage==0) {
                if(magnitude>=protocol_.stage_net) s_.selection_pending=true;
                return;
            }
            const uint32_t threshold=protocol_.stage_net+(s_.stage<4?s_.stage:s_.stage-1)*protocol_.stage_increment;
            if(magnitude>=threshold) {
                if(s_.stage<4) {
                    ++s_.stage;
                    if(s_.stage>s_.maximum_stage) s_.maximum_stage=s_.stage;
                    transition(s_.stage==4?PaletteTransition::FullColor:PaletteTransition::StageUp);
                    if(s_.stage==4 && !s_.completed_excursion) {
                        ++s_.completed; s_.completed_excursion=true;
                        if(static_cast<uint32_t>(s_.index)==protocol_.target_index) ++s_.target_completed;
                    }
                }
            } else {
                --s_.stage;
                if(!s_.stage) {
                    s_.index=-1; ++s_.returns; s_.completed_excursion=false;
                    transition(PaletteTransition::ReturnedWhite);
                } else transition(PaletteTransition::StageDown);
            }
        } else if(magnitude>=protocol_.leap_net) {
            s_.index=-1; s_.white_remaining=protocol_.white_words; ++s_.leaps;
            transition(PaletteTransition::LeapWhite);
        } else if(magnitude>=protocol_.stage_net) {
            // Handbook: high moves left, low right. Positive angular movement
            // follows red -> orange -> yellow, i.e. clockwise.
            const int direction=net<0?1:-1;
            s_.index=(s_.index+direction+8)%8; ++s_.steps;
            if(static_cast<uint32_t>(s_.index)==protocol_.target_index && !s_.first_target_sample)
                s_.first_target_sample=s_.samples;
            s_.displacement_steps+=direction;
            transition(direction>0?PaletteTransition::Clockwise:PaletteTransition::Counterclockwise);
        }
    }
};
}
