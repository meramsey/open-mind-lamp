#pragma once
#include "esp_err.h"
#include <cstddef>
struct esp_vfs_spiffs_conf_t {
    const char* base_path;
    const char* partition_label;
    int max_files;
    bool format_if_mount_failed;
};
esp_err_t esp_vfs_spiffs_register(const esp_vfs_spiffs_conf_t*);
esp_err_t esp_spiffs_info(const char*,size_t*,size_t*);
