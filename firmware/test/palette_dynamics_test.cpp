#include "../main/lighting/palette_dynamics.hpp"
#include <cassert>
using namespace oml;
static void window(PaletteDynamics& p,uint32_t word) {
    for(uint32_t i=0;i<p.protocol().window_words;++i) p.sample(word);
}
int main() {
    PaletteProtocol config;
    assert(valid_palette_protocol(config));
    auto bad=config; bad.window_words=0; assert(!valid_palette_protocol(bad));
    bad=config; bad.leap_net=48; assert(!valid_palette_protocol(bad));
    for(unsigned color=0;color<8;++color) {
        PaletteDynamics p;
        assert(p.reset(Mode::WhiteToColor,config));
        assert(p.state().index==-1 && p.state().stage==0);
        window(p,0xaaaaaaaa); assert(p.state().stage==0 && !p.state().selection_pending);
        window(p,0x000fffff); // 20 ones -> +8 per word; crosses first threshold
        assert(p.state().selection_pending && p.state().stage==0);
        p.sample(color); // independent selection word, not used for a threshold
        assert(p.state().index==static_cast<int>(color) && p.state().stage==1);
        assert(p.state().net==0 && p.state().words==0);
        for(unsigned stage=2;stage<=4;++stage) {
            window(p,0x000fffff); assert(p.state().stage==stage);
        }
        assert(p.state().completed==1 && p.state().maximum_stage==4);
        window(p,0xaaaaaaaa); assert(p.state().stage==3);
        window(p,0x000fffff); assert(p.state().stage==4 && p.state().completed==1);
        for(unsigned stage=3;;--stage) {
            window(p,0xaaaaaaaa); assert(p.state().stage==stage);
            if(!stage) break;
        }
        assert(p.state().index==-1 && p.state().returns==1);
        window(p,0x000fffff); p.sample((color+1)%8);
        assert(p.state().index==static_cast<int>((color+1)%8) && p.state().selections==2);
    }
    PaletteDynamics rainbow;
    assert(rainbow.reset(Mode::Rainbow,config));
    rainbow.sample(0); assert(rainbow.state().index==0);
    window(rainbow,0x0003ffff); // 18 ones, +64 net, below leap
    assert(rainbow.state().index==7 && rainbow.state().displacement_steps==-1);
    window(rainbow,0x00003fff); // 14 ones, -64 net
    assert(rainbow.state().index==0 && rainbow.state().displacement_steps==0);
    window(rainbow,0xaaaaaaaa); assert(rainbow.state().steps==2);
    window(rainbow,0x000fffff); assert(rainbow.state().leaps==1 && rainbow.state().index==-1);
    for(unsigned i=0;i<config.white_words;++i) rainbow.sample(0xaaaaaaaa);
    assert(rainbow.state().selection_pending && rainbow.state().index==-1);
    rainbow.sample(5); assert(rainbow.state().index==5 && rainbow.state().selections==2);
    assert(rainbow.state().displacement_steps==0); // leaps are not adjacent steps
    // Failed configuration must leave the current state untouched.
    assert(!rainbow.reset(Mode::Walk,config) && rainbow.state().index==5);
}
