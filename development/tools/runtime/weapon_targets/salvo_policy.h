#pragma once
#include <cmath>
#include <algorithm>

namespace rd::salvo {
// Positions throughout this policy are game coordinates, including altitude.
template<class V> bool valid_point(V plane,V point,double minimum) {
    const double distance=std::hypot(double(point.x)-plane.x,double(point.y)-plane.y);
    return std::isfinite(plane.z) && std::isfinite(distance) && distance>minimum;
}
template<class V> bool in_envelope(V plane,V point,double minimum,double live_range){
    return valid_point(plane,point,minimum) && std::isfinite(live_range) && live_range>0 &&
        std::hypot(double(point.x)-plane.x,double(point.y)-plane.y)<=1.5*live_range;
}
template<class V> V at_altitude(V plane,V point) {
    point.z=plane.z;
    return point;
}
template<class V> bool inside(V origin,V forward,V target) {
    const double x=double(target.x)-origin.x,y=double(target.y)-origin.y,z=double(target.z)-origin.z;
    const double a=forward.x,b=forward.y,c=forward.z;
    const double dot=x*a+y*b+z*c;
    return dot>0 && std::isfinite(dot) && 4*dot*dot>=3*(x*x+y*y+z*z)*(a*a+b*b+c*c);
}
// Aim past the marker before the next native collision segment can touch it.
// The extended aim is on the original line even if the aircraft has turned.
template<class V> V aim(V plane,V point,V now,double step,double budget) {
    const double dx=double(point.x)-plane.x,dy=double(point.y)-plane.y;
    const double length=std::hypot(dx,dy);
    const double progress=((now.x-plane.x)*dx+(now.y-plane.y)*dy)/length;
    if(progress+step<length)return at_altitude(plane,point);
    const double scale=(progress+step+budget)/length;
    return {static_cast<float>(plane.x+dx*scale),static_cast<float>(plane.y+dy*scale),plane.z};
}
// Keep the native salvo open by staging just the next round. The native
// charge consumes the current round and controls the next permissible tick.
inline bool stage_next(unsigned& reserve,unsigned& loaded,unsigned cost,unsigned available,unsigned capacity) {
    if(!cost || available<=1 || available>capacity || loaded!=cost ||
       reserve/cost!=available-1 || cost>~0u/2)return false;
    reserve-=cost;
    loaded+=cost;
    return true;
}
enum class Phase { Search, Tracking, Native };
struct State {
    Phase phase=Phase::Search;
    unsigned target=~0u;
    bool acquire(unsigned id) {
        if(phase!=Phase::Search || id==~0u)return false;
        phase=Phase::Tracking;
        target=id;
        return true;
    }
    bool lose() {
        if(phase!=Phase::Tracking)return false;
        phase=Phase::Native;
        return true;
    }
    bool owns_point(double travelled,double budget) const {
        return phase==Phase::Search && travelled>=0 && travelled<budget;
    }
};
}
