#pragma once
#include "protocol.hpp"
#include "cJSON.h"
namespace oml {
void duo_init();
bool duo_configure(DuoRole role,const uint8_t peer_mac[6],const uint8_t key[16]);
bool duo_unpair();
void duo_tick(uint64_t now_us,uint32_t sample_count,uint32_t outcome_value,
              bool session_active,uint64_t session_id);
void duo_poll(uint64_t now_us);
DuoRole duo_role();
bool duo_fresh();
bool duo_paired();
bool duo_remote_session_active();
cJSON* duo_status(uint64_t now_us);
}
