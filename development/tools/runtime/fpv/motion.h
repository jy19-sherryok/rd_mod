#pragma once
#include <algorithm>
#include <cmath>

namespace rd::fpv {
// Retail helicopter descriptors and VitesseCombat use 52 units per km/h.
// Map-distance units/metre are a different conversion, unsuitable for speed.
inline double helicopter_speed(double kmh) { return kmh*52.0; }

template<class Vector>
bool advance_motion(Vector& position,Vector& velocity,const Vector& goal,double speed,double seconds) {
    if (!std::isfinite(seconds) || seconds<=0 || !std::isfinite(speed) || speed<0) return false;
    const double dx=goal.x-position.x,dy=goal.y-position.y,dz=goal.z-position.z;
    const double length=std::hypot(std::hypot(dx,dy),dz);
    if (!std::isfinite(length)) return false;
    const double ratio=length>0 ? std::min(speed*seconds/length,1.0) : 0;
    const Vector next{static_cast<decltype(position.x)>(position.x+dx*ratio),
                      static_cast<decltype(position.y)>(position.y+dy*ratio),
                      static_cast<decltype(position.z)>(position.z+dz*ratio)};
    velocity={static_cast<decltype(position.x)>((next.x-position.x)/seconds),
              static_cast<decltype(position.y)>((next.y-position.y)/seconds),
              static_cast<decltype(position.z)>((next.z-position.z)/seconds)};
    position=next;
    return true;
}

template<class Vector>
bool brake_motion(Vector& position,Vector& velocity,double deceleration,double seconds) {
    if (!std::isfinite(seconds) || seconds<=0 || !std::isfinite(deceleration) || deceleration<=0) return false;
    const double speed=std::hypot(std::hypot(velocity.x,velocity.y),velocity.z);
    if (!std::isfinite(speed)) return false;
    const double duration=std::min(seconds,speed/deceleration);
    const double step=speed>0 ? (speed*duration-0.5*deceleration*duration*duration)/speed : 0;
    position={static_cast<decltype(position.x)>(position.x+velocity.x*step),
              static_cast<decltype(position.y)>(position.y+velocity.y*step),
              static_cast<decltype(position.z)>(position.z+velocity.z*step)};
    const double ratio=speed>0 ? std::max(0.0,speed-deceleration*seconds)/speed : 0;
    velocity={static_cast<decltype(position.x)>(velocity.x*ratio),
              static_cast<decltype(position.y)>(velocity.y*ratio),
              static_cast<decltype(position.z)>(velocity.z*ratio)};
    return true;
}
} // namespace rd::fpv
