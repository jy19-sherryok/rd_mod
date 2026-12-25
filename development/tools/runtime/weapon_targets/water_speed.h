#pragma once
#include <array>
#include <cstring>

namespace rd::water {
struct Profile {
    std::array<unsigned char,16> guid;
    unsigned moving;
    float land,water;
};

// SDBMask is an identity here, not a set of independent water flags. BocageMoyen
// also multiplies track speed by 0.5. SousLesPonts has its own speed restriction.
inline bool eligible(unsigned mask,unsigned moving,float original) {
    return (moving==7 || moving==8) && original==0.5f && (mask==54 || mask==34 || mask==22);
}

template<std::size_t N>
inline float adjust(const Profile (&table)[N],const void* guid,unsigned mask,unsigned moving,float original) {
    if(guid && eligible(mask,moving,original)) {
        for(const auto& p:table) {
            if(p.moving==moving && std::memcmp(guid,p.guid.data(),p.guid.size())==0)
                return p.water/p.land;
        }
    }
    return original;
}
}
#include "water_speed_data.h"
