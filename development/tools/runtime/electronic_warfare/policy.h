#pragma once
#include <cmath>
#include <algorithm>
namespace rd::ew {
inline bool inside(double x,double y,double centre_x,double centre_y,double radius=2000) {
    if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(centre_x)||!std::isfinite(centre_y))return false;
    const double dx=x-centre_x,dy=y-centre_y;
    return dx*dx+dy*dy<=radius*radius;
}
// The game stores ECM as a negative fractional hit-roll modifier.
inline float aura_ecm(float original,float bonus,float scale) {
    if(!(scale>0) || !std::isfinite(scale) || original<=-1.0f)return original;
    return std::max(-1.0f,original-bonus*scale);
}
}
