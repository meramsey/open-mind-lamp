#pragma once
#include "FreeRTOS.h"
struct TestSemaphore;
using SemaphoreHandle_t=TestSemaphore*;
BaseType_t xSemaphoreTake(SemaphoreHandle_t,TickType_t);
BaseType_t xSemaphoreGive(SemaphoreHandle_t);
