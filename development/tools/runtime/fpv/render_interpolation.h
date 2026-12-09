#pragma once
#include "../smoke_self/ability.h"
#include <algorithm>
#include <cstdint>

namespace rd::fpv {
// Rendering only: interpolate observed endpoints, never extrapolate or alter IA.
class RenderEndpoints {
    smoke::Vec3 from_start_{},to_start_{},from_goal_{},to_goal_{};
    std::uint64_t started_=0,last_sample_=0,duration_=200;
    unsigned tick_=0;
    bool ready_=false;
    smoke::Vec3 blend(smoke::Vec3 start,smoke::Vec3 goal,std::uint64_t now) const {
        const double t=std::clamp(static_cast<double>(now>=started_ ? now-started_ : 0)/duration_,0.0,1.0);
        return {start.x+(goal.x-start.x)*t,start.y+(goal.y-start.y)*t,start.z+(goal.z-start.z)*t};
    }
public:
    smoke::Vec3 from(std::uint64_t now) const { return blend(from_start_,from_goal_,now); }
    smoke::Vec3 to(std::uint64_t now) const { return blend(to_start_,to_goal_,now); }
    void sample(smoke::Vec3 source,smoke::Vec3 destination,unsigned tick,std::uint64_t now) {
        if (!ready_ || tick<tick_) {
            from_start_=from_goal_=source; to_start_=to_goal_=destination;
            tick_=tick; started_=last_sample_=now; duration_=200; ready_=true;
        } else if (tick!=tick_) {
            from_start_=from(now); to_start_=to(now);
            from_goal_=source; to_goal_=destination;
            // Follow the actual sample cadence (including game speed changes).
            duration_=std::clamp<std::uint64_t>(now>=last_sample_ ? now-last_sample_ : 1,1,10000);
            tick_=tick; started_=last_sample_=now;
        }
    }
};
} // namespace rd::fpv
