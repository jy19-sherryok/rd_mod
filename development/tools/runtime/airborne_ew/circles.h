#pragma once
#include <mutex>
#include <vector>
#include <utility>
namespace rd::air_ew {
struct Circle {float x,y,scale;};
// Render workers must never acquire the simulation/UI lock: native panel
// construction can wait for these workers while holding that lock.
class CircleSnapshot {
    std::mutex lock_;
    std::vector<Circle> circles_;
public:
    void publish(std::vector<Circle> values) {
        std::lock_guard<std::mutex> guard(lock_);circles_.swap(values);
    }
    float at(float x,float y) {
        std::lock_guard<std::mutex> guard(lock_);
        for(const auto& c:circles_) {
            const float dx=x-c.x,dy=y-c.y;
            if(dx*dx+dy*dy<=13.0f*13.0f)return c.scale;
        }
        return 1.0f;
    }
};
}
