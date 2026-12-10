#pragma once
#include "policy.h"
#include "firefighter_data.h"
#include "../awacs/native.h"
namespace rd::firefighter::native {
using namespace rd::smoke::native;
inline const data::Bomb* bomb(const void* ammo) {
    if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return nullptr;
    for(const auto& b:data::bombs)if(!std::memcmp(static_cast<const unsigned char*>(ammo)+0xc,b.guid.data(),16))return &b;
    return nullptr;
}
inline void* smoke(const void* owner,Float3 position) {
    if(!owner || field<unsigned>(owner)!=kTeamVtable || !project_ground(position))return nullptr;
    void* descriptor=find_smoke(data::smoke);if(!descriptor)return nullptr;
    // Same native path as a 60mm smoke impact, for any valid player team.
    detail::NativeProperties properties(position);detail::NativeParams params;
    fill_smoke_params(params.params,reinterpret_cast<unsigned>(owner),position);
    void* result=at<Create>(kCreateUnit)(&params.params,&properties.list,descriptor,1,0);
    return result && field<void*>(result,0x28)==descriptor?result:nullptr;
}
class Manager {
    void* world_=nullptr;unsigned tick_=~0u;
    std::map<unsigned,void*> removed_;
public:
    using Log=void (__cdecl*)(const char*,...);
    void reset(){world_=nullptr;tick_=~0u;removed_.clear();}
    void impact(const data::Bomb& spec,const void* owner,const Float3& position,Log log) {
        void* world=global(0x201d31c);if(!world || !global(0x201d318))return;
        const unsigned tick=field<unsigned>(world,0x2bc);
        if(world!=world_ || tick!=tick_){removed_.clear();world_=world;tick_=tick;}
        struct Fire {unsigned id;void* identity;Float3 position;};std::vector<Fire> fires;
        // Every retail fire/napalm descriptor uses world 7 and TFireModule.
        // Collect first: lifecycle dispatch can change this registry.
        void* table=reinterpret_cast<void*>(0x2037d34+7*0x50);
        auto** entries=field<void**>(table);const unsigned count=field<unsigned>(table,4);
        if(!entries || count>65536)return;
        for(unsigned i=0;i<count;++i) {
            void* unit=entries[i];const unsigned id=7u<<16|i;
            if(!unit || field<unsigned>(unit)!=0x199d9a8 || field<unsigned>(unit,0x20)!=id || !field<unsigned char>(unit,0x40))continue;
            if(!rd::awacs::native::module(unit,0x19b3a84))continue;
            void* p=rd::awacs::native::module(unit,0x19a1184);if(!p)continue;
            const Float3 at_position=field<Float3>(p,0x30);
            if(!rd::firefighter::inside(at_position.x,at_position.y,position.x,position.y,spec.radius))continue;
            const auto found=removed_.find(id);if(found!=removed_.end() && found->second==unit)continue;
            fires.push_back({id,unit,at_position});
        }
        unsigned emitted=0;
        for(const auto& f:fires) {
            using Resolve=void* (__thiscall*)(const unsigned*);
            // B00690 accepts only combat-unit type 1; fire is base TUnite.
            // B006D0 is the retail generic UID resolver used by AFEB30.
            void* resolved=at<Resolve>(0xb006d0)(&f.id);
            if(resolved!=f.identity || !field<unsigned char>(resolved,0x40))continue;
            removed_[f.id]=f.identity;
            // Exact retail expiry branch C71A10..C71A30: send the native
            // disappearance event, including module/database/FX cleanup.
            const unsigned reason=~0u;
            using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&f.id,&reason);
            void* created=smoke(owner,f.position);if(created)++emitted;
            if(log)log("firefighter: fire=%08x expired smoke=%08x tick=%u xyz=%.2f,%.2f,%.2f",f.id,created?field<unsigned>(created,0x20):~0u,tick,f.position.x,f.position.y,f.position.z);
        }
        if(log)log("firefighter: impact tick=%u radius=%.2f fires=%u smokes=%u xyz=%.2f,%.2f,%.2f",tick,spec.radius,static_cast<unsigned>(fires.size()),emitted,position.x,position.y,position.z);
    }
};
}
