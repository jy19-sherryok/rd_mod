#pragma once
#include <array>
#include <cstring>

namespace purchase {
using Guid=std::array<unsigned char,16>;
#include "showroom_purchases.h"

inline bool exact(const unsigned char* id) {
    if(id)for(const auto& v:exactVehicles)
        if(!std::memcmp(id,v.data(),16))return true;
    return false;
}
}
