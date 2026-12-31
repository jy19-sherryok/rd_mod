#pragma once
#include "tag_index.h"
#include "vertical.h"
#include "../missile/trajectory.h"

#ifdef RD_LAND_VLS
namespace rd::weapon_targets::land_vls {
using rd::missile::Vec3;

inline const data::LandVls* profile(const data::Guid& ammo){
    const auto key=rd::spectrum::canonical(ammo);
    for(const auto& p:data::land_vls)if(p.ammo==key)return &p;
    return nullptr;
}
template<class Vec> bool upright(const Vec& v){
    // HQ-17 has an internal launcher but can also publish an inclined launch.
    return v.z>0 && v.z*v.z>=.99f*(v.x*v.x+v.y*v.y+v.z*v.z);
}
inline double active_fraction(unsigned completed){
    // The interval 0.4..0.6 s contains only 0.1 s of assisted travel.
    return std::clamp(double(completed+1)-data::land_vls_delay/.2,0.,1.);
}
struct Bend {
    Vec3 offset, direction;
    bool aligned;
};
inline double dot(Vec3 a,Vec3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}

// Reuse the distance and aim (including native miss offsets) of this simulation
// step. The first part of a split tick keeps the game's original displacement.
// The remaining distance follows a circular arc, then the tangent to the aim.
inline bool bend(Vec3 start,Vec3 end,Vec3 aim,double fraction,Bend& out){
    const double radius=data::land_vls_radius*520./7.;
    if(!finite(start)||!finite(end)||!finite(aim)||!(fraction>0 && fraction<=1))return false;
    const double travel=length(end-start);
    if(travel<1. || length(aim-start)<=travel+2*radius)return false;
    const Vec3 forward=(end-start)*(1./travel);
    const double usable=travel*fraction;
    const Vec3 origin=end-forward*usable;
    const Vec3 delta=aim-origin;
    const double along=dot(delta,forward);
    const Vec3 transverse=delta-forward*along;
    const double across=length(transverse);
    if(across<.01)return false;
    const Vec3 side=transverse*(1./across);
    const double to_center=std::hypot(along,across-radius);
    if(to_center<=radius)return false;
    const double angle=std::atan2(across-radius,along)+std::asin(radius/to_center);
    if(!(angle>0))return false;
    const double turn=std::min(angle,usable/radius);
    const double c=std::cos(turn),s=std::sin(turn);
    out.direction=forward*c+side*s;
    out.offset=forward*(radius*s-usable)+side*(radius*(1-c))
               +out.direction*std::max(0.,usable-radius*turn);
    out.aligned=turn>=angle;
    return finite(out.offset)&&finite(out.direction);
}
} // namespace rd::weapon_targets::land_vls
#endif
