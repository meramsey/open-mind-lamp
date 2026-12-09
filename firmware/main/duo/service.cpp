#include "service.hpp"
#include "storage/settings.hpp"
#include "storage/bounded_json.hpp"
#include "esp_now.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "mbedtls/platform_util.h"
#include "psa/crypto.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include <algorithm>
#include <atomic>
#include <cinttypes>
#include <cstdio>
#include <cstring>
namespace oml {
namespace {
struct Config { uint8_t role=0,local_mac[6]{},peer[6]{},key[16]{},local_identity[8]{},peer_identity[8]{}; } config;
struct Received { uint8_t source[6]{}; DuoMessage message{}; };
constexpr size_t queue_capacity=8;
QueueHandle_t receive_queue=nullptr;
DuoReceiver receiver; DuoSequence sequence;
uint32_t local_boot=0; uint64_t local_session=0;
bool initialized=false,send_failure=false,was_active=false;
std::atomic<bool> last_sequence_gap{false};
std::atomic<int> send_completion{0};
std::atomic<uint8_t> callback_role{0};
std::atomic<uint64_t> total_gaps{0},discarded_packets{0};
uint64_t last_sent_sequence=0;
uint64_t last_send_us=0,last_send_ack_us=0; bool pending_send=false; DuoMessage pending_message{};
bool parse_hex(const cJSON* value,uint8_t* out,size_t bytes) {
    if (!cJSON_IsString(value) || std::strlen(value->valuestring)!=bytes*2) return false;
    for(size_t i=0;i<bytes;++i) {
        auto digit=[](char c)->int { return c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:c>='A'&&c<='F'?c-'A'+10:-1; };
        const int high=digit(value->valuestring[2*i]),low=digit(value->valuestring[2*i+1]);
        if(high<0 || low<0) return false;
        out[i]=static_cast<uint8_t>((high<<4)|low);
    }
    return true;
}
void hex(const uint8_t* value,size_t bytes,char* out) {
    for(size_t i=0;i<bytes;++i) std::snprintf(out+2*i,3,"%02x",value[i]);
}
bool mac_equal(const uint8_t* a,const uint8_t* b) { return std::memcmp(a,b,6)==0; }
bool authenticate(DuoMessage& message,bool create) {
    uint8_t digest[32]{};
    const size_t prefix=offsetof(DuoMessage,mac);
    psa_key_attributes_t attributes=PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_type(&attributes,PSA_KEY_TYPE_HMAC);
    psa_set_key_bits(&attributes,sizeof(config.key)*8);
    psa_set_key_usage_flags(&attributes,PSA_KEY_USAGE_SIGN_MESSAGE);
    psa_set_key_algorithm(&attributes,PSA_ALG_HMAC(PSA_ALG_SHA_256));
    psa_key_id_t key_id=0;
    const psa_status_t imported=psa_import_key(&attributes,config.key,sizeof(config.key),&key_id);
    psa_reset_key_attributes(&attributes);
    if(imported!=PSA_SUCCESS) return false;
    size_t digest_length=0;
    const psa_status_t result=psa_mac_compute(key_id,PSA_ALG_HMAC(PSA_ALG_SHA_256),
        reinterpret_cast<const uint8_t*>(&message),prefix,digest,sizeof(digest),&digest_length);
    psa_destroy_key(key_id);
    if(result!=PSA_SUCCESS || digest_length!=sizeof(digest)) {
        mbedtls_platform_zeroize(digest,sizeof(digest)); return false;
    }
    if(create) std::memcpy(message.mac,digest,sizeof(message.mac));
    uint8_t difference=0;
    for(size_t i=0;i<sizeof(message.mac);++i) difference|=message.mac[i]^digest[i];
    const bool valid=difference==0;
    mbedtls_platform_zeroize(digest,sizeof(digest));
    return create || valid;
}
void receive_callback(const esp_now_recv_info_t* info,const uint8_t* data,int length) {
    if(callback_role.load()!=static_cast<uint8_t>(DuoRole::DetailsDisplay)) return;
    if(!info || !info->src_addr || !data || length!=sizeof(DuoMessage) || !receive_queue) {
        ++discarded_packets; return;
    }
    Received received; std::memcpy(received.source,info->src_addr,6);
    std::memcpy(&received.message,data,sizeof(received.message));
    if(xQueueSend(receive_queue,&received,0)!=pdTRUE) ++discarded_packets;
}
void send_callback(const esp_now_send_info_t*,esp_now_send_status_t status) {
    send_completion.store(status==ESP_NOW_SEND_SUCCESS?1:-1);
}
void reset_pending_send() {
    pending_send=false; last_send_us=last_send_ack_us=0; send_failure=false; was_active=false;
    send_completion.store(0);
}
bool load_config(Config& out) {
    char text[256]{}; if(!read_secret("duo_v1",text,sizeof(text))) return false;
    cJSON* root=parse_bounded_json(text,std::strlen(text));
    const auto* role=cJSON_GetObjectItemCaseSensitive(root,"role");
    const auto* mac=cJSON_GetObjectItemCaseSensitive(root,"peer_mac");
    const auto* key=cJSON_GetObjectItemCaseSensitive(root,"link_key");
    const auto* identity=cJSON_GetObjectItemCaseSensitive(root,"peer_id");
    const bool valid=cJSON_IsNumber(role) && (role->valueint==1 || role->valueint==2) &&
        parse_hex(mac,out.peer,6) && parse_hex(key,out.key,16) &&
        parse_hex(identity,out.peer_identity,8);
    if(valid) out.role=role->valueint;
    if(cJSON_IsString(key)) mbedtls_platform_zeroize(key->valuestring,std::strlen(key->valuestring));
    cJSON_Delete(root); mbedtls_platform_zeroize(text,sizeof(text)); return valid;
}
bool install_peer() {
    if(config.role==0) return true;
    if(!initialized) return false;
    if(esp_now_set_pmk(config.key)!=ESP_OK) return false;
    if(esp_now_is_peer_exist(config.peer)) esp_now_del_peer(config.peer);
    esp_now_peer_info_t peer{}; std::memcpy(peer.peer_addr,config.peer,6);
    std::memcpy(peer.lmk,config.key,sizeof(config.key)); peer.channel=0;
    peer.ifidx=WIFI_IF_STA; peer.encrypt=true;
    return esp_now_add_peer(&peer)==ESP_OK;
}
}

void duo_init() {
    if(psa_crypto_init()!=PSA_SUCCESS) return;
    receive_queue=xQueueCreate(queue_capacity,sizeof(Received));
    if(!receive_queue) return;
    if(!load_config(config)) config=Config{};
    local_boot=esp_random(); local_session=0;
    uint8_t mac[6]{}; esp_read_mac(mac,ESP_MAC_WIFI_STA);
    std::memcpy(config.local_mac,mac,6); std::memcpy(config.local_identity,mac,6);
    config.local_identity[6]='O'; config.local_identity[7]='M';
    sequence.begin(local_boot);
    if(esp_now_init()!=ESP_OK) return;
    initialized=true;
    ESP_ERROR_CHECK(esp_now_register_recv_cb(receive_callback));
    ESP_ERROR_CHECK(esp_now_register_send_cb(send_callback));
    if(config.role!=0) {
        receiver.pair(config.peer,config.peer_identity);
        if(!install_peer()) { config.role=0; mbedtls_platform_zeroize(config.key,sizeof(config.key)); }
    }
    callback_role.store(config.role);
}

bool duo_configure(DuoRole role,const uint8_t peer_mac[6],const uint8_t key[16]) {
    if(!initialized || !peer_mac || !key ||
       (role!=DuoRole::MeasurementLight && role!=DuoRole::DetailsDisplay)) return false;
    uint8_t own[6]{}; if(esp_read_mac(own,ESP_MAC_WIFI_STA)!=ESP_OK || mac_equal(own,peer_mac)) return false;
    bool zero_mac=true,zero_key=true;
    for(size_t i=0;i<6;++i) zero_mac &= peer_mac[i]==0;
    for(size_t i=0;i<16;++i) zero_key &= key[i]==0;
    if(zero_mac || (peer_mac[0]&1) || zero_key) return false;
    Config next{}; next.role=static_cast<uint8_t>(role); std::memcpy(next.peer,peer_mac,6);
    std::memcpy(next.key,key,16); std::memcpy(next.local_mac,own,6);
    std::memcpy(next.local_identity,own,6);
    next.local_identity[6]='O'; next.local_identity[7]='M';
    std::memcpy(next.peer_identity,peer_mac,6); next.peer_identity[6]='O'; next.peer_identity[7]='M';
    char peer_text[13],key_text[33],id_text[17]; hex(next.peer,6,peer_text);
    hex(next.key,16,key_text); hex(next.peer_identity,8,id_text);
    cJSON* root=cJSON_CreateObject(); cJSON_AddNumberToObject(root,"role",next.role);
    cJSON_AddStringToObject(root,"peer_mac",peer_text); cJSON_AddStringToObject(root,"link_key",key_text);
    cJSON_AddStringToObject(root,"peer_id",id_text); char* json=cJSON_PrintUnformatted(root);
    const bool saved=json && write_secret("duo_v1",json);
    if(json) mbedtls_platform_zeroize(json,std::strlen(json));
    auto* stored_key=cJSON_GetObjectItemCaseSensitive(root,"link_key");
    if(cJSON_IsString(stored_key)) mbedtls_platform_zeroize(stored_key->valuestring,std::strlen(stored_key->valuestring));
    cJSON_free(json); cJSON_Delete(root);
    if(!saved) {
        mbedtls_platform_zeroize(next.key,sizeof(next.key));
        mbedtls_platform_zeroize(key_text,sizeof(key_text));
        return false;
    }
    if(config.role && esp_now_is_peer_exist(config.peer)) esp_now_del_peer(config.peer);
    config=next; receiver.pair(config.peer,config.peer_identity);
    callback_role.store(config.role);
    reset_pending_send();
    mbedtls_platform_zeroize(next.key,sizeof(next.key));
    mbedtls_platform_zeroize(key_text,sizeof(key_text));
    if(!install_peer()) { duo_unpair(); return false; }
    return true;
}
bool duo_unpair() {
    if(!initialized) return false;
    if(config.role && esp_now_is_peer_exist(config.peer)) esp_now_del_peer(config.peer);
    receiver.unpair(); mbedtls_platform_zeroize(config.key,sizeof(config.key)); config.role=0;
    callback_role.store(0); reset_pending_send();
    return write_secret("duo_v1","{}");
}

void duo_tick(uint64_t now_us,uint32_t sample_count,uint32_t outcome_value,
              bool session_active,uint64_t session_id) {
    if(!initialized || config.role!=static_cast<uint8_t>(DuoRole::MeasurementLight)) return;
    const int completion=send_completion.exchange(0);
    if(pending_send && completion==1) {
        pending_send=false; send_failure=false; last_send_ack_us=now_us;
        if(now_us-last_send_us<1000000) return;
    }
    else if(pending_send && completion<0) send_failure=true;
    if(pending_send && now_us-last_send_us<250000) return;
    if(!pending_send && now_us-last_send_us<1000000) return;
    if(!pending_send) {
        if(session_active && (!was_active || session_id!=local_session)) {
            if(!sequence.begin_session(session_id)) { send_failure=true; return; }
            local_session=session_id;
        }
        was_active=session_active;
        pending_message=sequence.make(session_active?DuoKind::Session:DuoKind::Heartbeat,
            session_active?1:0,sample_count,outcome_value,now_us,config.local_identity);
        if(!authenticate(pending_message,true)) { send_failure=true; return; }
        last_sent_sequence=pending_message.sequence; pending_send=true;
    }
    last_send_us=now_us;
    const auto result=esp_now_send(config.peer,reinterpret_cast<const uint8_t*>(&pending_message),sizeof(pending_message));
    if(result!=ESP_OK) { send_failure=true; send_completion.store(-1); }
}

void duo_poll(uint64_t now_us) {
    if(!initialized || config.role!=static_cast<uint8_t>(DuoRole::DetailsDisplay)) return;
    Received item;
    while(xQueueReceive(receive_queue,&item,0)==pdTRUE) {
        if(!mac_equal(item.source,config.peer) || std::memcmp(item.message.peer_id,config.peer_identity,8)!=0) {
            ++discarded_packets; continue;
        }
        const bool valid=authenticate(item.message,false);
        const auto result=receiver.accept(item.source,item.message,valid,now_us);
        if(result==DuoFreshness::Gap) { last_sequence_gap=true; ++total_gaps; }
        else if(result==DuoFreshness::Accepted) last_sequence_gap=false;
        else ++discarded_packets;
    }
}
DuoRole duo_role() { return static_cast<DuoRole>(config.role); }
bool duo_fresh() { return receiver.fresh(esp_timer_get_time()); }
bool duo_paired() { return initialized && config.role!=0 && receiver.paired(); }
bool duo_remote_session_active() {
    return receiver.kind()==static_cast<uint8_t>(DuoKind::Session) && (receiver.flags()&1u);
}
cJSON* duo_status(uint64_t now_us) {
    auto* result=cJSON_CreateObject();
    cJSON_AddNumberToObject(result,"schema",1);
    cJSON_AddStringToObject(result,"role",config.role==1?"measurement_light":config.role==2?"details_display":"disabled");
    char own_mac[13],peer_mac[13]; hex(config.local_mac,6,own_mac); hex(config.peer,6,peer_mac);
    cJSON_AddStringToObject(result,"device_mac",own_mac);
    cJSON_AddStringToObject(result,"peer_mac",config.role?peer_mac:"");
    cJSON_AddBoolToObject(result,"paired",config.role!=0 && initialized);
    const bool fresh=config.role==static_cast<uint8_t>(DuoRole::MeasurementLight)
        ? (last_send_ack_us && now_us>=last_send_ack_us && now_us-last_send_ack_us<=3000000 && !send_failure)
        : receiver.fresh(now_us);
    cJSON_AddBoolToObject(result,"fresh",fresh);
    cJSON_AddBoolToObject(result,"stale",config.role!=0 && !fresh);
    cJSON_AddBoolToObject(result,"sequence_gap",last_sequence_gap);
    cJSON_AddNumberToObject(result,"protocol_version",2);
    char sequence_received[21],sequence_sent[21],session_id[17];
    std::snprintf(sequence_received,sizeof(sequence_received),"%" PRIu64,receiver.last_sequence());
    std::snprintf(sequence_sent,sizeof(sequence_sent),"%" PRIu64,last_sent_sequence);
    std::snprintf(session_id,sizeof(session_id),"%016" PRIx64,receiver.session_id());
    cJSON_AddStringToObject(result,"sequence_received",sequence_received);
    cJSON_AddStringToObject(result,"sequence_sent",sequence_sent);
    cJSON_AddNumberToObject(result,"boot_id",receiver.boot_id());
    cJSON_AddNumberToObject(result,"session_epoch",receiver.session_epoch());
    cJSON_AddStringToObject(result,"session_id",session_id);
    cJSON_AddNumberToObject(result,"remote_sample_count",receiver.sample_count());
    cJSON_AddNumberToObject(result,"remote_health_ones",receiver.outcome_value());
    cJSON_AddBoolToObject(result,"remote_session_active",receiver.kind()==static_cast<uint8_t>(DuoKind::Session));
    cJSON_AddNumberToObject(result,"last_received_us",receiver.last_received_us());
    cJSON_AddNumberToObject(result,"gaps_total",static_cast<double>(total_gaps));
    cJSON_AddNumberToObject(result,"discarded_packets",static_cast<double>(discarded_packets));
    cJSON_AddBoolToObject(result,"send_failure",send_failure);
    cJSON_AddStringToObject(result,"endpoint_semantics","informational remote session activity/sample count; never part of the local experimental endpoint");
    return result;
}
}
