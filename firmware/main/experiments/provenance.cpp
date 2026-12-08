#include "provenance.hpp"
#include "esp_app_desc.h"
#include "esp_mac.h"
#include "psa/crypto.h"
#include <cstring>

namespace oml {
bool initialize_provenance(SessionProvenance& out) {
    const auto* app=esp_app_get_description();
    if (!app) return false;
    for (size_t i=0;i<sizeof(app->app_elf_sha256);++i)
        std::snprintf(out.firmware_image_sha256+2*i,3,"%02x",app->app_elf_sha256[i]);
    out.firmware_image_hash_chars=64;
    uint8_t mac[6], digest[32];
    if (esp_read_mac(mac, ESP_MAC_WIFI_STA) != ESP_OK) return false;
    static constexpr char salt[]="OpenMindLamp pseudonymous device id v1";
    uint8_t input[sizeof(salt)-1+sizeof(mac)];
    std::memcpy(input,salt,sizeof(salt)-1); std::memcpy(input+sizeof(salt)-1,mac,sizeof(mac));
    size_t digest_length=0;
    if (psa_crypto_init()!=PSA_SUCCESS ||
        psa_hash_compute(PSA_ALG_SHA_256,input,sizeof(input),digest,sizeof(digest),&digest_length)!=PSA_SUCCESS ||
        digest_length!=sizeof(digest)) return false;
    for (size_t i=0;i<sizeof(digest);++i)
        std::snprintf(out.device_id+2*i,3,"%02x",digest[i]);
    return true;
}
}
