#pragma once
#include <cmath>
namespace rd::ew {
inline bool inside(double x,double y,double centre_x,double centre_y,double radius=2000) {
    if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(centre_x)||!std::isfinite(centre_y))return false;
    const double dx=x-centre_x,dy=y-centre_y;
    return dx*dx+dy*dy<=radius*radius;
}
}
