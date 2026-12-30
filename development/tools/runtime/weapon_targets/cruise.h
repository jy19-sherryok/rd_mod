#pragma once
#include "../multiplayer/protocol.h"
#include "cruise_policy.h"
#include "cruise_mount.h"
#include "../loitering/native.h"
#include "../engineer/native.h"

#ifdef RD_CRUISE
namespace rd::cruise {
using namespace rd::smoke::native;
namespace wt=rd::weapon_targets::data;
namespace native=rd::weapon_targets::native;
namespace flight=rd::loitering::native;
using flight::units;
using flight::metres;
using flight::put;
using rd::salvo::matches;
using Log=rd::salvo::Log;
// Match the speed field of fixed wings (52 world units per displayed km/h).
constexpr Config config{wt::cruise_minimum_m,wt::cruise_maximum_m,wt::cruise_speed_kmh*52./flight::scale,
                        wt::cruise_radius_m,wt::cruise_clearance_m,wt::cruise_terminal_m,wt::cruise_interval_s*5};
struct Profile {
    Config motion;
    unsigned count,slot;
    bool ground;
    wt::Guid entity,ammoKey;
    double error_m=0.;
};
inline bool profile(const void* source,Profile& p,const void* a=nullptr){
    if(matches(source,wt::cruise_unit) && (!a || matches(a,wt::cruise_ammo))){
        p={config,wt::cruise_count,wt::cruise_slot,false,wt::cruise_entity,wt::cruise_ammo};
        return true;
    }
#ifdef RD_CHI46
    for(const auto& row:wt::ground_cruise)if(matches(source,row.unit) && (!a || matches(a,row.ammo))){
        p={{row.minimum,row.maximum,row.speed/flight::scale,config.radius,config.clearance,config.terminal,row.delay},2,0,true,row.entity,row.ammo};
#ifdef RD_GROUND_CRUISE_ACCURACY
        p.error_m=row.error_m;
#endif
        return true;
    }
#endif
    return false;
}
inline unsigned capacity(const void* a){
    if(matches(a,wt::cruise_ammo))return wt::cruise_count;
#ifdef RD_CHI46
    for(const auto& row:wt::ground_cruise)if(matches(a,row.ammo))return 2;
#endif
    return 0;
}
inline bool ammo(const void* a){return capacity(a)!=0;}
inline bool mount(void* cursor){
    void* m=cursor?field<void*>(cursor,0x14):nullptr;
    return m && ammo(field<void*>(m,0xc));
}
inline bool enabled(void* cursor){
    return mount(cursor) && !at<bool (__thiscall*)(void*)>(0xce1e80)(cursor);
}
inline bool point(void* target,Float3& p){
    if(!target || field<unsigned>(target)!=0x19a94e4)return false;
    void* location=flight::module(target,0x19a1184);
    if(!location)return false;
    p=field<Float3>(location,0x30);
    return project_ground(p) && finite(metres(p));
}
inline bool eligible(void* source,void* target,const Float3* origin){
    Float3 goal{};
    Profile p{};
    return source && profile(field<void*>(source,0x28),p) && origin &&
        point(target,goal) && within(p.motion,metres(*origin),metres(goal));
}
struct Series {
    rd::salvo::Order order;
    Burst burst;
    Config motion;
};
struct Record {
    Flight path{};
    Config motion{};
    bool propulsion=false;
    void* unit=nullptr;
    void* engine=nullptr;
    unsigned id=~0u,born=0,last=0;
    alignas(4) std::array<unsigned char,0x68> shot{};
};
struct Release {
    UnitPose plane;
    Profile profile{};
    unsigned count=0;
    Vec goal;
    bool created=false;
};
inline thread_local Release* pending=nullptr;
class Manager {
    std::map<unsigned,Series> series_;
    std::map<unsigned,Record> flying_;
    void* world_=nullptr;
    unsigned tick_=0;
    bool clock(){
        void* w=global(0x201d31c);
        if(!w || !global(0x201d318)){reset();return false;}
        unsigned now=field<unsigned>(w,0x2bc);
        if(w!=world_ || now<tick_){reset();world_=w;}
        tick_=now;
        return true;
    }
    static bool launcher_enabled(const UnitPose& plane){
        Profile p{};
        return profile(plane.descriptor,p) &&
            enabled(launcher(flight::module(plane.unit,0x19bf3a8),p.ammoKey,p.slot));
    }
    static void publish(const Record& r){
        auto* p=flight::module(r.unit,0x19a1184);
        if(!p)return;
        const Vec v=r.path.v;
        const Float3 angles{static_cast<float>(std::atan2(v.y,v.x)),
                            static_cast<float>(-std::atan2(v.z,horizontal(v))),0};
        std::array<float,4> rotation{};
        at<void* (__cdecl*)(void*,const Float3*)>(0x540620)(rotation.data(),&angles);
        const auto pos=units(r.path.p),velocity=units(v);
        put(p,0x3c,velocity);
        at<void (__thiscall*)(void*,const Float3*,const void*)>(0xb53e90)(p,&pos,rotation.data());
        native::publish_motion(p,pos,rotation,velocity);
    }
    static void expire(const Record& r){
        if(native::resolve(r.id)!=r.unit || !field<unsigned char>(r.unit,0x40))return;
        if(r.propulsion)native::play_attached_fx(r.unit,"fx_propulsion_off");
        const unsigned reason=~0u;
        at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xafeb30)(&r.id,&reason);
    }
    void impact(Record& r,Vec start){
        // Copy of the game's own 0x68-byte impact. One contact, one damage pass.
        auto* s=r.shot.data();
        const auto hit=r.path.p;
        put(s,4,~0u);put(s,0x14,units(start));put(s,0x20,units(hit));put(s,0x2c,units(hit));
        put(s,0x38,units(hit-start));put(s,0x44,static_cast<float>(horizontal(hit-start)*flight::scale));
        put(s,0x4c,tick_);put(s,0x60,.2f);put(s,0x64,7u);
        at<void (__thiscall*)(void*,void*)>(0xcf8490)(r.engine,s);
        if(log)log("mp-event: tick=%u cruise contact=%08x terminal=%u",tick_,mp::location(units(hit)),unsigned(r.path.diving));
        if(log)log("cruise: contact id=%08x tick=%u terminal=%u remaining_m=%.2f",r.id,tick_,
                   unsigned(r.path.diving),horizontal(r.path.goal-hit));
    }
public:
    Log log=nullptr;
    void reset(){series_.clear();flying_.clear();tick_=0;world_=nullptr;}
    void interrupt(const rd::salvo::Selection* selection){
        for(auto it=series_.begin();it!=series_.end();){
            const unsigned id=it->first;
            const auto saved=it->second;
            UnitPose plane{};
            if(!resolve_entity(id,plane,false) || !saved.order.same(rd::salvo::current(plane.unit))){
                it=series_.erase(it);continue;
            }
            if(selection ? !selection->contains(id,rd::fpv::native::company_id(plane.unit)) :
                launcher_enabled(plane) && within(saved.motion,metres(plane.position),saved.burst.goal)){
                ++it;continue;
            }
            it=series_.erase(it);
            if(log)log("cruise: interrupted source=%08x tick=%u",id,tick_);
            rd::engineer::native::stop_state(saved.order.state);
        }
    }
    // CE1830 creates the native shot synchronously via CE1B50. Only accept
    // that primary record, never the extra cosmetic pass or a stale shot.
    void remember(void* engine,void* shot){
        if(!pending || pending->created || !shot || !engine || !ammo(field<void*>(shot)))return;
        const auto& plane=pending->plane;
        if(field<unsigned>(shot,8)!=plane.entity)return;
        Record r;
        r.last=r.born=tick_;r.engine=engine;
        std::memcpy(r.shot.data(),shot,r.shot.size());
        const Vec forward=normal({plane.hull_forward.x,plane.hull_forward.y,0});
        const Vec left{-forward.y,forward.x,0};
        const auto& rail=wt::cruise_rails[pending->count-1];
        const auto& p=pending->profile;
        r.motion=p.motion;
        Vec start=metres(plane.position);
        if(p.ground){
            double floor=0;
            if(!flight::ground(start.x,start.y,floor))return;
            start.z=std::max(start.z,floor)+11.;
        }else start=start+forward*(rail[0]/flight::scale)+
                        left*(rail[1]/flight::scale)+Vec{0,0,rail[2]/flight::scale};
        const auto origin=metres(plane.position);
        double error=azimuth_error(mp::path(origin,pending->goal),tick_,pending->count);
#ifdef RD_GROUND_CRUISE_ACCURACY
        if(p.ground)error=ground_azimuth_error(error,horizontal(pending->goal-origin),p.error_m);
#endif
        Vec initial{};
        if(!release_goal(origin,pending->goal,error,flight::ground,initial))return;
        Vec launch=forward;
        if(p.ground){
            const auto delta=initial-start;
            launch=normal({delta.x,delta.y,.55*horizontal(delta)});
        }
        r.path={start,launch*r.motion.speed,initial,false};
        r.unit=native::spawn_owned(plane.team,p.entity,units(start),plane.entity,plane.hull_forward);
        if(!r.unit || field<unsigned>(r.unit)!=0x199440c)return;
        r.id=field<unsigned>(r.unit,0x20);
        pending->created=true;
        publish(r);
        r.propulsion=native::play_attached_fx(r.unit);
        flying_[r.id]=r;
        if(log)log("mp-event: tick=%u cruise release=%u goal=%08x ammo=%08x delta_z_m=%.1f",tick_,
                   pending->count,mp::location(units(initial)),field<unsigned>(field<void*>(shot),12),
                   pending->goal.z-metres(plane.position).z);
        if(log)log("cruise: release source=%08x entity=%08x tick=%u distance_m=%.2f error_deg=%.4f",
                   plane.entity,r.id,tick_,horizontal(r.path.goal-metres(plane.position)),error*180./pi);
    }
    void emit(const unsigned* id,void* snapshot,void* weapon,void* a,void* pose,void* vector,
              const Float3* velocity,float angle,void* rule,void* tracked,unsigned flags){
        rd::salvo::rejected={weapon,true};
        Release launch{};
        auto& plane=launch.plane;
        const auto reject=[&](const char* reason){
            if(log)log("mp-event: tick=%u cruise rejected=%s ammo=%08x",tick_,reason,a?field<unsigned>(a,12):0u);
        };
        if(!id||!snapshot||!clock()||!resolve_entity(*id,plane,false))return reject("actor");
        auto& p=launch.profile;
        if(!profile(plane.descriptor,p,a))return reject("descriptor");
        void* wm=flight::module(plane.unit,0x19bf3a8);
        if(!weapon || weapon!=launcher(wm,p.ammoKey,p.slot))return reject("mount-unmatched");
        if(!enabled(weapon))return reject("mount-disabled");
        const auto order=rd::salvo::current(plane.unit);
        void* rack=field<void*>(weapon,0x6c);
        const unsigned count=rd::fpv::live::stock(plane.unit,p.slot);
        if(!order.state || !count || count>p.count || !wm || !rack ||
           rack!=field<unsigned char*>(wm,0xc4)+p.slot*0x50)return reject("order-stock-rack");
        auto it=series_.find(*id);
        if(it!=series_.end() && it->second.order.same(order)){
            if(!it->second.burst.next(p.motion,tick_,metres(plane.position),true,true,count))return reject("cadence-or-range");
            launch.goal=it->second.burst.goal;
        }else{
            Float3 goal{};
            if(!point(native::resolve(field<unsigned>(snapshot,0x60)),goal))return reject("point");
            launch.goal=metres(goal);
        }
        if(!within(p.motion,metres(plane.position),launch.goal))return reject("range");
        launch.count=count;
        const auto goal=units(launch.goal);
        Release* old=pending;pending=&launch;
        at<rd::salvo::Emit>(0xce1830)(id,snapshot,weapon,a,pose,vector,&goal,velocity,angle,rule,tracked,flags);
        pending=old;
        if(!launch.created){
            if(log)log("cruise: release failed, retaining stock source=%08x",*id);
            return;
        }
        rd::salvo::rejected={};
        const unsigned cost=field<unsigned>(rack,0x10);
        unsigned reserve=field<unsigned>(rack),loaded=field<unsigned>(rack,8);
        if(!field<unsigned>(rack,4) && rd::salvo::stage_next(reserve,loaded,cost,count,p.count)){
            put(rack,0,reserve);put(rack,8,loaded);
        }
        if(count>1)series_[*id]={order,{launch.goal,tick_},p.motion};
        else series_.erase(*id);
    }
    void pump(){
        if(!clock())return;
        interrupt(nullptr);
        for(auto it:mp::flight_order(flying_,[](const Record& r){
            return mp::flight_key(r.born,r.path,field<unsigned>(r.shot.data(),0x5c));
        })){
            auto& r=it->second;
            if(native::resolve(r.id)!=r.unit || !field<unsigned char>(r.unit,0x40)){
                if(log)log("cruise: intercepted id=%08x payload cancelled",r.id);
                flying_.erase(it);continue;
            }
            if(!r.propulsion)r.propulsion=native::play_attached_fx(r.unit);
            if(tick_==r.last)continue;
            if(tick_-r.born>max_flight_ticks){expire(r);flying_.erase(it);continue;}
            Step state=Step::Airborne;
            Vec start{};
            while(r.last<tick_ && state==Step::Airborne){
                ++r.last;
                for(int j=0;j<steps_per_tick && state==Step::Airborne;++j){
                    start=r.path.p;state=advance(r.path,r.motion,.01,flight::ground);
                }
            }
            if(state!=Step::Invalid)publish(r);
            if(state==Step::Airborne)continue;
            Record done=r;
            flying_.erase(it);
            if(state==Step::Contact)impact(done,start);
            expire(done);
        }
    }
};
}
#endif
