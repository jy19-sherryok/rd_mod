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
    float match_radius_=13.f;
    float missing_=0.f;
public:
    void publish(std::vector<Circle> values,float match_radius=13.f,float missing=1.f) {
        std::lock_guard<std::mutex> guard(lock_);
        circles_.swap(values);
        match_radius_=match_radius;
        missing_=missing;
    }
    float at(float x,float y) {
        std::lock_guard<std::mutex> guard(lock_);
        float best=match_radius_*match_radius_,value=missing_;
        for(const auto& c:circles_) {
            const float dx=x-c.x,dy=y-c.y;
            const float distance=dx*dx+dy*dy;
            if(distance<best || (distance==best && c.scale>value)){best=distance;value=c.scale;}
        }
        return value;
    }
};
}
