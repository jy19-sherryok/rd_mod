#pragma once
#include "policy.h"
#include "awacs_data.h"
#include "../smoke_self/native_unit.h"
#ifdef RD_WEAPON_TARGETS
#include "../weapon_targets/unman.h"
#include "../airborne_ew/spectrum.h"
#endif
#include <map>
#include <array>
#include <vector>

namespace rd::awacs::native {
using namespace rd::smoke::native;
inline float (*suppression_against)(const void*)=nullptr;
inline float suppression(const void* descriptor,const void* owner) {
#ifdef RD_WEAPON_TARGETS
    return rd::weapon_targets::unman::incoming(descriptor,owner,suppression_against);
#else
    (void)descriptor;
    return suppression_against?suppression_against(owner):0;
#endif
}
inline unsigned (*attenuation_tier)(float)=nullptr;
inline const void* (*attenuated_ammunition)(unsigned,unsigned)=nullptr;
inline void* module(void* u,unsigned vtable) {
    const unsigned n=field<unsigned>(u,0x30)&0x7ffffff;
    const auto* list=field<const unsigned char*>(u,0x34);
    if(!list || n>256)return nullptr;
    for(unsigned i=0;i<n;++i) {
        void* m=field<void*>(list,i*8+4);
        if(m && field<unsigned>(m)==vtable)return m;
    }
    return nullptr;
}
#ifdef RD_WEAPON_TARGETS
namespace spec=rd::spectrum;
inline bool (*covered)(const UnitPose&)=nullptr;
inline const spec::data::Platform* platform(const void* descriptor){
    return descriptor?spec::lookup(spec::data::units,field<spec::Guid>(descriptor,12)):nullptr;
}
#else
inline const data::Platform* platform(const void* descriptor) {
    if(!descriptor)return nullptr;
    static std::map<const void*,const data::Platform*> cache;
    const auto found=cache.find(descriptor);if(found!=cache.end())return found->second;
    for(const auto& p:data::platforms)
        if(!std::memcmp(static_cast<const unsigned char*>(descriptor)+0xc,p.guid.data(),16)) {
            cache[descriptor]=&p;return &p;
        }
    cache[descriptor]=nullptr;
    return nullptr;
}
#endif
inline const void* team(void* u) {
    using Get=const void* (__cdecl*)(void*);
    const void* t=at<Get>(0xb9c670)(u);
    return t && field<unsigned>(t)==kTeamVtable ? t : nullptr;
}
inline bool allied(const void* a,const void* b) {
    if(!a || !b)return false;
    if(a==b)return true;
    using Allied=bool (__cdecl*)(unsigned,unsigned);
    // Relation 0 is alliance; relation 2 is the enemy predicate B7ABF0.
    return at<Allied>(0xa63600)(field<unsigned>(a,0x5c),field<unsigned>(b,0x5c));
}
#ifdef RD_WEAPON_TARGETS
struct Source { const void* team; unsigned awacs,ew; };
inline std::map<const void*,float> ratios;
inline float ratio(const void* owner){
    const auto it=ratios.find(owner);
    return it==ratios.end()?1.f:it->second;
}
inline float effective(void* u,const void* owner,unsigned kind){
    const float m=ratio(owner);
    if(m>=1.f || (kind!=0 && kind!=2) || !covered)return m;
    UnitPose pose;
    return spec::local(m,kind,resolve_entity(field<unsigned>(u,0x20),pose,false) && covered(pose));
}
#else
struct Source { const void* team; Bonus bonus; unsigned entity; };
#endif
inline void scale_scanner(void* scanner,float scale,float floor=field<float>(reinterpret_cast<void*>(0x202625c))){
    if(scanner) {
        const void* descriptor=field<void*>(scanner,4);
        if(descriptor && field<unsigned>(descriptor)==0x19a1c10) {
            // B5C610 maps SpecializedDetections[4] to +80.
            // Recompute from the immutable base on every scan, including a
            // LINK missile's own scanner. Keep ground/TBA optics independent.
            const float vision=field<float>(descriptor,0x1c);
            const float detection=field<float>(descriptor,0x24);
            const float plane=field<float>(descriptor,0x74)*scale;
            const float strength=field<float>(descriptor,0x2c)*scale;
            const float specific=field<float>(descriptor,0x4c);
            const float plane_strength=specific>0?specific*scale:specific;
            const float sea_base=field<float>(descriptor,0x54);
            const float sea_strength=(sea_base>0?sea_base:field<float>(descriptor,0x28))*scale;
            const float sea_distance=field<float>(descriptor,0x7c)*scale;
            std::memcpy(static_cast<unsigned char*>(scanner)+0x18,&vision,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x20,&detection,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x80,&plane,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x34,&strength,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x58,&plane_strength,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x60,&sea_strength,4);
            std::memcpy(static_cast<unsigned char*>(scanner)+0x88,&sea_distance,4);
            float maximum=std::max({field<float>(scanner,0x14),vision,detection,field<float>(scanner,0x24),floor});
            for(unsigned k=0;k<9;++k)if(k!=2 && k!=3 && k!=5)maximum=std::max(maximum,field<float>(scanner,0x70+4*k));
            maximum*=maximum;
            std::memcpy(static_cast<unsigned char*>(scanner)+0x28,&maximum,4);
        }
    }
}
struct Mount {
    // TWeaponCursor.+14 is a borrowed raw descriptor pointer. CD0170 does
    // not release it. Never put a fake ammo/refcounted object in that slot:
    // the replacement ammunition is a real, NDF-owned TAmmunition.
    std::array<unsigned char,0x20> bytes{};
    const void* original=nullptr;
};
class Manager {
    void* world_=nullptr;
    unsigned tick_=~0u;
    std::vector<Source> sources_;
    // Stable for the process lifetime, including HUD destruction and world
    // changes: native cursors may outlive the HUD's reset callback.
    std::map<std::pair<const void*,unsigned>,Mount> mounts_;
    std::map<const void*,const void*> originals_;
    unsigned source_count_=~0u;
    bool trace_=false;
public:
    void reset() {
        world_=nullptr;tick_=~0u;sources_.clear();source_count_=~0u;
#ifdef RD_WEAPON_TARGETS
        ratios.clear();
#endif
    }
    Bonus bonus(const void* owner,float incoming) const {
#ifdef RD_WEAPON_TARGETS
        (void)owner;
        return {incoming*incoming,incoming,incoming};
#else
        std::vector<Bonus> candidates;
        for(const auto& s:sources_)if(allied(owner,s.team))candidates.push_back(s.bonus);
        Bonus result=strongest(candidates);
        const float factor=1.0f/(1.0f+incoming);
        result.vision=1+(result.vision-1)*factor;
        result.range=1+(result.range-1)*factor;
        result.accuracy=1+(result.accuracy-1)*factor;
        return result;
#endif
    }
    const void* base_mount(const void* m) const {
        const auto it=originals_.find(m);return it==originals_.end()?m:it->second;
    }
    const void* enhanced(const void* m,unsigned kind,float suppression=0) {
        m=base_mount(m);
        if(!m || field<unsigned>(m)!=0x19ba048)return m;
        const void* ammo=field<void*>(m,0xc);
        if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return m;
#ifdef RD_WEAPON_TARGETS
        (void)kind;
        if(suppression==1.f || suppression<=0.f)return m;
        const auto* round=spec::lookup(spec::data::rounds,field<spec::Guid>(ammo,12));
        if(!round)return m;
        const unsigned level=spec::tier(suppression);
        {
#else
        const unsigned level=attenuation_tier?attenuation_tier(suppression):0;
        for(unsigned index=0;index<data::ammunition.size();++index) {
            const auto& pair=data::ammunition[index];
            if(kind==3 && !pair.anti_ship)continue;
            if(kind==1 && !pair.fire_and_forget && !pair.anti_ship)continue;
            if(std::memcmp(static_cast<const unsigned char*>(ammo)+0xc,pair.base.data(),16))continue;
#endif
            const auto key=std::make_pair(m,level);
            auto found=mounts_.find(key);
            if(found!=mounts_.end())return found->second.bytes.data();
            using Find=void* (__cdecl*)(const void*,int);
#ifdef RD_WEAPON_TARGETS
            alignas(4) const auto guid=spec::variant(static_cast<unsigned>(round-spec::data::rounds.data()),level);
            const void* replacement=at<Find>(0xb59d70)(guid.data(),0);
            if(!replacement || field<spec::Guid>(replacement,12)!=guid)return m;
#else
            alignas(4) const auto guid=pair.boosted;
            const void* replacement=attenuated_ammunition?attenuated_ammunition(index,level):at<Find>(0xb59d70)(guid.data(),0);
#endif
            if(!replacement || field<unsigned>(replacement)!=0x19b00ac)return m;
            Mount copy;copy.original=m;std::memcpy(copy.bytes.data(),m,copy.bytes.size());
            std::memcpy(copy.bytes.data()+0xc,&replacement,4);
            auto& saved=mounts_.emplace(key,copy).first->second;
            originals_[saved.bytes.data()]=m;
            return saved.bytes.data();
        }
#ifndef RD_WEAPON_TARGETS
        return m;
#endif
    }
    void pump(unsigned tick,void (__cdecl* log)(const char*,...)) {
        void* world=global(0x201d31c);
        if(!world || !global(0x201d318)){reset();return;}
        if(world==world_ && tick==tick_)return;
        world_=world;tick_=tick;
        std::vector<void*> units;
        // Validate both world/index identity and the native live-unit flag.
        for(unsigned w=0;w<32;++w) {
            const auto table=0x2037d34u+w*0x50u;
            auto** entries=field<void**>(reinterpret_cast<void*>(table));
            unsigned n=field<unsigned>(reinterpret_cast<void*>(table+4));
            if(!entries || n>65536)continue;
            for(unsigned i=0;i<n;++i) {
                void* u=entries[i];
                if(!u || field<unsigned>(u)!=0x199440c || !field<unsigned char>(u,0x40))continue;
                const unsigned id=field<unsigned>(u,0x20);
                if((id>>16)!=w || (id&0xffff)!=i)continue;
                units.push_back(u);
            }
        }
        sources_.clear();
#ifdef RD_WEAPON_TARGETS
        ratios.clear();
        for(void* u:units){
            const auto* p=platform(field<void*>(u,0x28));
            const auto* owner=team(u);
            if(!owner)continue;
            ratios.emplace(owner,1.f);
            if(!p || !p->provider || !module(u,0x19a1184))continue;
            for(const auto& src:spec::data::sources)if(p->guid==src.guid){
                if(src.ship || module(u,0x19b0844))sources_.push_back({owner,src.awacs,src.ew});
                break;
            }
        }
        using Enemy=bool (__thiscall*)(const void*,const void*);
        for(auto& entry:ratios){
            spec::Network net;
            for(const auto& src:sources_){
                if(allied(entry.first,src.team))net.add(src.awacs,0);
                else if(at<Enemy>(0xb7abf0)(entry.first,src.team))net.add(0,src.ew);
            }
            entry.second=net.ratio();
        }
#else
        for(void* u:units) {
            const auto* p=platform(field<void*>(u,0x28));
            if(!p || !p->provider)continue;
            // Airport-only records/ghosts have no live position/flight module.
            if(!module(u,0x19a1184) || !module(u,0x19b0844))continue;
            const void* owner=team(u);
            if(owner)sources_.push_back({owner,kj2000_bonus,field<unsigned>(u,0x20)});
        }
#endif
        if(source_count_!=sources_.size()) {
            trace_=true;
            source_count_=static_cast<unsigned>(sources_.size());
            if(log)log("awacs: providers=%u tick=%u",source_count_,tick);
        }
        for(void* u:units) {
            const auto* p=platform(field<void*>(u,0x28));
            if(!p)continue;
            const auto* owner=team(u);
#ifdef RD_WEAPON_TARGETS
            const float incoming=effective(u,owner,p->kind);
            const bool scan=p->scanner;
#else
            const float incoming=suppression(field<void*>(u,0x28),owner);
            const bool scan=p->kind==1;
#endif
            const Bonus b=bonus(owner,incoming);
            if(trace_ && log && (p->provider || p->kind==1 || b.range>1))
                log("awacs: unit=%08x kind=%u provider=%u bonus=%.2f/%.2f/%.2f",field<unsigned>(u,0x20),p->kind,p->provider?1u:0u,b.vision,b.range,b.accuracy);
            if(scan)scale_scanner(module(u,0x19a1bb8),b.vision);
            if(p->kind>3)continue;
            void* manager=module(u,0x19bf3a8);
            if(!manager)continue;
            unsigned count=field<unsigned>(manager,0x24);
            void** turrets=field<void**>(manager,0x20);
            if(!turrets || count>64)continue;
            for(unsigned ti=0;ti<count;++ti) {
                void* turret=turrets[ti];if(!turret)continue;
                unsigned n=field<unsigned>(turret,0x24);
                auto* cursors=field<unsigned char*>(turret,0x20);
                if(!cursors || n>128)continue;
                for(unsigned wi=0;wi<n;++wi) {
                    auto* cursor=cursors+wi*0x70;
                    const void* m=field<void*>(cursor,0x14);
                    const void* selected=b.range!=1?enhanced(m,p->kind,incoming):base_mount(m);
                    if(selected!=m)std::memcpy(cursor+0x14,&selected,4);
                }
            }
        }
        trace_=false;
    }
};
}
