#pragma once
#include "lighting/color_modes.hpp"
#include "cJSON.h"
namespace oml {
inline cJSON* palette_dynamics_json(const PaletteDynamicsState& s) {
    auto* j=cJSON_CreateObject();
#define NUMBER(field) cJSON_AddNumberToObject(j,#field,static_cast<double>(s.field))
    NUMBER(index); NUMBER(net); NUMBER(last_window_net); NUMBER(words); NUMBER(stage);
    NUMBER(white_remaining); NUMBER(samples); NUMBER(selections); NUMBER(completed);
    NUMBER(target_selections); NUMBER(target_completed); NUMBER(returns); NUMBER(steps);
    NUMBER(leaps); NUMBER(transitions); NUMBER(displacement_steps); NUMBER(last_transition_sample);
    NUMBER(first_activation_sample); NUMBER(first_target_sample); NUMBER(maximum_stage); NUMBER(transition);
#undef NUMBER
    cJSON_AddBoolToObject(j,"selection_pending",s.selection_pending);
    cJSON_AddBoolToObject(j,"completed_excursion",s.completed_excursion);
    return j;
}
inline void add_palette_dynamics(cJSON* palette,const PaletteDynamicsState& state,double target_saturation) {
    cJSON_AddStringToObject(palette,"algorithm","window-deviation-palette-v2");
    cJSON_AddNumberToObject(palette,"target_saturation",target_saturation);
    cJSON_AddItemToObject(palette,"dynamics",palette_dynamics_json(state));
}
inline cJSON* palette_status_json(const ColorModes& mode,const Settings& settings) {
    auto* j=cJSON_CreateObject();
    cJSON_AddNumberToObject(j,"index",mode.index());
    cJSON_AddNumberToObject(j,"level",mode.level());
    cJSON_AddNumberToObject(j,"saturation",mode.saturation());
    cJSON_AddNumberToObject(j,"target_index",settings.palette_target);
    cJSON_AddNumberToObject(j,"color_since_us",static_cast<double>(mode.color_since_us()));
    cJSON_AddNumberToObject(j,"window_words",settings.palette_window_words);
    cJSON_AddNumberToObject(j,"stage_net",settings.palette_stage_net);
    cJSON_AddNumberToObject(j,"deviation_z",mode.dynamics().last_window_net/std::sqrt(32.0*settings.palette_window_words));
    add_palette_dynamics(j,mode.dynamics(),mode.target_saturation());
    auto* history=cJSON_AddArrayToObject(j,"history");
    for(unsigned i=0;i<mode.history_size();++i) {
        const auto& event=mode.history(i);
        auto* row=cJSON_CreateObject();
        cJSON_AddNumberToObject(row,"at_us",static_cast<double>(event.at_us));
        cJSON_AddNumberToObject(row,"sample",static_cast<double>(event.sample));
        cJSON_AddNumberToObject(row,"index",event.index);
        cJSON_AddNumberToObject(row,"stage",event.stage);
        cJSON_AddNumberToObject(row,"kind",static_cast<unsigned>(event.kind));
        cJSON_AddItemToArray(history,row);
    }
    return j;
}
}
