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
}
