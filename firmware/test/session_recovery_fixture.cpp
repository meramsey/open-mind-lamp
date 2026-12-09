#include "experiments/session.hpp"
#include "esp_partition.h"
#include "esp_spiffs.h"
#include <cassert>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <new>

static bool fail_workspace=false;
static unsigned workspace_allocations=0;
void* operator new[](std::size_t size,const std::nothrow_t&) noexcept {
    if(size==4096) {
        ++workspace_allocations;
        if(fail_workspace) return nullptr;
    }
    try { return ::operator new[](size); }
    catch(const std::bad_alloc&) { return nullptr; }
}

static const esp_partition_t partition{256};
const esp_partition_t* esp_partition_find_first(int,int,const char*) { return &partition; }
esp_err_t esp_partition_read(const esp_partition_t*,size_t,void* data,size_t size) {
    std::memset(data,0,size); return ESP_OK;
}
esp_err_t esp_vfs_spiffs_register(const esp_vfs_spiffs_conf_t* config) {
    assert(!config->format_if_mount_failed); return ESP_OK;
}
esp_err_t esp_spiffs_info(const char*,size_t* total,size_t* used) {
    *total=1024*1024; *used=1; return ESP_OK;
}
int64_t esp_timer_get_time() { return 0; }
uint32_t esp_random() { return 0; }
#include "esp_app_desc.h"
const esp_app_desc_t* esp_app_get_description() {
    static const esp_app_desc_t description{"test","v6.1"}; return &description;
}
static std::string read(const char* path) {
    std::ifstream file(path,std::ios::binary);
    return {std::istreambuf_iterator<char>(file),std::istreambuf_iterator<char>()};
}
int main(int argc,char** argv) {
    assert(argc==4 || argc==5);
    fail_workspace=argc==5 && std::strcmp(argv[4],"allocation-failure")==0;
    std::filesystem::create_directories(OML_SESSION_BASE);
    std::remove(oml::Session::path); std::remove(oml::Session::partial_path);
    const bool partial=std::strcmp(argv[3],"partial")==0;
    const char* target=partial?oml::Session::partial_path:oml::Session::path;
    const auto original=read(argv[1]);
    { std::ofstream file(target,std::ios::binary); file<<original; assert(file.good()); }
    for (int reboot=0;reboot<2;++reboot) {
        oml::Session session; session.init();
        assert(workspace_allocations==static_cast<unsigned>(reboot+1));
        assert(!session.active() && session.available());
        assert(read(target)==original);
        cJSON* state=session.status(); char* text=cJSON_PrintUnformatted(state);
        assert(text); if(reboot==1) std::puts(text);
        cJSON_free(text); cJSON_Delete(state);
        std::ofstream exported(argv[2],std::ios::binary);
        exported<<read(session.export_path());
        if(session.export_finalization_marker()) exported<<session.export_finalization_marker();
        assert(exported.good());
    }
    std::remove(target);
}
