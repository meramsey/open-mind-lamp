#pragma once
#include "core.hpp"
#include "color.hpp"

namespace oml {
struct PaletteEntry { const char* name; double hue; };
inline constexpr PaletteEntry named_palette[8] = {
    {"red",0.0},{"orange",28.0},{"yellow",55.0},{"green",120.0},
    {"cyan",180.0},{"blue",240.0},{"purple",275.0},{"magenta",315.0}
};
inline unsigned unbiased_palette_index(uint32_t word) { return word & 7u; }

class ColorModes {
    Mode mode_=Mode::Walk;
    int index_=-1;
    uint32_t words_in_step_=0;
    int32_t pending_net_=0;
    unsigned level_=0;
    double target_hue_=0, rendered_hue_=0, saturation_=0;
public:
    void reset(Mode mode) {
        mode_=mode; index_=-1; words_in_step_=0; pending_net_=0; level_=0;
        target_hue_=rendered_hue_=0; saturation_=0;
    }
    void sample(uint32_t word) {
        if (mode_!=Mode::WhiteToColor && mode_!=Mode::Rainbow && mode_!=Mode::ColorOutcome) return;
        if (index_<0) {
            if (mode_==Mode::ColorOutcome) return;
            index_=static_cast<int>(unbiased_palette_index(word));
            target_hue_=named_palette[index_].hue; words_in_step_=0; pending_net_=0;
            level_=mode_==Mode::WhiteToColor ? 1u : 0u;
            saturation_=mode_==Mode::WhiteToColor ? .25 : 1;
            if (mode_==Mode::WhiteToColor) words_in_step_=1; // choice word is level one's first accepted word
            return;
        }
        if (mode_==Mode::WhiteToColor || mode_==Mode::ColorOutcome) {
            if (++words_in_step_!=16) return;
            words_in_step_=0;
            if (level_<4) { ++level_; saturation_=.25*level_; }
            else { index_=-1; level_=0; target_hue_=0; saturation_=0; }
            return;
        }
        pending_net_+=net_bits(word);
        if (++words_in_step_!=16) return;
        words_in_step_=0;
        if (pending_net_>0) index_=(index_+1)%8;
        else if (pending_net_<0) index_=(index_+7)%8;
        pending_net_=0; target_hue_=named_palette[index_].hue;
    }
    double render(double dt_ms, double smoothing_ms) {
        const double delta=wrap(target_hue_-rendered_hue_+180)-180;
        rendered_hue_=wrap(rendered_hue_+delta*(smoothing_ms<=0?1:-std::expm1(-dt_ms/smoothing_ms)));
        return rendered_hue_;
    }
    double saturation() const { return saturation_; }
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
