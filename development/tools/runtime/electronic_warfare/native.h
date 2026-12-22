#pragma once
#include "policy.h"
#include "ew_data.h"
#include "fpv_data.h"
#include "../fpv/native_factory.h"
#include "../awacs/native.h"
#include <set>

#ifdef RD_WEAPON_TARGETS
namespace rd::airdrop { inline bool suspended(unsigned); }
#endif
namespace rd::ew::native {
using namespace rd::smoke::native;
using rd::awacs::native::team;
inline float (*radius_scale)(const void*)=nullptr;
inline bool enemy(const void* a,const void* b) {
    using Enemy=bool (__thiscall*)(const void*,const void*);
    return a && b && at<Enemy>(0xb7abf0)(a,b);
}
inline bool embarked(void* unit){
    auto* rider=rd::fpv::native::module_by_vtable(unit,0x19be678);
    return rider&&field<unsigned>(rider,0x10)!=~0u;
}
class Manager {
    struct Source {unsigned entity;void* identity;const void* owner;Float3 position;float strength;float radius;bool airborne;};
    std::vector<Source> sources_;
    void* world_=nullptr;
    unsigned tick_=~0u;
    std::set<unsigned> spotted_,lost_;
public:
    using Log=void (__cdecl*)(const char*,...);
    Log log=nullptr;
    void reset() {sources_.clear();world_=nullptr;tick_=~0u;spotted_.clear();lost_.clear();}
    void pump(unsigned tick) {
        void* world=global(0x201d31c);
        if(!world || !global(0x201d318)){reset();return;}
        if(world!=world_ || tick<tick_){reset();world_=world;}
        if(tick==tick_)return;
        tick_=tick;sources_.clear();
        std::vector<unsigned> drones;
        for(unsigned w=0;w<32;++w) {
            const auto table=reinterpret_cast<void*>(0x2037d34+w*0x50);
            auto** entries=field<void**>(table);const auto n=field<unsigned>(table,4);
            if(!entries || n>65536)continue;
            for(unsigned i=0;i<n;++i) {
                void* unit=entries[i];
                if(!unit || field<unsigned>(unit)!=0x199440c || !field<unsigned char>(unit,0x40))continue;
                const unsigned id=field<unsigned>(unit,0x20);
                if(id!=(w<<16|i))continue;
                const void* descriptor=field<void*>(unit,0x28);
                if(rd::fpv::native::is_drone_descriptor(descriptor))
                    drones.push_back(id);
                if(!descriptor)continue;
                const auto* key=static_cast<const unsigned char*>(descriptor)+0xc;
                bool sx250=!std::memcmp(key,data::jammer_guid.data(),16);
                bool airborne=false;
#ifdef RD_WEAPON_TARGETS
                if(rd::airdrop::suspended(id))continue;
                for(const auto& c:rd::weapon_targets::data::cargo_catalog)
                    if(c.original==128043 && rd::weapon_targets::data::matches(key,c.guid))airborne=sx250=true;
#endif
                bool jammer=sx250;
                float strength=sx250?1.f:0.f;
                float radius=data::radius_units;
#ifdef RD_WEAPON_TARGETS
                if(rd::weapon_targets::data::matches(key,rd::weapon_targets::data::agi815_unit)){
                    jammer=true;
                    radius=rd::weapon_targets::data::agi815_radius_m*static_cast<float>(kUnitsPerMetre);
                    strength=rd::weapon_targets::data::agi815_ew_multiplier;
                }
                if(rd::weapon_targets::data::matches(key,rd::weapon_targets::data::scv_unit))
                    radius=1500.f*static_cast<float>(kUnitsPerMetre);
                for(const auto& source:rd::weapon_targets::data::chi_ew_units)
                    if(rd::weapon_targets::data::matches(key,source))jammer=true;
#endif
                if(!jammer||embarked(unit))continue;
                UnitPose pose;
                if(resolve_entity(id,pose,false))sources_.push_back({id,unit,pose.team,pose.position,strength,radius,airborne});
            }
        }
        // Include enemy/external FPVs even if no local flight record exists.
        // Defer removal until registry enumeration has completed.
        for(unsigned id:drones) {
            UnitPose pose;
            if(!resolve_entity(id,pose,false) || !covers(pose,true))continue;
            const unsigned attacker=~0u;
            using Kill=void (__cdecl*)(const unsigned*,unsigned,const unsigned*);
            at<Kill>(0xafe8c0)(&id,0,&attacker);
            if(log)log("ew: intercepted hostile FPV=%08x tick=%u",id,tick);
        }
    }
    float coverage(const UnitPose& target,bool hostile,bool sx250_only) const {
#ifdef RD_WEAPON_TARGETS
        if(hostile && rd::weapon_targets::unman::tagged(target.descriptor))return 0;
#endif
        float best=0;
        for(const auto& source:sources_) {
            if(sx250_only && source.strength<=0.f)continue;
            const bool related=hostile?enemy(source.owner,target.team):rd::awacs::native::allied(source.owner,target.team);
            if(!related)continue;
            const float scale=radius_scale?radius_scale(source.owner):1.0f;
            const float effect=scale*(sx250_only?source.strength:1.f);
            if(effect<=best || !inside(target.position.x,target.position.y,source.position.x,source.position.y,
                                      source.radius*scale))continue;
            UnitPose current;
            if(!resolve_entity(source.entity,current,false) || current.unit!=source.identity ||
               !field<unsigned char>(current.unit,0x40) || current.team!=source.owner || embarked(current.unit))continue;
            // Allied auras use the strongest live source, irrespective of registry order.
            best=effect;
            if(!sx250_only)break;
        }
        return best;
    }
    bool covers(const UnitPose& target,bool hostile) const {
        return coverage(target,hostile,false)>0;
    }
#ifdef RD_WEAPON_TARGETS
    std::vector<unsigned> airborne_trucks() const {
        std::vector<unsigned> result;
        for(const auto& s:sources_)if(s.airborne)result.push_back(s.entity);
        return result;
    }
    float target_ecm(unsigned id,const void* descriptor,float original) const {
        if(sources_.empty() || world_!=global(0x201d31c) || id==~0u)return original;
        UnitPose target;
        if(!resolve_entity(id,target,false) || field<const void*>(target.unit,0xdc)!=descriptor ||
           !field<unsigned char>(target.unit,0x40))return original;
        return aura_ecm(original,rd::weapon_targets::data::sx250_ecm,coverage(target,false,true));
    }
#endif
    std::vector<std::pair<Float3,float>> circles() const {
        std::vector<std::pair<Float3,float>> result;
#ifdef RD_WEAPON_TARGETS
        // Same local observer and discovery query as the native unit display.
        // This runs on the simulation side. A hidden source still contributes
        // fully to the game and masks nearby circles in the render snapshot.
        using Viewer=const void* (__thiscall*)(void*);
        using Discovery=int (__thiscall*)(void*,const void*);
        const auto* viewer=world_?at<Viewer>(0x70ac20)(world_):nullptr;
        if(!viewer || field<unsigned>(viewer)!=kTeamVtable || field<unsigned>(viewer,0x5c)>=32)return result;
#endif
        for(const auto& source:sources_) {
            UnitPose current;
            if(resolve_entity(source.entity,current,false) && current.unit==source.identity &&
               current.team==source.owner && field<unsigned char>(current.unit,0x40) && !embarked(current.unit)){
#ifdef RD_WEAPON_TARGETS
                if(!rd::awacs::native::allied(viewer,source.owner)){
                    void* visibility=field<void*>(current.unit,0x140);
                    if(!visibility || !enemy(viewer,source.owner) ||
                       at<Discovery>(0xba5850)(visibility,viewer)<1){
                        result.push_back({current.position,0.f});
                        continue;
                    }
                }
#endif
                result.push_back({current.position,(radius_scale?radius_scale(source.owner):1.0f)*source.radius/data::radius_units});
            }
        }
        return result;
    }
    bool protected_target(unsigned id) const {
        UnitPose pose;
        return resolve_entity(id,pose,false) && covers(pose,false);
    }
    bool protected_from(unsigned id,const void* observer) const {
        UnitPose target;
        return resolve_entity(id,target,false) && enemy(target.team,observer) && covers(target,false);
    }
    bool emitter(const unsigned* id) {
        using Original=bool (__cdecl*)(const unsigned*);
        if(id && protected_target(*id)) {
            if(log && lost_.insert(*id).second)log("ew: SEAD target=%08x shielded; retail radar-off/target-loss branch",*id);
            return false;
        }
        return at<Original>(0xdb0610)(id);
    }
    float detection(const unsigned* target,unsigned kind,unsigned special,void* scanner) {
        using Original=float (__cdecl*)(const unsigned*,unsigned,unsigned,void*);
        const auto original=at<Original>(0xcaaad0);
        if(!target || !scanner || field<unsigned>(scanner)!=0x19a1bb8)return original(target,kind,special,scanner);
        UnitPose observer;
        if(!resolve_entity(field<unsigned>(scanner,8),observer,false) || !protected_from(*target,observer.team))
            return original(target,kind,special,scanner);
        const float saved=field<float>(scanner,0x38),zero=0;
        std::memcpy(static_cast<unsigned char*>(scanner)+0x38,&zero,4);
        const float value=original(target,kind,special,scanner);
        std::memcpy(static_cast<unsigned char*>(scanner)+0x38,&saved,4);
        if(log && saved>0 && spotted_.insert(*target).second)
            log("ew: denied anti-radar illumination target=%08x observer=%08x; normal optics retained",*target,observer.entity);
        return value;
    }
    bool eligible(void* ammo,void* source,void* target,const Float3* origin,void* snapshot,bool forced,unsigned channel) {
        using Original=bool (__cdecl*)(void*,void*,void*,const Float3*,void*,bool,unsigned);
        if(ammo && field<unsigned>(ammo)==0x19b00ac && field<unsigned>(ammo,0x108)==2 &&
           source && target && field<unsigned>(target)==0x199440c &&
           protected_from(field<unsigned>(target,0x20),team(source)))return false;
        return at<Original>(0xda2c70)(ammo,source,target,origin,snapshot,forced,channel);
    }
};
}
