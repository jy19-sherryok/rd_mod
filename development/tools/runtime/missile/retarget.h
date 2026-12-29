#pragma once
#include "../multiplayer/protocol.h"
#include "trajectory.h"
#include <cstdint>
#include <vector>

namespace rd::missile {
inline constexpr unsigned no_target=~0u;
struct TargetCandidate {
    unsigned id=no_target, company=no_target;
    std::uintptr_t identity=0, company_identity=0;
    Vec3 position{};
    bool alive=false, visible=false, enemy=false, legal=false;
};
struct RetargetState {
    unsigned target=no_target, company=no_target;
    std::uintptr_t identity=0, company_identity=0;
    Vec3 last_seen{};
    bool enabled=false, spent=false;
};
inline bool autonomous_lock(bool tgs,bool linked,bool fire_and_forget) {
    return tgs && !linked && fire_and_forget;
}
// Retention and acquisition have different rules. Neither current visibility
// nor the launcher's survival is a property of an already bound target.
struct BoundTarget {
    std::uintptr_t identity=0;
    bool active=false,enemy=false,embarked=false,targetable=false,channel=false;
};
inline const char* binding_loss(const RetargetState& lock,const BoundTarget& unit) {
    if(!unit.identity || unit.identity!=lock.identity)return "missing-or-replaced";
    if(unit.embarked)return "embarked";
    if(!unit.active)return "inactive";
    if(!unit.enemy)return "not-hostile";
    if(!unit.targetable)return "untargetable";
    if(!unit.channel)return "unsupported-channel";
    return nullptr;
}
inline bool track_visible(RetargetState& s,const TargetCandidate& c) {
    if(c.id!=s.target || c.identity!=s.identity || !c.alive || !c.visible || !c.enemy || !finite(c.position))
        return false;
    s.last_seen=c.position; s.company=c.company; s.company_identity=c.company_identity;
    return true;
}
struct RetargetChoice { unsigned id=no_target; bool same_company=false; };
struct SearchWindow {
    Vec3 missile{}, forward{};
    double last_position_radius=700, minimum_forward=300, cone_degrees=30, missile_radius=1050;
};
inline bool inside_search_window(Vec3 last_seen,Vec3 candidate,const SearchWindow& w) {
    if(!finite(last_seen)||!finite(candidate)||!finite(w.missile)||!finite(w.forward)) return false;
    const double direction_length=length(w.forward);
    const Vec3 offset=candidate-w.missile;
    const double distance=length(offset);
    if(direction_length<1e-9 || distance<1e-9 || distance>w.missile_radius
        || length(candidate-last_seen)>w.last_position_radius) return false;
    const double forward=(offset.x*w.forward.x+offset.y*w.forward.y+offset.z*w.forward.z)/direction_length;
    constexpr double pi=3.14159265358979323846;
    return forward>=w.minimum_forward && forward/distance>=std::cos(w.cone_degrees*pi/180)-1e-12;
}
// One attempt, including a failed search. Rank by company, then 3D
// distance to the LAST VISIBLE position, then world coordinates, never an allocation index.
inline RetargetChoice choose_replacement(RetargetState& s,const std::vector<TargetCandidate>& candidates,
                                        const SearchWindow& window) {
    if(!s.enabled || s.spent || !finite(s.last_seen)) return {};
    s.spent=true;
    RetargetChoice choice;
    double best=0;Vec3 winner{};bool tied=false;
    for(const auto& c:candidates) {
        if(c.id==no_target || c.id==s.target || !c.identity || !c.alive || !c.visible
            || !c.enemy || !c.legal || !inside_search_window(s.last_seen,c.position,window)) continue;
        const bool group=s.company!=no_target && s.company_identity
            && c.company==s.company && c.company_identity==s.company_identity;
        const double distance=length(c.position-s.last_seen);
        if(choice.id==no_target || (group && !choice.same_company)
            || (group==choice.same_company && (distance<best || (distance==best && mp::xyz(c.position)>mp::xyz(winner))))) {
            choice={c.id,group}; best=distance;winner=c.position;tied=false;
        }else if(group==choice.same_company&&distance==best&&mp::xyz(c.position)==mp::xyz(winner)&&c.id!=choice.id)tied=true;
    }
    return tied?RetargetChoice{}:choice;
}
} // namespace rd::missile
