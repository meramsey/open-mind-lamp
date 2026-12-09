#pragma once
#include "cJSON.h"
#include <cstddef>
namespace oml {
// Bound parser/validator recursion before cJSON touches any untrusted persisted or HTTP JSON.
inline constexpr unsigned json_max_depth=8;
inline cJSON* parse_bounded_json(const char* text,size_t length) {
    unsigned depth=0; bool quoted=false,escaped=false;
    for(size_t i=0;i<length;++i) {
        const char c=text[i];
        if(!c) return nullptr;
        if(quoted) {
            if(escaped) escaped=false;
            else if(c=='\\') escaped=true;
            else if(c=='"') quoted=false;
        } else if(c=='"') quoted=true;
        else if(c=='{' || c=='[') { if(++depth>json_max_depth) return nullptr; }
        else if(c=='}' || c==']') { if(!depth) return nullptr; --depth; }
    }
    if(depth || quoted) return nullptr;
    return cJSON_ParseWithLengthOpts(text,length+1,nullptr,true);
}
}
