#pragma once
#include <cstring>
namespace oml {
// Route ownership is centralized here: each authenticated status endpoint
// acquires exactly one application lock. The response callback must not reacquire
// it; the dispatcher releases the lock before returning to the HTTP handler.
template<class Lock,class App,class DuoResponse,class StatusResponse>
bool dispatch_status_get(const char* uri,bool authenticated,App& app,
                         DuoResponse&& duo_response,StatusResponse&& status_response) {
    if(!authenticated || !uri) return false;
    const bool duo=std::strcmp(uri,"/api/duo")==0;
    const bool status=std::strcmp(uri,"/api/status")==0;
    if(!duo && !status) return false;
    Lock lock(app);
    if(!lock.owns_lock()) return false;
    if(duo) duo_response(app);
    else status_response(app);
    return true;
}
}
