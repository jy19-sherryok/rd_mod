#pragma once
#include <algorithm>
#include <array>
#include <cmath>

namespace showroom {
struct Point { float x,y,z; };
struct DisplayUnit {
    std::array<unsigned char,16> id;
    unsigned extent;
    float body[6];
};
// The waterline and the deck extend to both ends. The high point is a
// mast, not a wall running the length of the ship.
inline Point fitShip(const DisplayUnit& ship,Point center,Point eye,Point dir) {
    const float h=std::hypot(dir.x,dir.y);
    if(!(h>.01f))return eye;
    const float x=dir.x/h,y=dir.y/h;
    const float top=ship.body[5],lift=.39f*top;
    float distance=std::max(.87f*ship.extent,2.95f*top);
    for(unsigned i=0;i<4;++i) {
        const float px=ship.body[(i&1)?3:0],py=ship.body[(i&2)?4:1];
        const float along=px*x+py*y,across=std::abs(px*y-py*x);
        for(float z:{-lift,.24f*top-lift}) {
            const float depth=along*h+z*dir.z;
            const float up=-along*dir.z+z*h;
            const float vertical=up*(up>0 ? 4.5f : -2.7f);
            distance=std::max(distance,std::max(2.72f*across,vertical)-depth);
        }
    }
    // Keep the long end of the native wheel range available beyond the fit.
    const float raw=std::hypot(std::hypot(center.x-eye.x,center.y-eye.y),center.z-eye.z);
    distance=std::max(raw,distance+.8f*std::clamp(raw-13000.f,0.f,11000.f));
    return {center.x-distance*dir.x,center.y-distance*dir.y,center.z+lift-distance*dir.z};
}
struct Selection {
    const DisplayUnit *primary, *comparison;
    bool paired;
    static unsigned span(const DisplayUnit* p) { return p ? p->extent : 0; }
    unsigned total() const { return span(primary)+span(comparison); }
    float offset() const { return paired ? total()*.25f+2200.f : 0.f; }
    // Keep the stock camera's near-face clearance on large airframes too.
    // Both the nose/tail depth and the projected span vary with azimuth.
    float clearance(Point forward) const {
        const float h=std::hypot(forward.x,forward.y);
        if(!(h>.32f))return 0.f;
        const float x=forward.x/h,y=forward.y/h;
        float result=0.f;
        for(unsigned n=0;n<(paired?2u:1u);++n) {
            const auto* plane=n ? comparison : primary;
            const float offsetY=n ? -offset() : offset();
            // A ground unit in a mixed comparison retains the native pad.
            const float pad=plane ? .92f*plane->extent : 2000.f;
            for(int i=0;i<4;++i) {
                const float px=plane ? plane->body[(i&1)?3:0] : ((i&1)?1200.f:-1200.f);
                const float py=offsetY+(plane ? plane->body[(i&2)?4:1] : ((i&2)?1200.f:-1200.f));
                const float depth=-(px*x+py*y);
                const float across=std::abs(px*y-py*x);
                // Fit the closest corner and both lateral extremities, even
                // when two aircraft are separated by the comparison pads.
                result=std::max(result,depth+std::max(pad,2.05f*across));
            }
        }
        return result;
    }
    const float* bounds(float relativeY,const float* box) const {
        // Retain game bounds (including moving parts and stores). The runway
        // sub-depiction is over 230k wide, registered aircraft below 30k.
        if(box[3]-box[0]<60000.f && box[4]-box[1]<60000.f)return box;
        const auto* plane=paired && relativeY<0.f ? comparison : primary;
        return plane ? plane->body : box;
    }
};
struct Orbit {
    Point last{};
    bool valid=false;
    void reset() { valid=false; }
    Point position(Point aim,Point forward,float distance) {
        double x=forward.x,y=forward.y,z=forward.z;
        double length=std::sqrt(x*x+y*y);
        double scale=distance/length;
        Point next{float(aim.x-x*scale),float(aim.y-y*scale),float(aim.z-z*scale)};
        if(valid && std::abs(next.x-last.x)<=.5f && std::abs(next.y-last.y)<=.5f &&
           std::abs(next.z-last.z)<=.5f) return last;
        valid=true;
        last=next;
        return last;
    }
    Point stabilize(Point aim,Point eye,Point forward,float minimum=0.f) {
        // Compute from the marker every frame. Never shrink the previous
        // eye by multiplying its distance by the pitch cosine again.
        const float h=std::hypot(forward.x,forward.y);
        const float along=(aim.x-eye.x)*forward.x+(aim.y-eye.y)*forward.y;
        if(!(h>.32f && along>0.f))return eye;
        const float range=along/h;
        return position(aim,forward,range>minimum+.5f ? range : minimum);
    }
};
}
