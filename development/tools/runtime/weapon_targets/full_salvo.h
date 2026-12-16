#pragma once
#include "salvo_policy.h"
#include "weapon_targets_data.h"
#include "../missile/native_targeting.h"
#include "../fpv/live.h"
#include <map>

namespace rd::salvo {
using namespace rd::smoke::native;
namespace wt=rd::weapon_targets::data;
namespace targeting=rd::missile::targeting;
using Log=void (__cdecl*)(const char*,...);

inline bool matches(const void* desc,const wt::Guid& key) {
    return desc && !std::memcmp(static_cast<const unsigned char*>(desc)+12,key.data(),16);
}
template<class T> inline void store(void* p,unsigned offset,T value) {
    std::memcpy(static_cast<unsigned char*>(p)+offset,&value,sizeof(value));
}
// Position target class 5 reads PorteeMaximaleHA. Scanner keys use a separate enum.
inline constexpr unsigned high_air=5;
inline bool aircraft(unsigned id) {
    using Channel=unsigned (__cdecl*)(const unsigned*);
    return at<Channel>(0xda5b90)(&id)==high_air;
}
inline bool order_point(void* target,const Float3& plane,Float3& point) {
    if(!target || field<unsigned>(target)!=0x19a94e4)return false;
    void* location=targeting::module(target,0x19a1184);
    if(!location)return false;
    point=at_altitude(plane,field<Float3>(location,0x30));
    return valid_point(plane,point,wt::salvo_minimum);
}

struct Launch {
    Float3 plane,point;
    unsigned source,created=0;
};
// CE1830 creates the guided module synchronously, including CEDD10.
// Keep this context only for that call, never on a reused launcher or UI ID.
inline thread_local Launch* pending=nullptr;
// D8DF86 compares the manual order's shot count to the shared rack's
// one-shot limit. Only override that comparison for the private mount.
inline bool command_mount(void* cursor) {
    void* mount=cursor?field<void*>(cursor,0x14):nullptr;
    return mount && matches(field<void*>(mount,0xc),wt::salvo_command);
}
inline bool enabled(void* turret) {
    if(!turret || field<unsigned>(turret,0x24)!=2)return false;
    auto* records=field<unsigned char*>(turret,0x20);
    if(!records || !command_mount(records+0x70))return false;
    using Blocked=bool (__thiscall*)(void*);
    return !at<Blocked>(0xce1e80)(records) && !at<Blocked>(0xce1e80)(records+0x70);
}
// The aircraft's own state stays idle during player orders. Its company
// changes generation even for a replacement order of the same type.
struct Order {
    void* unit;
    void* state;
    unsigned generation;
    bool same(const Order& next) const {
        return state && unit==next.unit && state==next.state && generation==next.generation;
    }
};
inline Order current(void* unit) {
    const unsigned id=rd::fpv::native::company_id(unit);
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* company=id==~0u?nullptr:at<Resolve>(0xb006d0)(&id);
    void* state=company?targeting::module(company,0x19a26b4):nullptr;
    return {unit,state,state?field<unsigned>(state,0x14):0};
}
inline std::map<unsigned,Order> bursts;
// B3157E receives simulation IDs after resolving the issuing selection.
// The second span is the target list and must never interrupt its members.
struct Selection {
    const unsigned* ids;
    unsigned size;
    bool contains(unsigned id,unsigned company) const {
        if(!ids || id==~0u)return false;
        for(unsigned i=0;i<size;++i)
            if(ids[i]==id || (company!=~0u && ids[i]==company))return true;
        return false;
    }
};
template<class Stop> inline void interrupt(const Selection& selected,Stop stop,Log log){
    for(auto it=bursts.begin();it!=bursts.end();){
        const auto id=it->first;
        const auto previous=it->second;
        void* unit=targeting::resolve(id);
        if(!unit || unit!=previous.unit || field<unsigned>(unit)!=0x199440c ||
           !matches(field<void*>(unit,0x28),wt::salvo_unit) || !previous.same(current(unit))){
            it=bursts.erase(it);
            continue;
        }
        const auto company=rd::fpv::native::company_id(unit);
        if(!selected.contains(id,company)){++it;continue;}
        it=bursts.erase(it);
        void* params=field<void*>(previous.state,0x18);
        if(!params || field<unsigned>(params)!=0x19babd4)continue;
        if(log)log("full salvo: interrupt source=%08x company=%08x generation=%u",id,company,previous.generation);
        stop(previous.state);
    }
}
inline bool continuing(unsigned id,const Order& next) {
    auto it=bursts.find(id);
    if(it==bursts.end())return false;
    if(it->second.same(next))return true;
    bursts.erase(it);
    return false;
}
inline unsigned __fastcall limit(void* cursor,void*) {
    if(command_mount(cursor)){
        void* turret=field<void*>(cursor,0x18);
        void* unit=turret?field<void*>(turret,0xb8):nullptr;
        if(!unit)return 0;
        const unsigned id=field<unsigned>(unit,0x20);
        if(!enabled(turret)){bursts.erase(id);return 0;}
        if(field<unsigned>(turret,0x1b0) && !continuing(id,current(unit)))return 0;
        return wt::salvo_capacity;
    }
    return at<unsigned (__thiscall*)(void*)>(0xce3440)(cursor);
}
// CDF148 is the immediate charge following CDF11C. A plane can enter
// the inner circle during aiming. Rejecting the shot must not spend it.
inline thread_local void* rejected_cursor=nullptr;
inline void __fastcall charge(void* cursor,void*,unsigned count,unsigned next,unsigned aborting){
    if(cursor && rejected_cursor==cursor){
        rejected_cursor=nullptr;
        return;
    }
    using Original=void (__thiscall*)(void*,unsigned,unsigned,unsigned);
    at<Original>(0xcd7580)(cursor,count,next,aborting);
}
using Emit=void (__cdecl*)(const unsigned*,void*,void*,void*,void*,void*,const Float3*,
                           const Float3*,float,void*,void*,unsigned);
inline void emit(Log log,const unsigned* id,void* snapshot,void* cursor,void* command,
                 void* pose,void* vector,const Float3* position,const Float3* velocity,
                 float angle,void* rule,void* tracked,unsigned flags) {
    auto original=at<Emit>(0xce1830);
    rejected_cursor=nullptr;
    if(!matches(command,wt::salvo_command)) {
        original(id,snapshot,cursor,command,pose,vector,position,velocity,angle,rule,tracked,flags);
        return;
    }
    rejected_cursor=cursor;
    UnitPose plane{};
    if(!id || !snapshot || !cursor || !resolve_entity(*id,plane,false) ||
       !matches(plane.descriptor,wt::salvo_unit))return;
    Launch launch{plane.position,{},*id};
    if(!order_point(targeting::resolve(field<unsigned>(snapshot,0x60)),plane.position,launch.point))return;
    void* round=rd::fpv::native::find_descriptor(wt::salvo_ammo,0x19b00ac);
    void* wm=targeting::module(plane.unit,0x19bf3a8);
    void* rack=field<void*>(cursor,0x6c);
    void* turret=field<void*>(cursor,0x18);
    if(!enabled(turret)){bursts.erase(*id);return;}
    const unsigned shots=field<unsigned>(turret,0x1b0);
    const auto order=current(plane.unit);
    if(!order.state || !shots || (shots>1 && !continuing(*id,order)))return;
    const unsigned count=rd::fpv::live::stock(plane.unit,wt::salvo_stock);
    if(!round || !wm || !rack || !count || count>wt::salvo_capacity ||
       rack!=field<unsigned char*>(wm,0xc4)+wt::salvo_stock*0x50)return;
    const unsigned cost=field<unsigned>(rack,0x10);
    if(!cost)return;
    if(shots==1)bursts[*id]=order;
    const unsigned saved=field<unsigned>(snapshot,0x64);
    Launch* previous=pending;
    pending=&launch;
    // The native factory queries range by channel on its shot-local snapshot.
    // Use the HA channel of the actual round, never the map order's range.
    store(snapshot,0x64,high_air);
    original(id,snapshot,cursor,round,pose,vector,&launch.point,velocity,angle,rule,tracked,flags);
    store(snapshot,0x64,saved);
    pending=previous;
    // At least one factory call completed, even if the LINK registration
    // was unavailable. The native loaded round was physically emitted.
    rejected_cursor=nullptr;
    // D9AE90 charges +8 and selects the stock shot interval if one remains.
    // Do not retain any shot-local pointers between updates.
    unsigned reserve=field<unsigned>(rack),loaded=field<unsigned>(rack,8);
    if(launch.created && !field<unsigned>(rack,4) &&
       stage_next(reserve,loaded,cost,count,wt::salvo_capacity)){
        store(rack,0,reserve);
        store(rack,8,loaded);
    }else bursts.erase(*id);
    if(log)log("full salvo: source=%08x stock=%u created=%u order=%u shots=%u generation=%u token=%u point=%.1f,%.1f,%.1f",
               *id,count,launch.created,field<unsigned>(turret,0x1ac),shots,order.generation,field<unsigned>(order.state,0x10),
               launch.point.x,launch.point.y,launch.point.z);
}

struct Flight {
    State state{};
    Float3 plane{},point{};
    std::uintptr_t identity=0;

    static void coordinates(void* guided,Float3 goal) {
        void* movement=field<void*>(guided,0xa8);
        store(guided,0x1c,~0u);store(guided,0x24,~0u);
        store(guided,0x28,goal);store(guided,0x34,Float3{});
        store(movement,0x188,goal);store(movement,0x194,Float3{});
    }
    bool start(void* guided) {
        if(!pending || field<unsigned>(guided,0x18)!=pending->source)return false;
        ++pending->created;
        plane=pending->plane;
        point=pending->point;
        coordinates(guided,point);
        return true;
    }
    static bool cone(void* guided,Float3 target) {
        const auto origin=field<Float3>(field<void*>(guided,0xb0),0x30);
        const auto direction=field<Float3>(field<void*>(guided,0xa8),0x1a0);
        return inside(origin,direction,target);
    }
    // Filter the engine's own reverse-scan contribution. Actual assignment
    // below requires independent confirmation of team visibility.
    static bool detects(void* guided,unsigned id) {
        void* unit=targeting::resolve(id);
        if(!unit || field<unsigned>(unit)!=0x199440c || !aircraft(id))return false;
        void* p=targeting::module(unit,0x19a1184);
        return p && cone(guided,field<Float3>(p,0x30));
    }
    bool search(void* guided,const void* team,Float3 origin) {
        const unsigned entity=field<unsigned>(guided,8);
        void* missile=targeting::resolve(entity);
        if(!missile || (entity>>16)>=32)return false;
        auto* table=reinterpret_cast<void*>(0x2037d34+(entity>>16)*0x50);
        auto** entries=field<void**>(table);
        const unsigned count=field<unsigned>(table,4);
        if(!entries || count>65536)return false;
        for(unsigned i=0;i<count;++i){
            const unsigned id=(entity&0xffff0000u)|i;
            void* u=entries[i];
            if(!u || field<unsigned>(u)!=0x199440c || field<unsigned>(u,0x20)!=id || id==entity)continue;
            rd::missile::TargetCandidate c;
            if(!targeting::observe(id,team,c) || !aircraft(id))continue;
            const auto p=field<Float3>(targeting::module(u,0x19a1184),0x30);
            if(!cone(guided,p) || !targeting::legal(field<void*>(guided,0x14),missile,u,origin))continue;
            if(!state.acquire(id))return false;
            identity=c.identity;
            store(guided,0x1c,id);store(guided,0x24,~0u);
            store(guided,0x58,at<float (__cdecl*)(unsigned)>(0xb9cbb0)(id));
            store(guided,0x40,static_cast<unsigned char>(!at<bool (__cdecl*)(const unsigned*)>(0xb9daf0)(&id)));
            return true;
        }
        return false;
    }
    bool owns(void* guided) const {
        void* m=field<void*>(guided,0xa8);
        return field<unsigned>(m,0x160)<=1 && state.owns_point(field<float>(m,0x1ac),field<float>(guided,0x44));
    }
    // True suppresses only coordinate refresh. Retail motion and collision
    // still run on every tick. Never reset distance, speed, turn or G limits.
    bool refresh(void* guided,const void* team,Log log) {
        const auto id=field<unsigned>(guided,8);
        if(state.phase==Phase::Tracking){
            rd::missile::TargetCandidate c;
            if(field<unsigned>(guided,0x1c)!=state.target ||
               !targeting::observe(state.target,team,c) || c.identity!=identity){
                state.lose();
                store(guided,0x1c,~0u);store(guided,0x24,~0u);
                if(log)log("full salvo: native loss entity=%08x target=%08x",id,state.target);
            }
            return false;
        }
        if(!owns(guided))return false;
        const auto origin=field<Float3>(field<void*>(guided,0xb0),0x30);
        if(search(guided,team,origin)){
            if(log)log("full salvo: lock entity=%08x target=%08x",id,state.target);
            return false;
        }
        void* m=field<void*>(guided,0xa8);
        const double step=.2*field<float>(m,0x130);
        coordinates(guided,aim(plane,point,origin,step,field<float>(guided,0x44)));
        return true;
    }
    bool maintain(void* guided) const {
        if(!owns(guided))return false;
        // Preserve the native activation threshold (CED86D) and hand back
        // the exhaustion transition at CEDC2C even for a shot with no lock.
        void* m=field<void*>(guided,0xa8);
        if(!field<unsigned>(m,0x160) && field<float>(m,0x1ac)>=field<float>(field<void*>(guided,4),0x18))
            store(m,0x160,1u);
        return true;
    }
};
}
