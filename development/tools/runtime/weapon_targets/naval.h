#pragma once
#include "naval_policy.h"
#include "naval_pairs.h"
#include "native.h"
#include "../fpv/live.h"

namespace rd::airdrop {
inline void* create(const rd::smoke::native::UnitPose&,rd::smoke::native::Float3,void*,void*,void*,unsigned);
}
namespace rd::naval {
using namespace rd::smoke::native;
using rd::fpv::native::module_by_vtable;
using Log=void (*)(const char*,...);

inline Log logger=nullptr;

// This runs on the tactical AI worker. Read only the snapshot built by the
// original call, never the simulation's live deck or company registries.
// The engine already falls back to 0x27 for <2 raw references. Apply the
// same fallback after it has removed self and unmapped references. Both
// transporter and rider passes subsequently assume targets[0] exists.
inline void __fastcall snapshot_order(void* ai,void*,unsigned index,void* orders){
    using Build=void (__thiscall*)(void*,unsigned,void*);
    at<Build>(0x103a780)(ai,index,orders);
    auto* kinds=field<unsigned*>(ai,0x220);
    if(!kinds||(kinds[index]!=12&&kinds[index]!=13))return;
    const auto* list=field<const unsigned char*>(ai,0x25c);
    const auto* row=list?list+index*16:nullptr;
    const auto* targets=row?field<const unsigned*>(row,8):nullptr;
    const unsigned count=row?field<unsigned>(row,12):0;
    const unsigned before=kinds[index];
    kinds[index]=tactic_order(before,count,targets);
    if(logger&&kinds[index]!=before)
        logger("naval: incomplete transport snapshot entity=%08x index=%u kind=%u count=%u missing=%u",
               orders?field<unsigned>(orders,8):~0u,index,before,count,targets?0u:1u);
}

// A retail purchase contains three descriptor pointers followed by training.
// The deck UI reads the first as the principal card. The simulation instead
// creates the first inactive, and the second active with a passenger link.
// Scope this conversion to the exact ordered pair and one creation call.
inline bool (*zubr_full)(unsigned)=nullptr;
inline bool (*forward_available)(unsigned)=nullptr;
inline void* __fastcall deploy(void* order,void*,unsigned owner,unsigned index,void* group,void* out) {
    using Spawn=void* (__thiscall*)(void*,unsigned,unsigned,void*,void*);
    const auto spawn=at<Spawn>(0xc0a330);
    auto** pair=reinterpret_cast<void**>(static_cast<unsigned char*>(order)+0xc);
    auto matches=[](const void* d,const data::Guid& id){
        return d&&field<unsigned>(d)==0x19a8858&&!std::memcmp(static_cast<const unsigned char*>(d)+0xc,id.data(),id.size());
    };
    const auto* plan=pair[2]?nullptr:deck_purchase(pair[0],pair[1],matches);
    if(!plan){
        if(pair[1]||pair[2]||!matches(pair[0],data::zubr_main))return spawn(order,owner,index,group,out);
        auto* hull=rd::fpv::native::find_descriptor(data::zubr_ship);
        if(!hull)return nullptr;
        auto* old=pair[0];pair[0]=hull;
        auto* result=spawn(order,owner,index,group,out);
        pair[0]=old;
        return result;
    }
    struct Restore {
        void** pair;void* first;void* second;
        ~Restore(){pair[0]=first;pair[1]=second;}
    } restore{pair,pair[0],pair[1]};
    if(!pair[1]){
        if(void* bare=rd::fpv::native::find_descriptor(plan->solo))pair[0]=bare;
    }else{
        void* ship=rd::fpv::native::find_descriptor(plan->ship);
        void* heli=rd::fpv::native::find_descriptor(plan->heli);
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
inline bool dual_deck(void* u){return is(u,data::landing_ship)||is(u,data::san_ship);}
inline const DeckPair* carrier(void* ship){
    return physical_deck(ship,is);
}
inline bool helicopter(void* heli){
    return parked_view(heli,is)!=nullptr;
}
inline bool compatible(void* ship,void* heli){
    return accepts(ship,heli,is);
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
inline Float3 socket_position(void* base,bool front=false) {
    alignas(16) float matrix[16]{};
    using Transform=float* (__thiscall*)(void*,float*);
    at<Transform>(0xb50580)(base,matrix);
    auto* ship=lookup(field<unsigned>(base,8));
    const auto* socket=is(ship,data::lst_ship)?lst_pad:is(ship,data::orca_ship)?orca_pad:
        is(ship,data::san_ship)?(front?san_front:san_aft):
        dual_deck(ship)?(front?forward_pad:aft_pad):data::deck_xyz;
    return deck_point(field<Float3>(base,0x30),matrix,socket);
}
inline bool __cdecl rendezvous(const unsigned* carrier,const unsigned* rider,Float3* hold,Float3* land,float range){
    using Native=bool (__cdecl*)(const unsigned*,const unsigned*,Float3*,Float3*,float);
    void* ship=single_member(*carrier);
    if(is(ship,data::zubr_ship)&&zubr_full&&zubr_full(field<unsigned>(ship,0x20)))return false;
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
    *land=socket_position(base,forward_available&&forward_available(pose.entity));
    const auto speed=field<Float3>(base,0x3c);
    if(logger)logger("naval: rendezvous ship=%08x heli=%08x speed=%.1f stern=%.0f,%.0f",
        pose.entity,flight.entity,std::hypot(speed.x,speed.y),land->x,land->y);
    return true;
}

inline void* create_view(const UnitPose& parent,Float3 point,void* visitor) {
    const auto* parked=parked_view(visitor,is);
    if(!parked||!carrier(parent.unit))return nullptr;
    void* desc=rd::fpv::native::find_descriptor(*parked,kSmokeDescriptorVtable);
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
    bool seen=false,visible=false;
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
    void update(const UnitPose& pose,unsigned tick,Log log,bool front=false){
        seen=true;
        void* slot=module_by_vtable(ship,0x19be770);
        void* base=module_by_vtable(ship,0x19a1184);
        if(!slot||!base){hide();return;}
        const unsigned id=front?cargo:field<unsigned>(slot,0x10);
        const Float3 point=socket_position(base,front);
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
        visible=rd::fpv::live::link_visible(pose);
        if(!visual||lookup(marker)!=visual){
            visual=create_view(pose,marker_view(point,false),u);
            marker=visual?field<unsigned>(visual,0x20):~0u;
            if(log)log("naval: parked=%08x location=%.0f,%.0f,%.0f",marker,point.x,point.y,point.z);
            if(visual)sync(base,point,tick);
        }else if(last_tick!=tick)sync(base,point,tick);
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
            rd::weapon_targets::native::publish_motion(p,marker_view(point,visible),rotation,
                                                       visible?motion:Float3{});
        }
    }
};
// The first helicopter remains a real, inactive rider with its own
// company, health, fuel and experience. Free only the carrier-side links
// so the next single-aircraft return goes through the retail orders.
inline void* transport_company(unsigned id){
    if(id==~0u||!global(0x201e6a0))return nullptr;
    const auto type=field<unsigned>(global(0x201e6a0),0x1f0);
    if(type>=4096)return nullptr;
    auto* registry=global(0x2026f10+type*4);
    if(!registry)return nullptr;
    struct Table{void** entries;unsigned size;} t{};
    using Read=void (__thiscall*)(void*,Table*,Table*);
    field<Read>(field<void*>(registry),0x40)(registry,&t,nullptr);
    auto* m=t.entries&&(id&0xffff)<t.size?t.entries[id&0xffff]:nullptr;
    return m&&field<unsigned>(m,8)==id?m:nullptr;
}
inline void slot_link(void* slot,unsigned id){
    std::memcpy(static_cast<unsigned char*>(slot)+0x10,&id,4);
    if(auto* view=field<void*>(slot,0xc)){
        using Write=unsigned char* (__thiscall*)(void*);
        auto* dst=field<Write>(field<void*>(view),0x20)(view);
        auto* unit=lookup(id);
        if(unit)std::memcpy(dst+0x18,static_cast<unsigned char*>(unit)+0x1c,4);
        dst[0x1c]=unit?0:1;
    }
}
struct Carrier:Deck {
    Deck front;
    bool send_front=false;
    unsigned requested=0;
    bool forward_free() const{return free_forward(dual_deck(ship),front.cargo);}
    bool aboard() const{
        if(!front.passenger||lookup(front.cargo)!=front.passenger||!helicopter(front.passenger))return false;
        auto* rider=module_by_vtable(front.passenger,0x19be678);
        return rider&&field<unsigned>(rider,0x10)==field<unsigned>(ship,0x20)&&!field<unsigned char>(front.passenger,0x40);
    }
    void forget(){
        front.hide();front.cargo=~0u;front.passenger=nullptr;front.turn={};send_front=false;
    }
    void retire(){
        hide();
        const auto id=front.cargo;
        auto* heli=lookup(id);
        if(heli&&heli==front.passenger&&!field<unsigned char>(heli,0x40)&&helicopter(heli)){
            const auto company=rd::fpv::native::company_id(heli);
            const unsigned reason=~0u;
            using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&id,&reason);
            if(lookup(company))at<Expire>(0xafeb30)(&company,&reason);
        }
        forget();
    }
    void park(const UnitPose& p,unsigned tick,bool first,Log log){
        auto* slot=module_by_vtable(ship,0x19be770);
        if(!slot)return;
        if(front.cargo!=~0u&&!aboard())forget();
        const unsigned id=field<unsigned>(slot,0x10);
        auto* heli=lookup(id);
        if(!helicopter(heli)||!forward_free())return;
        auto* rider=module_by_vtable(heli,0x19be678);
        if(!rider||field<unsigned>(rider,0x10)!=p.entity||field<unsigned char>(heli,0x40))return;
        const auto parent=rd::fpv::native::company_id(ship);
        const auto passenger_id=rd::fpv::native::company_id(heli);
        auto* company=transport_company(parent);
        if(!company||field<unsigned>(company,0x10)!=passenger_id){
            if(log)log("naval: company not linked ship=%08x co=%08x expected=%08x linked=%08x",p.entity,parent,passenger_id,company?field<unsigned>(company,0x10):~0u);
            return;
        }
        // Only the paired purchase gets a second aircraft. A bare hull
        // recovering its first visitor never produces a free helicopter.
        if(first&&(is(heli,data::landing_heli)||is(heli,data::san_heli))){
            auto* desc=rd::fpv::native::find_descriptor(is(heli,data::san_heli)?data::san_heli:data::landing_heli);
            auto* carrier_desc=field<void*>(ship,0x28);
            auto* base=module_by_vtable(ship,0x19a1184);
            if(!desc||!base)return;
            auto training=rd::fpv::native::initial_training(heli);
            auto* second=rd::airdrop::create(p,socket_position(base),desc,nullptr,carrier_desc,training.level);
            if(!second)return;
            const auto second_id=field<unsigned>(second,0x20);
            const auto second_co=rd::fpv::native::company_id(second);
            if(second_co!=~0u)at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xd8cc50)(&second_co,&parent);
            if(field<unsigned>(slot,0x10)!=second_id){
                if(log)log("naval: pair failed ship=%08x second=%08x",p.entity,second_id);
                return;
            }
        }else{
            slot_link(slot,~0u);
            at<void (__thiscall*)(void*)>(0xafed90)(static_cast<unsigned char*>(company)+0x10);
        }
        front.ship=ship;front.cargo=id;front.passenger=heli;front.service_tick=tick;
        if(log)log("naval: pads ship=%08x front=%08x aft=%08x initial=%u tick=%u",p.entity,id,field<unsigned>(slot,0x10),first?1u:0u,tick);
    }
    void launch_front(unsigned id,unsigned tick,Log log){
        if(!send_front||!aboard())return;
        if(tick-requested>100){send_front=false;return;}
        auto* base=module_by_vtable(ship,0x19a1184);
        auto* slot=module_by_vtable(ship,0x19be770);
        if(!base||!slot||field<unsigned>(slot,0x10)!=~0u||!stationary(field<Float3>(base,0x3c)))return;
        const auto heli=front.cargo;
        const auto company=rd::fpv::native::company_id(front.passenger);
        if(company==~0u)return;
        slot_link(slot,heli);
        unsigned rider[]{0,0x2040c7c,heli},carrier[]{0,0x2040c7d,id};
        unsigned* props[]{rider,carrier};
        struct Event {unsigned char pad[0x7c];unsigned** list;unsigned count;};
        const Event event{{},props,2};
        at<void (__cdecl*)(const void*)>(0xd8c480)(&event);
        if(field<unsigned>(slot,0x10)!=~0u){slot_link(slot,~0u);send_front=false;return;}
        // Companion to the individual activation in the stock company
        // unload. The native order has already handled the aft company.
        at<void (__cdecl*)(const unsigned*,unsigned,unsigned)>(0xafe7f0)(&company,1,0);
        if(log)log("naval: front airborne ship=%08x heli=%08x tick=%u",id,heli,tick);
        forget();
    }
};
class Manager {
    std::map<unsigned,Carrier> decks;
    unsigned last=~0u;
public:
    template<class Fn> void visit_landing(Fn visit) const {
        for(const auto& [id,deck]:decks){
            UnitPose p{};
            if(lookup(id)==deck.ship&&(dual_deck(deck.ship)||is(deck.ship,data::lst_ship))&&resolve_entity(id,p,false))visit(p);
        }
    }
    void reset(){decks.clear();last=~0u;}
    bool single(unsigned id) const{
        auto it=decks.find(id);
        return it!=decks.end()&&it->second.front.cargo!=~0u&&it->second.cargo==~0u;
    }
    bool unload_single(const UnitPose& p){
        if(!single(p.entity))return false;
        auto& d=decks.at(p.entity);
        if(d.ship!=p.unit||!d.aboard()||d.send_front)return false;
        rd::engineer::native::stop(rd::fpv::native::company_id(p.unit));
        d.send_front=true;d.requested=last;
        return true;
    }
    bool forward(unsigned id)const{
        auto it=decks.find(id);
        return it!=decks.end()&&it->second.forward_free();
    }
    void moved(void* base){
        if(decks.empty())return;
        const auto it=decks.find(field<unsigned>(base,8));
        if(it==decks.end())return;
        auto& d=it->second;
        if(lookup(it->first)!=d.ship||module_by_vtable(d.ship,0x19a1184)!=base)return;
        if(auto* sim=global(0x201d31c)){
            const unsigned tick=field<unsigned>(sim,0x2bc);
            if(d.visual&&lookup(d.marker)==d.visual)d.sync(base,socket_position(base),tick);
            if(d.front.visual&&lookup(d.front.marker)==d.front.visual)d.front.sync(base,socket_position(base,true),tick);
        }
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
            // A delayed local rotor animation must not extend hover initialization.
            if(!launching(id,d.launch,last,d.release_tick) &&
               !launching(id,d.front.launch,last,d.front.release_tick))continue;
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
        const bool front=it->second.forward_free();
        point=socket_position(base,front);
        if(attitude)*attitude=field<Rotation>(base,0x60);
        return front?&it->second.front:&it->second;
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
            auto& pair=item.second;
            const bool front=pair.front.cargo==id;
            Deck& deck=front?pair.front:static_cast<Deck&>(pair);
            if(deck.cargo!=id||!deck.passenger||lookup(id)!=deck.passenger||
                module_by_vtable(deck.passenger,0x19a1184)!=position)continue;
            UnitPose pose{};
            if(!resolve_entity(item.first,pose,false)||pose.unit!=deck.ship)break;
            void* base=module_by_vtable(deck.ship,0x19a1184);
            if(!base)break;
            const auto point=socket_position(base,front);
            if(!front&&pair.aboard()){pair.send_front=true;pair.requested=last;}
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
            const bool first=deck.ship!=pose.unit;
            if(first){
                deck.retire();deck=Carrier{};deck.ship=pose.unit;deck.front.ship=pose.unit;
                if(log)log("naval: carrier=%08x tick=%u",id,tick);
            }
            stopped(id,deck,tick);
            if(dual_deck(pose.unit)){
                deck.launch_front(id,tick,log);
                deck.park(pose,tick,first,log);
                deck.front.update(pose,tick,log,true);
            }
            deck.update(pose,tick,log);
        }
        for(auto it=decks.begin();it!=decks.end();){
            if(it->second.seen){++it;continue;}
            it->second.retire();it=decks.erase(it);
        }
    }
};
}
