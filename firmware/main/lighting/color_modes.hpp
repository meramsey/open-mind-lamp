#pragma once
#include "core.hpp"
#include "color.hpp"
#include "palette_dynamics.hpp"

namespace oml {
struct PaletteEntry { const char* name; double hue; };
inline constexpr PaletteEntry named_palette[8] = {
    {"red",0.0},{"orange",28.0},{"yellow",55.0},{"green",120.0},
    {"cyan",180.0},{"blue",240.0},{"purple",275.0},{"magenta",315.0}
};
inline unsigned unbiased_palette_index(uint32_t word) { return word & 7u; }

class ColorModes {
public:
    struct History { uint64_t at_us=0,sample=0; int index=-1; unsigned stage=0; PaletteTransition kind=PaletteTransition::None; };
private:
    Mode mode_=Mode::Walk;
    int index_=-1;
    uint32_t words_in_step_=0;
    int32_t pending_net_=0;
    unsigned level_=0;
    double target_hue_=0, rendered_hue_=0, saturation_=0;
    double rendered_saturation_=0;
    PaletteDynamics dynamics_;
    History history_[16]{};
    unsigned history_size_=0,history_next_=0;
    uint64_t color_since_us_=0;
public:
    void reset(Mode mode,const Settings& settings=Settings{}) {
        mode_=mode; index_=-1; words_in_step_=0; pending_net_=0; level_=0;
        target_hue_=rendered_hue_=0; saturation_=rendered_saturation_=0;
        dynamics_.reset(mode==Mode::Rainbow?Mode::Rainbow:Mode::WhiteToColor,palette_protocol(settings));
        history_size_=history_next_=0;
        color_since_us_=0;
    }
    unsigned history_size() const { return history_size_; }
    uint64_t color_since_us() const { return color_since_us_; }
    const History& history(unsigned i) const { return history_[(history_next_+16-history_size_+i)%16]; }
    const PaletteDynamicsState& dynamics() const { return dynamics_.state(); }
    double target_saturation() const { return saturation_; }
    void sample(uint32_t word,uint64_t at_us=0) {
        if (mode_!=Mode::WhiteToColor && mode_!=Mode::Rainbow && mode_!=Mode::ColorOutcome) return;
        if(mode_==Mode::WhiteToColor || mode_==Mode::Rainbow) {
            const int previous=index_;
            dynamics_.sample(word);
            const auto& state=dynamics_.state();
            index_=state.index; level_=state.stage; words_in_step_=state.words; pending_net_=state.net;
            if(previous!=index_ || !color_since_us_) color_since_us_=at_us;
            if(index_>=0) target_hue_=named_palette[index_].hue;
            saturation_=index_<0?0:(mode_==Mode::WhiteToColor?.25*level_:1);
            if(state.transition!=PaletteTransition::None) {
                history_[history_next_]={at_us,state.samples,index_,level_,state.transition};
                history_next_=(history_next_+1)%16;
                if(history_size_<16) ++history_size_;
            }
            return;
        }
        // Keep the fixed-N outcome presentation v1 unchanged.
        if(index_<0 || ++words_in_step_!=16) return;
        words_in_step_=0;
        if(level_<4) { ++level_; saturation_=.25*level_; }
        else { index_=-1; level_=0; target_hue_=0; saturation_=0; }
    }
    double render(double dt_ms, double smoothing_ms) {
        const double delta=wrap(target_hue_-rendered_hue_+180)-180;
        const double alpha=smoothing_ms<=0?1:-std::expm1(-dt_ms/smoothing_ms);
        rendered_hue_=wrap(rendered_hue_+delta*alpha);
        rendered_saturation_+=(saturation_-rendered_saturation_)*alpha;
        if(mode_==Mode::Rainbow && index_<0) rendered_saturation_=0; // capped white flash
        return rendered_hue_;
    }
    double saturation() const {
        return mode_==Mode::ColorOutcome?saturation_:rendered_saturation_;
    }
    void choose_color(unsigned index) {
        if (mode_!=Mode::ColorOutcome || index>=8) return;
        index_=static_cast<int>(index); target_hue_=named_palette[index_].hue;
        level_=1; words_in_step_=0; pending_net_=0; saturation_=.25;
    }
    int index() const { return index_; }
    unsigned level() const { return level_; }
    uint32_t words_in_step() const { return words_in_step_; }
    int32_t pending_net() const { return pending_net_; }
    double target_hue() const { return target_hue_; }
    double rendered_hue() const { return rendered_hue_; }
};

inline ColorFrame color_mode_frame(Settings display, ColorModes& modes, double walk_hue,
                                   double elapsed_ms, double seconds, uint32_t activity,
                                   bool experiment_active) {
    double hue=walk_hue;
    if (display.mode==Mode::WhiteToColor || display.mode==Mode::Rainbow ||
        display.mode==Mode::ColorOutcome) {
        hue=modes.render(elapsed_ms,display.smoothing_ms);
        display.saturation*=modes.saturation();
    }
    return color_frame(display,hue,seconds,activity,experiment_active);
}
}
