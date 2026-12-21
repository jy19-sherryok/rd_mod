#pragma once
#include <array>
#include <cstring>

namespace purchase {
using Guid=std::array<unsigned char,16>;
#include "showroom_purchases.h"

// Three separate UI paths override country flags for native NAV cards.
// Preserve the original alliance artwork outside the US/TW tactical set.
inline bool useCountryFlag(const unsigned char* unit) {
    unsigned factory=0;
    std::memcpy(&factory,unit+0xa8,sizeof(factory));
    if(factory!=12) return true;
    for(const auto& id:nationalNavy)
        if(!std::memcmp(unit+12,id.data(),id.size())) return true;
    return false;
}

inline bool exact(const unsigned char* id) {
    if(id)for(const auto& v:exactVehicles)
        if(!std::memcmp(id,v.data(),16))return true;
    return false;
}

// Both lists have already appended the selected transport. Only the
// transport slot needs filtering, never the leading unit or the barge.
struct UpgradeList { unsigned reserved[2]; const void* items; unsigned count; };
inline constexpr UpgradeList none{};
template<class Original>
inline const UpgradeList* additional(const unsigned char* vehicle, Original original) {
    if(vehicle && exact(vehicle+12))return &none;
    return original(vehicle);
}
}
