#pragma once
#include "native_factory.h"
#include "profile.h"
#include "launch_phase.h"
#include "motion.h"
#include "control_circle.h"
#include <map>
#include <algorithm>
#include <vector>

namespace rd::fpv::live {
using namespace rd::smoke::native;
using Log = void (*)(const char*, ...);
// The EW adapter installs this simulation-only predicate. Ordinary FPV builds
// keep the original behavior; view() and launch() share the same readiness gate.
inline bool (*electromagnetic_blocked)(const UnitPose&)=nullptr;
inline bool resolve_tracked(unsigned entity,UnitPose& pose) {
    return rd::smoke::native::resolve_entity(entity,pose,false);
}
inline LinkScene link_scene() {
    return {reinterpret_cast<std::uintptr_t>(global(0x201D31C)),
            reinterpret_cast<std::uintptr_t>(global(0x201D318)),
            reinterpret_cast<std::uintptr_t>(global(0x20237d4))};
}
inline unsigned link_color(const UnitPose& source) {
    // Resolve the badge while we still have a live, identity-checked operator.
    unsigned color=0;
    using Color=unsigned* (__cdecl*)(unsigned*,unsigned,const void*,unsigned);
    at<Color>(0xB50470)(&color,0,source.team,0);
    return path_color(color);
}
inline bool light_drone(const UnitPose& drone) {
    return drone.descriptor && !std::memcmp(static_cast<const std::uint8_t*>(drone.descriptor)+0xc,
                                            light_airframe.data(),16);
}
inline bool link_visible(const UnitPose& source) {
    if (!source.team || field<unsigned>(source.team)!=kTeamVtable ||
        !global(0x201D31C) || !global(0x201D318) || !global(0x20237d4)) return false;
    if (is_local_team(source.team)) return true;
    void* world=global(0x201D31C);
    if (!world) return false;
    using Local=const void* (__thiscall*)(void*);
    const void* viewer=at<Local>(0x70AC20)(world);
    if (!viewer) return false;
    // Retail XP banners use this exact unit/team visibility predicate.
    // It queries the hunter's visibility, never the drone's visibility.
    using Visible=bool (__thiscall*)(void*,const void*);
    return at<Visible>(0xA737F0)(source.unit,viewer);
}
#ifdef RD_WEAPON_TARGETS
inline bool scv_collision_ammo(const void* ammo) {
    if (!ammo || field<std::uintptr_t>(ammo)!=0x19b00ac) return false;
    const auto* guid=static_cast<const std::uint8_t*>(ammo)+0xc;
    return rd::weapon_targets::data::matches(guid,rd::weapon_targets::data::scv_drone_he) ||
           rd::weapon_targets::data::matches(guid,rd::weapon_targets::data::scv_drone_heat);
}
#endif
inline bool collision_ammo(const void* ammo) {
    if (!ammo || field<std::uintptr_t>(ammo)!=0x19b00ac) return false;
    const auto* guid=static_cast<const std::uint8_t*>(ammo)+0xc;
#ifdef RD_WEAPON_TARGETS
    if (scv_collision_ammo(ammo)) return true;
#endif
    return !std::memcmp(guid,data::he_guid.data(),16) || !std::memcmp(guid,data::heat_guid.data(),16);
}
struct View { unsigned remaining = 0; bool ready = false; bool supported = false; unsigned capacity = 0; };
struct LinkView {
    unsigned source;
    unsigned identity;
    unsigned color;
    Float3 from, to;
    unsigned tick=0;
};
struct NativeImpact {
    void* engine = nullptr;
    Float3 acquired{};
    // Retail C4B0F0 copies these 0x68 bytes without retaining pointers;
    // the UID destructors at CFF684/CFF68B are empty (4DC2C0).
    alignas(4) std::array<std::uint8_t,0x68> shot{};
};
struct Flight {
    unsigned source = ~0u, entity = ~0u;
    void* source_identity = nullptr;
    void* drone_identity = nullptr;
    Float3 source_position{}, previous{};
    double distance_m = 0;
    unsigned last_tick = ~0u;
    bool terminating = false;
    bool suspended = false;
    Float3 hover_position{};
    double fuel_seconds = 0;
    void* position_identity = nullptr;
    unsigned company = ~0u;
    bool card_link_ready = false;
    float flight_altitude = 0;
    unsigned target = ~0u;
    bool point_target = false;
    Float3 point_position{};
    bool diving = false;
    Float3 dive_position{};
    Float3 dive_velocity{};
    unsigned contact_tick = ~0u;
    float observed_damage = 0;
    unsigned last_dive_log = ~0u;
    unsigned last_attack_log = ~0u;
    bool payload_committed = false;
    CollisionReservation reservation{};
    std::vector<NativeImpact> impacts;
    rd::fpv::LaunchPhase ascent{data::launch_seconds};
    Float3 launch_origin{}, launch_position{};
    ControlCircle<Float3> control{};
    bool returning = false;
    Float3 return_position{};
    void cancel_attack() {
        impacts.clear();payload_committed=false;diving=false;point_target=false;
        target=~0u;contact_tick=~0u;dive_velocity={};
    }
};
inline void* module(void* unit, std::uintptr_t vtable) {
    const auto count = field<unsigned>(unit,0x30) & 0x7ffffff;
    auto* modules = field<const std::uint8_t*>(unit,0x34);
    if (!modules || count > 256) return nullptr;
    for (unsigned i=0; i<count; ++i) {
        void* m = field<void*>(modules,i*8+4);
        if (m && field<std::uintptr_t>(m) == vtable) return m;
    }
    return nullptr;
}
inline unsigned stock(void* unit, unsigned index) {
    void* wm = module(unit,0x19bf3a8);
    if (!wm || index >= field<unsigned>(wm,0xc8) || !field<void*>(wm,0xc4)) return 0;
    using Get = unsigned (__thiscall*)(void*,unsigned);
    const unsigned cost=at<Get>(0xDA3570)(wm,index);
    return cost ? at<Get>(0xDA3490)(wm,index)/cost : 0;
}
inline unsigned stock_capacity(void* unit,unsigned index) {
    void* wm=module(unit,0x19bf3a8);
    if(!wm || index>=field<unsigned>(wm,0xc8))return 0;
    const auto* stocks=field<const unsigned char*>(wm,0xc4);
    if(!stocks)return 0;
    using Get=unsigned (__thiscall*)(void*,unsigned);
    const unsigned cost=at<Get>(0xDA3570)(wm,index);
    // Retail DA3510 divides the three current buckets by +18 to publish the
    // stock fill ratio. +18 is total capacity in cost units, not round count.
    return cost?field<unsigned>(stocks,index*0x50+0x18)/cost:0;
}
inline bool panicked(void* unit) {
    void* damage=module(unit,0x19b5b08);
    // C95E00 selects the index of PaliersSuppressDamages (0/.25/.5/.75)
    // and C9F230 stores it at +1b0. Index 3 is the panicked tier.
    return damage && (field<unsigned>(damage,0x1b0)>=3 || field<unsigned char>(damage,0x1c6));
}
inline bool moving(void* unit) {
    // Use the exact movement predicate used by native C8F700's moving-fire
    // modifier. Position synchronization alone can briefly move an idle pose.
    using Movement=void* (__thiscall*)(void*);
    void* handler=at<Movement>(0xA73DE0)(unit);
    if (!handler) return false;
    using Moving=bool (__thiscall*)(void*);
    return at<Moving>(field<std::uintptr_t>(field<void*>(handler),0x6c))(handler);
}
inline void stop_company(unsigned company) {
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* card=at<Resolve>(0xB006D0)(&company);
    unsigned ui=card ? field<unsigned>(card,0x1c) : 0;
    if (!ui || ui==~0u) return;
    PropertyList32 selection{};
    selection.data=reinterpret_cast<unsigned>(&ui);
    selection.count=selection.capacity=1;
    // Retail Stop accepts UI selections and converts them to their company.
    using Stop=void (__cdecl*)(unsigned,PropertyList32*,unsigned);
    at<Stop>(0xCFE1D0)(0,&selection,0);
}
inline bool debit(const UnitPose& source) {
    void* unit=source.unit;
    const unsigned index=native::inventory_slot(source);
    void* wm = module(unit,0x19bf3a8);
    if (!wm || stock(unit,index) == 0) return false;
    using Get = unsigned (__thiscall*)(void*,unsigned);
    const unsigned cost=at<Get>(0xDA3570)(wm,index);
    if (!cost) return false;
    using Delta = void (__thiscall*)(void*,unsigned,float);
    at<Delta>(0xDAF890)(wm,index,-static_cast<float>(cost));
    using Publish = void (__thiscall*)(void*);
    at<Publish>(0xDAF8F0)(wm);
    return true;
}
inline bool kill(unsigned entity) {
    UnitPose p;
    if (!resolve_tracked(entity,p)) return true;
    const unsigned attacker = ~0u;
    using Kill = void (__cdecl*)(const unsigned*,unsigned,const unsigned*);
    at<Kill>(0xAFE8C0)(&entity,0,&attacker);
    return true;
}
inline bool restore_collision_round(void* unit) {
    if (stock_capacity(unit,0)!=1) return false;
    void* wm=module(unit,0x19bf3a8);
    using Get=unsigned (__thiscall*)(void*,unsigned);
    if (!wm || at<Get>(0xDA3490)(wm,0)!=0) return false;
    const unsigned cost=at<Get>(0xDA3570)(wm,0);
    if (!cost) return false;
    using Delta=void (__thiscall*)(void*,unsigned,float);
    using Publish=void (__thiscall*)(void*);
    at<Delta>(0xDAF890)(wm,0,static_cast<float>(cost));
    at<Publish>(0xDAF8F0)(wm);
    return stock(unit,0)==1;
}
inline bool publish_fuel(void* unit,double consumed_seconds,double duration) {
    void* fuel=module(unit,0x19b3dbc);
    if (!fuel || !std::isfinite(consumed_seconds) || consumed_seconds<0) return false;
    const float capacity=field<float>(fuel,0x18);
    const float current=field<float>(fuel,0x1c);
    if (!std::isfinite(capacity) || capacity<=0 || !std::isfinite(current)) return false;
    const float remaining=capacity*static_cast<float>(std::clamp(1.0-consumed_seconds/duration,0.0,1.0));
    // C718D4's native resupply path writes this same amount field, then
    // publishes through the IATo3D wrapper. Use one cumulative flight budget:
    // subtracting our cost from native consumption would charge movement twice.
    std::memcpy(static_cast<std::uint8_t*>(fuel)+0x1c,&remaining,sizeof(remaining));
    using Publish=void (__thiscall*)(void*);
    at<Publish>(0xC73970)(fuel);
    return true;
}
inline unsigned attack_target(void* unit) {
    void* state=module(unit,0x19a26b4);
    void* order=state ? field<void*>(state,0x18) : nullptr;
    // TAttackOrderParameters: current explicit/native acquired target, not
    // the TargetManager's visibility candidates. Live right-click capture
    // shows unit target C and its company target D at +4 respectively.
    if (!order) return ~0u;
    const auto type=field<std::uintptr_t>(order);
    return type==0x19baba4 || type==0x19babd4 ? field<unsigned>(order,4) : ~0u;
}
inline bool target_position(unsigned entity,Float3& position,const void* owner,bool* point=nullptr) {
    if (entity==~0u || !global(0x201D318) || !global(0x201D31C)) return false;
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* unit=at<Resolve>(0xB00690)(&entity);
    if (!unit || field<unsigned>(unit,0x20)!=entity) return false;
    // Native Fire Pos owns a TUniteFakeTarget, with a regular position module.
    const auto type=field<std::uintptr_t>(unit);
    const bool ground=type==0x19a94e4;
    if (point) *point=ground;
    if (!ground) {
        if (type!=0x199440c) return false;
        using Team=const void* (__cdecl*)(void*);
        const void* team=at<Team>(0xB9C670)(unit);
        using Enemy=bool (__thiscall*)(const void*,const void*);
        if (!team || !owner || !at<Enemy>(0xb7abf0)(team,owner)) return false;
    }
    void* location=module(unit,0x19a1184);
    if (!location) return false;
    position=field<Float3>(location,0x30);
    return std::isfinite(position.x) && std::isfinite(position.y) && std::isfinite(position.z);
}
inline bool inventory_enabled(const UnitPose& source) {
    void* unit=source.unit;
    void* wm=module(unit,0x19bf3a8);
    if (!wm || field<unsigned>(wm,0x24)>32) return false;
    auto turrets=field<void**>(wm,0x20);
    if (!turrets) return false;
    for (unsigned i=0;i<field<unsigned>(wm,0x24);++i) {
        void* turret=turrets[i];
        if (!turret || field<unsigned>(turret,0x24)>32) continue;
        auto records=field<std::uint8_t*>(turret,0x20);
        if (!records) continue;
        for (unsigned j=0;j<field<unsigned>(turret,0x24);++j) {
            void* weapon=records+j*0x70;
            // Retail DB2DD0 uses CE0F00 to resolve the salvo index. Hunter's
            // FPV inventory replaces index 2, independently of turret order.
            using Index=int (__thiscall*)(void*);
            using Blocked=bool (__thiscall*)(void*);
            if (at<Index>(0xCE0F00)(weapon)==static_cast<int>(native::inventory_slot(source)) && !at<Blocked>(0xCE1E80)(weapon)) return true;
        }
    }
    return false;
}
inline bool set_position(void* unit,const Float3& position) {
    void* location=module(unit,0x19a1184);
    if (!location) return false;
    // B53E90 only updates IA. B54590 also projects the ground-relative
    // height and submits the native position/rotation event to IATo3D.
    using Set=void (__thiscall*)(void*,const Float3*);
    at<Set>(0xB54590)(location,&position);
    return true;
}
class Manager {
    struct SourceLink { unsigned source; void* source_identity; void* drone_identity; };
    std::map<unsigned,Flight> flights_;
    // Keep native shot attribution valid after the single-use flying unit is
    // removed. Clear on battle reset; validate the hunter's identity on use.
    std::map<unsigned,SourceLink> shot_sources_;
    std::map<unsigned,void*> rejected_;
    Log log_ = nullptr;
    std::vector<LinkView> links_;
    LinkScene scene_;
public:
    void log(Log value) { log_=value; }
    void invalidate_links() { scene_={}; links_.clear(); }
    void reset() { flights_.clear(); shot_sources_.clear(); rejected_.clear(); invalidate_links(); }
    bool current_scene() const { return scene_.matches(link_scene()); }
    const std::vector<LinkView>& links() const { return links_; }
    bool active() const { return !flights_.empty(); }
    bool managed_movement_event(void* writer) const {
        // B1D205/B1D31B submit the helicopter handler's independent render
        // samples. Its XY can remain at the firing point after a committed
        // shot, even though our Position has continued the terminal dive.
        // Managed phases have one authoritative position publisher; ordinary
        // cruise and braking keep the untouched native event stream.
        for (const auto& entry:flights_) {
            const auto& f=entry.second;
            if (f.terminating || !f.position_identity ||
                (!f.diving && !f.returning && !f.ascent.active && !(f.control.radius && f.suspended))) continue;
            UnitPose drone;
            if (!resolve_tracked(f.entity,drone) || drone.unit!=f.drone_identity ||
                module(drone.unit,0x19a1184)!=f.position_identity ||
                field<void*>(f.position_identity,0x80)!=writer) continue;
            // The manager publishes this trajectory through B54590 once per
            // simulation tick. Do not also queue the helicopter's independent
            // extrapolated samples: they have another origin and event phase.
            return true;
        }
        return false;
    }
    bool weapon_locked(const void* weapon) const {
        // DB2DD0 iterates native turret pointers (+20/+24), then their
        // 0x70-byte mounted-weapon records (+20/+24). Match the exact record
        // of an owned, live carrier; never change another unit's availability.
        for (const auto& entry:flights_) {
            const auto& f=entry.second;
            if (f.terminating) continue;
            const bool locked=f.ascent.active || f.suspended || f.returning || f.control.stop_requested || f.payload_committed;
            if (!locked && !f.control.radius)continue;
            UnitPose drone;
            if (!resolve_tracked(f.entity,drone) || drone.unit!=f.drone_identity) continue;
            if (!locked) {
                Float3 goal{};
                const auto id=attack_target(drone.unit);
                // No order yet: native acquisition must remain possible.
                if (!f.control.outside(drone.position) && (id==~0u ||
                    (target_position(id,goal,drone.team) && !f.control.outside(goal))))continue;
            }
            void* wm=module(drone.unit,0x19bf3a8);
            if (!wm || field<unsigned>(wm,0x24)>32) continue;
            auto turrets=field<void**>(wm,0x20);
            if (!turrets) continue;
            for (unsigned i=0;i<field<unsigned>(wm,0x24);++i) {
                void* turret=turrets[i];
                if (!turret || field<unsigned>(turret,0x24)>32) continue;
                auto records=field<const std::uint8_t*>(turret,0x20);
                if (!records) continue;
                for (unsigned j=0;j<field<unsigned>(turret,0x24);++j)
                    if (weapon==records+j*0x70) return true;
            }
        }
        return false;
    }
    void defer_impact(void* engine,const void* shot) {
        const unsigned entity=field<unsigned>(shot,8);
        for (auto& entry:flights_) {
            auto& f=entry.second;
            UnitPose drone;
            if (f.entity!=entity || f.terminating || !resolve_tracked(entity,drone) || drone.unit!=f.drone_identity) continue;
            unsigned target=field<unsigned>(shot,4);
            Float3 goal{};
            bool point=false;
            if (!target_position(target,goal,drone.team,&point)) target=f.target;
            if (!target_position(target,goal,drone.team,&point)) target=attack_target(drone.unit);
            bool valid=target_position(target,goal,drone.team,&point);
            if (!valid && f.point_target) {
                target=f.target; goal=f.point_position; point=true; valid=true;
            }
            if (!valid || f.returning || f.impacts.size()>=8 || f.control.outside(goal) ||
                f.control.outside(drone.position) || f.ascent.active || f.suspended) {
                if(log_)log_("fpv: rejected payload drone=%08x target=%08x valid=%u outside=%u return=%u",
                    entity,target,unsigned(valid),unsigned(valid && f.control.outside(goal)),unsigned(f.returning));
                return;
            }
            NativeImpact impact;
            impact.engine=engine;
            impact.acquired=goal;
            std::memcpy(impact.shot.data(),shot,impact.shot.size());
            if (point) {
                // A fake point has no armor classification. Explicitly choose
                // our HE descriptor; both payloads share the same hit-roll rule.
                // Preserve the original scatter, phase flags and impact record.
                auto guid=data::he_guid;
#ifdef RD_WEAPON_TARGETS
                if(scv_collision_ammo(field<void*>(shot)))
                    guid=rd::weapon_targets::data::scv_drone_he;
#endif
                void* he=native::find_descriptor(guid,0x19b00ac);
                if (!he) return;
                std::memcpy(impact.shot.data(),&he,sizeof(he));
            }
            f.impacts.push_back(impact);
            f.payload_committed=true;
            f.target=target;
            f.point_target=point;
            if (point) f.point_position=goal;
            if (log_) log_("fpv: native payload deferred unit=%08x target=%08x flags=%u count=%u",
                entity,target,field<unsigned>(shot,0x64),static_cast<unsigned>(f.impacts.size()));
            if (log_) {
                const auto endpoint=field<Float3>(shot,0x20);
                log_("fpv: native payload endpoint direct_target=%08x xyz=%.3f,%.3f,%.3f",
                    field<unsigned>(shot,4),endpoint.x,endpoint.y,endpoint.z);
                if (point) log_("fpv: point payload HE unit=%08x target=%08x goal=%.3f,%.3f,%.3f",
                    entity,target,goal.x,goal.y,goal.z);
            }
            return;
        }
        // A retail projectile can arrive after its flying carrier was shot
        // down. An intercepted FPV must never inflict a late remote impact.
        if (log_) log_("fpv: discarded intercepted payload unit=%08x",entity);
    }
    unsigned shot_source(unsigned entity) const {
        const auto it=shot_sources_.find(entity);
        if (it==shot_sources_.end()) return entity;
        UnitPose source,drone;
        if (!resolve_tracked(it->second.source,source) || source.unit!=it->second.source_identity ||
            !rd::fpv::native::is_hunter(source)) return entity;
        if (resolve_tracked(entity,drone) && drone.unit!=it->second.drone_identity) return entity;
        return it->second.source;
    }
    Float3 constrain_position(void* position,const Float3& requested) {
        if (!position || field<std::uintptr_t>(position)!=0x19a1184) return requested;
        for (auto& entry:flights_) {
            auto& f=entry.second;
            // A vertical terminal attitude has no horizontal forward vector.
            // Match the owned position module directly instead of requiring
            // the ground-unit pose resolver's nonzero horizontal heading.
            if (f.terminating || f.position_identity!=position || field<unsigned>(position,8)!=f.entity) continue;
            // All native Position setters converge on B53E90. Own the full
            // trajectory during climb, recovery and dive. Otherwise leave helicopter
            // terrain planning and horizontal physics intact.
            if (f.returning)return f.return_position;
            if (f.control.radius && f.suspended)return f.hover_position;
            if (f.ascent.active) return f.launch_position;
            if (f.diving) return f.dive_position;
            if (f.control.radius) {
                const auto current=field<Float3>(position,0x30);
                if(f.control.stop_requested)return current;
                return f.control.constrain(current,requested);
            }
            // LowAltitudeFlyingAltitude/NearGroundFlyingAltitude are both 80m
            // in our private Position descriptor. Preserve native terrain and
            // nearby-obstacle height planning instead of locking world Z.
            return requested;
        }
        return requested;
    }
    View view(const UnitPose& p) const {
        if (!rd::fpv::native::is_hunter(p) || !rd::fpv::native::descriptor(p)) return {};
        const unsigned rounds = stock(p.unit,native::inventory_slot(p));
        const auto failed=rejected_.find(p.entity);
        const bool blocked=failed!=rejected_.end() && failed->second==p.unit;
        int capacity=1;
#ifdef RD_WEAPON_TARGETS
        if(rd::weapon_targets::data::matches(static_cast<const unsigned char*>(p.descriptor)+0xc,
                rd::weapon_targets::data::scv_unit)) capacity=2;
#endif
        const auto active=std::count_if(flights_.begin(),flights_.end(),[&](const auto& item){
            return item.second.source==p.entity && item.second.source_identity==p.unit;
        });
        return {rounds, rounds && inventory_enabled(p) && active<capacity && !blocked
            && !panicked(p.unit)
            && !(electromagnetic_blocked && electromagnetic_blocked(p)), true,
            stock_capacity(p.unit,native::inventory_slot(p))};
    }
    bool launch(const UnitPose& source,unsigned tick) {
        const auto v=view(source);
        if (!v.ready) return false;
        const auto receipt = rd::fpv::native::spawn_for_probe(source);
        if (!receipt.unit) {
            // An unexpected non-null engine allocation is not ours to free.
            // Fail closed for this hunter so retries cannot leave duplicates.
            if (receipt.entity!=~0u || receipt.rejected_vtable) rejected_[source.entity]=source.unit;
            if (log_) log_("fpv: factory rejected source=%08x entity=%08x vtable=%08x",source.entity,
                           receipt.entity,static_cast<unsigned>(receipt.rejected_vtable));
            return false;
        }
        // All mutations run in the same simulation callback. Stock was checked
        // immediately before creation; retain the receipt even on debit failure.
        flights_[receipt.entity] = {source.entity,receipt.entity,source.unit,receipt.unit,
                                  source.position,receipt.requested,0,tick};
#ifdef RD_WEAPON_TARGETS
        if(rd::weapon_targets::data::matches(static_cast<const unsigned char*>(source.descriptor)+0xc,
                rd::weapon_targets::data::scv_unit)) {
            auto& circle=flights_[receipt.entity].control;
            circle.centre=source.position;
            circle.radius=100000.*kUnitsPerMetre;
        }
        for(const auto& guid:rd::weapon_targets::data::limited_operators) {
            if(!rd::weapon_targets::data::matches(static_cast<const unsigned char*>(source.descriptor)+0xc,guid))continue;
            auto& circle=flights_[receipt.entity].control;
            circle.centre=source.position;
            circle.radius=rd::weapon_targets::data::control_radius_m*kUnitsPerMetre;
            break;
        }
#endif
        flights_[receipt.entity].company=receipt.company;
        flights_[receipt.entity].position_identity=module(receipt.unit,0x19a1184);
        shot_sources_[receipt.entity]={source.entity,source.unit,receipt.unit};
        flights_[receipt.entity].flight_altitude=source.position.z+static_cast<float>(data::cruise_height_m*kUnitsPerMetre);
        flights_[receipt.entity].launch_origin=receipt.requested;
        flights_[receipt.entity].launch_position=receipt.requested;
        if (log_) {
            const auto velocity=field<Float3>(flights_[receipt.entity].position_identity,0x3c);
            log_("fpv: initial native velocity unit=%08x v=%.3f,%.3f,%.3f",receipt.entity,velocity.x,velocity.y,velocity.z);
        }
        // Keep the carrier's native salvo intact. Its availability query is
        // gated during ascent instead of simulating ammunition consumption.
        if (!debit(source)) {
            kill(receipt.entity);
            flights_[receipt.entity].terminating=true;
            if (log_) log_("fpv: debit failed; removed entity=%08x",receipt.entity);
            return false;
        }
        if (log_) log_("fpv: launch source=%08x unit=%08x company=%08x ptr=%p stock=%u position=(%.2f,%.2f,%.2f)",
                      source.entity,receipt.entity,receipt.company,receipt.unit,stock(source.unit,native::inventory_slot(source)),
                      receipt.requested.x,receipt.requested.y,receipt.requested.z);
        return true;
    }
    void pump(unsigned tick) {
        links_.clear();
        scene_=link_scene();
        for (auto it=flights_.begin(); it!=flights_.end();) {
            auto& f=it->second;
            UnitPose drone, source;
            if (!resolve_tracked(f.entity,drone) || drone.unit != f.drone_identity) {
                if (log_) log_("fpv: ended entity=%08x",f.entity);
                it=flights_.erase(it); continue;
            }
            if (!f.card_link_ready && f.company!=~0u) {
                using Resolve=void* (__thiscall*)(const unsigned*);
                void* card=at<Resolve>(0xB006D0)(&f.company);
                const unsigned ui=card ? field<unsigned>(card,0x1c) : 0;
                void* membership=module(drone.unit,0x19b2350);
                if (ui && ui!=~0u && membership) {
                    using SetCompany=void (__thiscall*)(void*,const unsigned*);
                    at<SetCompany>(0xC582D0)(membership,&f.company);
                    f.card_link_ready=true;
                    if (log_) log_("fpv: independent card ready unit=%08x company=%08x ui=%08x",f.entity,f.company,ui);
                }
            }
            if (f.terminating) { ++it; continue; }
            if(electromagnetic_blocked && electromagnetic_blocked(drone)) {
                f.impacts.clear();f.payload_committed=false;
                kill(f.entity);f.terminating=true;
                if(log_)log_("fpv: electromagnetic interception unit=%08x tick=%u; pending payload discarded",f.entity,tick);
                ++it;continue;
            }
            if (void* damage=module(drone.unit,0x19b5b08)) {
                const float received=field<float>(damage,0x19c);
                if (received!=f.observed_damage) {
                    f.observed_damage=received;
                    if (log_) log_("fpv: received damage unit=%08x total=%.4f remaining=%.4f diving=%u",
                        f.entity,received,field<float>(damage,0x194)-received,f.diving?1u:0u);
                }
            }
            const bool alive = resolve_tracked(f.source,source) && source.unit == f.source_identity;
            const double moved = alive ? std::hypot(source.position.x-f.source_position.x,
                                                    source.position.y-f.source_position.y)/kUnitsPerMetre : 0;
            const bool panic=alive && panicked(source.unit);
            if (!alive) {
                kill(f.entity);
                f.terminating=true;
                if (log_) log_("fpv: link lost entity=%08x source_alive=%u moved_m=%.3f panic=%u current=%.3f,%.3f origin=%.3f,%.3f tick=%u",
                    f.entity,alive?1u:0u,moved,panic?1u:0u,source.position.x,source.position.y,
                    f.source_position.x,f.source_position.y,tick);
                ++it; continue;
            }
            f.control.centre=source.position;
            const bool outside=f.control.outside(drone.position);
            if (outside!=f.returning) {
                // Discard the old attack and outward order once. A moving circle
                // does not destroy the carrier or create a new one.
                f.return_position=drone.position;
                f.returning=outside;
                f.control.stop_requested=true;
                if(log_)log_("fpv: circle %s source=%08x drone=%08x tick=%u distance_m=%.3f",
                    outside?"return":"restored",f.source,f.entity,tick,
                    std::hypot(double(drone.position.x)-source.position.x,double(drone.position.y)-source.position.y)/kUnitsPerMetre);
            }
            if(f.control.stop_requested) {
                // Edge clipping can coincide with a valid Fire Pos. Do not
                // discard that impact merely because the old velocity pointed out.
                Float3 goal{};
                const bool acquired=f.point_target ? (goal=f.point_position,true) :
                    target_position(f.target,goal,drone.team);
                if (outside || !(f.payload_committed || f.diving) || !acquired || f.control.outside(goal)) {
                    f.cancel_attack();
                    stop_company(f.company);
                }
                f.control.stop_requested=false;
            }
            const bool paused=panic;
            const bool resumed=f.suspended && !paused;
            if (paused && !f.suspended) {
                f.hover_position=drone.position;
                f.suspended=true;
                if (log_) log_("fpv: control suspended unit=%08x panic=%u moved_m=%.3f hold=%.3f,%.3f,%.3f",f.entity,panic?1u:0u,moved,
                    f.hover_position.x,f.hover_position.y,f.hover_position.z);
            }
            if (resumed) {
                // Discard input queued during the lock before restoring control.
                stop_company(f.company);
                f.suspended=false;
                if (log_) log_("fpv: control restored unit=%08x",f.entity);
            }
            if (f.last_tick != tick) {
                const unsigned elapsed=tick-f.last_tick;
                const double distance=std::hypot(std::hypot(drone.position.x-f.previous.x,drone.position.y-f.previous.y),
                                                drone.position.z-f.previous.z)/kUnitsPerMetre;
                f.distance_m += distance;
                // Use the native helicopter movement state. Position sync and
                // hover bob must not turn hovering into full-rate consumption.
                f.fuel_seconds += elapsed*0.2*((f.returning || moving(drone.unit) || (!paused && (f.diving || f.ascent.active))) ? 1.0 : 0.5);
                f.previous=drone.position; f.last_tick=tick;
                const bool light=light_drone(drone);
                if (f.reservation.released(tick,stock(drone.unit,0),f.diving || f.payload_committed ||
                        !f.impacts.empty() || f.contact_tick!=~0u)) {
                    const bool restored=restore_collision_round(drone.unit);
                    if(log_)log_("fpv: cancelled payload drone=%08x tick=%u restored=%u",
                        f.entity,tick,unsigned(restored));
                }
                publish_fuel(drone.unit,f.fuel_seconds,endurance(light));
                // Native simulation ticks are 200 ms; wall time would incorrectly
                // consume endurance while the match is paused.
                if (f.distance_m >= 100000 || f.fuel_seconds >= endurance(light)) {
                    kill(f.entity); f.terminating=true;
                    ++it; continue;
                }
                if (f.returning) {
                    f.return_position=f.control.recover(drone.position,4.*kUnitsPerMetre,
                        helicopter_speed(cruise_speed(light)),elapsed*0.2);
                    Float3 ground=f.return_position;
                    if (project_ground(ground)) f.return_position.z=std::max(f.return_position.z,
                        ground.z+static_cast<float>(0.5*kUnitsPerMetre));
                    if (paused) f.hover_position=f.return_position;
                    if (f.ascent.active) {
                        f.launch_origin.x=f.launch_position.x=f.return_position.x;
                        f.launch_origin.y=f.launch_position.y=f.return_position.y;
                    }
                    set_position(drone.unit,f.return_position);
                    if (link_visible(source)) links_.push_back({f.source,f.entity,link_color(source),
                        source.position,f.return_position,tick});
                    ++it; continue;
                }
                if (paused) {
                    // Clear queued orders. Limited flights hold their sampled
                    // position while the operator moves independently.
                    stop_company(f.company);
                    if (f.control.radius) {
                        // Hold while panicked unless the moving circle requires recovery.
                        set_position(drone.unit,f.hover_position);
                    } else if (f.ascent.active) set_position(drone.unit,f.launch_position);
                    if (f.diving && !f.control.radius) {
                        // Private Kiowa descriptor: MaxDeceleration=10400.
                        rd::fpv::brake_motion(f.dive_position,f.dive_velocity,10400.0,elapsed*0.2);
                        Float3 ground=f.dive_position;
                        if (project_ground(ground)) f.dive_position.z=std::max(f.dive_position.z,
                            ground.z+static_cast<float>(0.5*kUnitsPerMetre));
                        set_position(drone.unit,f.dive_position);
                    }
                    if (link_visible(source)) links_.push_back({f.source,f.entity,link_color(source),source.position,
                        f.diving ? f.dive_position : drone.position,tick});
                    ++it; continue;
                }
                if (f.ascent.active) {
                    stop_company(f.company);
                    f.ascent.advance(elapsed*0.2);
                    f.launch_position=f.launch_origin;
                    f.launch_position.z+=static_cast<float>((f.flight_altitude-f.launch_origin.z)*f.ascent.height_fraction());
                    set_position(drone.unit,f.launch_position);
                    // Hold XY at the Position boundary and discard climb-time
                    // input. Publish altitude through the ordinary native path.
                    if (log_) log_("fpv: ascent unit=%08x seconds=%.3f z=%.3f stock=%u",f.entity,f.ascent.elapsed,
                                   f.launch_position.z,stock(drone.unit,0));
                    if (log_) {
                        const auto velocity=field<Float3>(module(drone.unit,0x19a1184),0x3c);
                        log_("fpv: ascent native pose unit=%08x z=%.3f velocity=%.3f,%.3f,%.3f",f.entity,
                             drone.position.z,velocity.x,velocity.y,velocity.z);
                    }
                    if (f.ascent.ready()) {
                        // Drop all climb-time input before releasing the lock.
                        stop_company(f.company);
                        f.ascent.finish();
                        if (log_) log_("fpv: ascent complete unit=%08x z=%.3f seconds=%.3f stock=%u",f.entity,f.launch_position.z,f.ascent.elapsed,stock(drone.unit,0));
                    }
                    if (link_visible(source)) links_.push_back({f.source,f.entity,link_color(source),source.position,f.launch_position,tick});
                    ++it; continue;
                }
                unsigned target=attack_target(drone.unit);
                void* state=module(drone.unit,0x19a26b4);
                // Native state transitions may clear an attack order while its
                // committed terminal maneuver is still in progress.
                if (f.payload_committed || (target==~0u && f.diving && state && !field<void*>(state,0x18))) target=f.target;
                Float3 goal{};
                bool point=false;
                bool valid=target_position(target,goal,drone.team,&point);
                // The stock Shoot order destroys its fake target when firing.
                // Retain the already acquired point through the terminal dive.
                if (f.point_target && (f.payload_committed || (!valid && f.diving && target==f.target))) {
                    target=f.target; goal=f.point_position; point=true; valid=true;
                }
                if (valid && f.control.outside(goal)) {
                    // No terminal motion or deferred hit against an out-of-circle
                    // goal. A normal approach can still fly up to the boundary.
                    if (log_ && (f.last_attack_log==~0u || tick-f.last_attack_log>=10)) {
                        f.last_attack_log=tick;
                        log_("fpv: target beyond control drone=%08x target=%08x point=%u distance_m=%.2f stock=%u",
                            f.entity,target,unsigned(point),std::hypot(double(goal.x)-source.position.x,
                            double(goal.y)-source.position.y)/kUnitsPerMetre,stock(drone.unit,0));
                    }
                    if(f.diving || f.payload_committed)stop_company(f.company);
                    f.cancel_attack();
                    valid=false;
                }
                if (!valid) {
                    if (f.payload_committed) {
                        f.impacts.clear();
                        kill(f.entity); f.terminating=true;
                        if (log_) log_("fpv: committed target lost unit=%08x target=%08x",f.entity,f.target);
                        ++it; continue;
                    }
                    f.target=~0u; f.point_target=false; f.diving=false; f.contact_tick=~0u;
                } else {
                    if (target!=f.target) {
                        f.target=target; f.diving=false; f.contact_tick=~0u;
                        if (log_) log_("fpv: native attack unit=%08x target=%08x point=%u",f.entity,target,point?1u:0u);
                    }
                    f.point_target=point;
                    if (point) f.point_position=goal;
                    const double horizontal_to_target=std::hypot(goal.x-drone.position.x,goal.y-drone.position.y)/kUnitsPerMetre;
                    if (f.last_attack_log==~0u || tick-f.last_attack_log>=5) {
                        f.last_attack_log=tick;
                        const void* order=state ? field<void*>(state,0x18) : nullptr;
                        if (log_) log_("fpv: attack approach unit=%08x target=%08x point=%u horizontal_m=%.3f order=%08x stock=%u",
                            f.entity,target,point?1u:0u,horizontal_to_target,order?field<unsigned>(order):0,stock(drone.unit,0));
                    }
                    // Enter the terminal maneuver at the weapon's native range.
                    // Waiting for either a shot or a stopped movement handler
                    // did not repair distant FirePos orders and delays attacks.
                    if (horizontal_to_target<=data::attack_range_m || f.diving) {
                        if (!f.diving && log_) log_("fpv: terminal dive unit=%08x target=%08x distance_m=%.2f z=%.2f goal_z=%.2f",f.entity,target,horizontal_to_target,drone.position.z,goal.z);
                        if (!f.diving) f.dive_position=drone.position;
                        f.diving=true;
                        const Float3 contact=goal;
                        goal.z+=static_cast<float>(0.5*kUnitsPerMetre);
                        rd::fpv::advance_motion(f.dive_position,f.dive_velocity,goal,
                            rd::fpv::helicopter_speed(cruise_speed(light)),elapsed*0.2);
                        const auto& pos=f.dive_position;
                        const double terminal_distance=std::hypot(goal.x-pos.x,goal.y-pos.y,goal.z-pos.z);
                        if(f.control.outside(f.dive_position)) {
                            f.cancel_attack();stop_company(f.company);
                            ++it;continue;
                        }
                        set_position(drone.unit,f.dive_position);
                        if (f.last_dive_log==~0u || tick-f.last_dive_log>=5) {
                            f.last_dive_log=tick;
                            if (log_) log_("fpv: dive progress unit=%08x target=%08x distance_3d_m=%.3f z=%.2f goal_z=%.2f stock=%u",
                                f.entity,target,terminal_distance/kUnitsPerMetre,drone.position.z,goal.z,stock(drone.unit,0));
                        }
                        if (terminal_distance<=5.0*kUnitsPerMetre) {
                            if (f.contact_tick==~0u) f.contact_tick=tick;
                            // Retail creates/selects/rolls the single HE/HEAT
                            // payload at terminal acquisition. Apply the saved
                            // result only when the carrier actually arrives.
                            const bool fired=!f.impacts.empty();
                            if (fired) {
                                for (auto& impact:f.impacts) {
                                    const unsigned owner=shot_source(f.entity);
                                    std::memcpy(impact.shot.data()+8,&owner,4);
                                    const bool tracked=!light && follow_direct_hit(impact.shot,target,point,impact.acquired,contact);
                                    if (log_) log_("fpv: native impact drone=%08x hunter=%08x target=%08x light=%u tracked=%u",f.entity,owner,field<unsigned>(impact.shot.data(),4),unsigned(light),unsigned(tracked));
                                    using Apply=void (__thiscall*)(void*,void*);
                                    at<Apply>(0xCF8490)(impact.engine,impact.shot.data());
                                }
                                f.impacts.clear();
                            }
                            if (fired || tick-f.contact_tick>=25) {
                                kill(f.entity); f.terminating=true;
                                if (log_) log_("fpv: contact unit=%08x target=%08x native_shot=%u",f.entity,target,fired?1u:0u);
                            }
                        }
                    }
                }
            }
            if (!f.terminating && link_visible(source)) links_.push_back({f.source,f.entity,link_color(source),source.position,
                f.diving ? f.dive_position : drone.position,tick});
            ++it;
        }
    }
};
} // namespace rd::fpv::live
