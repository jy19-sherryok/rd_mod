#pragma once

#include "native_spawn.h"

namespace rd::smoke::native {

struct UnitPose {
    std::uint32_t entity = 0;
    void* unit = nullptr;
    void* descriptor = nullptr;
    const void* team = nullptr;
    Float3 position{};
    Float3 hull_forward{};
};

// The UI uses a separate registry. Resolve its selection through the game's
// converter, then resolve the simulation ID with the native alive check.
inline bool resolve_entity(std::uint32_t entity, UnitPose& pose, bool local_only=true) {
    if (!global(0x201D318) || !global(0x201D31C)) return false;
    using Resolve = void* (__thiscall*)(const std::uint32_t*);
    void* unit = at<Resolve>(0xB00690)(&entity);
    if (!unit || field<std::uintptr_t>(unit) != 0x199440C
        || field<std::uint32_t>(unit, 0x20) != entity) return false;
    using Team = const void* (__cdecl*)(void*);
    const void* team = at<Team>(0xB9C670)(unit);
    if (!team || (local_only && !is_local_team(team))) return false;
    void* descriptor = field<void*>(unit, 0x28);
    const auto count = field<std::uint32_t>(unit, 0x30) & 0x7ffffff;
    auto* modules = field<const std::uint8_t*>(unit, 0x34);
    if (!descriptor || count > 256 || !modules) return false;
    for (std::uint32_t i = 0; i < count; ++i) {
        void* module = field<void*>(modules, i * 8 + 4);
        if (!module || field<std::uintptr_t>(module) != 0x19A1184) continue;
        alignas(16) float transform[16]{};
        using Transform = float* (__thiscall*)(void*, float*);
        at<Transform>(0xB50580)(module, transform);
        pose = {entity, unit, descriptor, team, field<Float3>(module, 0x30),
                {transform[0], transform[4], transform[8]}};
        return std::isfinite(pose.position.x) && std::isfinite(pose.position.y)
               && std::isfinite(pose.position.z)
               && std::isfinite(pose.hull_forward.x) && std::isfinite(pose.hull_forward.y)
               && std::hypot(pose.hull_forward.x, pose.hull_forward.y) > 0.0001;
    }
    return false;
}

inline bool resolve_ui_unit(std::uint32_t ui_id, UnitPose& pose) {
    if (!global(0x201D318) || !global(0x201D31C)) return false;
    using Convert = std::uint32_t* (__cdecl*)(std::uint32_t*, std::uint32_t);
    std::uint32_t entity = 0xffffffff;
    at<Convert>(0xB07460)(&entity, ui_id);
    return resolve_entity(entity, pose);
}

inline bool is_ztz100(const UnitPose& pose) {
    return pose.descriptor
           && std::memcmp(static_cast<const std::uint8_t*>(pose.descriptor) + 0xc,
                          kZtz100Guid.data(), kZtz100Guid.size()) == 0;
}

inline Float3 forward_point(const UnitPose& pose, double metres) {
    const double length = std::hypot(pose.hull_forward.x, pose.hull_forward.y);
    const double distance = metres * kUnitsPerMetre / length;
    return {static_cast<float>(pose.position.x + distance * pose.hull_forward.x),
            static_cast<float>(pose.position.y + distance * pose.hull_forward.y), pose.position.z};
}

} // namespace rd::smoke::native
