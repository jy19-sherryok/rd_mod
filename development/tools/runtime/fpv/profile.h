#pragma once
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace rd::fpv {
// Both tiers keep one expendable payload and a nominal 100 km endurance.
inline constexpr std::array<std::uint8_t,16> light_airframe{
    198,165,146,186,220,210,0,153,238,76,214,28,20,86,150,86};
inline constexpr std::array<std::uint8_t,16> light_inventory{
    0,196,185,251,10,237,153,180,79,131,67,9,147,145,104,196};

constexpr double cruise_speed(bool light) { return light ? 150.0 : 200.0; }
constexpr double endurance(bool light) { return 360000.0/cruise_speed(light); }
constexpr unsigned impact_side(bool top_attack,unsigned side) { return top_attack ? 4u : side; }

// The collision round is a reservation until the carrier reaches contact.
// Wait across native callback ordering, and only restore an observed 1 -> 0
// transition on a live, idle single-use carrier. Never restock the operator.
struct CollisionReservation {
    bool seen_loaded=false;
    unsigned empty_since=~0u;
    bool released(unsigned tick,unsigned count,bool in_use) {
        if (count || in_use) {
            if (count) seen_loaded=count==1;
            empty_since=~0u;
            return false;
        }
        if (!seen_loaded) return false;
        if (empty_since==~0u) empty_since=tick;
        if (tick-empty_since<3u) return false;
        seen_loaded=false;
        return true;
    }
};

// A deferred direct hit stores world coordinates from acquisition. Keep the
// sweep at the same offset from the moving victim. Never re-roll a miss or
// translate a Fire Position, a different target or an intercepted shot.
template<class V>
bool follow_direct_hit(std::array<std::uint8_t,0x68>& record,unsigned target,
                       bool point,const V& original,const V& current) {
    static_assert(sizeof(V)==12);
    if(point || target==~0u)return false;
    unsigned aimed,flags;
    std::memcpy(&aimed,record.data()+4,4);
    std::memcpy(&flags,record.data()+0x64,4);
    if(aimed!=target || flags!=7)return false;
    const V delta{current.x-original.x,current.y-original.y,current.z-original.z};
    if(delta.x==0 && delta.y==0 && delta.z==0)return false;
    std::array<V,3> sweep{};
    std::memcpy(sweep.data(),record.data()+0x14,sizeof(sweep));
    for(auto& p:sweep) {
        p.x+=delta.x; p.y+=delta.y; p.z+=delta.z;
        if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z))return false;
    }
    std::memcpy(record.data()+0x14,sweep.data(),sizeof(sweep));
    return true;
}

// Compare identifiers only. No unit or team pointer may cross to the renderer.
struct LinkScene {
    std::uintptr_t world=0, simulation=0, viewer=0;
    bool matches(LinkScene current) const {
        return world && simulation && viewer && current.world==world &&
               current.simulation==simulation && current.viewer==viewer;
    }
};
constexpr unsigned path_color(unsigned abgr) {
    return (abgr&0xff00ff00u) | ((abgr&0xffu)<<16) | ((abgr&0xff0000u)>>16);
}
} // namespace rd::fpv
