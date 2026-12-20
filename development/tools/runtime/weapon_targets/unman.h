#pragma once
#include "weapon_targets_data.h"
#include <cstring>

namespace rd::weapon_targets::unman {
// Resolve by the owning unit's descriptor. The same ammunition may also
// be mounted on a crewed platform or be aimed at an ordinary target.
inline bool tagged(const void* descriptor) {
    if(!descriptor)return false;
    const auto* guid=static_cast<const unsigned char*>(descriptor)+0xc;
    if(data::matches(guid,data::orca_ship)||data::matches(guid,data::orca_heli))return true;
    for(const auto& id:data::unman_units)
        if(data::matches(guid,id))return true;
    return false;
}
inline void filter_damage(void* result,unsigned type,const void* victim_descriptor) {
    if(!result || type!=1 || !tagged(victim_descriptor))return;
    const float zero=0;
    std::memcpy(static_cast<unsigned char*>(result)+0xc,&zero,sizeof(zero));
}
inline float incoming(const void* descriptor,const void* team,float (*against)(const void*)) {
    return against && !tagged(descriptor) ? against(team) : 0.f;
}
}
