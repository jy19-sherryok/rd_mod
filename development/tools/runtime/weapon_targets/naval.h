#pragma once
#include "naval_policy.h"
#include "native.h"
#include "../fpv/live.h"

namespace rd::naval {
using namespace rd::smoke::native;
namespace data=rd::weapon_targets::data;
using rd::fpv::native::module_by_vtable;
using Log=void (*)(const char*,...);

// A retail purchase contains three descriptor pointers followed by training.
// The deck UI reads the first as the principal card. The simulation instead
// creates the first inactive, and the second active with a passenger link.
// Scope this conversion to the exact ordered pair and one creation call.
inline Log logger=nullptr;
inline void* __fastcall deploy(void* order,void*,unsigned owner,unsigned index,void* group,void* out) {
    using Spawn=void* (__thiscall*)(void*,unsigned,unsigned,void*,void*);
    const auto spawn=at<Spawn>(0xc0a330);
    auto** pair=reinterpret_cast<void**>(static_cast<unsigned char*>(order)+0xc);
    auto matches=[](const void* d,const data::Guid& id){
        return d&&field<unsigned>(d)==0x19a8858&&!std::memcmp(static_cast<const unsigned char*>(d)+0xc,id.data(),id.size());
    };
    const bool landing=matches(pair[0],data::landing_main);
    if(pair[2]||(!landing&&!matches(pair[0],data::naval_main))||
       (pair[1]&&!matches(pair[1],landing?data::landing_option:data::naval_option)))
        return spawn(order,owner,index,group,out);
    struct Restore {
        void** pair;void* first;void* second;
        ~Restore(){pair[0]=first;pair[1]=second;}
    } restore{pair,pair[0],pair[1]};
    if(!pair[1]){
        if(void* bare=rd::fpv::native::find_descriptor(landing?data::landing_ship:data::naval_solo))pair[0]=bare;
    }else{
        void* ship=rd::fpv::native::find_descriptor(landing?data::landing_ship:data::naval_ship);
        void* heli=rd::fpv::native::find_descriptor(landing?data::landing_heli:data::naval_heli);
        if(logger)logger("naval: deployment index=%u ship=%p heli=%p",index,ship,heli);
        if(!ship||!heli)return nullptr;
        pair[0]=heli;pair[1]=ship;
    }
    return spawn(order,owner,index,group,out);
}

inline void* lookup(unsigned id) {
    // A passenger need not be active in the simulation registry.
    if((id>>16)>=32)return nullptr;
    using Get=void* (__thiscall*)(const unsigned*);
    void* u=at<Get>(0xb006d0)(&id);
    return u&&field<unsigned>(u,0x20)==id?u:nullptr;
}
inline bool is(void* u,const data::Guid& id) {
    if(!u||field<unsigned>(u)!=0x199440c)return false;
    const auto* d=field<const unsigned char*>(u,0x28);
    return d&&!std::memcmp(d+0xc,id.data(),id.size());
}
inline bool carrier(void* ship){return is(ship,data::naval_ship)||is(ship,data::landing_ship);}
inline bool helicopter(void* heli){return is(heli,data::naval_heli)||is(heli,data::landing_heli);}
inline bool compatible(void* ship,void* heli){
    return is(heli,is(ship,data::landing_ship)?data::landing_heli:data::naval_heli);
}
// The stock barge rendezvous searches for a beach on both sides of the
// waterline. Only replace its two points for a single compatible deck.
inline void* single_member(unsigned company) {
    void* card=lookup(company);
    void* list=card?module_by_vtable(card,0x19bf314):nullptr;
    if(!list||field<unsigned>(list,0x34)!=1)return nullptr;
    auto* ids=field<unsigned*>(list,0x30);
    return ids?lookup(*ids):nullptr;
}
inline Float3 socket_position(void* base) {
    alignas(16) float matrix[16]{};
    using Transform=float* (__thiscall*)(void*,float*);
    at<Transform>(0xb50580)(base,matrix);
    constexpr float spot[]={-16284.73f,0.f,2350.85f};
    const auto* socket=is(lookup(field<unsigned>(base,8)),data::landing_ship)?spot:data::deck_xyz;
    return deck_point(field<Float3>(base,0x30),matrix,socket);
}
inline bool __cdecl rendezvous(const unsigned* carrier,const unsigned* rider,Float3* hold,Float3* land,float range){
    using Native=bool (__cdecl*)(const unsigned*,const unsigned*,Float3*,Float3*,float);
    void* ship=single_member(*carrier);
    if(!rd::naval::carrier(ship))
        return at<Native>(0xc82720)(carrier,rider,hold,land,range);
    void* heli=single_member(*rider);
    void* base=module_by_vtable(ship,0x19a1184);
    void* slot=module_by_vtable(ship,0x19be770);
    UnitPose pose{},flight{};
    if(!base||!slot||!compatible(ship,heli)
        ||!deck_available(field<unsigned>(slot,0x10),field<Float3>(base,0x3c),ReturnStage::Approach)
        ||!resolve_entity(field<unsigned>(ship,0x20),pose,false)
        ||!resolve_entity(field<unsigned>(heli,0x20),flight,false)||flight.team!=pose.team)return false;
    // Holding the current ship position brakes it. The provisional stern
    // point is resampled by landing_socket after the hull has stopped.
    *hold=pose.position;
    *land=socket_position(base);
    const auto speed=field<Float3>(base,0x3c);
    if(logger)logger("naval: rendezvous ship=%08x heli=%08x speed=%.1f stern=%.0f,%.0f",
        pose.entity,flight.entity,std::hypot(speed.x,speed.y),land->x,land->y);
    return true;
}

inline void* create_view(const UnitPose& parent,Float3 point) {
    void* desc=rd::fpv::native::find_descriptor(is(parent.unit,data::landing_ship)?data::landing_parked:data::naval_parked,kSmokeDescriptorVtable);
    void* link=module_by_vtable(parent.unit,0x199cb64);
    if(!desc||!link||field<unsigned>(link,0x10)==~0u)return nullptr;
    detail::NativeProperties props(point);
    const unsigned team=field<unsigned>(link,0x10),mode=1;
    rd::fpv::native::add_property(props.list,3,-1,&team,4);
    using Mode=void (__thiscall*)(PropertyList32*,const unsigned*,int);
    at<Mode>(0xaf4580)(&props.list,&mode,-1);
    detail::NativeParams params;
    rd::fpv::native::fill_params(params,parent,point,1);
    return at<Create>(kCreateUnit)(&params.params,&props.list,desc,1,0);
}

// One second of onboard service. No SupplyController, searches or radius.
inline void service(void* u,Log log) {
    float added=0,repair=0;
    if(void* f=module_by_vtable(u,0x19b3dbc)){
        const float cap=field<float>(f,0x18),was=field<float>(f,0x1c);
        if(was>=0&&was<cap){
            added=std::min(30.f,cap-was);
            const float now=was+added;
            std::memcpy(static_cast<unsigned char*>(f)+0x1c,&now,4);
            at<void (__thiscall*)(void*)>(0xc73970)(f);
        }
    }
    if(void* d=module_by_vtable(u,0x19b5b08)){
        const float damage=field<float>(d,0x19c);
        if(damage>0&&damage<field<float>(d,0x194)){
            repair=std::min(.1f,damage);
            at<bool (__thiscall*)(void*,float)>(0xca01a0)(d,repair);
        }
    }
    int budget=25;
    if(void* wm=module_by_vtable(u,0x19bf3a8)){
        const auto* stocks=field<const unsigned char*>(wm,0xc4);
        const auto n=field<unsigned>(wm,0xc8);
        using Count=int (__thiscall*)(void*,unsigned);
        using Add=void (__thiscall*)(void*,unsigned,float);
        for(unsigned i=0;stocks&&n<=64&&i<n&&budget;++i){
            const int cap=field<int>(stocks,i*0x50+0x18);
            const int delta=replenish(at<Count>(0xda3490)(wm,i),cap,budget);
            if(delta){at<Add>(0xdaf890)(wm,i,static_cast<float>(delta));budget-=delta;}
        }
        if(budget<25)at<void (__thiscall*)(void*)>(0xdaf8f0)(wm);
    }
    if(log&&(added||repair||budget<25))log("naval: service heli=%08x fuel=%.1f repair=%.2f supply=%d",
        field<unsigned>(u,0x20),added,repair,25-budget);
}

struct Deck {
    void* ship=nullptr;
    void* passenger=nullptr;
    unsigned cargo=~0u,marker=~0u,service_tick=0;
    void* visual=nullptr;
    bool seen=false;
    unsigned launch=~0u,release_tick=0,pending=~0u,wait_tick=0;
    Float3 last_offset{};
    unsigned last_tick=~0u;
    DeckTurn turn;
    void start_rotors(unsigned tick,Log log){
        if(launch==~0u||tick-release_tick<2)return;
        void* heli=lookup(launch);
        if(!compatible(ship,heli)||!field<unsigned char>(heli,0x40))return;
        void* rider=module_by_vtable(heli,0x19be678);
        void* flight=module_by_vtable(heli,0x19ba3fc);
        void* app=module_by_vtable(heli,0x199599c);
        if(!rider||field<unsigned>(rider,0x10)!=~0u||!flight||!app||
           !field<void*>(app,0x14)||field<unsigned>(app,0x1c)==~0u)return;
        // The initial hover event can precede activation of the passenger's
        // appearance. Replay the native spin-up once the flying view exists.
        const unsigned id=launch,mode=field<unsigned>(flight,0x160);
        launch=~0u;
        const float duration=at<float (__cdecl*)(const unsigned*,float)>(0xdafff0)(&id,1.f);
        if(log)log("naval: rotors tick=%u heli=%08x mode=%u duration=%.2f",tick,id,mode,duration);
    }
    void hide(){
        if(visual&&lookup(marker)==visual&&field<unsigned char>(visual,0x40)){
            const unsigned reason=~0u;
            using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&marker,&reason);
        }
        visual=nullptr;marker=~0u;
    }
    void update(const UnitPose& pose,unsigned tick,Log log){
        seen=true;
        void* slot=module_by_vtable(ship,0x19be770);
        void* base=module_by_vtable(ship,0x19a1184);
        if(!slot||!base){hide();return;}
        const unsigned id=field<unsigned>(slot,0x10);
        const Float3 point=socket_position(base);
        const auto velocity=field<Float3>(base,0x3c);
        if(cargo!=id){
            if(log)log("naval: tick=%u ship=%08x cargo=%08x -> %08x velocity=%.2f,%.2f",tick,pose.entity,cargo,id,velocity.x,velocity.y);
            // The retail order owns removal, activation and any sinking damage.
            hide();passenger=nullptr;cargo=id;service_tick=tick;turn={};
        }
        if(launch!=~0u&&(tick-release_tick>15||launch==id))launch=~0u;
        start_rotors(tick,log);
        void* u=lookup(id);
        if(!compatible(ship,u)){hide();return;}
        void* rider=module_by_vtable(u,0x19be678);
        if(!passenger&&log)log("naval: heli=%08x active=%u parent=%08x",id,field<unsigned char>(u,0x40),
            rider?field<unsigned>(rider,0x10):~0u);
        passenger=u;
        if(rider&&field<unsigned>(rider,0x10)==pose.entity&&tick-service_tick>=5){
            service_tick=tick;service(u,log);
        }
        if(!rd::fpv::live::link_visible(pose)){hide();return;}
        if(!visual||lookup(marker)!=visual){
            visual=create_view(pose,point);
            marker=visual?field<unsigned>(visual,0x20):~0u;
            if(log)log("naval: parked=%08x location=%.0f,%.0f,%.0f",marker,point.x,point.y,point.z);
            if(visual)sync(base,point,tick);
        }
    }
    void sync(void* base,Float3 point,unsigned tick){
        const auto origin=field<Float3>(base,0x30);
        const auto velocity=field<Float3>(base,0x3c);
        const Float3 offset{point.x-origin.x,point.y-origin.y,point.z-origin.z};
        const auto motion=deck_velocity(velocity,last_offset,offset,
            last_tick!=~0u&&tick==last_tick+1?.2f:0.f);
        last_offset=offset;last_tick=tick;
        if(void* p=module_by_vtable(visual,0x19a1184)){
            auto rotation=field<std::array<float,4>>(base,0x60);
            using Set=void (__thiscall*)(void*,const Float3*,const void*);
            at<Set>(0xb53e90)(p,&point,rotation.data());
            rd::weapon_targets::native::publish_motion(p,point,rotation,motion);
        }
    }
};
class Manager {
    std::map<unsigned,Deck> decks;
    unsigned last=~0u;
public:
    template<class Fn> void visit_landing(Fn visit) const {
        for(const auto& [id,deck]:decks){
            UnitPose p{};
            if(lookup(id)==deck.ship&&is(deck.ship,data::landing_ship)&&resolve_entity(id,p,false))visit(p);
        }
    }
    void reset(){decks.clear();last=~0u;}
    void moved(void* base){
        if(decks.empty())return;
        const auto it=decks.find(field<unsigned>(base,8));
        if(it==decks.end())return;
        Deck& d=it->second;
        if(!d.visual||lookup(it->first)!=d.ship||module_by_vtable(d.ship,0x19a1184)!=base||
           lookup(d.marker)!=d.visual)return;
        if(auto* sim=global(0x201d31c))d.sync(base,socket_position(base),field<unsigned>(sim,0x2bc));
    }
    // Retail sends the unload event as soon as braking starts. Keep the
    // original two references linked until the hull has actually stopped.
    bool defer(const void* event){
        if(decks.empty())return false;
        auto** props=field<void**>(event,0x7c);
        unsigned ship=~0u,heli=~0u;
        const unsigned n=field<unsigned>(event,0x80);
        for(unsigned i=0;props&&n<=64&&i<n;++i){
            if(field<unsigned>(props[i],4)==0x2040c7c)heli=field<unsigned>(props[i],8);
            if(field<unsigned>(props[i],4)==0x2040c7d)ship=field<unsigned>(props[i],8);
        }
        auto it=decks.find(ship);
        if(it==decks.end())return false;
        auto& d=it->second;
        if(d.cargo!=heli||!d.passenger||lookup(ship)!=d.ship||lookup(heli)!=d.passenger)return false;
        void* base=module_by_vtable(d.ship,0x19a1184);
        if(!base||stationary(field<Float3>(base,0x3c)))return false;
        d.pending=heli;d.wait_tick=last;
        if(logger)logger("naval: waiting for stop ship=%08x heli=%08x",ship,heli);
        return true;
    }
    void stopped(unsigned id,Deck& d,unsigned tick){
        if(d.pending==~0u)return;
        auto* base=module_by_vtable(d.ship,0x19a1184);
        if(!base||tick-d.wait_tick>100||!d.passenger||d.pending!=d.cargo||lookup(d.pending)!=d.passenger){
            d.pending=~0u;return;
        }
        if(!stationary(field<Float3>(base,0x3c)))return;
        // D8C480 consumes only these two entity properties, rechecks both
        // links and owns activation. Never retain pointers to the old event.
        unsigned rider[]{0,0x2040c7c,d.pending},carrier[]{0,0x2040c7d,id};
        unsigned* properties[]{rider,carrier};
        struct Event { unsigned char pad[0x7c];unsigned** list;unsigned n; };
        const Event event{{},properties,2};
        d.pending=~0u;
        at<void (__cdecl*)(const void*)>(0xd8c480)(&event);
    }
    bool taking_off(void* pos){
        if(decks.empty())return false;
        const unsigned id=field<unsigned>(pos,8);
        for(auto& item:decks){
            auto& d=item.second;
            if(id==~0u||id!=d.launch)continue;
            auto* unit=lookup(id);
            if(!helicopter(unit)||module_by_vtable(unit,0x19a1184)!=pos)continue;
            if(logger)logger("naval: airborne initialization heli=%08x",id);
            return true;
        }
        return false;
    }
    Deck* landing_socket(const void* handler,Float3& point,Rotation* attitude=nullptr){
        if(decks.empty()||field<unsigned>(handler)!=0x19ba3fc)return nullptr;
        const unsigned id=field<unsigned>(handler,8);
        auto* unit=lookup(id);
        if(!helicopter(unit)||module_by_vtable(unit,0x19ba3fc)!=handler)return nullptr;
        auto* state=module_by_vtable(unit,0x19a26b4);
        auto* order=state?field<void*>(state,0x18):nullptr;
        if(!order||field<unsigned>(order)!=0x19bac04)return nullptr;
        const unsigned ship=field<unsigned>(order,0x10);
        const auto it=decks.find(ship);
        if(it==decks.end()||lookup(ship)!=it->second.ship||it->second.cargo!=~0u||!compatible(it->second.ship,unit))return nullptr;
        void* base=module_by_vtable(it->second.ship,0x19a1184);
        void* slot=module_by_vtable(it->second.ship,0x19be770);
        if(!slot||!base||!deck_available(field<unsigned>(slot,0x10),field<Float3>(base,0x3c),ReturnStage::Landing))
            return nullptr;
        point=socket_position(base);
        if(attitude)*attitude=field<Rotation>(base,0x60);
        return &it->second;
    }
    bool landing(void* search,float* out){
        auto* handler=static_cast<unsigned char*>(search)-0x1e8;
        Float3 point{};
        auto* deck=landing_socket(handler,point);
        if(!deck)return false;
        deck->turn={};
        out[0]=point.x;out[1]=point.y;
        if(logger)logger("naval: landing tick=%u heli=%08x deck=%.0f,%.0f,%.0f",last,
            field<unsigned>(handler,8),point.x,point.y,point.z);
        return true;
    }
    float altitude(const unsigned* id,unsigned layer,const Float3* goal,float terrain){
        Float3 point{};
        if(layer!=2||!id||!goal||!landing_socket(reinterpret_cast<const unsigned char*>(id)-8,point)
            ||!above_socket(*goal,point,1.f))return terrain;
        if(logger)logger("naval: approach tick=%u heli=%08x terrain=%.1f deck=%.1f",last,*id,terrain,point.z);
        return point.z;
    }
    void motion(const Float3* pos,void* event){
        const auto* flight=reinterpret_cast<const unsigned char*>(pos)-0x174;
        Float3 point{};
        Rotation target{};
        auto* deck=landing_socket(flight,point,&target);
        if(!deck||!above_socket(*pos,point,2500.f))return;
        auto* bytes=static_cast<unsigned char*>(event);
        auto& view=*static_cast<Float3*>(event);
        auto& velocity=*reinterpret_cast<Float3*>(bytes+0x20);
        deck_floor(point.z,view.z,velocity.z);
        const unsigned mode=field<unsigned>(flight,0x160),id=field<unsigned>(flight,8);
        if(mode!=8&&mode!=2)return;
        const auto aligned=deck->turn.sample(id,last,field<Rotation>(event,0x10),target,mode==2);
        std::memcpy(bytes+0x10,aligned.data(),sizeof(aligned));
        // As in the parked pose, discard the flying controller's angular
        // derivative so extrapolation cannot turn the nose away again.
        std::memset(bytes+0x40,0,sizeof(Rotation));
        if(logger)logger("naval: descent tick=%u heli=%08x mode=%u dx=%.1f dy=%.1f z=%.1f view=%.1f vz=%.1f deck=%.1f alignment=%.7f",
            last,id,mode,view.x-point.x,view.y-point.y,pos->z,view.z,velocity.z,point.z,std::abs(dot_rotation(aligned,target)));
    }
    // D8C480 clears the two links before publishing the initial position,
    // and activates the passenger afterwards. Use the last confirmed pair.
    void release(void* position,const Float3* shore){
        using Place=void (__thiscall*)(void*,const Float3*);
        const auto place=at<Place>(0xb543d0);
        const unsigned id=field<unsigned>(position,8);
        for(auto& item:decks){
            Deck& deck=item.second;
            if(deck.cargo!=id||!deck.passenger||lookup(id)!=deck.passenger||
                module_by_vtable(deck.passenger,0x19a1184)!=position)continue;
            UnitPose pose{};
            if(!resolve_entity(item.first,pose,false)||pose.unit!=deck.ship)break;
            void* base=module_by_vtable(deck.ship,0x19a1184);
            if(!base)break;
            const auto point=socket_position(base);
            deck.launch=id;
            deck.release_tick=last;

            auto rotation=field<std::array<float,4>>(base,0x60);
            std::memcpy(static_cast<unsigned char*>(position)+0x60,rotation.data(),sizeof(rotation));
            if(logger)logger("naval: release heli=%08x deck=%.0f,%.0f,%.0f",id,point.x,point.y,point.z);
            place(position,&point);
            return;
        }
        place(position,shore);
    }
    void pump(unsigned tick,Log log){
        if(last==tick)return;
        last=tick;
        for(auto& item:decks)item.second.seen=false;
        // Snapshot IDs before creation, which may reallocate the world table.
        std::vector<unsigned> ships;
        void* table=reinterpret_cast<void*>(0x2037d34);
        auto** entries=field<void**>(table);
        const auto n=field<unsigned>(table,4);
        for(unsigned i=0;entries&&n<=65536&&i<n;++i)
            if(carrier(entries[i])&&field<unsigned char>(entries[i],0x40))ships.push_back(i);
        for(auto id:ships){
            UnitPose pose{};
            if(!resolve_entity(id,pose,false))continue;
            auto& deck=decks[id];
            if(deck.ship!=pose.unit){
                deck.hide();deck=Deck{};deck.ship=pose.unit;
                if(log)log("naval: carrier=%08x tick=%u",id,tick);
            }
            stopped(id,deck,tick);
            deck.update(pose,tick,log);
        }
        for(auto it=decks.begin();it!=decks.end();){
            if(it->second.seen){++it;continue;}
            it->second.hide();it=decks.erase(it);
        }
    }
};
}
