#pragma once
#include <algorithm>
#include <cmath>

namespace ub {
constexpr float width=11199552, height=7864320, terrain=13119552;

// Project the four viewport corners onto the sea plane. Clip the view, not
// just its aim point. The NDF fixes vertical FOV at 45 degrees with no roll.
inline void constrain(float* v, float aspect) {
    const float fx=v[11], fy=v[12], down=-v[13], h=v[9]-6450;
    const float horizontal=std::hypot(fx,fy);
    if (!(h>0 && down>.50f && horizontal>.01f)) return;
    const float dx=fx/horizontal, dy=fy/horizontal;
    constexpr float half=.414214f;
    float left=0, right=0, top=0, bottom=0;
    for (float y : {-half,half}) {
        const float depth=h/(down-y*horizontal);
        const float reach=depth*(horizontal+y*down);
        for (float x : {-half*aspect,half*aspect}) {
            const float px=reach*dx+depth*x*dy;
            const float py=reach*dy-depth*x*dx;
            left=std::min(left,px);
            right=std::max(right,px);
            top=std::min(top,py);
            bottom=std::max(bottom,py);
        }
    }
    // Clear the shader's fade at the outer rim. Permit the player to
    // approach coastal sectors more closely as the camera descends.
    const float rim=std::min(420000.f,100000.f+h*.16f);
    const float cx=h*fx/down, cy=h*fy/down;
    const float minX=rim-left, minY=rim-top;
    // Leave room to select the easternmost island beside the order panel.
    const float maxX=std::min(terrain-rim-right,width-cx-.22f*(right-cx));
    const float maxY=std::min(terrain-rim-bottom,height-cy-.70f*(bottom-cy));
    auto shift=[](float pos,float low,float high) {
        return (low<high ? std::clamp(pos,low,high) : (low+high)*.5f)-pos;
    };
    const float x=shift(v[7],minX,maxX), y=shift(v[8],minY,maxY);
    // Ground target, zero-height intersection and eye must stay collinear.
    for (int i : {1,4,7}) {
        v[i]+=x;
        v[i+1]+=y;
    }
}
}
