#pragma once
#include <cmath>
namespace rd::firefighter {
inline bool inside(float x,float y,float center_x,float center_y,float radius) {
    if(!std::isfinite(x) || !std::isfinite(y) || !std::isfinite(center_x) || !std::isfinite(center_y) || !std::isfinite(radius) || radius<0)return false;
    const double dx=static_cast<double>(x)-center_x,dy=static_cast<double>(y)-center_y;
    return dx*dx+dy*dy<=static_cast<double>(radius)*radius;
}
}
