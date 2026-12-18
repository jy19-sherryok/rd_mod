#pragma once
#include "policy.h"
#include "illumination_data.h"
#include "../awacs/native.h"
#include <set>
namespace rd::illumination::native {
using namespace rd::smoke::native;
inline bool guid(const void* object,const data::Guid& id) {
    return object&&!std::memcmp(static_cast<const unsigned char*>(object)+0xc,id.data(),16);
}
inline bool command(const void* ammo){
    if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return false;
#ifdef RD_WEAPON_TARGETS
    if(guid(ammo,rd::weapon_targets::data::scv_reveal))return true;
#ifdef RD_PCL_IMPACT
    for(const auto& id:rd::weapon_targets::data::pcl_flash)if(guid(ammo,id))return true;
#endif
#endif
    return guid(ammo,data::command);
}
inline bool impact_ammo(const void* ammo){return ammo&&field<unsigned>(ammo)==0x19b00ac&&guid(ammo,data::impact);}
inline void* find_ammo(const data::Guid& id) {
    if(!global(0x203a8d0))return nullptr;
    using Find=void* (__cdecl*)(const void*,int);
    void* p=at<Find>(0xb59d70)(id.data(),0);
    return p&&field<unsigned>(p)==0x19b00ac&&guid(p,id)?p:nullptr;
}
inline void* find_marker() {
    if(!global(0x203a8d0))return nullptr;
    using Find=void* (__cdecl*)(const void*,int);
    void* p=at<Find>(0xb59d70)(data::marker.data(),0);
    return p&&field<unsigned>(p)==kSmokeDescriptorVtable&&field<unsigned>(p,0x20)==0&&guid(p,data::marker)?p:nullptr;
}
inline unsigned team_entity(const void* owner) {
    auto** entries=field<void**>(reinterpret_cast<void*>(0x2037d34));
    const unsigned count=field<unsigned>(reinterpret_cast<void*>(0x2037d34),4);
    if(!entries||count>65536)return ~0u;
    for(unsigned i=0;i<count;++i) {
        void* u=entries[i];if(!u||field<unsigned>(u)!=0x199440c||!field<unsigned char>(u,0x40)||rd::awacs::native::team(u)!=owner)continue;
        if(void* link=rd::awacs::native::module(u,0x199cb64))return field<unsigned>(link,0x10);
    }
    return ~0u;
}
inline bool enemy(const void* owner,void* victim) {
    const void* team=rd::awacs::native::team(victim);
    using Enemy=bool (__thiscall*)(const void*,const void*);
    return owner&&team&&at<Enemy>(0xb7abf0)(owner,team);
}
class Manager {
    struct Marker {unsigned id;void* identity;};
    void* world_=nullptr;unsigned tick_=~0u;
    std::vector<Area> areas_;
    std::vector<Marker> markers_;
    std::map<unsigned,void*> affected_;
    static void* spawn(const void* owner,Float3 position,void* descriptor) {
        void* created=nullptr;
        if(owner&&field<unsigned>(owner)==kTeamVtable&&descriptor) {
            detail::NativeProperties properties(position);detail::NativeParams params;
            fill_smoke_params(params.params,reinterpret_cast<unsigned>(owner),position);
            const unsigned team_id=team_entity(owner),mode=1;
            if(team_id!=~0u) {
                if(properties.list.count==properties.list.capacity){using Grow=void (__thiscall*)(PropertyList32*);at<Grow>(0x9d5c70)(&properties.list);}
                auto* p=reinterpret_cast<Property*>(properties.list.data)+properties.list.count++;
                p->tag=3;p->scope=-1;std::memcpy(p->value.data(),&team_id,4);
                using Mode=void (__thiscall*)(PropertyList32*,const unsigned*,int);at<Mode>(0xaf4580)(&properties.list,&mode,-1);
                params.params.bytes[4]=1;
                created=at<Create>(kCreateUnit)(&params.params,&properties.list,descriptor,1,0);
            }
        }
        return created;
    }
    static void expire(Marker marker) {
        using Resolve=void* (__thiscall*)(const unsigned*);
        void* unit=marker.id!=~0u?at<Resolve>(0xb006d0)(&marker.id):nullptr;
        if(unit==marker.identity&&unit&&field<unsigned char>(unit,0x40)) {
            const unsigned reason=~0u;using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&marker.id,&reason);
        }
    }
#ifdef RD_PCL_IMPACT
    struct Contact { Marker marker; const void* owner; unsigned born; float x,y; };
    std::vector<Contact> contacts_;
#endif
public:
    using Log=void (__cdecl*)(const char*,...);
    Log log=nullptr;
    void reset(){world_=nullptr;tick_=~0u;areas_.clear();markers_.clear();affected_.clear();
#ifdef RD_PCL_IMPACT
        contacts_.clear();
#endif
    }
    bool supported(const void* descriptor)const{
#ifdef RD_WEAPON_TARGETS
        for(const auto& unit:rd::weapon_targets::data::chi_illum_units)
            if(guid(descriptor,unit))return true;
#endif
        return guid(descriptor,data::unit);
    }
    void apply(void* visibility) {
        using Original=void (__thiscall*)(void*);
        at<Original>(0xba9df0)(visibility);
        if(!visibility||field<unsigned>(visibility)!=0x19aabfc||areas_.empty())return;
        void* unit=field<void*>(visibility,0x10);
        if(!unit||field<unsigned>(unit)!=0x199440c||!field<unsigned char>(unit,0x40))return;
        void* p=rd::awacs::native::module(unit,0x19a1184);if(!p)return;
        const Float3 position=field<Float3>(p,0x30);
        void* world=global(0x201d31c);if(world!=world_)return;
        const unsigned tick=field<unsigned>(world,0x2bc);
        const float scale=factor(areas_,position.x,position.y,tick,data::duration_ticks,data::radius,data::stealth_factor);
        if(scale==1)return;
        const float base=field<float>(visibility,0x24),value=base*scale;
        std::memcpy(static_cast<unsigned char*>(visibility)+0x24,&value,4);
        const unsigned id=field<unsigned>(unit,0x20);
        if(log&&!affected_.count(id))log("illumination: enter entity=%08x tick=%u stealth=%.5f -> %.5f",id,tick,base,value);
        affected_[id]=unit;
    }
    void pump(unsigned tick) {
        void* world=global(0x201d31c);
        if(!world||!global(0x201d318)){reset();return;}
        if(world_!=world||tick<tick_){reset();world_=world;}
        if(tick==tick_)return;tick_=tick;
#ifdef RD_PCL_IMPACT
        for(auto it=contacts_.begin();it!=contacts_.end();) {
            if(active(tick,it->born,rd::weapon_targets::data::pcl_ticks)){++it;continue;}
            expire(it->marker);
            it=contacts_.erase(it);
        }
#endif
        for(std::size_t i=0;i<areas_.size();) {
            if(active(tick,areas_[i].born,data::duration_ticks)){++i;continue;}
            const auto marker=markers_[i];
            expire(marker);
            if(log)log("illumination: expired marker=%08x tick=%u born=%u",marker.id,tick,areas_[i].born);
            areas_.erase(areas_.begin()+i);markers_.erase(markers_.begin()+i);
        }
        if(areas_.empty()&&affected_.empty())return;
        // Restore through the original live calculation, then reapply once
        // if covered. Never multiply the previous tick's modified value.
        auto previous=std::move(affected_);affected_.clear();
        for(unsigned w=0;w<32;++w) {
            void* table=reinterpret_cast<void*>(0x2037d34+w*0x50);
            auto** entries=field<void**>(table);const unsigned count=field<unsigned>(table,4);
            if(!entries||count>65536)continue;
            for(unsigned i=0;i<count;++i) {
                void* unit=entries[i];const unsigned id=w<<16|i;
                if(!unit||field<unsigned>(unit)!=0x199440c||field<unsigned>(unit,0x20)!=id||!field<unsigned char>(unit,0x40))continue;
                void* p=rd::awacs::native::module(unit,0x19a1184);if(!p)continue;
                const Float3 position=field<Float3>(p,0x30);
                const bool covered=factor(areas_,position.x,position.y,tick,data::duration_ticks,data::radius,data::stealth_factor)!=1;
                const auto old=previous.find(id);
                if(!covered&&(old==previous.end()||old->second!=unit))continue;
                if(void* v=rd::awacs::native::module(unit,0x19aabfc)) {
                    if(covered&&old!=previous.end()&&old->second==unit)affected_[id]=unit;
                    apply(v);
                    if(!covered&&log)log("illumination: exit entity=%08x tick=%u restored=%.5f",id,tick,field<float>(v,0x24));
                }
            }
        }
    }
#ifdef RD_PCL_IMPACT
    // Called only after the native impact pass, including the temporary
    // illumination substitution. An intercepted shell never reaches here.
    void observe(void* shot) {
        if(!shot)return;
        const void* ammo=field<void*>(shot);
        const auto& link=rd::weapon_targets::data::pcl_link;
        if(!guid(ammo,link[0])&&!guid(ammo,link[1]))return;
        void* world=global(0x201d31c);
        if(!world||!global(0x201d318))return;
        Float3 position=field<Float3>(shot,0x2c);
        if(!project_ground(position))return;
        const unsigned tick=field<unsigned>(world,0x2bc);
        pump(tick);
        const void* owner=field<const void*>(shot,0xc);
        for(const auto& item:contacts_)
            if(item.born==tick&&item.owner==owner&&item.x==position.x&&item.y==position.y)return;
        const auto& id=rd::weapon_targets::data::pcl_observer;
        using Find=void* (__cdecl*)(const void*,int);
        void* desc=global(0x203a8d0)?at<Find>(0xb59d70)(id.data(),0):nullptr;
        if(!desc||field<unsigned>(desc)!=kSmokeDescriptorVtable||!guid(desc,id))return;
        void* created=spawn(owner,position,desc);
        if(!created){if(log)log("PCL-161: observation marker creation failed");return;}
        contacts_.push_back({{field<unsigned>(created,0x20),created},owner,tick,position.x,position.y});
        if(log)log("PCL-161: observation tick=%u x=%.1f y=%.1f",tick,position.x,position.y);
    }
#endif
    void impact(void* engine,void* shot) {
        void* ammo=find_ammo(data::impact);if(!ammo){if(log)log("illumination: missing impact descriptor");return;}
        // Preserve native per-shot bookkeeping across the impact pass. A copy
        // would discard its flags and let the same shell create a second area.
        void* command_ammo=field<void*>(shot);std::memcpy(shot,&ammo,4);
        using Original=void (__thiscall*)(void*,void*);
        at<Original>(0xcf8490)(engine,shot);
        std::memcpy(shot,&command_ammo,4);
#ifdef RD_PCL_IMPACT
        observe(shot);
#endif
        Float3 position=field<Float3>(shot,0x2c);if(!project_ground(position))return;
        void* world=global(0x201d31c);if(!world)return;
        const unsigned tick=field<unsigned>(world,0x2bc);pump(tick);
        // Retail can dispatch both simulation and cosmetic impact passes for
        // the same shell. They share the exact scattered position and tick.
        for(const auto& area:areas_)if(area.born==tick&&area.x==position.x&&area.y==position.y)return;
        void* created=spawn(field<const void*>(shot,0xc),position,find_marker());
        const unsigned id=created?field<unsigned>(created,0x20):~0u;
        areas_.push_back({position.x,position.y,tick});markers_.push_back({id,created});
        if(log)log("illumination: burst tick=%u marker=%08x radius=%.1f duration=%u xyz=%.2f,%.2f,%.2f",tick,id,data::radius,data::duration_ticks,position.x,position.y,position.z);
    }
};
}
