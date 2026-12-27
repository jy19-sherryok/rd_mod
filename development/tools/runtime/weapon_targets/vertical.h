#pragma once
#include <cmath>

// Distances are expressed in the game's range scale, independent of mesh dimensions.
namespace rd::vertical {
constexpr float units=520.f/7.f, altitude=500.f*units, dt=.2f;
constexpr unsigned steps=3;
inline float height(float launch,unsigned step){
    return launch+altitude*(step>=steps?1.f:float(step)/steps);
}
inline bool driving(float vx,float vy){return vx*vx+vy*vy>1.f;}
inline float pitch(bool moving){return moving?0.f:1.5707963f;}
inline float speed(){return altitude/(steps*dt);}
// A vertical launcher points away from every sea-level aim point once
// above the deck. The retail passed-target test uses the pose, not the
// movement's next direction. Limit the correction to the launch interval.
template<class Vec> inline bool launch_heading(unsigned step,const Vec& p,const Vec& aim,
                                               const Vec& forward,Vec& heading){
    if(step>steps)return false;
    const float x=aim.x-p.x,y=aim.y-p.y,z=aim.z-p.z;
    const float n2=x*x+y*y;
    if(!(n2>1.f) || !std::isfinite(n2) ||
       !(x*forward.x+y*forward.y+z*forward.z<0.f))return false;
    const float n=std::sqrt(n2);
    heading=Vec{x/n,y/n,0.f};
    return true;
}
}
