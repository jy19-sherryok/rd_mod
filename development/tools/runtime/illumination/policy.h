#pragma once
#include <cmath>
#include <vector>
#include <algorithm>
namespace rd::illumination {
struct Area {float x,y;unsigned born;};
inline bool active(unsigned now,unsigned born,unsigned duration) {return now>=born && now-born<duration;}
inline bool inside(float x,float y,float cx,float cy,float radius) {
    if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(cx)||!std::isfinite(cy)||!std::isfinite(radius)||radius<0)return false;
    const double dx=static_cast<double>(x)-cx,dy=static_cast<double>(y)-cy;
    return dx*dx+dy*dy<=static_cast<double>(radius)*radius;
}
inline float factor(const std::vector<Area>& areas,float x,float y,unsigned tick,unsigned duration,float radius,float reduction) {
    for(const auto& a:areas)if(active(tick,a.born,duration)&&inside(x,y,a.x,a.y,radius))return reduction;
    return 1;
}
}
