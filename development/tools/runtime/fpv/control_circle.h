#pragma once
#include <algorithm>
#include <cmath>
#include "motion.h"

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
    // A moving operator can leave a hovering drone outside. Recover at flight
    // speed, with a small margin against centre jitter. Never chase an
    // approaching operator once back inside or pull an in-range drone along.
    Vector recover(Vector p,double inset,double speed,double seconds) const {
        if (!outside(p)) return p;
        const double dx=double(p.x)-centre.x,dy=double(p.y)-centre.y;
        const double scale=(radius-std::clamp(inset,0.,radius))/std::hypot(dx,dy);
        const Vector goal{static_cast<float>(centre.x+dx*scale),
                          static_cast<float>(centre.y+dy*scale),p.z};
        Vector velocity{};
        advance_motion(p,velocity,goal,speed,seconds);
        return p;
    }
    // Clip player orders. While outside, only the recovery controller writes XY.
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
