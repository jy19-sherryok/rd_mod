#pragma once
#include <algorithm>
#include <array>
#include <cmath>

namespace rd::heat {
using Point=std::array<double,3>;
// B50580 returns a row-major world transform. Project onto its three axes.
template<class V> inline Point local(const float* m,const V& point){
    const double x=point.x-m[3],y=point.y-m[7],z=point.z-m[11];
    return {x*m[0]+y*m[4]+z*m[8],x*m[1]+y*m[5]+z*m[9],x*m[2]+y*m[6]+z*m[10]};
}
inline bool crosses(const Point& a,const Point& b,const Point& lo,const Point& hi){
    double first=0,last=1;
    for(unsigned axis=0;axis<3;++axis){
        const double v=b[axis]-a[axis];
        if(!std::isfinite(a[axis]) || !std::isfinite(v))return false;
        if(v==0){
            if(a[axis]<=lo[axis] || a[axis]>=hi[axis])return false;
            continue;
        }
        double l=(lo[axis]-a[axis])/v,h=(hi[axis]-a[axis])/v;
        if(l>h)std::swap(l,h);
        first=std::max(first,l);
        last=std::min(last,h);
        if(first>=last)return false;
    }
    return true;
}
// Local model units, 219.56 per real metre. Conservative inner volumes
// only. The overall AABB includes the barrel, tracks and roof fittings.
inline bool z100_core(const Point& a,const Point& b){
    return crosses(a,b,{-680,-295,55},{680,295,330}) ||
           crosses(a,b,{-240,-190,330},{195,190,490});
}
inline bool candidate(unsigned victim,unsigned aimed,unsigned kind,float flight,float distance,float radius){
    return aimed!=~0u && victim==aimed && kind==7 && flight>=0 && flight<=.20001f &&
           radius>0 && distance>=radius && std::isfinite(distance);
}
}
