#pragma once

#include <cstring>
#include "ability.h"
#include "native_layout.h"
#include "unit_registry.h"
#ifdef RD_WEAPON_TARGETS
#include "weapon_targets_data.h"
#endif
#ifdef RD_EW
#include "ew_data.h"
#endif

namespace rd::smoke {

// Every land unit (infantry included, amphibious vehicles while swimming) uses
// the ZTZ-100 spread; every helicopter uses the Z-9A spread; warships use the
// sustained barrage. Descriptor ids come from the generated unit registry.
inline Config make_land_config() {
    Config c;
    c.descriptor = "land";
    c.smoke_descriptor = "000000000000000004000000ef030000";
    c.capacity = 8;
    c.cooldown_ms = 5000;
    c.forward_m = 75;
    c.direction = Direction::Hull;
    c.placement = Placement::GroundProjected;
    c.main_count = 2;
    c.extra_count = 4;
    c.extra_forward_m = 50;
    c.extra_lateral_m = 50;
    c.extra_delay_ms = 200;
    return c;
}
inline Config make_heli_config() {
    Config c = make_land_config();
    c.descriptor = "heli";
    c.capacity = 2;
    c.placement = Placement::AboveGroundClamped;
    c.clearance_m = 25;
    c.below_count = 2;
    return c;
}
inline Config make_naval_config(int capacity=16) {
    Config c;
    c.descriptor = capacity==16 ? "naval" : "fleet";
    c.smoke_descriptor = "000000000000000004000000ed030000";
    c.capacity = capacity;
    c.cooldown_ms = 15000;
    c.direction = Direction::Hull;
    c.placement = Placement::SourceHeight;
    c.main_count = 2;
    c.pattern = Pattern::Barrage;
    c.waves = 10;
    c.wave_interval_ms = 1000;
    c.barrage_ahead_m = 200;
    c.barrage_side_ahead_m = 100;
    c.barrage_side_m = 75;
    c.air_count = 2;
    c.air_m = 150;
    c.air_delay_ms = 200;
    return c;
}

struct Binding {
    std::array<std::uint8_t, 16> unit_guid;
    std::array<std::uint8_t, 16> smoke_guid;
    Config config;
};

inline const Binding kLandBinding{{}, native::kSmokeGuid, make_land_config()};
inline const Binding kHeliBinding{{}, native::kSmokeGuid, make_heli_config()};
inline const Binding kNavalBinding{{}, native::kNavalSmokeGuid, make_naval_config()};
#ifdef RD_WEAPON_TARGETS
inline const Binding kFleetBinding{{},native::kNavalSmokeGuid,make_naval_config(rd::weapon_targets::data::fleet_capacity)};
#ifdef RD_LANDING_SMOKE
inline const Binding kLandingBinding{{},native::kNavalSmokeGuid,[] {
    auto c=make_naval_config(rd::weapon_targets::data::landing_smoke_capacity);
    c.descriptor="landing";
    return c;
}()};
#endif
inline Binding zbl_binding(const char* name,int capacity) {
    Config c=make_land_config();
    c.descriptor=name;
    c.capacity=capacity;
    return Binding{{},native::kSmokeGuid,c};
}
inline const Binding kLandTwo=zbl_binding("land_two",2);
inline const Binding kLandFour=zbl_binding("land_four",4);
inline const Binding kZblCommand=zbl_binding("zbl_command",6);
inline const Binding kZblTransport=zbl_binding("zbl_transport",3);
inline const Binding kC625Binding{rd::weapon_targets::data::c625_unit, native::kSmokeGuid, [] {
    Config c=make_land_config();
    c.descriptor="c625e";
    c.capacity=rd::weapon_targets::data::c625_smoke;
    return c;
}()};
#endif
inline const Binding* const kBindings[]{&kLandBinding, &kHeliBinding, &kNavalBinding,
#ifdef RD_WEAPON_TARGETS
    &kFleetBinding, &kC625Binding, &kLandTwo, &kLandFour, &kZblCommand, &kZblTransport,
#ifdef RD_LANDING_SMOKE
    &kLandingBinding,
#endif
#endif
};

inline const Binding* binding_for(const void* descriptor) {
    if (!descriptor) return nullptr;
    const auto* guid = static_cast<const std::uint8_t*>(descriptor) + 0xc;
#ifdef RD_WEAPON_TARGETS
#ifdef RD_LANDING_SMOKE
    // LCAC/LCU copies may also appear in the legacy naval registry.
    for(const auto& unit:rd::weapon_targets::data::landing_smoke)
        if(rd::weapon_targets::data::matches(guid,unit))return &kLandingBinding;
#endif
    for(const auto& unit:rd::weapon_targets::data::fleet_smoke)
        if(rd::weapon_targets::data::matches(guid,unit))return &kFleetBinding;
    for(const auto& unit:rd::weapon_targets::data::c625_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kC625Binding;
    for(const auto& unit:rd::weapon_targets::data::zbl_command_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kZblCommand;
    for(const auto& unit:rd::weapon_targets::data::zbl_transport_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kZblTransport;
    for(const auto& unit:rd::weapon_targets::data::land_two_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kLandTwo;
    for(const auto& unit:rd::weapon_targets::data::land_four_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kLandFour;
    for(const auto& unit:rd::weapon_targets::data::chi_land_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kLandBinding;
    for(const auto& unit:rd::weapon_targets::data::chi_heli_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kHeliBinding;
    for(const auto& unit:rd::weapon_targets::data::chi_naval_units)
        if(rd::weapon_targets::data::matches(guid,unit))return &kNavalBinding;
#endif
#ifdef RD_EW
    if(!std::memcmp(guid,rd::ew::data::jammer_guid.data(),16))return &kLandBinding;
#endif
    if (!std::memcmp(guid, native::kKongoGuid.data(), native::kKongoGuid.size()))
        return &kNavalBinding;
    if (native::is_land(guid)) return &kLandBinding;
    if (native::is_heli(guid)) return &kHeliBinding;
    return nullptr;
}

} // namespace rd::smoke
