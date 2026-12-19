#pragma once
#include <cmath>
namespace showroom {
struct Point { float x,y,z; };
constexpr float hangarRadius(float extent) {
    return extent*1.01f>3880.f ? extent*1.01f : 3880.f;
}
constexpr float apronRadius(unsigned extent,bool paired) {
    // Keep one lens position across comparable airframes. Do not zoom
    // back and forth for different wing tips or a change of armament.
    unsigned span=paired || extent>5300 ? extent :
                  extent<=3600 ? 3600 : extent<=4550 ? 4550 : 5300;
    return 1.45f*span+(paired?8000.f:0.f);
}
struct Orbit {
    Point last{};
    bool valid=false;
    void reset() { valid=false; }
    Point position(Point aim,Point forward,float distance) {
        // Reconstruct from the centre instead of repeatedly translating
        // an already rounded world position. The pitch comes from the viewer.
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
};
// The camera translates along the full forward axis. Only its horizontal
// projection contributes to the separation used for framing.
constexpr float correction(float radius,float projected,float horizontalSquared) {
    // World coordinates around 2.2 million quantize to quarter-unit steps.
    // Do not shift the camera back and forth inside this rounding band.
    return projected>0 && projected<radius-.5f && horizontalSquared>.5f
         ? (projected-radius)/horizontalSquared : 0.f;
}
}
