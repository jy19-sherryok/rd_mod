#pragma once
#include "infantry_armor_data.h"
#include <algorithm>
#include <cstring>

namespace rd::weapon_targets::armor {
// CFA120 writes physical damage at +0x0c, Arme at +0x14 and the resolved
// armor column at +0x18. Only scale gun hits on the ordinary infantry column.
inline void filter_damage(void* result, unsigned type, const void* descriptor) {
    if (type != 2 || !result || !descriptor) return;
    auto* record = static_cast<unsigned char*>(result);
    unsigned kind, column;
    std::memcpy(&kind, record + 0x14, sizeof(kind));
    if (kind > 1) return;
    std::memcpy(&column, record + 0x18, sizeof(column));
    if (column != 2) return;
    data::Guid id{};
    std::memcpy(id.data(), static_cast<const unsigned char*>(descriptor) + 0xc, id.size());
    if (!std::binary_search(squads.begin(), squads.end(), id)) return;
    float damage;
    std::memcpy(&damage, record + 0xc, sizeof(damage));
    if (damage > 0.f) {
        damage *= factors[kind];
        std::memcpy(record + 0xc, &damage, sizeof(damage));
    }
}
}
