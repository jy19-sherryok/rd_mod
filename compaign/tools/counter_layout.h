#pragma once
#include <cmath>

namespace ub {
struct Pair {float x,y;};
inline void varyCounter(const unsigned char* guid,Pair& xy,Pair& dir) {
    // Stable per descriptor. Keep the center within 8% of a native grid cell.
    constexpr float tau=6.283185307f;
    float angle=float(guid[10])*tau/256;
    float radius=900.f+float(guid[11])*1100.f/255.f;
    xy.x+=std::cos(angle)*radius;
    xy.y+=std::sin(angle)*radius;
    float turn=(float(guid[12])-127.5f)*(.245f/127.5f);
    float c=std::cos(turn),s=std::sin(turn);
    dir={dir.x*c-dir.y*s,dir.y*c+dir.x*s};
}
}
