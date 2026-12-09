#pragma once
#include "esp_err.h"
#include <cstddef>
#include <cstdint>
struct esp_partition_t { size_t size; };
constexpr int ESP_PARTITION_TYPE_DATA=1;
constexpr int ESP_PARTITION_SUBTYPE_DATA_SPIFFS=2;
const esp_partition_t* esp_partition_find_first(int,int,const char*);
esp_err_t esp_partition_read(const esp_partition_t*,size_t,void*,size_t);
