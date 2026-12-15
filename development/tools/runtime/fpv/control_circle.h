#pragma once
#include <algorithm>
#include <cmath>

namespace rd::fpv {
// XY map distance. A disabled limit leaves other operators untouched.
template<class Vector> struct ControlCircle {
    double radius=0;
    Vector centre{};
    bool stop_requested=false;

    bool outside(const Vector& p) const {
        const double dx=double(p.x)-centre.x,dy=double(p.y)-centre.y;
        return radius>0 && dx*dx+dy*dy>radius*radius;
    }
    // Only the aircraft's own movement is clipped. Moving the centre past a
    // stationary aircraft must be detected before projecting any new position.
    Vector constrain(const Vector& current,Vector next) {
        if(!radius)return next;
        if(outside(current))return current;
        if(!outside(next))return next;
        stop_requested=true;
        const double dx=double(next.x)-centre.x,dy=double(next.y)-centre.y;
        const double scale=radius/std::hypot(dx,dy);
        next.x=static_cast<float>(centre.x+dx*scale);
        next.y=static_cast<float>(centre.y+dy*scale);
        // A float rounded outward must not turn a boundary stop into link loss.
        if(outside(next)) {
            next.x=std::nextafter(next.x,centre.x);
            next.y=std::nextafter(next.y,centre.y);
        }
        return outside(next)?current:next;
    }
};
} // namespace rd::fpv
