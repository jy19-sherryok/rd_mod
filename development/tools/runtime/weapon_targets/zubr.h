#pragma once
#include "landing.h"

// Use the same physical rider links, company boarding event and activation
// as the stock barge. As on the second 071 pad, an inactive rider retains its
// parent while the public slot accepts the next right-click. No standby ledger.
namespace rd::zubr {
using namespace rd::smoke::native;
namespace wt=rd::weapon_targets::data;
namespace factory=rd::fpv::native;
using naval::lookup;
using naval::module_by_vtable;
using airdrop::log_event;
struct Passenger {
    unsigned id;
    void* unit;
    bool swims;
};
struct Craft {
    void* hull=nullptr;
    std::vector<Passenger> hold;
    bool seen=false,approach=false,public_slot=false;
    Float3 beach{};
    unsigned started=0;
};
inline std::map<unsigned,Craft> ships;
// Read under state_lock from the HUD. Never resolve a simulation pointer here.
inline bool can_unload(unsigned id){
    auto it=ships.find(id);
    return it!=ships.end() && landing::unload_enabled(
        unsigned(it->second.hold.size()),it->second.public_slot,it->second.approach);
}
inline thread_local unsigned releasing=~0u;
inline thread_local Float3 point{};
inline unsigned last=~0u;
inline void reset(){ships.clear();last=~0u;}
inline bool aboard(unsigned id,const Passenger& x){
    if(lookup(x.id)!=x.unit||field<unsigned char>(x.unit,0x40))return false;
    auto* rider=module_by_vtable(x.unit,0x19be678);
    return rider&&field<unsigned>(rider,0x10)==id;
}
inline void retire(unsigned id,Craft& c){
    for(auto x:c.hold)if(aboard(id,x)){
        const auto co=factory::company_id(x.unit);
        const unsigned reason=~0u;
        using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
        at<Expire>(0xafeb30)(&x.id,&reason);
        if(lookup(co))at<Expire>(0xafeb30)(&co,&reason);
    }
    c=Craft{};
}
inline void* slot(void* u){return module_by_vtable(u,0x19be770);}
inline unsigned rider(void* u){auto* s=slot(u);return s?field<unsigned>(s,0x10):~0u;}
inline bool link(void* vehicle,void* unit){
    if(!vehicle||!unit||rider(vehicle)!=~0u)return false;
    const auto parent=factory::company_id(vehicle),child=factory::company_id(unit);
    if(parent==~0u||child==~0u)return false;
    at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xd8cc50)(&child,&parent);
    return rider(vehicle)==field<unsigned>(unit,0x20);
}
inline void park(const UnitPose& p,Craft& c,bool opening=false){
    const auto id=rider(p.unit);
    if(id==~0u||!landing::can_park(unsigned(c.hold.size()),opening))return;
    void* u=lookup(id);
    if(!u)return;
    Passenger x{id,u,false};
    if(!aboard(p.entity,x))return;
    auto* co=naval::transport_company(factory::company_id(p.unit));
    if(!co||field<unsigned>(co,0x10)!=factory::company_id(u))return;
    for(auto& g:wt::zubr_swimmers)if(naval::is(u,g)){x.swims=true;break;}
    naval::slot_link(slot(p.unit),~0u);
    at<void (__thiscall*)(void*)>(0xafed90)(static_cast<unsigned char*>(co)+0x10);
    c.hold.push_back(x);
    if(log_event)log_event("zubr: embarked ship=%08x rider=%08x amphibious=%u count=%u",p.entity,id,x.swims?1u:0u,unsigned(c.hold.size()));
}
inline void purchase(const UnitPose& p,Craft& c){
    auto* tank=factory::find_descriptor(wt::zubr_tank);
    auto* ifv=factory::find_descriptor(wt::zubr_ifv);
    auto* infantry=factory::find_descriptor(wt::zubr_squad);
    if(!tank||!ifv||!infantry||!slot(p.unit)||rider(p.unit)!=~0u)return;
    const auto vet=factory::initial_training(p.unit).level;
    auto* vehicle=airdrop::create(p,p.position,tank,nullptr,field<void*>(p.unit,0x28),vet);
    if(link(p.unit,vehicle))park(p,c);
    else if(vehicle)airdrop::remove_marker(field<unsigned>(vehicle,0x20),vehicle);
    if(rider(p.unit)!=~0u)return;
    auto* squad=airdrop::create(p,p.position,infantry,nullptr,ifv,vet);
    if(!squad)return;
    const auto squad_id=field<unsigned>(squad,0x20);
    auto* apc=airdrop::create(p,p.position,ifv,infantry,field<void*>(p.unit,0x28),vet);
    if(link(apc,squad)&&link(p.unit,apc))park(p,c);
    else{
        if(apc)airdrop::remove_marker(field<unsigned>(apc,0x20),apc);
        airdrop::remove_marker(squad_id,squad);
    }
}
inline bool unload_one(const UnitPose& p,const Passenger& x,Float3 pos){
    if(!aboard(p.entity,x)||rider(p.unit)!=~0u)return false;
    const auto co=factory::company_id(x.unit);
    if(co==~0u)return false;
    naval::slot_link(slot(p.unit),x.id);
    unsigned child[]{0,0x2040c7c,x.id},parent[]{0,0x2040c7d,p.entity};
    unsigned* props[]{child,parent};
    struct Event{unsigned char pad[0x7c];unsigned** list;unsigned count;};
    const Event event{{},props,2};
    releasing=x.id;point=pos;
    at<void (__cdecl*)(const void*)>(0xd8c480)(&event);
    releasing=~0u;
    if(rider(p.unit)!=~0u){naval::slot_link(slot(p.unit),~0u);return false;}
    at<void (__cdecl*)(const unsigned*,unsigned,unsigned)>(0xafe7f0)(&co,1,0);
    if(log_event)log_event("zubr: unloaded ship=%08x rider=%08x water=%u tick=%u",p.entity,x.id,airdrop::surface_at(pos)==2?1u:0u,last);
    return true;
}
inline float distance(Float3 a,Float3 b){return std::hypot(a.x-b.x,a.y-b.y);}
inline bool dry_ground(Float3& q){
    if(!project_ground(q))return false;
    const unsigned layer=airdrop::surface_at(q);
    if(layer!=1)return false;
    // Query the same spatial terrain table used by AE522F and D88530.
    // The all-layers query returns the dominant terrain bit at this XY.
    void* table=global(0x2026e74);
    if(!table || field<unsigned>(table)!=0x19dec00)return false;
    using Query=unsigned* (__thiscall*)(void*,unsigned*,const Float3*,unsigned);
    unsigned terrain=0;
    at<Query>(0xf6eb50)(table,&terrain,&q,~0u);
    return landing::dry_terrain(layer,terrain);
}
inline bool discharge_land(const UnitPose& p,Craft& c){
    // Snapshot nearby active units before native release can change the
    // world registry. Include prior releases when the order is repeated.
    std::vector<Float3> occupied;
    const void* table=reinterpret_cast<const void*>(0x2037d34);
    auto** units=field<void**>(table);
    const auto count=field<unsigned>(table,4);
    if(!units || count>65536)return false;
    for(unsigned j=0;j<count;++j){
        void* u=units[j];
        if(u==p.unit || !rd::weapon_targets::native::live(u))continue;
        auto* loc=module_by_vtable(u,0x19a1184);
        if(!loc)continue;
        const auto q=field<Float3>(loc,0x30);
        if(distance(q,p.position)<11440.f+landing::dry_gap)occupied.push_back(q);
    }
    unsigned released=0;
    for(auto it=c.hold.begin();it!=c.hold.end();){
        Float3 dest{};
        const bool found=landing::dry_exit(p.position,released,dest,[&](Float3& q){
            return landing::dry_site(p.position,q,occupied,dry_ground,airdrop::surface_at);
        });
        if(!found)break; // Same remaining space for every outer passenger.
        if(!unload_one(p,*it,dest)){++it;continue;}
        occupied.push_back(dest);
        it=c.hold.erase(it);
        ++released;
    }
    if(log_event)log_event("zubr: ashore ship=%08x released=%u retained=%u tick=%u",
                           p.entity,released,unsigned(c.hold.size()),last);
    return released!=0;
}
inline bool shore(const UnitPose& p,Craft& c){
    // Search outwards from this craft. Never use an inland spawn or a
    // non-water movement target. Revalidate at arrival before activating.
    Float3 water{},land{};
    bool found=false;
    for(float r=2500.f;!found&&r<=1800000.f;r+=5000.f){
        for(unsigned j=0;j<64;++j){
            const float a=j*.09817477042f;
            Float3 dir{std::cos(a),std::sin(a),0};
            land=landing::along(p.position,dir,r);
            if(!project_ground(land)||airdrop::surface_at(land)==2)continue;
            float lo=std::max(0.f,r-5000.f),hi=r;
            for(int k=0;k<6;++k){
                float mid=(lo+hi)*.5f;
                auto q=landing::along(p.position,dir,mid);
                if(airdrop::surface_at(q)==2)lo=mid;else hi=mid;
            }
            water=landing::along(p.position,dir,std::max(0.f,lo-5200.f));
            land=landing::along(p.position,dir,hi+1800.f);
            found=project_ground(land)&&airdrop::surface_at(land)!=2&&airdrop::surface_at(water)==2;
            if(found)break;
        }
    }
    if(!found){if(log_event)log_event("zubr: no beach ship=%08x",p.entity);return false;}
    c.beach=land;c.started=last;
    return distance(p.position,land)<=11440.f||rd::engineer::native::move(p.unit,water);
}
inline void discharge(const UnitPose& p,Craft& c,bool wet){
    unsigned index=0;
    for(auto it=c.hold.begin();it!=c.hold.end();){
        if(it->swims!=wet){++it;continue;}
        auto dest=wet?p.position:c.beach;
        for(unsigned j=0;j<8;++j){
            const float a=(index+j)*.7853981634f;
            auto q=dest;
            const float r=wet?6800.f:1500.f;
            q.x+=r*std::cos(a);q.y+=r*std::sin(a);
            if(project_ground(q)&&(airdrop::surface_at(q)==2)==wet&&(wet||distance(p.position,q)<=11440.f)){dest=q;index+=j+2;break;}
        }
        if(landing::unload_here(it->swims,airdrop::surface_at(dest)==2,distance(p.position,dest)<=11440.f)&&unload_one(p,*it,dest))it=c.hold.erase(it);
        else ++it;
    }
}
inline bool start(const UnitPose& p){
    auto i=ships.find(p.entity);
    if(i==ships.end()||i->second.hull!=p.unit)return false;
    auto& c=i->second;
    if(c.approach)return false;
    park(p,c,true);
    c.public_slot=rider(p.unit)!=~0u;
    if(c.hold.empty()||rider(p.unit)!=~0u)return false;
    const auto layer=airdrop::surface_at(p.position);
    if(landing::on_land(layer))return discharge_land(p,c);
    if(layer!=2)return false;
    discharge(p,c,true);
    c.approach=std::any_of(c.hold.begin(),c.hold.end(),[](auto x){return !x.swims;})&&shore(p,c);
    return true;
}
inline void order(const salvo::Selection& s){
    for(auto& [id,c]:ships)if(c.approach&&lookup(id)==c.hull&&s.contains(id,factory::company_id(c.hull)))c.approach=false;
}
inline void pump(unsigned tick){
    if(tick==last)return;
    last=tick;
    for(auto& [id,c]:ships)c.seen=false;
    std::vector<unsigned> ids;
    void* table=reinterpret_cast<void*>(0x2037d34);
    auto** v=field<void**>(table);
    auto n=field<unsigned>(table,4);
    for(unsigned j=0;v&&n<=65536&&j<n;++j)
        if(naval::is(v[j],wt::zubr_ship)&&field<unsigned char>(v[j],0x40))ids.push_back(j);
    for(auto id:ids){
        UnitPose p{};
        if(!resolve_entity(id,p,false)){
            auto existing=ships.find(id);
            if(existing!=ships.end()&&lookup(id)==existing->second.hull)existing->second.seen=true;
            continue;
        }
        auto& c=ships[id];
        if(c.hull!=p.unit){retire(id,c);c.hull=p.unit;purchase(p,c);}
        c.seen=true;
        c.hold.erase(std::remove_if(c.hold.begin(),c.hold.end(),[&](auto x){return !aboard(id,x);}),c.hold.end());
        park(p,c);
        c.public_slot=rider(p.unit)!=~0u;
        if(!c.approach)continue;
        if(tick-c.started>1800u){c.approach=false;continue;}
        if(landing::on_land(airdrop::surface_at(p.position))){
            c.approach=false;
            discharge_land(p,c);
            continue;
        }
        if(distance(p.position,c.beach)<=11440.f&&airdrop::surface_at(c.beach)!=2){
            discharge(p,c,false);
            c.approach=false;
        }
    }
    for(auto i=ships.begin();i!=ships.end();){
        if(i->second.seen){++i;continue;}
        retire(i->first,i->second);i=ships.erase(i);
    }
}
}
