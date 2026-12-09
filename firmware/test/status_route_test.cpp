#include "../main/api/app_lock.hpp"
#include "../main/api/status_route.hpp"
#include <atomic>
#include <cassert>
#include <chrono>
#include <initializer_list>
#include <mutex>
#include <thread>

struct TestSemaphore { std::timed_mutex mutex; };
BaseType_t xSemaphoreTake(SemaphoreHandle_t semaphore,TickType_t) {
    return semaphore->mutex.try_lock_for(std::chrono::milliseconds(60))?pdTRUE:pdFALSE;
}
BaseType_t xSemaphoreGive(SemaphoreHandle_t semaphore) {
    semaphore->mutex.unlock(); return pdTRUE;
}

struct TestApp {
    TestSemaphore semaphore;
    SemaphoreHandle_t mutex=&semaphore;
    bool trial_active=true;
    std::atomic<unsigned> duo_responses{0},status_responses{0};
    std::atomic<unsigned> acquisitions{0},renders{0},recording_ticks{0};
};
class TestLock:public oml::AppLock {
public:
    explicit TestLock(TestApp& app):AppLock(app.mutex) {}
};

static bool dispatch(TestApp& app,const char* uri,bool authenticated) {
    return oml::dispatch_status_get<TestLock>(uri,authenticated,app,
        [](TestApp& locked) {
            assert(locked.trial_active); // GET must work during a running trial.
            ++locked.duo_responses;
        },
        [](TestApp& locked) {
            assert(locked.trial_active);
            ++locked.status_responses;
        });
}

int main() {
    TestApp app;
    std::atomic<bool> stop{false};
    std::thread main_loop([&] {
        while(!stop.load()) {
            TestLock lock(app);
            if(lock.owns_lock()) {
                ++app.acquisitions;
                ++app.renders;
                ++app.recording_ticks;
            }
            std::this_thread::yield();
        }
    });
    for(const char* uri:{"/api/duo","/api/status"}) {
        assert(dispatch(app,uri,true));
        const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(1);
        const auto prior=app.recording_ticks.load();
        while(app.recording_ticks.load()==prior && std::chrono::steady_clock::now()<deadline)
            std::this_thread::yield();
        assert(app.recording_ticks>prior);
    }
    assert(app.duo_responses==1 && app.status_responses==1);
    assert(!dispatch(app,"/api/duo",false));
    assert(app.duo_responses==1);

    // Simulate accidentally nesting the production dispatcher while the same
    // application lock is held: the timed host semaphore must fail closed.
    {
        TestLock outer(app);
        assert(outer.owns_lock());
        assert(!dispatch(app,"/api/duo",true));
    }
    stop=true; main_loop.join();
    assert(app.acquisitions>0 && app.renders>0 && app.recording_ticks>0);
    return 0;
}
