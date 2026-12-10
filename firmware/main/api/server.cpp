#include "app.hpp"
#include "storage/bounded_json.hpp"
#include "color_json.hpp"
#include "rng_json.hpp"
#include "networking/network.hpp"
#include "duo/service.hpp"
#include "status_route.hpp"
#include "palette_json.hpp"
#include "mbedtls/platform_util.h"
#include "esp_http_server.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/task.h"
#include "sdkconfig.h"
#include <cstring>
#include <cstdio>
#include <cerrno>
#include <cstdlib>
#include <inttypes.h>
#include <memory>
#include <new>
#include <utility>
namespace oml {
extern const unsigned char index_start[] asm("_binary_index_html_start");
extern const unsigned char index_end[] asm("_binary_index_html_end");
extern const unsigned char js_start[] asm("_binary_app_js_start");
extern const unsigned char js_end[] asm("_binary_app_js_end");
extern const unsigned char css_start[] asm("_binary_style_css_start");
extern const unsigned char css_end[] asm("_binary_style_css_end");
extern const unsigned char manifest_start[] asm("_binary_manifest_webmanifest_start");
extern const unsigned char manifest_end[] asm("_binary_manifest_webmanifest_end");
extern const unsigned char icon192_start[] asm("_binary_icon_192_png_start");
extern const unsigned char icon192_end[] asm("_binary_icon_192_png_end");
extern const unsigned char icon512_start[] asm("_binary_icon_512_png_start");
extern const unsigned char icon512_end[] asm("_binary_icon_512_png_end");
static App* app;
static constexpr size_t http_stack_size=8192;
static bool step_request(const cJSON* j, uint32_t& run, uint32_t& step) {
    const auto* r=cJSON_GetObjectItemCaseSensitive(j,"run_id");
    const auto* s=cJSON_GetObjectItemCaseSensitive(j,"step");
    const auto integer=[](const cJSON* v) {
        return cJSON_IsNumber(v) && std::isfinite(v->valuedouble) && v->valuedouble>=0 &&
            v->valuedouble<=UINT32_MAX && std::floor(v->valuedouble)==v->valuedouble;
    };
    if (!integer(r) || !integer(s)) return false;
    run=static_cast<uint32_t>(r->valuedouble); step=static_cast<uint32_t>(s->valuedouble); return true;
}
static void headers(httpd_req_t* req) {
    httpd_resp_set_hdr(req,"X-OML-API-Schema","2");
    httpd_resp_set_hdr(req,"Cache-Control","no-store");
    httpd_resp_set_hdr(req,"X-Content-Type-Options","nosniff");
    httpd_resp_set_hdr(req,"X-Frame-Options","DENY");
    httpd_resp_set_hdr(req,"Referrer-Policy","no-referrer");
    httpd_resp_set_hdr(req,"Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
}
static esp_err_t fail(httpd_req_t* r,const char* status,const char* error) {
    httpd_resp_set_status(r,status); httpd_resp_set_type(r,"application/json");
    return httpd_resp_send(r,error,HTTPD_RESP_USE_STRLEN);
}
static esp_err_t json(httpd_req_t* r,cJSON* data) {
    if (!data) return fail(r,"500 Internal Server Error","{\"error\":\"allocation failure\"}");
    char* text=cJSON_PrintUnformatted(data); cJSON_Delete(data);
    if (!text) return fail(r,"500 Internal Server Error","{\"error\":\"allocation failure\"}");
    httpd_resp_set_type(r,"application/json"); auto result=httpd_resp_send(r,text,HTTPD_RESP_USE_STRLEN);
    cJSON_free(text); return result;
}
static esp_err_t send_trace(httpd_req_t* r,const TraceSnapshot& s,uint64_t after) {
    auto* metadata=trace_metadata_json(s);
    if (!metadata) return fail(r,"500 Internal Server Error","{\"error\":\"trace metadata allocation failed\"}");
    char* header=cJSON_PrintUnformatted(metadata); cJSON_Delete(metadata);
    if (!header) return fail(r,"500 Internal Server Error","{\"error\":\"trace serialization failed\"}");
    httpd_resp_set_type(r,"application/json");
    // Stream bounded events individually rather than allocating a full trace tree.
    auto result=httpd_resp_send_chunk(r,header,std::strlen(header)-1); cJSON_free(header);
    if (result!=ESP_OK || httpd_resp_send_chunk(r,",\"events\":[",11)!=ESP_OK) return ESP_FAIL;
    bool first=true;
    for (uint64_t seq=s.rng.oldest();seq<=s.rng.sequence;++seq) {
        if (seq<=after) continue;
        if (!first && httpd_resp_send_chunk(r,",",1)!=ESP_OK) return ESP_FAIL;
        auto* event=trace_event_json(s.rng.events[(seq-1)%RngDiagnostics::capacity]);
        if (!event) return ESP_FAIL;
        char* text=cJSON_PrintUnformatted(event); cJSON_Delete(event);
        if (!text) return ESP_FAIL;
        const esp_err_t sent=httpd_resp_send_chunk(r,text,std::strlen(text)); cJSON_free(text);
        if (sent!=ESP_OK) return ESP_FAIL;
        first=false;
    }
    if (httpd_resp_send_chunk(r,"]}",2)!=ESP_OK) return ESP_FAIL;
    return httpd_resp_send_chunk(r,nullptr,0);
}
static bool authorized(httpd_req_t* r) {
    char auth[80]={};
    if (httpd_req_get_hdr_value_len(r,"Authorization")!=71 || httpd_req_get_hdr_value_str(r,"Authorization",auth,sizeof(auth))!=ESP_OK) return false;
    unsigned diff=0; const char* token=admin_token();
    for (unsigned i=0;i<7;++i) diff|=static_cast<unsigned char>(auth[i]^"Bearer "[i]);
    for (unsigned i=0;i<64;++i) diff|=static_cast<unsigned char>(auth[i+7]^token[i]);
    return diff==0;
}
static bool lighting_authorized(httpd_req_t* r) {
    if(!integration_route(r->uri))return false;
    char auth[80]{};
    if(httpd_req_get_hdr_value_len(r,"Authorization")!=71 || httpd_req_get_hdr_value_str(r,"Authorization",auth,sizeof(auth))!=ESP_OK)return false;
    Lock lock(*app);return app->smart.authorized(auth);
}
static cJSON* light_state(int64_t now) {
    app->smart.update_clock();
    auto* j=cJSON_CreateObject();if(!j)return nullptr;cJSON_AddNumberToObject(j,"api_version",1);
    cJSON_AddStringToObject(j,"device_id",app->provenance.device_id);
    cJSON_AddStringToObject(j,"firmware",esp_app_get_description()->version);
    cJSON_AddNumberToObject(j,"boot_id",app->rng.boot_id);cJSON_AddNumberToObject(j,"monotonic_ms",now/1000);
    cJSON_AddNumberToObject(j,"uptime_s",now/1e6);
    cJSON_AddBoolToObject(j,"available",app->led_ok && !app->health.failed() && entropy_ready_checked());
    cJSON_AddBoolToObject(j,"rng_healthy",!app->health.failed());cJSON_AddNumberToObject(j,"sample_count",app->health.words);
    cJSON_AddBoolToObject(j,"recording",app->session.active());cJSON_AddBoolToObject(j,"visual_audit",app->session.visual_audited());
    cJSON_AddBoolToObject(j,"details_display",duo_role()==DuoRole::DetailsDisplay);
    cJSON_AddNumberToObject(j,"underlying_mode",static_cast<int>(app->settings.mode));
    cJSON_AddBoolToObject(j,"volatile_lighting",app->smart.volatile_lighting);
    cJSON_AddNumberToObject(j,"active_mode",static_cast<int>(app->color.frame.mode));
    cJSON_AddBoolToObject(j,"on",app->color.valid && app->color.frame.lit_mask!=0);
    cJSON_AddNumberToObject(j,"brightness",app->color.frame.brightness/.125);
    cJSON_AddNumberToObject(j,"hue",app->color.frame.logical_hue);cJSON_AddNumberToObject(j,"saturation",app->color.frame.saturation);
    cJSON_AddItemToObject(j,"effective_output",color_json(app->color,now));
    cJSON_AddItemToObject(j,"output_layer",output_audit_json(app->smart.output));
    cJSON_AddNumberToObject(j,"active_overrides",app->smart.light.active_count(now));
    auto* overrides=cJSON_AddArrayToObject(j,"overrides");
    if(!overrides){cJSON_Delete(j);return nullptr;}
    for(size_t index=0;index<5;++index) {
        LightCommand command;int64_t started;
        if(!app->smart.light.active_command(index,now,command,started))continue;
        auto* row=cJSON_CreateObject();if(!row){cJSON_Delete(j);return nullptr;}cJSON_AddStringToObject(row,"request_id",command.id);
        cJSON_AddStringToObject(row,"pattern",pattern_name(command.pattern));cJSON_AddNumberToObject(row,"priority",command.priority);
        cJSON_AddNumberToObject(row,"remaining_s",(started+command.duration_us-now)/1e6);
        cJSON_AddBoolToObject(row,"selected",!std::strcmp(command.id,app->smart.output.id));
        cJSON_AddItemToArray(overrides,row);
    }
    cJSON_AddBoolToObject(j,"schedule_suppressed",app->smart.suppressed);cJSON_AddBoolToObject(j,"clock_valid",app->smart.clock_valid);
    cJSON_AddItemToObject(j,"integration",app->smart.configuration());
    auto* control=cJSON_AddObjectToObject(j,"control");
    if(!control){cJSON_Delete(j);return nullptr;}
    cJSON_AddBoolToObject(control,"on",app->settings.enabled);cJSON_AddNumberToObject(control,"brightness",app->settings.brightness/.125);
    cJSON_AddNumberToObject(control,"hue",app->settings.starting_hue);cJSON_AddNumberToObject(control,"saturation",app->settings.saturation);
    cJSON_AddNumberToObject(control,"mode",static_cast<int>(app->settings.mode));cJSON_AddNumberToObject(control,"transition_s",0);
    if(!cJSON_IsObject(cJSON_GetObjectItemCaseSensitive(j,"integration")) || !cJSON_IsObject(cJSON_GetObjectItemCaseSensitive(j,"output_layer")) || !cJSON_IsObject(cJSON_GetObjectItemCaseSensitive(j,"effective_output"))) {cJSON_Delete(j);return nullptr;}
    return j;
}
static bool unique_json_keys(const cJSON* item) {
    if (cJSON_IsObject(item)) {
        for (const cJSON* a=item->child;a;a=a->next) {
            if (!a->string) return false;
            for (const cJSON* b=a->next;b;b=b->next)
                if (!b->string || !std::strcmp(a->string,b->string)) return false;
        }
    }
    if (cJSON_IsObject(item) || cJSON_IsArray(item))
        for (const cJSON* child=item->child;child;child=child->next)
            if (!unique_json_keys(child)) return false;
    return true;
}
static cJSON* body(httpd_req_t* r) {
    if (r->content_len==0 || r->content_len>2048) return nullptr;
    // The single HTTP server task owns this bounded workspace. cJSON copies its
    // strings before another request can run; no request retains a buffer pointer.
    static char buffer[2049]; size_t used=0;
    while(used<r->content_len) {
        const int n=httpd_req_recv(r,buffer+used,r->content_len-used);
        if(n<=0) { std::memset(buffer,0,used+1); return nullptr; }
        used+=n;
    }
    buffer[used]=0;
    cJSON* j=parse_bounded_json(buffer,used);
    std::memset(buffer,0,used+1);
    if (!cJSON_IsObject(j)) { cJSON_Delete(j); return nullptr; }
    if (!unique_json_keys(j)) { cJSON_Delete(j); return nullptr; }
    return j;
}
static esp_err_t get(httpd_req_t* r) {
    headers(r);
    if(!std::strcmp(r->uri,"/")) { httpd_resp_set_type(r,"text/html; charset=utf-8"); return httpd_resp_send(r,reinterpret_cast<const char*>(index_start),index_end-index_start); }
    if(!std::strcmp(r->uri,"/src/app.js")) { httpd_resp_set_type(r,"text/javascript; charset=utf-8"); return httpd_resp_send(r,reinterpret_cast<const char*>(js_start),js_end-js_start); }
    if(!std::strcmp(r->uri,"/src/style.css")) { httpd_resp_set_type(r,"text/css; charset=utf-8"); return httpd_resp_send(r,reinterpret_cast<const char*>(css_start),css_end-css_start); }
    if(!std::strcmp(r->uri,"/manifest.webmanifest")) { httpd_resp_set_type(r,"application/manifest+json"); return httpd_resp_send(r,reinterpret_cast<const char*>(manifest_start),manifest_end-manifest_start); }
    if(!std::strcmp(r->uri,"/icon-192.png")) { httpd_resp_set_type(r,"image/png"); return httpd_resp_send(r,reinterpret_cast<const char*>(icon192_start),icon192_end-icon192_start); }
    if(!std::strcmp(r->uri,"/icon-512.png")) { httpd_resp_set_type(r,"image/png"); return httpd_resp_send(r,reinterpret_cast<const char*>(icon512_start),icon512_end-icon512_start); }
    const bool admin=authorized(r);
    if(!admin && !lighting_authorized(r)) return fail(r,"401 Unauthorized","{\"error\":\"Valid scoped token required\"}");
    if(!std::strcmp(r->uri,"/api/light/v1/state")) {cJSON* snapshot;{Lock lock(*app);snapshot=light_state(esp_timer_get_time());}if(snapshot)cJSON_AddStringToObject(snapshot,"credential_scope",admin?"administrator":"lighting");return json(r,snapshot);}
    if(!admin)return fail(r,"403 Forbidden","{\"error\":\"Lighting credential cannot access this operation\"}");
    if(!std::strcmp(r->uri,"/api/integrations")) {cJSON* snapshot;{Lock lock(*app);snapshot=light_state(esp_timer_get_time());}return json(r,snapshot);}
    if(!std::strcmp(r->uri,"/api/rng/trace") || !std::strncmp(r->uri,"/api/rng/trace?",15)) {
        uint64_t after=0;
        if (httpd_req_get_url_query_len(r)) {
            char query[64], value[24];
            if (httpd_req_get_url_query_str(r,query,sizeof(query))!=ESP_OK ||
                httpd_query_key_value(query,"after",value,sizeof(value))!=ESP_OK ||
                !value[0] || std::strspn(value,"0123456789")!=std::strlen(value))
                return fail(r,"400 Bad Request","{\"error\":\"after must be an unsigned sequence number\"}");
            errno=0; after=std::strtoull(value,nullptr,10);
            if (errno==ERANGE) return fail(r,"400 Bad Request","{\"error\":\"after overflow\"}");
        }
        std::unique_ptr<TraceSnapshot> s(new (std::nothrow) TraceSnapshot);
        if (!s) return fail(r,"500 Internal Server Error","{\"error\":\"trace snapshot allocation failed\"}");
        {
            Lock lock(*app);
            s->rng=app->rng; s->walk=app->walk; s->settings=app->settings; s->health=app->health;
            s->color=app->color; s->latest_word=app->last_word; s->revision=app->revision;
            s->color_modes=app->color_modes;
            s->provenance=app->provenance; s->provenance_valid=app->provenance_valid;
            s->session_status=app->session.status();
            s->ready=entropy_ready_checked(); s->calibration_active=app->calibration.active();
            s->experiment_active=app->session.active(); s->now_us=esp_timer_get_time();
            s->output_schema=true;
        }
        return send_trace(r,*s,after);
    }
    if(!std::strcmp(r->uri,"/api/export")) {
        FILE* file; const char* export_path; const char* finalization_marker;
        { Lock lock(*app);
          if(app->session.active() || !app->session.available()) return fail(r,"409 Conflict","{\"error\":\"Stop a recorded session before export\"}");
          export_path=app->session.export_path();
          finalization_marker=app->session.export_finalization_marker();
          file=std::fopen(export_path,"r"); }
        if(!file) return fail(r,"500 Internal Server Error","{\"error\":\"Could not read session\"}");
        httpd_resp_set_type(r,"application/x-ndjson");
        httpd_resp_set_hdr(r,"Content-Disposition","attachment; filename=trial.ndjson");
        char buffer[1024]; size_t n; esp_err_t result=ESP_OK;
        while((n=std::fread(buffer,1,sizeof(buffer),file))>0) if((result=httpd_resp_send_chunk(r,buffer,n))!=ESP_OK) break;
        const bool bad=std::ferror(file); std::fclose(file);
        if(result==ESP_OK && !bad && finalization_marker)
            result=httpd_resp_send_chunk(r,finalization_marker,std::strlen(finalization_marker));
        if(result!=ESP_OK || bad) return ESP_FAIL;
        return httpd_resp_send_chunk(r,nullptr,0);
    }
    esp_err_t status_response=ESP_FAIL;
    const bool routed=dispatch_status_get<Lock>(r->uri,true,*app,
        [&](App& state) { status_response=json(r,duo_status(esp_timer_get_time())); },
        [&](App& current) {
        cJSON* j=cJSON_CreateObject();
        cJSON_AddStringToObject(j,"version",esp_app_get_description()->version);
        cJSON_AddNumberToObject(j,"api_schema",2);
        cJSON_AddStringToObject(j,"source",hardware_source_name);
        cJSON_AddNumberToObject(j,"uptime_s",esp_timer_get_time()/1e6);
        cJSON_AddNumberToObject(j,"free_heap",esp_get_free_heap_size());
        cJSON_AddNumberToObject(j,"min_heap",esp_get_minimum_free_heap_size());
        auto* stack=cJSON_AddObjectToObject(j,"stack");
        cJSON_AddNumberToObject(stack,"main_size_bytes",CONFIG_ESP_MAIN_TASK_STACK_SIZE);
        cJSON_AddNumberToObject(stack,"main_free_min_bytes",main_stack_free_bytes());
        cJSON_AddNumberToObject(stack,"http_size_bytes",http_stack_size);
        cJSON_AddNumberToObject(stack,"http_free_min_bytes",uxTaskGetStackHighWaterMark(nullptr));
        cJSON_AddNumberToObject(j,"hue",current.walk.hue()); cJSON_AddNumberToObject(j,"target_hue",current.walk.target());
        const auto now=esp_timer_get_time();
        cJSON* walk=cJSON_CreateObject();
        cJSON_AddNumberToObject(walk,"elapsed_us",now-current.walk_started_us);
        cJSON_AddNumberToObject(walk,"reset_count",static_cast<double>(current.walk_reset_count));
        cJSON_AddNumberToObject(walk,"last_reset_us",static_cast<double>(current.last_walk_reset_us));
        cJSON_AddStringToObject(walk,"last_reset_reason",current.last_walk_reset_reason);
        cJSON_AddStringToObject(walk,"last_reset_id",current.last_walk_reset_id);
        char boot_id[9]; std::snprintf(boot_id,sizeof(boot_id),"%08" PRIx32,current.rng.boot_id);
        cJSON_AddStringToObject(walk,"boot_id",boot_id);
        cJSON_AddStringToObject(walk,"settings_save_semantics","preserve; explicit /api/walk/restart resets");
        cJSON_AddItemToObject(j,"walk",walk);
        cJSON_AddItemToObject(j,"color",color_json(current.color,now));
        cJSON_AddItemToObject(j,"calibration",calibration_json(current.calibration,current.settings,now));
        cJSON_AddItemToObject(j,"rng",rng_json(current.rng,current.walk,current.settings,current.health,current.last_word,entropy_ready_checked(),now));
        cJSON_AddNumberToObject(j,"rng_words",static_cast<double>(current.health.words));
        cJSON_AddNumberToObject(j,"rng_ones",static_cast<double>(current.health.ones));
        cJSON_AddNumberToObject(j,"missed_slots",static_cast<double>(current.missed_slots));
        cJSON_AddBoolToObject(j,"rng_failed",current.health.failed()); cJSON_AddBoolToObject(j,"led_ok",current.led_ok);
        cJSON_AddItemToObject(j,"network",network_status()); cJSON_AddItemToObject(j,"session",current.session.status());
        cJSON_AddItemToObject(j,"duo",duo_status(now));
        cJSON_AddItemToObject(j,"palette",palette_status_json(current.color_modes,current.settings));
        auto* smart=cJSON_AddObjectToObject(j,"smart_home");
        cJSON_AddStringToObject(smart,"layer",layer_name(current.smart.output.layer));
        cJSON_AddBoolToObject(smart,"schedule_suppressed",current.smart.suppressed);
        cJSON_AddNumberToObject(smart,"underlying_mode",static_cast<int>(current.settings.mode));
        cJSON_AddNumberToObject(smart,"active_overrides",current.smart.light.active_count(now));
        cJSON_AddBoolToObject(smart,"volatile_lighting",current.smart.volatile_lighting);
        status_response=json(r,j);
    });
    if(routed) return status_response;
    if(!std::strcmp(r->uri,"/api/settings")) {
        Lock lock(*app);
        if(!lock.owns_lock()) return ESP_FAIL;
        return json(r,settings_json(app->settings));
    }
    return fail(r,"404 Not Found","{\"error\":\"Unknown route\"}");
}
static esp_err_t post(httpd_req_t* r) {
    headers(r);
    const bool admin=authorized(r);
    if(!admin && !lighting_authorized(r)) return fail(r,"401 Unauthorized","{\"error\":\"Invalid token or scope\"}");
    cJSON* j=body(r);
    if(!j) { httpd_resp_set_hdr(r,"Connection","close"); return fail(r,"400 Bad Request","{\"error\":\"Expected a JSON object, maximum 2048 bytes, depth 8, unique keys\"}"); }
    if(integration_route(r->uri)) {
        const auto reply=[&]()->std::pair<const char*,const char*> {
        Lock lock(*app);const int64_t now=esp_timer_get_time();LightCommand command;
        const uint8_t action=!std::strcmp(r->uri,"/api/light/v1/control")?2:!std::strcmp(r->uri,"/api/light/v1/cancel")?1:0;
        const bool route=!std::strcmp(r->uri,"/api/light/v1/control")||!std::strcmp(r->uri,"/api/light/v1/cancel")||!std::strcmp(r->uri,"/api/light/v1/alert");
        const bool valid=route&&parse_light_command(j,action,command);cJSON_Delete(j);
        if(!valid)return {"400 Bad Request","{\"error\":\"Invalid v1 command fields\"}"};
        if(!light_action_allowed(action,duo_role()==DuoRole::DetailsDisplay,app->session.active(),app->session.visual_audited(),app->calibration.active()))
            return {"409 Conflict","{\"error\":\"Output role or active recording/calibration protects this operation\"}"};
        auto result=app->smart.light.submit(command,now,app->color.frame.brightness,action==1,true);
        if(result==CommandResult::Applied && action==2) {
            Settings next=app->settings;next.enabled=command.enabled;next.brightness=command.brightness;
            next.starting_hue=command.hue;next.saturation=command.saturation;next.mode=static_cast<Mode>(command.mode);
            if(!oml::valid(next) || (command.persist && !save_settings(next)))return {"503 Service Unavailable","{\"error\":\"Lighting settings could not be saved\"}"};
            const auto before=app->settings;app->settings=next;++app->revision;
            app->smart.volatile_lighting=!command.persist;
            if(palette_changed(before,next))app->color_modes.reset(next.mode,next);
            app->rng.settings_changed(next,app->health.words,now,app->revision,before.sensitivity,false,palette_changed(before,next),app->color_modes);
        }
        if(result==CommandResult::Applied)result=app->smart.light.submit(command,now,app->color.frame.brightness,action==1,false,app->color.frame.logical_hue,app->color.frame.saturation);
        if(result==CommandResult::Applied || result==CommandResult::Duplicate)return {"200 OK",result==CommandResult::Duplicate?"{\"ok\":true,\"duplicate\":true}":"{\"ok\":true,\"duplicate\":false}"};
        return {result==CommandResult::Forbidden?"403 Forbidden":result==CommandResult::Full?"429 Too Many Requests":result==CommandResult::Invalid?"400 Bad Request":"409 Conflict",
            "{\"error\":\"Disabled, disallowed bypass/persistence, stale boot/deadline, full capacity or conflicting request ID\"}"};
        }();
        return fail(r,reply.first,reply.second); // never hold acquisition mutex during socket writes
    }
    if(!admin){cJSON_Delete(j);return fail(r,"403 Forbidden","{\"error\":\"Administrative credential required\"}");}
    if(!std::strcmp(r->uri,"/api/integrations") || !std::strcmp(r->uri,"/api/integrations/clock")) {
        Lock lock(*app);
        if(app->session.active()||app->calibration.active()){cJSON_Delete(j);return fail(r,"409 Conflict","{\"error\":\"Finish recording/calibration before configuration changes\"}");}
        if(!std::strcmp(r->uri,"/api/integrations/clock")) {const bool ok=app->smart.set_clock(j);cJSON_Delete(j);return fail(r,ok?"200 OK":"400 Bad Request",ok?"{\"ok\":true}":"{\"error\":\"Expected utc_seconds\"}");}
        auto* response=app->smart.configure(j,!app->health.failed() && entropy_ready_checked());cJSON_Delete(j);return response?json(r,response):fail(r,"400 Bad Request","{\"error\":\"Invalid configuration, storage or entropy unavailable\"}");
    }
    bool ok=false; const char* error="Operation unavailable or invalid parameters";
    {
        Lock lock(*app);
        const auto now=esp_timer_get_time();
        app->calibration.expire(now);
        if (app->health.failed() || !entropy_ready() || !app->led_ok) app->calibration.interrupt();
        if(!std::strcmp(r->uri,"/api/settings")) {
            Settings next=app->settings;
            if(!app->session.active() && !app->calibration.active() &&
               !cJSON_HasObjectItem(j,"channel_order_confirmed") && patch_settings(j,next)) {
                if (next.rgb_order!=app->settings.rgb_order) next.channel_order_confirmed=false;
                if (save_settings(next)) {
                    app->smart.volatile_lighting=false;
                    const auto before=app->settings;
                    const auto applied=apply_settings_preserving_walk(app->walk,before,next,true);
                    if (applied.committed_pending) app->rng.commit(applied.commit,app->health.words,now);
                    if (before.sample_hz!=next.sample_hz || before.accumulation_ms!=next.accumulation_ms ||
                        before.sensitivity!=next.sensitivity) ++app->sampling_revision;
                    if (before.frame_hz!=next.frame_hz) ++app->frame_revision;
                    if (palette_changed(before,next)) app->color_modes.reset(next.mode,next);
                    app->settings=next; ++app->revision;
                    app->rng.settings_changed(next,app->health.words,now,app->revision,
                                              before.sensitivity,applied.committed_pending,
                                               palette_changed(before,next),app->color_modes);
                    ok=true;
                }
            }
            error="Settings must be in range; stop trial/calibration first; confirmation is workflow-only; storage must be writable";
        } else if(!std::strcmp(r->uri,"/api/walk/restart")) {
            const auto* request=cJSON_GetObjectItemCaseSensitive(j,"request_id");
            if (cJSON_IsString(request) && std::strlen(request->valuestring)==32 &&
                std::strspn(request->valuestring,"0123456789abcdefABCDEF")==32) {
                if (app->reset_requests.contains(request->valuestring)) ok=true;
                else if (!app->session.active() && !app->calibration.active()) {
                    ++app->revision;
                    app->reset_walk(app->settings.starting_hue,"user_restart",now,request->valuestring);
                    ok=true;
                }
            }
            error="Restart requires a fresh 32-hex request_id and no active trial or calibration";
        } else if(!std::strcmp(r->uri,"/api/calibration/start")) {
            if (duo_role()!=DuoRole::DetailsDisplay && !app->session.active() && !app->health.failed() && entropy_ready() && app->led_ok)
                ok=app->calibration.start(app->settings.rgb_order,now);
            error="Stop the trial first; calibration requires healthy entropy and LED transmission";
        } else if(!std::strcmp(r->uri,"/api/calibration/observe")) {
            uint32_t run,step; TestColor seen;
            const auto* observation=cJSON_GetObjectItemCaseSensitive(j,"observed");
            if (step_request(j,run,step) && cJSON_IsString(observation) && parse_color(observation->valuestring,seen))
                ok=app->calibration.observe(run,step,seen,now);
            error="Refresh status: observation must identify the current successfully transmitted calibration step";
        } else if(!std::strcmp(r->uri,"/api/calibration/save")) {
            uint32_t run,step;
            if (step_request(j,run,step) && app->calibration.matches(run,step) &&
                app->calibration.ready() && app->calibration.presented()) {
                Settings next=app->settings;
                next.rgb_order=app->calibration.candidate_order(); next.channel_order_confirmed=true;
                if (save_settings(next)) {
                    app->smart.volatile_lighting=false;
                    const auto before=app->settings;
                    app->settings=next; app->calibration.saved(); ++app->revision;
                    app->rng.settings_changed(next,app->health.words,now,app->revision,
                                              before.sensitivity,false,before.mode!=next.mode,app->color_modes);
                    ok=true;
                }
            }
            error="Confirm all seven colors first; refresh the step token; settings storage must be writable";
        } else if(!std::strcmp(r->uri,"/api/calibration/cancel")) {
            uint32_t run,step;
            if (step_request(j,run,step) && app->calibration.matches(run,step)) { app->calibration.cancel(); ok=true; }
            error="Refresh status before cancelling this calibration run";
        } else if(!std::strcmp(r->uri,"/api/session/start")) {
            const bool visual=app->smart.light.enabled || app->smart.light.quiet.enabled;
            if(!(visual && cJSON_HasObjectItem(j,"study")) && duo_role()!=DuoRole::DetailsDisplay && !app->calibration.active() &&
               !app->health.failed() && entropy_ready() && app->led_ok) {
                ok=app->session.start(j,app->settings,hardware_source_name,app->settings.starting_hue,
                                      app->health.state(),app->provenance,app->provenance_valid,app->rng.boot_id,
                                      app->walk_reset_count+1,visual);
                if(ok) { ++app->revision; app->reset_walk(app->settings.starting_hue,"trial_start",now);app->session.visual_output(app->smart.output,esp_timer_get_time(),app->color.valid); }
            }
            error="Export and clear previous trial; provide condition, direction, protocol, samples and client_utc; RNG must be healthy";
        } else if(!std::strcmp(r->uri,"/api/session/stop")) { app->session.stop("user_stopped"); ok=true;
        } else if(!std::strcmp(r->uri,"/api/session/clear")) { ok=app->session.clear();
        } else if(!std::strcmp(r->uri,"/api/wifi")) { if(!app->session.active() && !app->calibration.active()) ok=network_configure(j);
        } else if(!std::strcmp(r->uri,"/api/wifi/recover")) { if(!app->session.active() && !app->calibration.active()) ok=network_recover();
        } else if(!std::strcmp(r->uri,"/api/duo/config")) {
            const auto* role=cJSON_GetObjectItemCaseSensitive(j,"role");
            const auto* mac=cJSON_GetObjectItemCaseSensitive(j,"peer_mac");
            const auto* key=cJSON_GetObjectItemCaseSensitive(j,"link_key");
            uint8_t peer[6]{},secret[16]{};
            auto parse_hex=[](const cJSON* value,uint8_t* output,size_t bytes) {
                if(!cJSON_IsString(value) || std::strlen(value->valuestring)!=bytes*2) return false;
                for(size_t i=0;i<bytes;++i) {
                    auto digit=[](char c)->int { return c>='0'&&c<='9'?c-'0':c<='f'&&c>='a'?c-'a'+10:c<='F'&&c>='A'?c-'A'+10:-1; };
                    const int high=digit(value->valuestring[2*i]),low=digit(value->valuestring[2*i+1]);
                    if(high<0 || low<0) return false;
                    output[i]=static_cast<uint8_t>((high<<4)|low);
                }
                return true;
            };
            const bool valid=cJSON_GetArraySize(j)==3 && cJSON_IsString(role) &&
                cJSON_IsString(mac) && cJSON_IsString(key) &&
                parse_hex(mac,peer,sizeof(peer)) && parse_hex(key,secret,sizeof(secret));
            if(valid && !app->session.active() && !app->calibration.active()) {
                const DuoRole selected=!std::strcmp(role->valuestring,"measurement_light")
                    ? DuoRole::MeasurementLight:!std::strcmp(role->valuestring,"details_display")
                    ? DuoRole::DetailsDisplay:DuoRole::Disabled;
                if(selected!=DuoRole::Disabled && !app->session.active() && !app->calibration.active())
                    ok=duo_configure(selected,peer,secret);
            }
            mbedtls_platform_zeroize(secret,sizeof(secret));
            error="Configure a supported role, peer STA MAC and matching 128-bit pair key; configuration is saved privately";
        } else if(!std::strcmp(r->uri,"/api/duo/unpair")) {
            if(!app->session.active() && !app->calibration.active()) ok=duo_unpair();
            error="Could not remove Duo peer configuration";
        }
    }
    cJSON_Delete(j);
    if(ok) return fail(r,"200 OK","{\"ok\":true}");
    cJSON* result=cJSON_CreateObject(); cJSON_AddStringToObject(result,"error",error);
    httpd_resp_set_status(r,"409 Conflict"); return json(r,result);
}
void server_start(App& state) {
    app=&state; httpd_handle_t server=nullptr; httpd_config_t config=HTTPD_DEFAULT_CONFIG();
    config.uri_match_fn=httpd_uri_match_wildcard; config.max_uri_handlers=2;
    config.stack_size=http_stack_size; config.max_open_sockets=4; config.lru_purge_enable=true;
    config.recv_wait_timeout=5; config.send_wait_timeout=5;
    ESP_ERROR_CHECK(httpd_start(&server,&config));
    httpd_uri_t handler={}; handler.uri="/*"; handler.method=HTTP_GET; handler.handler=get;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&handler));
    handler.method=HTTP_POST; handler.handler=post; ESP_ERROR_CHECK(httpd_register_uri_handler(server,&handler));
}
}
