#include "storage/bounded_json.hpp"
#include <cassert>
#include <string>
#include <cstring>
static bool parses(const std::string& text) {
    cJSON* value=oml::parse_bounded_json(text.c_str(),text.size());
    const bool ok=value!=nullptr; cJSON_Delete(value); return ok;
}
int main() {
    assert(parses("{\"settings\":{\"rgb_order\":true}}"));
    assert(parses("{\"text\":\"brackets [{}] and escaped \\\" quote\"}"));
    assert(parses(std::string(8,'[')+"0"+std::string(8,']')));
    assert(!parses(std::string(9,'[')+"0"+std::string(9,']')));
    assert(!parses(std::string(1000,'[')+"0"+std::string(1000,']')));
    assert(!parses(std::string("{}\0{}",5)));
    assert(!parses("{} garbage"));
    assert(!parses("{]"));
    assert(!parses("{\"text\":\"unterminated}"));
    char workspace[]="{\"value\":\"retained\"}";
    cJSON* parsed=oml::parse_bounded_json(workspace,std::strlen(workspace));
    assert(parsed); std::memset(workspace,0,sizeof(workspace));
    assert(!std::strcmp(cJSON_GetObjectItemCaseSensitive(parsed,"value")->valuestring,"retained"));
    cJSON_Delete(parsed);
}
