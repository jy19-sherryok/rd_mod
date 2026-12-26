#pragma once
#include "landing_policy.h"
#include "airdrop.h"

namespace rd::landing {
using namespace rd::smoke::native;
namespace wt=rd::weapon_targets::data;
namespace factory=rd::fpv::native;
namespace air=rd::airdrop;
using naval::lookup;
using naval::Rotation;
using air::log_event;

struct Hold {
    void* hull=nullptr;
    std::deque<air::Load> cargo;
    Ramp ramp;
    unsigned gate=~0u;
    void* view=nullptr;
    unsigned tick=0;
    bool seen=false,boarded=false,visible=false;
};
struct Exit {
    void* identity;
    void* parent;
    unsigned ship;
    unsigned tick;
    void* location;
    Float3 point,direction,destination;
    Envelope box;
    air::Load load;
    float waterline;
    unsigned cleared=~0u;
};
inline std::map<unsigned,Hold> ships;
inline std::map<unsigned,Exit> exits;
struct Departure {
    void* identity;
    Float3 direction;
    unsigned freed;
};
inline std::map<unsigned,Departure> departures;
inline unsigned last=~0u;
inline void reset(){ships.clear();exits.clear();departures.clear();last=~0u;}
inline bool board(const UnitPose& p,unsigned serial){
    std::lock_guard<std::recursive_mutex> lock(air::gate);
    auto& ledger=air::manifests[p.team];
    auto ship=ships.find(p.entity);
    auto plane=air::planes.find(p.entity);
    std::deque<air::Load>* loads=nullptr;
    bool sea=false;
    bool* boarded=nullptr;
    if(ship!=ships.end()&&ship->second.hull==p.unit){
        loads=&ship->second.cargo;sea=true;boarded=&ship->second.boarded;
    }else if(plane!=air::planes.end()&&plane->second.identity==p.unit){
        loads=&plane->second.loads;boarded=&plane->second.boarded;
    }
    const bool ok=loads&&boarded&&!*boarded&&loads->empty()&&!ledger.due();
    if(ok){
        const auto type=air::lift_index(p.descriptor);
        *loads=ledger.take_ready(sea,air::lift_capacity(type));
        *boarded=true;
    }
    air::refresh_projection(p.team,serial);
    if(log_event&&ok){
        unsigned hash=2166136261u;
        for(auto& l:*loads)hash=mp::mix(mp::mix(mp::mix(hash,l.item),l.ride),l.training);
        log_event("mp-event: tick=%u board serial=%u sea=%u count=%u cargo=%08x standby=%u",
            field<unsigned>(global(0x201d31c),0x2bc),serial,sea?1u:0u,static_cast<unsigned>(loads->size()),hash,ledger.cost);
    }
    if(log_event)log_event("mp-board: serial=%u sea=%u accepted=%u loads=%u standby=%u pts=%u",
        serial,sea?1u:0u,ok?1u:0u,loads?static_cast<unsigned>(loads->size()):0u,
        static_cast<unsigned>(ledger.picks.size()),ledger.cost);
    return ok;
}
inline void interrupt(unsigned id){
    auto it=ships.find(id);
    if(it==ships.end()||!it->second.ramp.requested)return;
    it->second.ramp.cancel();
    if(log_event)log_event("landing: interrupt ship=%08x remaining=%u tick=%u",id,
                          static_cast<unsigned>(it->second.cargo.size()),last);
}
inline void manual(unsigned id){
    if(departures.erase(id)&&log_event)log_event("landing: manual entity=%08x tick=%u",id,last);
}
inline void order(const rd::salvo::Selection& selection){
    for(auto it=departures.begin();it!=departures.end();){
        const auto& [id,d]=*it++;
        if(lookup(id)==d.identity&&selection.contains(id,factory::company_id(d.identity)))manual(id);
    }
    for(auto& [id,h]:ships)if(h.ramp.requested&&lookup(id)==h.hull&&
        selection.contains(id,factory::company_id(h.hull)))interrupt(id);
}
inline void start(const UnitPose& p){
    auto i=ships.find(p.entity);
    if(i==ships.end()||i->second.hull!=p.unit||i->second.cargo.empty()||i->second.ramp.requested)return;
    // Apply the simulation stop synchronously. A queued HUD Stop would
    // arrive on the next tick and cancel our own request like a player Stop.
    rd::engineer::native::stop(factory::company_id(p.unit));
    i->second.ramp.start();
    if(log_event)log_event("landing: braking ship=%08x tick=%u",p.entity,last);
}
inline Float3 aft_vector(const UnitPose& p){
    const float norm=std::hypot(p.hull_forward.x,p.hull_forward.y);
    return {-p.hull_forward.x/norm,-p.hull_forward.y/norm,0.f};
}
inline Float3 along(Float3 p,Float3 dir,float distance){
    p.x+=dir.x*distance;p.y+=dir.y*distance;return p;
}
inline float longitudinal(Float3 p,Float3 origin,Float3 dir){
    return (p.x-origin.x)*dir.x+(p.y-origin.y)*dir.y;
}
// Only a non-interactive view exists in the well. Use one motion sample
// for its final frame and the real unit's initial position and velocity.
// Acceleration and turn rate are zero on this constant-speed segment.
inline void pose(void* location,const Exit& e){
    Rotation rot{};
    const Float3 angles{std::atan2(e.direction.y,e.direction.x),0.f,0.f};
    at<void* (__cdecl*)(void*,const Float3*)>(0x540620)(rot.data(),&angles);
    const Float3 v{e.box.speed*e.direction.x,e.box.speed*e.direction.y,0.f};
    using Set=void (__thiscall*)(void*,const Float3*,unsigned,const Float3*,float,const void*,float,unsigned);
    at<Set>(0xb50e90)(location,&e.point,2,&v,0.f,rot.data(),e.waterline,0);
    rd::weapon_targets::native::publish_motion(location,e.point,rot,v);
}
inline void sync_gate(Hold& h,void* base){
    if(!h.view||lookup(h.gate)!=h.view)return;
    auto* loc=factory::module_by_vtable(h.view,0x19a1184);
    if(!loc)return;
    alignas(16) float matrix[16]{};
    at<float* (__thiscall*)(void*,float*)>(0xb50580)(base,matrix);
    const bool front=naval::is(h.hull,wt::lst_ship);
    const float pivot[]{front?57.12f*naval::ship_metre:-hinge,0.f,front?8.32f*naval::ship_metre:hinge_z};
    const auto at_hinge=naval::deck_point(field<Float3>(base,0x30),matrix,pivot);
    // Local hinge is the transverse axis. Compose with the complete hull
    // quaternion so the bottom edge stays pinned during pitch, roll and yaw.
    const auto q=field<Rotation>(base,0x60);
    const float a=h.ramp.angle()*(front?-.53f:.5f),c=std::cos(a),s=std::sin(a);
    Rotation rot{q[0]*c-q[2]*s,q[1]*c-q[3]*s,q[2]*c+q[0]*s,q[3]*c+q[1]*s};
    const auto velocity=field<Float3>(base,0x3c);
    std::memcpy(static_cast<unsigned char*>(loc)+0x3c,&velocity,sizeof(velocity));
    using Set=void (__thiscall*)(void*,const Float3*,const void*);
    at<Set>(0xb53e90)(loc,&at_hinge,rot.data());
    rd::weapon_targets::native::publish_motion(loc,naval::marker_view(at_hinge,h.visible),rot,
                                               h.visible?velocity:Float3{});
}
inline void moved(void* base){
    if(ships.empty()||!base||naval::stationary(field<Float3>(base,0x3c)))return;
    auto i=ships.find(field<unsigned>(base,8));
    if(i!=ships.end()&&lookup(i->first)==i->second.hull&&factory::module_by_vtable(i->second.hull,0x19a1184)==base)
        sync_gate(i->second,base);
}
inline void hide(Hold& h){
    air::remove_marker(h.gate,h.view);h.view=nullptr;h.gate=~0u;
}
inline bool water_route(Float3 origin,Float3 dir,float distance){
    for(float x=0.f;x<distance;x+=1000.f)
        if(air::surface_at(along(origin,dir,std::min(x+1000.f,distance)))!=2)return false;
    return true;
}
inline void spread(unsigned tick){
    for(auto i=departures.begin();i!=departures.end();){
        const auto [id,d]=*i;
        if(!spread_due(tick,d.freed)){++i;continue;}
        i=departures.erase(i);
        UnitPose u{};
        if(!resolve_entity(id,u,false)||u.unit!=d.identity||!field<unsigned char>(u.unit,0x40))continue;
        bool sent=false;
        for(unsigned n=0;n<18&&!sent;++n){
            const float degrees=spread_angle(mp::path(u.position,d.direction),d.freed,n);
            const float a=degrees*.01745329252f,c=std::cos(a),s=std::sin(a);
            const Float3 dir{c*d.direction.x-s*d.direction.y,s*d.direction.x+c*d.direction.y,0.f};
            const float distance=n<12?40000.f:16000.f;
            if(!water_route(u.position,dir,distance))continue;
            sent=rd::engineer::native::move(u.unit,along(u.position,dir,distance));
            if(sent&&log_event)log_event("landing: spread entity=%08x tick=%u degrees=%.1f range=%.0f",id,tick,degrees,distance);
        }
        if(!sent&&log_event)log_event("landing: no spread route entity=%08x tick=%u",id,tick);
    }
}
inline void* launch(const UnitPose& p,const air::Load& load,Float3 point,Float3 direction){
    const auto n=load.item-wt::air_count;
    if(n>=wt::landing_loads.size())return nullptr;
    auto* unit=factory::find_descriptor(wt::landing_loads[n]);
    const bool swimming=wt::cargo_catalog[load.item].amphibious;
    const bool paired=wt::paired_rides[load.item]!=wt::Guid{};
    auto* boat=paired?factory::find_descriptor(wt::paired_rides[load.item]):
        swimming?nullptr:factory::find_descriptor(n>=wt::us_first?wt::us_lcm:wt::landing_boat);
    if(!unit||((paired||!swimming)&&!boat))return nullptr;
    UnitPose src=p;src.hull_forward=direction;
    void* passenger=air::create(src,point,unit,nullptr,boat,load.training);
    if(!boat||!passenger)return passenger;
    const unsigned id=field<unsigned>(passenger,0x20);
    const unsigned company=*at<unsigned* (__cdecl*)(const unsigned*)>(0xb9ca90)(&id);
    auto* craft=air::create(src,point,boat,unit,nullptr,load.training);
    unsigned carrier=~0u;
    if(craft)at<unsigned* (__cdecl*)(unsigned*,unsigned)>(0xdafe20)(&carrier,field<unsigned>(craft,0x20));
    if(craft&&company!=~0u&&carrier!=~0u){
        at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xd8cc50)(&company,&carrier);
        auto* slot=factory::module_by_vtable(craft,0x19be770);
        auto* rider=factory::module_by_vtable(passenger,0x19be678);
        const unsigned boat_id=field<unsigned>(craft,0x20);
        if(log_event)log_event("landing: boarding craft=%08x passenger=%08x slot=%08x parent=%08x",boat_id,id,
            slot?field<unsigned>(slot,0x10):~0u,rider?field<unsigned>(rider,0x10):~0u);
        if(slot&&rider&&field<unsigned>(slot,0x10)==id&&field<unsigned>(rider,0x10)==boat_id)return craft;
    }
    if(craft)air::remove_marker(field<unsigned>(craft,0x20),craft);
    air::remove_marker(id,passenger);
    return nullptr;
}
inline void advance(unsigned tick){
    spread(tick);
    for(auto i=exits.begin();i!=exits.end();){
        auto& e=i->second;
        UnitPose p{};
        auto hold=ships.find(e.ship);
        if(hold==ships.end()||hold->second.hull!=e.parent||
           !resolve_entity(e.ship,p,false)||p.unit!=e.parent||!field<unsigned char>(p.unit,0x40)){
            air::remove_marker(i->first,e.identity);
            i=exits.erase(i);continue;
        }
        e.point=along(e.point,e.direction,e.box.speed*.2f*(tick-e.tick));
        e.tick=tick;
        const bool visible=lookup(i->first)==e.identity;
        if(visible)pose(e.location,e);
        const float distance=std::hypot(e.point.x-p.position.x,e.point.y-p.position.y);
        if(!clear_hull(distance,e.box,naval::is(e.parent,wt::lst_ship)))e.cleared=~0u;
        else if(e.cleared==~0u){
            e.cleared=tick;
            if(log_event)log_event("landing: clear view=%08x tick=%u tail=%.0f",i->first,tick,distance-e.box.tail);
        }
        if(e.cleared==~0u||tick-e.cleared<extra_ticks){++i;continue;}
        auto* unit=air::surface_at(e.point)==2?launch(p,e.load,e.point,e.direction):nullptr;
        if(unit){
            const unsigned id=field<unsigned>(unit,0x20);
            auto* loc=factory::module_by_vtable(unit,0x19a1184);
            auto* mobile=factory::module_by_vtable(unit,0x199f658);
            if(loc&&mobile){
                // Creation can constrain the first water cell near the map
                // edge. Align the initial sample before the first physics
                // step. After that step the solver owns all further motion.
                const auto placed=field<Float3>(mobile,0x4c);
                if(log_event)log_event("landing: register entity=%08x initial=%.1f,%.1f tick=%u",id,placed.x,placed.y,tick);
                pose(loc,e);
                auto* m=static_cast<unsigned char*>(mobile);
                std::memcpy(m+0x4c,&e.point,sizeof(Float3));
                std::memcpy(m+0x3c,static_cast<unsigned char*>(loc)+0x3c,sizeof(Float3));
                std::memcpy(m+0x20,static_cast<unsigned char*>(loc)+0x60,sizeof(Rotation));
                std::memcpy(static_cast<unsigned char*>(loc)+0x10,&e.point,sizeof(Float3));
            }
            if(longitudinal(e.destination,e.point,e.direction)>0.f)
                rd::engineer::native::move(unit,e.destination);
            departures[id]={unit,e.direction,e.cleared};
            if(log_event)log_event("mp-event: tick=%u landing control=%u pos=%08x",tick,e.load.item,mp::location(e.point));
            if(log_event)log_event("landing: control entity=%08x tick=%u view=%08x clear=%u x=%.1f y=%.1f vx=%.1f vy=%.1f",
                id,tick,i->first,e.cleared,e.point.x,e.point.y,e.direction.x*e.box.speed,e.direction.y*e.box.speed);
        }else{
            auto& h=hold->second;
            h.cargo.push_front(e.load);
            h.ramp.cancel();
            if(log_event)log_event("landing: returned ticket=%u ship=%08x tick=%u",e.load.item,e.ship,tick);
        }
        air::remove_marker(i->first,e.identity);
        i=exits.erase(i);
    }
}
inline void update(const UnitPose& p,unsigned tick){
    auto& h=ships[p.entity];
    if(h.hull!=p.unit){
        hide(h);h=Hold{};h.hull=p.unit;h.tick=tick;
        std::lock_guard<std::recursive_mutex> lock(air::gate);
        mp::board(p);
    }
    h.seen=true;
    auto* base=factory::module_by_vtable(p.unit,0x19a1184);
    if(!base)return;
    const bool front=naval::is(p.unit,wt::lst_ship);
    auto dir=aft_vector(p);
    if(front){dir.x=-dir.x;dir.y=-dir.y;}
    const float origin=front?bow_birth:birth;
    const auto point=along(p.position,dir,origin);
    const auto shape=dimensions(!h.cargo.empty()&&wt::cargo_catalog[h.cargo.front().item].amphibious);
    bool occupied=false,space=true;
    for(const auto& [id,x]:exits)if(x.parent==p.unit&&x.ship==p.entity){
        occupied=true;
        const float ahead=longitudinal(x.point,point,dir);
        if(!clear_birth(ahead,x.box,shape))space=false;
    }
    const bool stopped=naval::stationary(field<Float3>(base,0x3c));
    const auto previous=h.ramp.step;
    const bool ready=h.ramp.advance(stopped,occupied,!h.cargo.empty(),tick-h.tick);
    h.tick=tick;
    if(previous!=h.ramp.step&&log_event)log_event("landing: gate ship=%08x step=%u tick=%u stationary=%u",
                                                  p.entity,h.ramp.step,tick,stopped?1u:0u);
    h.visible=rd::fpv::live::link_visible(p);
    if(!naval::is(p.unit,wt::san_ship)&&(!h.view||lookup(h.gate)!=h.view)){
        h.view=air::marker(p,naval::marker_view(point,false),front?wt::lst_gate:wt::landing_gate);
        h.gate=h.view?field<unsigned>(h.view,0x20):~0u;
        if(log_event)log_event("landing: gate view=%08x ship=%08x",h.gate,p.entity);
    }
    sync_gate(h,base);
    if(!ready||!space)return;
    // Do not force a launch through a shore or bridge.
    const float end=registration(shape,front);
    float route=end-origin+26000.f;
    while(route>end-origin&&!water_route(point,dir,route))route=std::max(end-origin,route-4000.f);
    if(air::surface_at(point)!=2||!water_route(point,dir,route)){
        h.ramp.cancel();
        if(log_event)log_event("landing: obstructed ship=%08x",p.entity);
        return;
    }
    const auto load=h.cargo.front();
    const bool swims=wt::cargo_catalog[load.item].amphibious;
    const bool us=load.item>=wt::shared_start?load.item>=wt::shared_start+3:load.item-wt::air_count>=wt::us_first;
    auto* view=air::marker(p,point,us?(swims?wt::us_swimmer:wt::us_barge):
                                      (swims?wt::landing_swimmer:wt::landing_barge));
    if(!view){h.ramp.cancel();return;}
    const unsigned id=field<unsigned>(view,0x20);
    auto* location=factory::module_by_vtable(view,0x19a1184);
    if(!location){air::remove_marker(id,view);h.ramp.cancel();return;}
    h.cargo.pop_front();
    auto& e=exits[id];
    e={view,p.unit,p.entity,tick,location,point,dir,along(point,dir,route),shape,load,point.z};
    // Native water offset sampled on the 63-I. Preserve it across the switch.
    if(swims)e.point.z-=195.416f;
    pose(location,e);
    if(log_event)log_event("mp-event: tick=%u landing exit=%u pos=%08x",tick,load.item,mp::location(e.point));
    if(log_event)log_event("landing: exit ship=%08x view=%08x tick=%u cargo=%s remaining=%u",
        p.entity,id,tick,wt::cargo_catalog[load.item].label,static_cast<unsigned>(h.cargo.size()));
}
inline void pump(unsigned tick,const rd::naval::Manager& decks){
    if(last==tick)return;
    last=tick;
    advance(tick);
    for(auto& [id,h]:ships)h.seen=false;
    decks.visit_landing([&](const UnitPose& p){update(p,tick);});
    for(auto it=ships.begin();it!=ships.end();){
        if(it->second.seen){++it;continue;}
        hide(it->second);it=ships.erase(it);
    }
}
}
