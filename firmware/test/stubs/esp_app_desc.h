#pragma once
struct esp_app_desc_t { const char* version; const char* idf_ver; };
const esp_app_desc_t* esp_app_get_description();
