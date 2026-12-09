#include "api/palette_json.hpp"
#include "storage/settings.hpp"
#include <cassert>
#include <cstdio>
#include <initializer_list>
using namespace oml;
int main() {
    for(auto mode:{Mode::WhiteToColor,Mode::Rainbow}) {
        Settings settings; settings.mode=mode;
        ColorModes slow,fast; slow.reset(mode,settings); fast.reset(mode,settings);
        uint32_t random=12345;
        for(unsigned i=0;i<1024;++i) {
            random=random*1664525u+1013904223u;
            const uint32_t word=i<128?0x000fffff:i<256?0xaaaaaaaa:random;
            slow.sample(word,i*50000); fast.sample(word,i*50000);
            const auto slow_frame=color_mode_frame(settings,slow,180,50,i*.05,word,false);
            for(unsigned frame=0;frame<5;++frame)
                color_mode_frame(settings,fast,180,10,i*.05,word,false);
            assert(slow.dynamics().transitions==fast.dynamics().transitions);
            assert(slow.index()==fast.index() && slow.level()==fast.level());
            assert(std::abs(slow.rendered_hue()-fast.rendered_hue())<1e-8);
            assert(std::abs(slow.saturation()-fast.saturation())<1e-8);
            assert(slow_frame.commanded_rgb.r<=32 && slow_frame.commanded_rgb.g<=32 && slow_frame.commanded_rgb.b<=32);
            auto* j=cJSON_CreateObject();
            cJSON_AddBoolToObject(j,"synthetic_data",true);
            cJSON_AddNumberToObject(j,"mode",static_cast<int>(mode));
            cJSON_AddNumberToObject(j,"word",word);
            cJSON_AddItemToObject(j,"state",palette_dynamics_json(slow.dynamics()));
            cJSON_AddItemToObject(j,"status",palette_status_json(slow,settings));
            auto* rgb=cJSON_AddArrayToObject(j,"commanded_rgb");
            cJSON_AddItemToArray(rgb,cJSON_CreateNumber(slow_frame.commanded_rgb.r));
            cJSON_AddItemToArray(rgb,cJSON_CreateNumber(slow_frame.commanded_rgb.g));
            cJSON_AddItemToArray(rgb,cJSON_CreateNumber(slow_frame.commanded_rgb.b));
            char* text=cJSON_PrintUnformatted(j); assert(text); std::puts(text);
            cJSON_free(text); cJSON_Delete(j);
        }
    }
}
