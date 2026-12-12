#pragma once
#include "policy.h"
#include "loitering_data.h"
#include "../weapon_targets/native.h"
#include <map>
namespace rd::loitering::native {
using namespace rd::smoke::native;
constexpr double scale=520./7.;
inline Vec metres(Float3 p){return {p.x/scale,p.y/scale,p.z/scale};}
inline Float3 units(Vec p){return {static_cast<float>(p.x*scale),static_cast<float>(p.y*scale),static_cast<float>(p.z*scale)};}
template<class T> inline void put(void* p,unsigned offset,const T& value){std::memcpy(static_cast<unsigned char*>(p)+offset,&value,sizeof(value));}
inline void* module(void* u,unsigned vt){return rd::fpv::native::module_by_vtable(u,vt);}
inline void* resolve(unsigned id){return rd::weapon_targets::native::resolve(id);}
inline bool ammunition(const void* a){return a&&field<unsigned>(a)==0x19b00ac&&!std::memcmp(static_cast<const unsigned char*>(a)+0xc,data::ammo.data(),16);}
inline bool ground(double x,double y,double& z){Float3 p=units({x,y,0});if(!project_ground(p))return false;z=p.z/scale;return true;}
inline Config config(){Config c;c.cruise=data::cruise_speed_mps;c.clearance=data::cruise_clearance_m;c.vertical=data::vertical_speed_mps;
    c.lookahead=data::terrain_lookahead_m;c.radius=data::turn_radius_m;c.terminal_factor=data::terminal_speed_factor;
    c.acceleration_seconds=data::terminal_accel_seconds;c.search_radius=data::search_radius_m;c.half_angle=data::sensor_half_angle_deg*pi/180;
    c.sensor_delay=data::sensor_delay_seconds;return c;}
inline bool native_release(Float3 from,Float3 to,Vec& velocity){
    struct Solution {float horizontal=0,vertical=0;unsigned valid=0;};
    static_assert(sizeof(Solution)==12,"retail physics solver result");
    const Vec delta=metres(to)-metres(from);const double distance=horizontal(delta);
    if(!finite(delta)||distance<1e-6)return false;
    const std::array<float,2> displacement{static_cast<float>(distance*scale),to.z-from.z};
    using Solve=Solution* (__cdecl*)(Solution*,float,float,float,const float*,bool);
    float speed=data::native_initial_speed;
    // DC4702..DC4776 retries an unreachable retail arc at x1.2 muzzle speed.
    // Keep that exact branch selection and cap, without touching any FX/UI state.
    const float cap=field<float>(reinterpret_cast<void*>(0x19c240c));
    for(unsigned attempt=0;attempt<192&&std::isfinite(speed)&&static_cast<double>(speed)*speed<=cap;++attempt){
        Solution result;at<Solve>(0xf26d90)(&result,speed,data::native_friction,data::native_gravity,displacement.data(),data::native_low_arc);
        if(result.valid&&std::isfinite(result.horizontal)&&std::isfinite(result.vertical)&&result.horizontal>0&&result.vertical>0){
            velocity={delta.x/distance*result.horizontal/scale,delta.y/distance*result.horizontal/scale,result.vertical/scale};return finite(velocity);
        }
        speed*=field<float>(reinterpret_cast<void*>(0x195d774));
    }
    return false;
}
inline const data::TargetClass* target_class(void* unit){
    if(!unit||field<unsigned>(unit)!=0x199440c)return nullptr;
    const void* desc=field<void*>(unit,0x28);if(!desc)return nullptr;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(desc)+0xc,16);
    const auto it=std::lower_bound(data::targets.begin(),data::targets.end(),guid,[](const auto& a,const auto& b){return a.guid<b;});
    return it!=data::targets.end()&&it->guid==guid?&*it:nullptr;
}
struct Record {
    unsigned entity=none,source=none,sequence=0,born=0,last_tick=0;void* identity=nullptr;void* engine=nullptr;
    const void* team=nullptr;Flight flight;bool registered=false,sensor_logged=false,infantry_payload=false,propulsion=false;
    std::map<unsigned,std::pair<unsigned,std::uintptr_t>> detections;
    alignas(4) std::array<unsigned char,0x68> shot{};
};
class Manager {
    std::map<unsigned,Record> flights_;
    void* world_=nullptr;unsigned tick_=0,pumped_=none;
    bool clock(){void* w=global(0x201d31c);if(!w||!global(0x201d318)){reset();return false;}
        const unsigned t=field<unsigned>(w,0x2bc);if(w!=world_||t<tick_){reset();world_=w;}tick_=t;return true;}
    double age(const Record& r) const {return tick_>=r.born?(tick_-r.born)*.2:0.;}
    bool eye_ready(const Record& r) const {return sensor_ready(age(r),config());}
    static void expire(Record& r){void* u=resolve(r.entity);if(u!=r.identity||!u||!field<unsigned char>(u,0x40))return;
        const unsigned reason=none;using Expire=void (__cdecl*)(const unsigned*,const unsigned*);at<Expire>(0xafeb30)(&r.entity,&reason);}
    bool observe(Record& r,unsigned id,Target& t,bool own_eye){
        void* u=resolve(id);if(!u||!field<unsigned char>(u,0x40)||!target_class(u)||!module(u,0x19b5b08))return false;
        const void* team=rd::awacs::native::team(u);using Enemy=bool (__thiscall*)(const void*,const void*);
        if(!team||!r.team||!at<Enemy>(0xb7abf0)(team,r.team))return false;
        using Visible=bool (__thiscall*)(void*,const void*);if(!at<Visible>(0xa737f0)(u,r.team))return false;
        void* p=module(u,0x19a1184);if(!p)return false;
        t={id,reinterpret_cast<std::uintptr_t>(u),metres(field<Float3>(p,0x30))};
        if(!finite(t.p)||!sector(r.flight.p,r.flight.forward,t.p,config().half_angle))return false;
        if(own_eye){const auto eye=r.detections.find(id);if(eye==r.detections.end()||tick_-eye->second.first>2||eye->second.second!=t.identity)return false;}
        return true;
    }
    void search(Record& r){
        auto& f=r.flight;if(!eye_ready(r)||!r.registered||f.lost)return;
        if(f.locked){Target t;
            if(observe(r,f.target,t,true)&&t.identity==f.identity)f.last=t.p;
            else {if(log)log("loitering: lost entity=%08x target=%08x last_m=%.2f,%.2f,%.2f",r.entity,f.target,f.last.x,f.last.y,f.last.z);lose(f);}
            return;
        }
        std::vector<Target> options;
        for(const auto& eye:r.detections){Target t;if(observe(r,eye.first,t,true))options.push_back(t);}
        const unsigned best=choose(f,config(),options,age(r));
        if(best!=none){const auto it=std::find_if(options.begin(),options.end(),[&](const auto& t){return t.id==best;});
            const auto before=f.phase;
            if(!acquire(f,config(),*it,age(r)))return;
            const auto* cls=target_class(resolve(best));r.infantry_payload=cls&&cls->infantry;
            if(log)log("loitering: acquire entity=%08x target=%08x goal_radius_m=%.2f distance_m=%.2f age_seconds=%.2f from_phase=%s vz_mps=%.2f",r.entity,best,horizontal(it->p-f.goal),length(it->p-f.p),age(r),name(before),f.v.z);}
    }
    void publish(Record& r){
        void* u=resolve(r.entity);if(u!=r.identity)return;void* p=module(u,0x19a1184);if(!p)return;
        const Vec direction=normal(r.flight.v,r.flight.forward);
        const double yaw=std::atan2(direction.y,direction.x),pitch=-std::atan2(direction.z,horizontal(direction));
        // Retail stores quaternions as WXYZ, not XYZW. Use the exact
        // yaw/pitch/roll conversion called by CF3057 for guided munitions.
        const Float3 angles{static_cast<float>(yaw),static_cast<float>(pitch),0};
        std::array<float,4> rotation{};
        using Rotation=void* (__cdecl*)(void*,const Float3*);at<Rotation>(0x540620)(rotation.data(),&angles);
        const auto value=units(r.flight.p),velocity=units(r.flight.v);put(p,0x3c,velocity);
        using Pose=void (__thiscall*)(void*,const Float3*,const void*);at<Pose>(0xb53e90)(p,&value,rotation.data());
        // CF3075..CF3090 (also used by LINK): type 3 / mask 7 carries pose
        // AND velocity. B54590 is a type-1 position reset without velocity;
        // calling it after Pose also overwrote the previous IA sample.
        if(void* writer=field<void*>(p,0x80)){
            alignas(16) std::array<unsigned char,0x60> state{};
            alignas(16) std::array<unsigned char,0x70> event{};
            using State=void* (__thiscall*)(void*,const Float3*,const void*,unsigned,bool,const Float3*);
            using Event=void* (__thiscall*)(void*,unsigned,unsigned,const void*);
            using Send=void (__thiscall*)(void*,const void*);
            at<State>(0x98db10)(state.data(),&value,rotation.data(),field<unsigned>(p,0xe8),false,&velocity);
            at<Event>(0x98dc80)(event.data(),3,7,state.data());
            at<Send>(0x9782e0)(writer,event.data());put(p,0xd0,3u);
        }
    }
    void propulsion(Record& r){
        if(r.propulsion)return;void* u=resolve(r.entity);if(u!=r.identity)return;
        void* app=module(u,0x199599c);if(!app||!field<void*>(app,0x14)||field<unsigned>(app,0x1c)==none)return;
        // Same action dispatch as CEA755, using Hellfire's existing on action.
        // No TCosmeticLaunchActionDesc (which requires the absent dead property).
        unsigned key=0;using Key=void* (__thiscall*)(void*,const char*);
        using Init=void* (__thiscall*)(void*);using Play=void (__thiscall*)(void*,const void*,const void*);
        using Destroy=void (__thiscall*)(void*);
        // ActionId elements are registry-index names (4E8800), NOT shared
        // string pointers (4E6B00, used for map path styles). Mixing them
        // crashes the render-side ActionId comparison in 4FDEB0/4FE070.
        at<Key>(0x4e8800)(&key,"fx_propulsion_on");
        const std::array<unsigned,5> names{key,0,0,0,1};
        alignas(4) std::array<unsigned char,0x18> args{};at<Init>(0x148aee0)(args.data());
        at<Play>(0xa73970)(app,names.data(),args.data());
        at<Destroy>(0x662680)(args.data());r.propulsion=true;
        if(log)log("loitering: retail Hellfire propulsion entity=%08x; motion type=3 mask=7",r.entity);
    }
    void impact(Record& r,Vec start,Vec end){
        // C4B0F0 copies this POD 0x68-byte native shot record. Its UID
        // destructors are empty; no pointer into the engine's shot vector is
        // retained across ticks. A new short segment avoids old mortar timing.
        auto* s=r.shot.data();const auto from=units(start),to=units(end),delta=units(end-start);
        unsigned target=none;
        if(r.flight.locked&&!r.flight.lost){void* u=resolve(r.flight.target);if(reinterpret_cast<std::uintptr_t>(u)==r.flight.identity)target=r.flight.target;}
        const bool heat=r.flight.locked&&!r.infantry_payload;
        void* payload=rd::fpv::native::find_descriptor(heat?data::heat_ammo:data::ammo,0x19b00ac);
        if(!payload){if(log)log("loitering: missing payload entity=%08x; impact cancelled",r.entity);return;}
        put(s,0,payload);put(s,4,target);put(s,0x14,from);put(s,0x20,to);put(s,0x2c,to);put(s,0x38,delta);
        put(s,0x44,static_cast<float>(horizontal(end-start)*scale));put(s,0x4c,tick_);put(s,0x60,.2f);
        // CF887A gates gameplay damage on bit 1; bits 2/4 drive cosmetics.
        // Retail CDF2E8 selects a cosmetic-only pass (6) via CFF3D0. Our
        // single contact pass must include gameplay damage as well (7).
        put(s,0x64,7u);using Apply=void (__thiscall*)(void*,void*);
        at<Apply>(0xcf8490)(r.engine,s);
        if(log)log("loitering: impact entity=%08x target=%08x payload=%s phase=%s p_m=%.2f,%.2f,%.2f",r.entity,target,heat?"20HEAT":"5HE",name(r.flight.phase),end.x,end.y,end.z);
    }
public:
    using Log=void (__cdecl*)(const char*,...);Log log=nullptr;
    void reset(){flights_.clear();world_=nullptr;tick_=0;pumped_=none;}
    bool suppress(void* shot){return shot&&ammunition(field<void*>(shot));}
    bool remember(void* engine,void* shot){
        if(!shot||!ammunition(field<void*>(shot)))return false;
        if(!clock())return true;
        Record r;r.engine=engine;r.source=field<unsigned>(shot,8);r.sequence=field<unsigned>(shot,0x5c);r.born=r.last_tick=tick_;
        r.team=field<const void*>(shot,0xc);if(!r.team||field<unsigned>(r.team)!=kTeamVtable)return true;
        std::memcpy(r.shot.data(),shot,r.shot.size());
        const auto start=field<Float3>(shot,0x14),end=field<Float3>(shot,0x20);const double duration=field<float>(shot,0x60);
        Vec release;Vec goal=metres(end);
        // Freeze the originally designated point, before mortar dispersion.
        if(void* target=resolve(field<unsigned>(shot,4)))if(void* position=module(target,0x19a1184))goal=metres(field<Float3>(position,0x30));
        const double gravity=-data::native_gravity/scale;
        if(!native_release(start,end,release)||!launch(r.flight,metres(start),goal,release,gravity,data::native_friction,data::launch_speed_factor,data::native_elevation_factor)){
            if(log)log("loitering: invalid native release source=%08x sequence=%u duration=%.3f",r.source,r.sequence,duration);return true;}
        void* descriptor=rd::fpv::native::find_descriptor(data::entity,0x19a8cc8);
        if(!descriptor){if(log)log("loitering: descriptor missing; shot cancelled");return true;}
        const Float3 forward{static_cast<float>(r.flight.forward.x),static_cast<float>(r.flight.forward.y),0};
        void* u=rd::weapon_targets::native::spawn_owned(r.team,data::entity,start,r.source,forward);
        if(!u||field<unsigned>(u)!=0x199440c){if(log)log("loitering: spawn failed source=%08x sequence=%u; shot cancelled",r.source,r.sequence);return true;}
        r.entity=field<unsigned>(u,0x20);r.identity=u;
        flights_[r.entity]=r;publish(flights_[r.entity]);propulsion(flights_[r.entity]);
        if(log)log("loitering: launch entity=%08x source=%08x sequence=%u native_duration=%.3f speed_mps=%.3f native_speed_mps=%.3f elevation_deg=%.3f gravity_mps2=%.5f goal_m=%.2f,%.2f,%.2f",r.entity,r.source,r.sequence,duration,length(r.flight.v),length(r.flight.v)/data::launch_speed_factor,std::atan2(r.flight.v.z,horizontal(r.flight.v))*180/pi,gravity,r.flight.goal.x,r.flight.goal.y,r.flight.goal.z);
        return true;
    }
    float detection(void* scanner,const unsigned* target,float strength){
        if(!scanner||!target)return strength;
        const auto it=flights_.find(field<unsigned>(scanner,8));if(it==flights_.end())return strength;auto& r=it->second;
        if(!eye_ready(r)||!std::isfinite(strength)||strength<=0)return 0;
        void* u=resolve(*target);void* p=u?module(u,0x19a1184):nullptr;
        if(!u||!target_class(u)||!p||!sector(r.flight.p,r.flight.forward,metres(field<Float3>(p,0x30)),config().half_angle))return 0;
        r.detections[*target]={tick_,reinterpret_cast<std::uintptr_t>(u)};
        if(!r.sensor_logged){r.sensor_logged=true;if(log)log("loitering: native sensor entity=%08x target=%08x strength=%.2f tick=%u",r.entity,*target,strength,tick_);}
        return strength;
    }
    void observers(void* lists){
        if(!lists||!clock())return;
        for(auto& pair:flights_){auto& r=pair.second;if(!eye_ready(r))continue;
            void* u=resolve(r.entity);if(u!=r.identity||!u||!field<unsigned char>(u,0x40)||!module(u,0x19aabfc)||!module(u,0x19b7044)||!module(u,0x19a1bb8))continue;
            const unsigned team_index=field<unsigned>(r.team,0x5c);if(team_index>=25)continue;
            auto* list=static_cast<unsigned char*>(lists)+team_index*16;unsigned n=field<unsigned>(list,0xc),capacity=field<unsigned>(list);
            if(n>capacity||capacity>65536)continue;auto* values=field<unsigned*>(list,8);
            if(n&&(!values||std::find(values,values+n,r.entity)!=values+n))continue;
            if(n==capacity){using Grow=void (__thiscall*)(void*);at<Grow>(0x5808a0)(list);values=field<unsigned*>(list,8);}
            if(!values||field<unsigned>(list)<=n)continue;values[n]=r.entity;put(list,0xc,n+1);
            if(!r.registered){r.registered=true;if(log)log("loitering: observer registered entity=%08x tick=%u age_seconds=%.2f phase=%s",r.entity,tick_,age(r),name(r.flight.phase));}
        }
    }
    void pump(unsigned){
        if(!clock()||pumped_==tick_)return;pumped_=tick_;
        for(auto it=flights_.begin();it!=flights_.end();){auto& r=it->second;void* u=resolve(r.entity);
            if(u!=r.identity||!u||!field<unsigned char>(u,0x40)){
                if(log)log("loitering: intercepted entity=%08x sequence=%u payload cancelled",r.entity,r.sequence);it=flights_.erase(it);continue;}
            if((tick_-r.born)*.2>data::maximum_lifetime_seconds){expire(r);if(log)log("loitering: timeout entity=%08x payload cancelled",r.entity);it=flights_.erase(it);continue;}
            if(tick_==r.last_tick){++it;continue;}r.last_tick=tick_;search(r);
            bool finished=false;const auto previous=r.flight.phase;
            for(unsigned step=0;step<10&&!finished;++step){const Vec start=r.flight.p;
                if(!advance(r.flight,config(),.02,ground)){expire(r);finished=true;if(log)log("loitering: invalid terrain/trajectory entity=%08x payload cancelled",r.entity);break;}
                Vec hit;bool terrain=terrain_contact(start,r.flight.p,data::terrain_collision_step_m,ground,hit);
                bool contact=r.flight.phase!=Phase::Launch&&passes_point(start,r.flight.p,r.flight.last,1.);
                if(terrain||contact){if(!terrain)hit=r.flight.last;
                    r.flight.p=hit;publish(r);impact(r,start,hit);expire(r);finished=true;}
            }
            if(finished){it=flights_.erase(it);continue;}
            publish(r);propulsion(r);
            if(previous!=r.flight.phase&&log)log("loitering: phase entity=%08x tick=%u %s->%s z_m=%.2f speed_mps=%.2f",r.entity,tick_,name(previous),name(r.flight.phase),r.flight.p.z,length(r.flight.v));
            for(auto seen=r.detections.begin();seen!=r.detections.end();)if(tick_-seen->second.first>5)seen=r.detections.erase(seen);else ++seen;
            ++it;
        }
    }
};
}
