#pragma once
#include "heat_contact.h"

namespace rd::hull {
using heat::Point;

// Bounds are in the packed mesh's local frame. Keep only the centre of
// the hull at the waterline. Masts, bow tips and the stern are excluded.
inline bool interior(const float* box,const Point& start,const Point& end,double& t){
    const double x=.5*std::min(-box[0],box[3]);
    const double y=.5*std::min(-box[1],box[4]);
    const Point lo{-x,-y,std::max(-300.,double(box[2]))};
    const Point hi{x,y,std::min(800.,.16*box[5])};
    if(!(x>0 && y>0 && lo[2]<hi[2]))return false;
    double enter=0,leave=1;
    for(unsigned i=0;i<3;++i){
        if(!std::isfinite(start[i]) || !std::isfinite(end[i]))return false;
        const double v=end[i]-start[i];
        if(v==0){
            if(start[i]<=lo[i] || start[i]>=hi[i])return false;
            continue;
        }
        double a=(lo[i]-start[i])/v,b=(hi[i]-start[i])/v;
        if(a>b)std::swap(a,b);
        enter=std::max(enter,a);
        leave=std::min(leave,b);
        if(enter>=leave)return false;
    }
    // A point just inside the hull avoids an edge-only contact after rounding.
    t=enter+(leave-enter)*.01;
    return true;
}

inline bool eligible(unsigned target,unsigned kind,float flight,bool antiship,bool hostile){
    return target!=~0u && kind==7 && flight>=0.f && flight<=.20001f && antiship && hostile;
}

template<class Vec>
inline bool supplement(const float* box,const float* matrix,const Vec& travel,float phase,
                       const Vec& a,const Vec& b,Vec& impact,float& fraction){
    // The ship moved during this tick. Compare both ends in its local frame.
    const Vec relative{a.x+travel.x,a.y+travel.y,a.z+travel.z};
    if(!(phase>=0.f && phase<=1.f))return false;
    const float left=1.f-phase;
    const Vec finish{b.x+left*travel.x,b.y+left*travel.y,b.z+left*travel.z};
    double t=0;
    if(!interior(box,heat::local(matrix,relative),heat::local(matrix,finish),t))return false;
    fraction=static_cast<float>(t);
    impact={a.x+(b.x-a.x)*fraction,a.y+(b.y-a.y)*fraction,a.z+(b.z-a.z)*fraction};
    return true;
}
}
