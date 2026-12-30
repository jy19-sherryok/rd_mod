#pragma once
#include "weapon_targets_data.h"
#include <algorithm>
#include <cmath>

#ifdef RD_STRIKE_VISION
namespace rd::weapon_targets::strike {
// This is the target's scanner UnitType, separate from weapon range channels.
// 0 (helicopters), 4 (fixed wing) and 6 (ships) are never restricted.
inline bool applies(unsigned observer,unsigned target) {
    return observer==4 && target==1;
}
inline bool configured(const data::Guid& key) {
    const auto& aircraft=data::strike_aircraft;
    return std::binary_search(aircraft.begin(),aircraft.end(),key);
}
inline bool inside(double fx,double fy,double dx,double dy) {
    const double dot=fx*dx+fy*dy;
    const double magnitude=(fx*fx+fy*fy)*(dx*dx+dy*dy);
    // The scanner sector is horizontal. The hull vector may be pitched.
    // Include the apex and the two 60 degree boundaries with float positions.
    return std::isfinite(magnitude) && (fx!=0 || fy!=0) && dot>=0 &&
           4*dot*dot>=magnitude*(1-1e-6);
}
}
#endif
