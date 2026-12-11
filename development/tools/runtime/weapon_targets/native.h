#pragma once
#include "policy.h"
#include "weapon_targets_data.h"
#include "../fpv/native_factory.h"
#include "../awacs/native.h"
#include <map>
#include <set>
namespace rd::weapon_targets::native {
using namespace rd::smoke::native;
inline const data::Ammo* ammunition(const void* ammo) {
    if(!ammo||field<unsigned>(ammo)!=0x19b00ac)return nullptr;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(ammo)+0xc,16);
    const auto it=std::lower_bound(data::ammo.begin(),data::ammo.end(),guid,
                                  [](const auto& a,const auto& b){return a.guid<b;});
    return it!=data::ammo.end()&&it->guid==guid?&*it:nullptr;
}
inline bool fpv(void* unit) {
    if(!unit||field<unsigned>(unit)!=0x199440c)return false;
    const void* d=field<void*>(unit,0x28);if(!d)return false;
    for(const auto& g:data::fpv)if(!std::memcmp(static_cast<const unsigned char*>(d)+0xc,g.data(),16))return true;
    return false;
}
inline Kind target_kind(void* unit) {
    if(!unit||field<unsigned>(unit)!=0x199440c)return Kind::Other;
    const void* d=field<void*>(unit,0x28);if(!d)return Kind::Other;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(d)+0xc,16);
    const auto it=std::lower_bound(data::targets.begin(),data::targets.end(),guid,
                                  [](const auto& a,const auto& b){return a.guid<b;});
    return it!=data::targets.end()&&it->guid==guid?static_cast<Kind>(it->kind):Kind::Other;
}
inline bool aps_ammunition(void* ammo) {
    return ammo&&field<unsigned>(ammo)==0x19b00ac&&
           !std::memcmp(static_cast<const unsigned char*>(ammo)+0xc,data::aps_ammo.data(),16);
}
inline void* resolve(unsigned id) {
    if(id==~0u)return nullptr;
    using Get=void* (__thiscall*)(const unsigned*);
    void* u=at<Get>(0xb00690)(&id);return u&&field<unsigned>(u,0x20)==id?u:nullptr;
}
inline void* spawn_owned(const void* team,const data::Guid& guid,const Float3& position,unsigned source,Float3 forward={1,0,0}) {
    if(!team||field<unsigned>(team)!=kTeamVtable)return nullptr;
    void* descriptor=rd::fpv::native::find_descriptor(guid,0x19a8cc8);if(!descriptor)return nullptr;
    void* owner=resolve(source);
    void* link=owner?rd::fpv::native::module_by_vtable(owner,0x199cb64):nullptr;
    if(!link||field<unsigned>(link,0x10)==~0u)return nullptr;
    detail::NativeProperties props(position);const unsigned team_entity=field<unsigned>(link,0x10);
    rd::fpv::native::add_property(props.list,3,-1,&team_entity,sizeof(team_entity));
    // Smoke kind=1 allocates a generic entity, absent from the unit registry
    // during Experience initialization. Kind=9 creates a real owned unit.
    detail::NativeParams params;UnitPose context{};context.team=team;context.hull_forward=forward;
    rd::fpv::native::fill_params(params,context,position,9);
    return at<Create>(kCreateUnit)(&params.params,&props.list,descriptor,1,0);
}
inline bool rejects(void* ammo,void* target) {
    if(aps_ammunition(ammo))return !permits_aps(target_kind(target),fpv(target));
    const auto* a=ammunition(ammo);return a&&fpv(target)&&!permits_fpv(static_cast<Kind>(a->kind));
}
class Manager {
    struct Record {void* ammo=nullptr;unsigned sequence=0,entity=~0u;void* identity=nullptr;
        Point start{},end{};unsigned born=0,due=0;double duration=0;bool intercepted=false,straight=false;};
    std::map<std::pair<void*,unsigned>,Record> shots_;
    std::set<std::pair<const void*,const void*>> denied_;
    void* world_=nullptr;unsigned tick_=0,pumped_=~0u;
    bool clock() {
        void* world=global(0x201d31c);if(!world||!global(0x201d318)){reset();return false;}
        const unsigned tick=field<unsigned>(world,0x2bc);
        if(world_!=world||tick<tick_){reset();world_=world;}tick_=tick;return true;
    }
    static void expire(Record& r) {
        void* unit=resolve(r.entity);
        if(unit==r.identity&&unit&&field<unsigned char>(unit,0x40)) {
            const unsigned reason=~0u;using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&r.entity,&reason);
        }
    }
public:
    using Log=void (__cdecl*)(const char*,...);Log log=nullptr;
    void reset(){shots_.clear();denied_.clear();world_=nullptr;tick_=0;pumped_=~0u;}
    bool deny(void* ammo,void* target) {
        if(!rejects(ammo,target))return false;
        const bool unit=target&&field<unsigned>(target)==0x199440c;
        if(log&&denied_.insert({ammo,unit?field<void*>(target,0x28):target}).second)
            log("weapon-targets: denied %s target=%08x kind=%u",aps_ammunition(ammo)?"ZTZ99A APS whitelist":"RADAR_AA -> FPV",
                unit?field<unsigned>(target,0x20):0u,static_cast<unsigned>(target_kind(target)));
        return true;
    }
    void remember(void* shot) {
        if(!clock()||!shot)return;
        void* ammo=field<void*>(shot);const auto* a=ammunition(ammo);
        if(!a||!a->proxy)return;
        const auto key=std::make_pair(ammo,field<unsigned>(shot,0x5c));
        if(shots_.count(key))return;
        const Float3 start=field<Float3>(shot,0x14),end=field<Float3>(shot,0x20);
        const double duration=field<float>(shot,0x60);
        const unsigned due=field<unsigned>(shot,0x4c);
        if(!std::isfinite(duration)||duration<=0||duration>600||
           !std::isfinite(start.x)||!std::isfinite(start.y)||!std::isfinite(start.z)||
           !std::isfinite(end.x)||!std::isfinite(end.y)||!std::isfinite(end.z))return;
        void* unit=spawn_owned(field<const void*>(shot,0xc),a->projectile,start,field<unsigned>(shot,8));
        if(!unit||field<unsigned>(unit)!=0x199440c) {
            if(log)log("weapon-targets: proxy spawn FAILED kind=%u shot=%u",a->kind,key.second);
            return;
        }
        Record r;r.ammo=ammo;r.sequence=key.second;r.entity=field<unsigned>(unit,0x20);r.identity=unit;
        r.start={start.x,start.y,start.z};r.end={end.x,end.y,end.z};r.duration=duration;
        r.straight=static_cast<Kind>(a->kind)==Kind::RPG;
        r.born=tick_;r.due=due;
        shots_.emplace(key,r);
        if(log)log("weapon-targets: proxy kind=%u shot=%u entity=%08x flight=%.3f born=%u due=%u",a->kind,key.second,r.entity,duration,tick_,r.due);
    }
    void pump(unsigned tick) {
        if(!clock())return;
        (void)tick;
        if(pumped_==tick_)return;pumped_=tick_;
        const double gravity=field<float>(reinterpret_cast<void*>(0x19ba9e0));
        if(!std::isfinite(gravity)||gravity<=0)return;
        for(auto it=shots_.begin();it!=shots_.end();) {
            auto& r=it->second;
            void* unit=resolve(r.entity);
            if(!r.intercepted&&cancelled(true,unit==r.identity,unit&&field<unsigned char>(unit,0x40))) {
                r.intercepted=true;
                if(log)log("weapon-targets: intercepted proxy shot=%u entity=%08x; impact suppressed",r.sequence,r.entity);
            }
            if(!r.intercepted) {
                const auto p=ballistic_position(r.start,r.end,r.duration,(tick_-r.born)*.2,r.straight?0.:gravity);
                if(void* position=rd::fpv::native::module_by_vtable(unit,0x19a1184)) {
                    const Float3 value{static_cast<float>(p.x),static_cast<float>(p.y),static_cast<float>(p.z)};
                    using Set=void (__thiscall*)(void*,const Float3*,const void*);
                    // Setter unconditionally reads a quaternion at arg2.
                    const auto rotation=field<std::array<float,4>>(position,0x60);
                    at<Set>(0xb53e90)(position,&value,rotation.data());
                }
            }
            // Normally erased by impact(). Bound the tombstone's lifetime if
            // retail discards a shot without producing an impact callback.
            if(tick_>r.born+static_cast<unsigned>(std::ceil(r.duration*5))+100) {expire(r);it=shots_.erase(it);}
            else ++it;
        }
    }
    bool impact(void* shot) {
        if(!shot||!clock())return true;
        const auto key=std::make_pair(field<void*>(shot),field<unsigned>(shot,0x5c));
        const auto it=shots_.find(key);if(it==shots_.end())return true;
        auto& r=it->second;void* unit=resolve(r.entity);
        const bool stopped=r.intercepted||cancelled(true,unit==r.identity,unit&&field<unsigned char>(unit,0x40));
        if(log)log("weapon-targets: impact shot=%u proxy=%08x cancelled=%u",r.sequence,r.entity,stopped?1u:0u);
        expire(r);shots_.erase(it);return !stopped;
    }
};
}
