#pragma once
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
namespace oml {
class AppLock {
    SemaphoreHandle_t mutex_;
    bool locked_;
public:
    explicit AppLock(SemaphoreHandle_t mutex)
        : mutex_(mutex),locked_(mutex_ && xSemaphoreTake(mutex_,portMAX_DELAY)==pdTRUE) {}
    ~AppLock() { if(locked_) xSemaphoreGive(mutex_); }
    bool owns_lock() const { return locked_; }
    AppLock(const AppLock&)=delete;
    AppLock& operator=(const AppLock&)=delete;
};
}
