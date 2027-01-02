#pragma once
#include "policy.h"
#include "datalink_data.h"
#include "../fpv/native_factory.h"
#include "../awacs/native.h"
#include "../fpv/native_link.h"
#ifdef RD_WEAPON_TARGETS
#include "../missile/native.h"
#include "../weapon_targets/tag_index.h"
#include "../weapon_targets/full_salvo.h"
#endif
#include <map>
namespace rd::datalink::native {
using namespace rd::smoke::native;
inline Vec vector(Float3 p){return {p.x,p.y,p.z};}
inline Float3 floats(Vec p){return {static_cast<float>(p.x),static_cast<float>(p.y),static_cast<float>(p.z)};}
template<class T> inline void put(void* p,unsigned offset,const T& value){std::memcpy(static_cast<unsigned char*>(p)+offset,&value,sizeof(value));}
inline void* module(void* u,unsigned vt){return rd::fpv::native::module_by_vtable(u,vt);}
inline void* resolve(unsigned id){if(id==none)return nullptr;using Get=void* (__thiscall*)(const unsigned*);void* u=at<Get>(0xB00690)(&id);return u&&field<unsigned>(u,0x20)==id?u:nullptr;}
#ifdef RD_WEAPON_TARGETS
// A native, non-ballistic LINK round. Ground reservations never apply.
inline const data::Profile air_link_profile{rd::weapon_targets::data::salvo_ammo,0,0,{},false,0,false};
#endif
inline const data::Profile* profile(const void* a){
#ifdef RD_WEAPON_TARGETS
    if(rd::salvo::linked(a))return &air_link_profile;
#endif
    if(a&&field<unsigned>(a)==0x19b00ac)for(const auto& p:data::profiles)
        if(!std::memcmp(static_cast<const unsigned char*>(a)+0xc,p.ammunition.data(),16))return &p;
    return nullptr;
}
inline bool ammunition(const void* a){return profile(a)!=nullptr;}
inline unsigned category(void* u){
    const void* desc=field<void*>(u,0x28);if(!desc)return 3;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(desc)+0xc,16);
    const auto found=std::lower_bound(data::classes.begin(),data::classes.end(),guid,[](const auto& a,const auto& b){return a.guid<b;});
    return found!=data::classes.end()&&found->guid==guid?found->kind:3;
}
struct Record {
    void* guided=nullptr;void* identity=nullptr;unsigned entity=none,source=none,target=none;std::uintptr_t target_identity=0;
    const void* team=nullptr;Vec origin{},last{},velocity{},forward{1,0,0};unsigned born=0,planned=none;
    const data::Profile* config=nullptr;
    bool reserved=false,sensor_logged=false,registered=false;Segment segment{};Vec start{};Acquisition acquisition;
#ifdef RD_WEAPON_TARGETS
    rd::missile::RetargetState seeker{};
    rd::salvo::Flight salvo{};
    bool approaching=false,hidden=false;
    unsigned tgs_tick=none;
#endif
#ifndef RD_NATIVE_LINK_TRAIL
    bool local_trail=false;
    std::vector<Vec> trail;unsigned trail_tick=none;
#endif
};
class Manager {
    std::map<void*,Record> records_;
    void* world_=nullptr;unsigned tick_=0;
    bool clock(){void* w=global(0x201d31c);if(!w||!global(0x201d318)){reset();return false;}
        const auto t=field<unsigned>(w,0x2bc);if(w!=world_||t<tick_){reset();world_=w;}tick_=t;return true;}
    bool observe(unsigned id,const void* viewer,Target& out){
#ifdef RD_WEAPON_TARGETS
        // Direct LINK acquisition and its one TGS replacement both come here.
        if(rd::airdrop::suspended(id))return false;
#endif
        void* u=resolve(id);if(!u||field<unsigned>(u)!=0x199440c||!field<unsigned char>(u,0x40)||!module(u,0x19b5b08))return false;
#ifdef RD_WEAPON_TARGETS
        if(rd::missile::targeting::embarked(u))return false;
#endif
        const void* owner=rd::awacs::native::team(u);using Enemy=bool (__thiscall*)(const void*,const void*);
        if(!owner||!viewer||!at<Enemy>(0xB7ABF0)(owner,viewer))return false;
        using Visible=bool (__thiscall*)(void*,const void*);if(!at<Visible>(0xA737F0)(u,viewer))return false;
        void* p=module(u,0x19a1184);const unsigned kind=category(u);if(!p||kind>=3)return false;
        out={id,kind,reinterpret_cast<std::uintptr_t>(u),vector(field<Float3>(p,0x30)),0};return finite(out.position);
    }
    unsigned reservations(const Target& target,const Record& self){unsigned n=0;
        for(const auto& pair:records_){const auto& r=pair.second;if(r.reserved&&r.target==target.id&&r.target_identity==target.identity&&rd::awacs::native::allied(r.team,self.team))++n;}
        return n;}
#ifdef RD_WEAPON_TARGETS
    // An automatic shot may already have a native lock before the first
    // reverse scan. Check that very same object without sampling its position.
    bool native_lock(const Record& r,Target& out){
        if(r.config->ballistic || r.target==none || field<unsigned>(r.guided,0x1c)!=r.target)return false;
        rd::missile::RetargetState lock{};
        lock.target=r.target;lock.identity=r.target_identity;
        const auto unit=rd::missile::targeting::bound_target(lock,r.team,field<void*>(r.guided,0x14));
        if(rd::missile::binding_loss(lock,unit))return false;
        const auto kind=category(reinterpret_cast<void*>(unit.identity));
        if(kind>=3)return false;
        out={r.target,kind,unit.identity,r.last,0};
        return true;
    }
#endif
    bool assignable(const Record& r,Target& t){
#ifdef RD_WEAPON_TARGETS
        // Ballistic releases use their own fall/steering model. A guided
        // anti-tank round must also support the actual unit channel (e.g.
        // airborne vs parked) and be able to reach the new point.
        if(!r.config->ballistic){
            auto* movement=field<void*>(r.guided,0xa8);
            const auto p=vector(field<Float3>(field<void*>(r.guided,0xb0),0x30));
            if(!reachable(p,t.position,field<float>(movement,0x1ac),field<float>(r.guided,0x44)))return false;
        }
        rd::missile::RetargetState lock{};
        lock.target=t.id;lock.identity=t.identity;
        const auto unit=rd::missile::targeting::bound_target(lock,r.team,field<void*>(r.guided,0x14),r.config->ballistic);
        if(rd::missile::binding_loss(lock,unit))return false;
#endif
        t.reserved=reservations(t,r);
        return t.reserved<r.config->limits[t.kind];
    }
    void search(Record& r){
        r.acquisition.last_tick=tick_;
        std::vector<Target> options;
        for(unsigned w=0;w<32;++w){const auto table=reinterpret_cast<void*>(0x2037d34+w*0x50);
            auto** entries=field<void**>(table);const unsigned n=field<unsigned>(table,4);if(!entries||n>65536)continue;
            for(unsigned i=0;i<n;++i){void* u=entries[i];if(!u||field<unsigned>(u)!=0x199440c||field<unsigned>(u,0x20)!=(w<<16|i))continue;
                Target target;if(!observe(w<<16|i,r.team,target))continue;
#ifdef RD_WEAPON_TARGETS
                // A released order can still have a stale allied sighting.
                if(!r.seeker.designated && target.id==r.seeker.target && target.identity==r.seeker.identity)continue;
#endif
                if(!in_sector(r.origin,r.forward,target.position,r.config->search_radius,r.config->search_cosine)
                   || !assignable(r,target))continue;
                options.push_back(target);}}
        const unsigned id=choose(r.origin,r.config->search_radius,r.config->limits,options,r.forward,r.config->search_cosine);
        if(id!=none){const auto it=std::find_if(options.begin(),options.end(),[&](const auto& t){return t.id==id;});
            r.target=id;r.target_identity=it->identity;r.last=it->position;r.reserved=true;}
        else if(r.target!=none){
            // An automatically assigned native target remains a fallback.
            // Explicit attacks have already bypassed this allocation pass.
            Target original;
#ifdef RD_WEAPON_TARGETS
            if(!r.config->ballistic){
                // Do not reapply launch constraints to an existing lock.
                // It still has to respect the allied reservation cap.
                if(native_lock(r,original) && reservations(original,r)<r.config->limits[original.kind]){
                    r.reserved=true;
                    r.seeker.last_seen=rd::missile::native::metres(floats(r.last));
                }else r.target=none;
            }else
#endif
            if(observe(r.target,r.team,original)&&original.identity==r.target_identity&&assignable(r,original))r.reserved=true;
            else r.target=none;
        }
        // A ground-point fallback is provisional. Retry once each simulation
        // tick until the first reservation. TGS never reopens this search.
        r.acquisition.sampled(tick_,r.reserved);
        const auto selected=std::find_if(options.begin(),options.end(),[&](const auto& t){return t.id==id;});
        if(log)log("datalink: assign munition=%08x tick=%u target=%08x reserved=%u fallback=%u candidates=%u prior=%u kind=%u",r.entity,tick_,r.target,r.reserved?1u:0u,id==none?1u:0u,static_cast<unsigned>(options.size()),selected!=options.end()?selected->reserved:0,selected!=options.end()?selected->kind:3);
    }
#ifdef RD_WEAPON_TARGETS
    void try_tgs(Record& r){
        auto& state=r.seeker;
        if(!r.acquisition.can_reselect(state.enabled,state.spent) || state.target==none || r.tgs_tick==tick_)return;
        r.tgs_tick=tick_;
        if(!r.config->ballistic && !rd::missile::native::active_guidance(r.guided)){
            r.approaching=false;
            return;
        }
        const auto origin=field<Float3>(field<void*>(r.guided,0xb0),0x30);
        const auto forward=field<Float3>(field<void*>(r.guided,0xa8),0x1a0);
        const rd::missile::SearchWindow window{rd::missile::native::metres(origin),{forward.x,forward.y,forward.z}};
        std::vector<rd::missile::TargetCandidate> options;
        if(rd::missile::search_overlap(state.last_seen,window))
            rd::missile::targeting::candidates(r.entity,r.team,field<void*>(r.guided,0x14),origin,state.last_seen,window,options);
        // Keep LINK's class and allied reservation rules on top of the
        // existing TGS eligibility check. A failed choice also spends TGS.
        auto available=[&](const auto& c,Target& t){
            return c.id!=state.target && observe(c.id,r.team,t) && t.identity==c.identity && assignable(r,t);
        };
        for(auto& c:options){Target t;c.legal=c.legal && available(c,t);}
        const bool any=std::any_of(options.begin(),options.end(),[](const auto& c){return c.legal;});
        if(rd::missile::wait_for_search(state.last_seen,window,any)){
            if(!r.approaching && log)log("datalink: approach munition=%08x tick=%u old=%08x distance_m=%.1f",
                r.entity,tick_,state.target,rd::missile::length(state.last_seen-window.missile));
            r.approaching=true;
            return;
        }
        r.approaching=false;
        const auto choice=rd::missile::choose_replacement(state,options,window);
        const auto found=std::find_if(options.begin(),options.end(),[&](const auto& c){return c.id==choice.id;});
        Target t;
        if(found!=options.end() && available(*found,t)){
            r.target=t.id;r.target_identity=t.identity;r.last=t.position;r.reserved=true;
        }
        if(log)log("datalink: TGS munition=%08x old=%08x new=%08x reserved=%u",r.entity,state.target,r.target,r.reserved?1u:0u);
    }
#endif
    void target(Record& r){
        const unsigned previous=r.target;
        bool valid=true;
#ifdef RD_WEAPON_TARGETS
        if(r.reserved && r.target!=none){
            r.seeker.target=r.target;r.seeker.identity=r.target_identity;
            const auto unit=rd::missile::targeting::bound_target(r.seeker,r.team,field<void*>(r.guided,0x14),
                                                               r.config->ballistic && !r.seeker.designated);
            const auto* reason=rd::missile::binding_loss(r.seeker,unit);
            valid=!reason;
            if(!valid){
                if(log)log("datalink: invalid tick=%u munition=%08x target=%08x manual=%u reason=%s",
                           tick_,r.entity,r.target,unsigned(r.seeker.designated),reason);
                if(rd::missile::release_invalid(r.seeker,unit))
                    r.acquisition.release_order(tick_,r.registered,r.seeker.enabled);
            }
        }
#endif
        // Wait for the first native reverse scan, including the very first
        // bomb of a pass. Otherwise it can never use its own newly born eye.
        if(r.acquisition.due(r.registered,tick_))search(r);
        Target t;
#ifdef RD_WEAPON_TARGETS
        // A helicopter may take off between launch and the first scan. Check
        // the inherited UID before reading even a visible unit's position.
        const bool provisional=provisional_lock(r.registered,r.reserved,r.config->ballistic,r.target);
        if(provisional)valid=native_lock(r,t);
#endif
        const bool visible=valid && r.target!=none && observe(r.target,r.team,t) && t.identity==r.target_identity;
#ifdef RD_WEAPON_TARGETS
        const auto status=contact(r.reserved || provisional,valid,visible);
        if(r.reserved && valid && r.hidden==visible && log)
            log("datalink: retained tick=%u munition=%08x target=%08x visible=%u manual=%u",
                tick_,r.entity,r.target,unsigned(visible),unsigned(r.seeker.designated));
        r.hidden=status==Contact::Hold;
#else
        const auto status=visible?Contact::Sample:Contact::Release;
#endif
        if(status==Contact::Sample){
            r.last=t.position;
#ifdef RD_WEAPON_TARGETS
            if(r.reserved && r.seeker.enabled && !r.seeker.spent){
                r.seeker.target=t.id;r.seeker.identity=t.identity;
                r.seeker.last_seen=rd::missile::native::metres(floats(t.position));
                rd::missile::TargetCandidate current;
                if(rd::missile::targeting::observe(t.id,r.team,current))rd::missile::track_visible(r.seeker,current);
            }
#endif
        }else if(r.target!=none && status==Contact::Release){
            if(log)log("datalink: target lost munition=%08x target=%08x last=%.1f,%.1f,%.1f",r.entity,r.target,r.last.x,r.last.y,r.last.z);
            r.target=none;r.reserved=false;
#ifdef RD_WEAPON_TARGETS
            // A provisional lock has never occupied a LINK slot. Leave
            // the first allocation and its later TGS attempt available.
            if(!provisional)try_tgs(r);
#endif
        }
#ifdef RD_WEAPON_TARGETS
        if(r.approaching){
            if(r.tgs_tick!=tick_)try_tgs(r);
            if(r.approaching){
                rd::missile::native::guide_to_last(r.guided,r.seeker.last_seen);
                return;
            }
        }
#endif
        // Only bombs are simulated as coordinate targets. Retain the native
        // ATGM target, velocity and hit state between LINK changes.
        const auto action=refresh_action(r.config->ballistic,field<unsigned>(r.guided,0x1c),r.target,previous);
        if(action==Refresh::Native)return;
        if(action==Refresh::Bind){
            put(r.guided,0x1c,r.target);put(r.guided,0x24,none);
            using AimHeight=float (__cdecl*)(unsigned);
            using Special=bool (__cdecl*)(const unsigned*);
            put(r.guided,0x58,at<AimHeight>(0xB9CBB0)(r.target));
            put(r.guided,0x40,static_cast<unsigned char>(!at<Special>(0xB9DAF0)(&r.target)));
            return;
        }
        // On loss, clear the stale UID once before retail target maintenance.
        put(r.guided,0x1c,none);put(r.guided,0x24,none);put(r.guided,0x28,floats(r.last));put(r.guided,0x34,Float3{});
        void* movement=field<void*>(r.guided,0xa8);put(movement,0x188,floats(r.last));put(movement,0x194,Float3{});
    }
    bool prepare(Record& r,void* movement){
        void* position=field<void*>(r.guided,0xb0);const Vec p=vector(field<Float3>(position,0x30));
        if(r.planned==tick_&&std::hypot(p.x-r.start.x,p.y-r.start.y)<.01&&std::abs(p.z-r.start.z)<.01)return true;
        target(r);Float3 ground=floats(r.last);if(!project_ground(ground))return false;
        const float gravity=field<float>(reinterpret_cast<void*>(0x19ba9e0));
        const double cap=field<float>(movement,0x130),accel=field<float>(movement,0x1c8),turn=field<float>(movement,0x1d4);
        if(!finite(p)||!finite(r.velocity)||!finite(r.last)||!std::isfinite(gravity)||gravity<=0||!std::isfinite(cap)||cap<=0||!std::isfinite(accel)||accel<0||!std::isfinite(turn)||turn<=0)return false;
        // A helicopter's aim point is airborne: plan horizontal arrival at its
        // last visible altitude, while retaining the same native gravity.
        r.start=p;r.segment=advance(p,r.velocity,r.last,std::max<double>(ground.z,r.last.z),cap,accel,turn,gravity);r.planned=tick_;
        return finite(r.segment.position)&&finite(r.segment.velocity);
    }
public:
    using Log=void (__cdecl*)(const char*,...);Log log=nullptr;
#ifndef RD_NATIVE_LINK_TRAIL
    std::vector<rd::fpv::live::LinkView> trails() const {
        std::vector<rd::fpv::live::LinkView> out;
        for(const auto& pair:records_){const auto& r=pair.second;
            // Cosmetics use only published simulation coordinates and the local
            // team's own ammunition; never reveal enemy trajectories through fog.
            if(!r.local_trail)continue;
            for(unsigned i=1;i<r.trail.size();++i)out.push_back({r.entity*16+i,r.entity,0,floats(r.trail[i-1]),floats(r.trail[i]),tick_});
        }
        return out;
    }
#endif
    void observers(void* lists){
        if(!clock()||!lists)return;
        // Retail D9F230 gathers only the team's gameplay-unit tree. Native
        // munitions live outside that tree, so explicitly append their UIDs to
        // this frame's reverse-scan inputs (never to the permanent unit tree).
        for(auto entry:mp::flight_order(records_,[](const Record& r){
            return std::make_tuple(r.born,r.config->ammunition,mp::location(r.origin),mp::location(r.last));
        })){
            auto* r=&entry->second;
            void* u=resolve(r->entity);
            if(!u || (r->identity && u!=r->identity) || !module(u,0x19aabfc)||!module(u,0x19b7044)||!module(u,0x19a1bb8))continue;
            r->identity=u;
            const unsigned team_index=field<unsigned>(r->team,0x5c);if(team_index>=25)continue;
#ifdef RD_WEAPON_TARGETS
            if(r->config==&air_link_profile && u==r->identity){
                const float m=rd::awacs::native::ratio(r->team);
                rd::awacs::native::scale_scanner(module(u,0x19a1bb8),m*m);
            }
#endif
            auto* list=static_cast<unsigned char*>(lists)+team_index*16;
            unsigned n=field<unsigned>(list,0xc),capacity=field<unsigned>(list);
            if(n>capacity||capacity>65536)continue;
            auto* values=field<unsigned*>(list,8);
            if(n&&!values)continue;
            // A UID already contributed by retail also completes registration.
            if(!n || std::find(values,values+n,r->entity)==values+n){
                if(n==capacity){using Grow=void (__thiscall*)(void*);at<Grow>(0x5808a0)(list);values=field<unsigned*>(list,8);}
                if(!values||field<unsigned>(list)<=n)continue;
                values[n]=r->entity;put(list,0xc,n+1);
            }
            if(!r->registered){r->registered=true;if(log)log("datalink: observer registered munition=%08x team=%u tick=%u",r->entity,team_index,tick_);}
        }
    }
    float sensor(void* scanner,const unsigned* target,float strength){
        if(!scanner||!target||!std::isfinite(strength)||strength<=0)return strength;
        const unsigned id=field<unsigned>(scanner,8);
        for(auto& pair:records_){
            auto& r=pair.second;
            if(r.entity!=id || (r.identity && resolve(id)!=r.identity))continue;
#ifdef RD_WEAPON_TARGETS
            if(r.config==&air_link_profile && !r.salvo.detects(r.guided,*target))return 0;
#endif
            if(!r.sensor_logged && log)log("datalink: native sensor munition=%08x target=%08x strength=%.1f",id,*target,strength);
            r.sensor_logged=true;
            break;
        }
        return strength;
    }
    void reset(){records_.clear();world_=nullptr;tick_=0;}
    void remember(void* guided){
        if(!clock()||!guided||field<unsigned>(guided)!=0x19b9e40||!ammunition(field<void*>(guided,0x14)))return;
        void* movement=field<void*>(guided,0xa8);void* position=field<void*>(guided,0xb0);
        if(!movement||!position||field<unsigned>(movement)!=0x19b9da4||field<unsigned>(position)!=0x19a1184)return;
        const auto previous=records_.find(movement);
        if(previous!=records_.end()){
            const auto& old=previous->second;
            if(old.guided==guided && old.entity==field<unsigned>(guided,8) &&
               (!old.identity || old.identity==resolve(old.entity)))return;
            records_.erase(previous);
        }
        Record r;r.guided=guided;r.entity=field<unsigned>(guided,8);r.source=field<unsigned>(guided,0x18);r.born=tick_;r.config=profile(field<void*>(guided,0x14));
#ifdef RD_WEAPON_TARGETS
        const auto* item=rd::weapon_targets::tags::find(rd::weapon_targets::data::ammo,r.config->ammunition);
        r.seeker.enabled=item && rd::weapon_targets::tags::has(item->tags,rd::weapon_targets::data::Tag::T_TGS);
#endif
        void* source=resolve(r.source);r.team=source?rd::awacs::native::team(source):nullptr;if(!r.team)return;
#ifndef RD_NATIVE_LINK_TRAIL
        r.local_trail=is_local_team(r.team);
#endif
        r.origin=vector(field<Float3>(position,0x30));r.last=vector(field<Float3>(guided,0x28));
#ifdef RD_WEAPON_TARGETS
        if(r.config==&air_link_profile){
            r.salvo.begin(guided);
            r.identity=resolve(r.entity);
            records_[movement]=r;
            if(log)log("air LINK: launch entity=%08x source=%08x tick=%u budget=%.1f point_order=%u",
                       r.entity,r.source,tick_,field<float>(guided,0x44),
                       r.salvo.state.phase==rd::salvo::Phase::Search?1u:0u);
            return;
        }
#endif
        r.target=field<unsigned>(guided,0x1c);Target original;
        bool keep_native=false;
#ifdef RD_WEAPON_TARGETS
        // Capture the actual fired-at member once. Its continuing validity
        // is independent of the source, selection, visibility and allied cap.
        auto* victim=resolve(r.target);
        if(!r.config->ballistic)r.target_identity=reinterpret_cast<std::uintptr_t>(victim);
        if(rd::missile::targeting::designated_shot(source,victim)){
            auto& lock=r.seeker;
            lock.target=r.target;
            lock.identity=reinterpret_cast<std::uintptr_t>(victim);
            lock.last_seen=rd::missile::native::metres(floats(r.last));
            lock.designated=true;
            if(!rd::missile::release_invalid(lock,rd::missile::targeting::bound_target(lock,r.team,field<void*>(guided,0x14)))){
                r.target_identity=lock.identity;
                r.acquisition.sampled(tick_,true);
                r.reserved=true; // visible to auto allocation, never capped itself
                if(log)log("datalink: designated munition=%08x target=%08x",r.entity,r.target);
            }else r.target=none;
        }
        if(provisional_lock(r.registered,r.reserved,r.config->ballistic,r.target)){
            keep_native=native_lock(r,original);
            if(!keep_native)r.target=none;
        }
#endif
        if(r.target!=none && observe(r.target,r.team,original)){
            r.target_identity=original.identity;r.last=original.position;
#ifdef RD_WEAPON_TARGETS
            rd::missile::TargetCandidate current;
            if(r.seeker.designated && rd::missile::targeting::observe(r.target,r.team,current))
                rd::missile::track_visible(r.seeker,current);
#endif
        }
        else if(!r.reserved && !keep_native)r.target=none;
        Float3 direction=field<Float3>(movement,0x1a0);const double length=std::hypot(direction.x,direction.y);
        if(length<.001||!finite(r.origin)||!finite(r.last))return;
        r.velocity=vector(field<Float3>(position,0x3c));
        r.forward={direction.x/length,direction.y/length,0};
        void* carrier_position=module(source,0x19a1184);
        const Vec carrier_velocity=carrier_position?vector(field<Float3>(carrier_position,0x3c)):Vec{};
        UnitPose carrier_pose;
        if(resolve_entity(r.source,carrier_pose,false))r.forward=vector(carrier_pose.hull_forward);
        if(r.config->ballistic){
            // Capture the actual horizontal velocity once per release, including
            // banked turns and acceleration. Never substitute nominal Maxspeed.
            if(r.config->inherit_carrier_velocity){
                if(!carrier_position||!finite(carrier_velocity))return;
                r.velocity={carrier_velocity.x,carrier_velocity.y,0};
            }else r.velocity={direction.x/length*r.config->initial_speed,direction.y/length*r.config->initial_speed,0};
            const float launch_speed=static_cast<float>(std::hypot(r.velocity.x,r.velocity.y));
            put(movement,0x1d8,launch_speed);put(movement,0x17c,floats(r.velocity));put(position,0x3c,floats(r.velocity));
        }
        void* entity=resolve(r.entity);
        r.identity=entity;
        records_[movement]=r;
        if(log)log("datalink: launch munition=%08x tick=%u source=%08x target=%08x speed=%.1f scanner=%p origin=%.1f,%.1f,%.1f aim=%.1f,%.1f,%.1f carrier_v=%.1f,%.1f forward=%.4f,%.4f",r.entity,tick_,r.source,r.target,std::hypot(r.velocity.x,r.velocity.y),entity?module(entity,0x19a1bb8):nullptr,r.origin.x,r.origin.y,r.origin.z,r.last.x,r.last.y,r.last.z,carrier_velocity.x,carrier_velocity.y,r.forward.x,r.forward.y);
    }
    void forget(void* guided){
        for(auto it=records_.begin();it!=records_.end();)if(it->second.guided==guided){
            if(log)log("datalink: removed munition=%08x tick=%u age=%u",it->second.entity,tick_,tick_-it->second.born);
            it=records_.erase(it);
        }else ++it;
    }
    // Retire reservations and observers even if destruction is deferred.
    void prune(){
        if(records_.empty()||!clock())return;
        for(auto it=records_.begin();it!=records_.end();){
            auto& r=it->second;
            void* u=resolve(r.entity);
            if(!r.identity && u)r.identity=u;
            if((u && u==r.identity && field<unsigned>(u)==0x199440c && field<unsigned char>(u,0x40))
               || tick_==r.born){++it;continue;}
            if(log)log("datalink: retired munition=%08x tick=%u",r.entity,tick_);
            it=records_.erase(it);
        }
    }
    Record* find(void* guided){if(!clock()||!guided)return nullptr;const auto it=records_.find(field<void*>(guided,0xa8));return it!=records_.end()&&it->second.guided==guided&&it->second.entity==field<unsigned>(guided,8)?&it->second:nullptr;}
    bool refresh(void* guided){
        auto* r=find(guided);if(!r)return false;
#ifdef RD_WEAPON_TARGETS
        if(r->config==&air_link_profile)return r->salvo.refresh(guided,r->team,log);
        if(!r->config->ballistic && !rd::missile::native::active_guidance(guided)){
            r->approaching=false;r->reserved=false;
            return false;
        }
#endif
        target(*r);
#ifdef RD_WEAPON_TARGETS
        if(r->approaching && !r->config->ballistic)return true;
#endif
        // Returning false calls the game's original target refresh exactly once.
        if(!r->config->ballistic)return false;
        put(field<void*>(guided,0xa8),0x160,1u);return true;
    }
    bool maintain(void* guided){auto* r=find(guided);if(!r)return false;
#ifdef RD_WEAPON_TARGETS
        if(r->config==&air_link_profile)return r->salvo.maintain(guided);
        if(r->approaching && !r->config->ballistic)return rd::missile::native::maintain_point(guided);
#endif
        if(!r->config->ballistic)return false;
        // Retail CED810 deliberately loses a coordinate-only target. The
        // datalink owns guidance, including its explicit last-position state.
        put(field<void*>(guided,0xa8),0x160,1u);return true;
    }
    bool collision(void* guided){using Original=bool (__thiscall*)(void*);auto* r=find(guided);if(!r)return at<Original>(0xCED210)(guided);
#ifdef RD_WEAPON_TARGETS
        if(r->config==&air_link_profile)return at<Original>(0xced210)(guided);
#endif
        if(!r->config->ballistic){
            const unsigned id=r->entity,age=tick_-r->born,selected=r->target;
            const bool contact=at<Original>(0xCED210)(guided);
            if(log && contact)log("datalink: ATGM contact munition=%08x tick=%u age=%u target=%08x",id,tick_,age,selected);
            return contact;
        }
        void* movement=field<void*>(guided,0xa8);if(!prepare(*r,movement))return at<Original>(0xCED210)(guided);
        void* position=field<void*>(guided,0xb0);const auto saved=field<Float3>(position,0x3c);
        const auto& p=r->segment.position;const auto& s=r->start;
        put(position,0x3c,floats({(p.x-s.x)/.2,(p.y-s.y)/.2,(p.z-s.z)/.2}));
        const bool hit=at<Original>(0xCED210)(guided);put(position,0x3c,saved);return hit;
    }
    bool motion(void* movement){if(!clock())return false;auto it=records_.find(movement);if(it==records_.end())return false;auto& r=it->second;
        if(!r.config->ballistic || (r.identity && resolve(r.entity)!=r.identity) || !prepare(r,movement))return false;
        const auto& p=r.segment.position;const auto& s=r.start;const auto& v=r.segment.velocity;
        const double speed=std::sqrt(v.x*v.x+v.y*v.y+v.z*v.z);if(speed<=0)return false;
        put(movement,0x164,floats(p));put(movement,0x170,floats({p.x-s.x,p.y-s.y,p.z-s.z}));put(movement,0x17c,floats(v));put(movement,0x1e8,floats(p));
        put(movement,0x1a0,floats({v.x/speed,v.y/speed,v.z/speed}));put(movement,0x1d8,static_cast<float>(speed));put(movement,0x1dc,0.0f);r.velocity=v;
#ifndef RD_NATIVE_LINK_TRAIL
        if(r.trail_tick!=tick_){
            if(r.trail.empty())r.trail.push_back(s);
            r.trail.push_back(p);if(r.trail.size()>10)r.trail.erase(r.trail.begin());r.trail_tick=tick_;
        }
#endif
#ifdef RD_DATALINK_TRACE
        if(log)log("datalink: step munition=%08x tick=%u target=%08x p=%.1f,%.1f,%.1f v=%.1f,%.1f,%.1f",r.entity,tick_,r.target,p.x,p.y,p.z,v.x,v.y,v.z);
#endif
        return true;
    }
};
}
