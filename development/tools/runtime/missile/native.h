#pragma once
#include "trajectory.h"
#include "../smoke_self/native_unit.h"
#include "missile_data.h"
#include "native_targeting.h"
#ifdef RD_WEAPON_TARGETS
#include "air_atgm_data.h"
#include "../weapon_targets/tag_index.h"
#endif
#include <map>

namespace rd::missile::native {
using namespace rd::smoke::native;
template<class T> inline void write(void* p,unsigned offset,const T& value) {
    std::memcpy(static_cast<std::uint8_t*>(p)+offset,&value,sizeof(value));
}
inline Vec3 metres(Float3 p) { return {p.x/kUnitsPerMetre,p.y/kUnitsPerMetre,p.z/kUnitsPerMetre}; }
inline Float3 units(Vec3 p) {
    return {static_cast<float>(p.x*kUnitsPerMetre),static_cast<float>(p.y*kUnitsPerMetre),
            static_cast<float>(p.z*kUnitsPerMetre)};
}
inline bool active_guidance(void* guided) {
    void* m=field<void*>(guided,0xa8);
    return m && rd::missile::active_guidance(field<unsigned>(m,0x160),
        field<unsigned char>(guided,0x4c)!=0,field<float>(m,0x1ac),field<float>(guided,0x44));
}
// Freeze only the known aim point. Do not follow a hidden target, change
// the shot roll or extend the original missile's flight budget.
inline void guide_to_last(void* guided,Vec3 last_seen) {
    void* m=field<void*>(guided,0xa8);
    const auto point=units(last_seen);
    write(guided,0x1c,no_target); write(guided,0x24,no_target);
    write(guided,0x28,point); write(guided,0x34,Float3{});
    write(m,0x188,point); write(m,0x194,Float3{});
}
// CED810 normally retires a round with no target ID. While heading for a
// point, preserve its activation threshold and surrender misses and expiry.
inline bool maintain_point(void* guided) {
    if(!active_guidance(guided))return false;
    void* m=field<void*>(guided,0xa8);
    if(!field<unsigned>(m,0x160)){
        const auto* config=field<const void*>(guided,4);
        if(!config)return false;
        if(field<float>(m,0x1ac)>=field<float>(config,0x18))write(m,0x160,1u);
    }
    return true;
}
inline bool aft_round(const void* ammo) {
#ifdef RD_WEAPON_TARGETS
    if(!ammo)return false;
    const auto* key=static_cast<const unsigned char*>(ammo)+0xc;
    return rd::weapon_targets::data::matches(key,rd::weapon_targets::data::aft_hj10_primary) ||
           rd::weapon_targets::data::matches(key,rd::weapon_targets::data::aft_hj10_he);
#else
    (void)ammo;
    return false;
#endif
}
// Both HJ-10 families use a terminal top-attack profile, with separate ammo.
inline bool scv_round(const void* ammo) {
#ifdef RD_WEAPON_TARGETS
    if(!ammo)return false;
    const auto* key=static_cast<const unsigned char*>(ammo)+0xc;
    return aft_round(ammo) || rd::weapon_targets::data::matches(key,rd::weapon_targets::data::scv_hj10_primary) ||
           rd::weapon_targets::data::matches(key,rd::weapon_targets::data::scv_hj10_he);
#else
    (void)ammo;
    return false;
#endif
}
inline bool air_round(const void* ammo,bool roof=false) {
#ifdef RD_WEAPON_TARGETS
    if(ammo)for(const auto& pair:rd::weapon_targets::data::air_atgm)
        if(rd::weapon_targets::data::matches(static_cast<const unsigned char*>(ammo)+0xc,
                roof ? pair.roof : pair.direct))return true;
#else
    (void)ammo; (void)roof;
#endif
    return false;
}
inline bool ammunition(const void* ammo) {
    if(air_round(ammo))return true;
    if(scv_round(ammo))return true;
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_ammo_guid.data(),16));
}
inline bool top_ammunition(const void* ammo) {
    if(air_round(ammo,true))return true;
#ifdef RD_WEAPON_TARGETS
    if(ammo && rd::weapon_targets::data::matches(static_cast<const unsigned char*>(ammo)+0xc,
            rd::weapon_targets::data::aft_hj10_top))return true;
    if(ammo && rd::weapon_targets::data::matches(static_cast<const unsigned char*>(ammo)+0xc,
            rd::weapon_targets::data::scv_hj10_top))return true;
#endif
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::top_ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_top_ammo_guid.data(),16));
}
inline bool hj8_ammunition(const void* ammo) {
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_top_ammo_guid.data(),16));
}
inline const char* label(bool hj8) { return hj8 ? "hj8" : "hj9"; }
#ifdef RD_TIDES
inline bool terminal_search(void* guided,bool& linked) {
    namespace wt=rd::weapon_targets;
    auto* ammo=field<void*>(guided,0x14);
    if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return false;
    const auto* row=wt::tags::find(wt::data::ammo,field<wt::data::Guid>(ammo,12));
    if(!row)return false;
    linked=wt::tags::has(row->tags,wt::data::Tag::T_DATALINK);
    if(wt::tags::has(row->tags,wt::data::Tag::T_TGS))return true;
    for(const auto& pair:wt::data::shared_tgs)if(row->guid==pair.ammo) {
        auto* launcher=targeting::resolve(field<unsigned>(guided,0x18));
        auto* desc=launcher?field<const unsigned char*>(launcher,0x28):nullptr;
        if(desc && wt::data::matches(desc+12,pair.unit))return true;
    }
    return false;
}
#endif
struct Record {
    void* guided=nullptr;
    unsigned entity=~0u;
    Flight flight{};
    Flight next{};
    Step segment{};
    Vec3 start{};
    bool pending=false;
    bool hj8=false;
    unsigned plan_tick=0;
    RetargetState seeker{};
    const void* viewer=nullptr;
    unsigned active_mode=0;
    bool guidance_lost=false;
    bool native_flight=false;
    bool autonomous=false,hidden=false,approaching=false;
};
class Manager {
    std::map<void*,Record> records_;
    void* world_=nullptr;
    unsigned last_tick_=0;
public:
    using Log=void (__cdecl*)(const char*,...);
    Log log=nullptr;
    void reset() { records_.clear(); world_=nullptr; last_tick_=0; }
    bool clock(unsigned& tick) {
        void* world=global(0x201D31C);
        if (!world || !global(0x201D318)) { reset(); return false; }
        tick=field<unsigned>(world,0x2bc);
        if (world!=world_ || tick<last_tick_) { reset(); world_=world; }
        last_tick_=tick;
        return true;
    }
    // CEDD10 receives the retail shot rule after CF3140 has bound source and
    // target UIDs. +a8/+b0 are the linked movement/Position modules. Register
    // only our cloned ammunition; no guesses based on shared missile meshes.
    void remember(void* guided) {
        unsigned tick=0;
        if (!clock(tick) || !guided || field<unsigned>(guided)!=0x19b9e40) return;
        auto* ammo=field<void*>(guided,0x14);
        const bool custom=ammunition(ammo);
        bool linked=false;
#ifdef RD_TIDES
        const bool terminal=terminal_search(guided,linked);
#else
        const bool terminal=false;
#endif
        if(!custom && !terminal)return;
        const bool hj8=hj8_ammunition(field<void*>(guided,0x14));
        const auto reject=[&](const char* reason){
            if(log)log("mp-event: tick=%u guided %s reject=%s",tick,label(hj8),reason);
        };
        void* movement=field<void*>(guided,0xa8);
        void* position=field<void*>(guided,0xb0);
        if (!movement || !position || field<unsigned>(movement)!=0x19b9da4
            || field<unsigned>(position)!=0x19a1184) return reject("module");
        const auto start=metres(field<Float3>(position,0x30));
        const auto target=metres(field<Float3>(guided,0x28));
        const auto maximum=field<float>(movement,0x130)/kUnitsPerMetre;
        const auto acceleration=field<float>(movement,0x1c8)/kUnitsPerMetre;
        const auto speed=field<float>(movement,0x1d8)/kUnitsPerMetre;
        if (!finite(start)||!finite(target)||!std::isfinite(maximum)||maximum<=0
            ||!std::isfinite(acceleration)||acceleration<0||!std::isfinite(speed)||speed<0) return reject("motion");
        if(log && custom)log("mp-event: tick=%u guided %s accepted=1",tick,label(hj8));
        Record r;
        r.native_flight=!custom;
        // Same IsFireAndForget byte used by native guidance at CED8FC.
        // Capture shared-ammo authorization once, before a launcher can leave.
        r.autonomous=autonomous_lock(terminal,linked,field<unsigned char>(ammo,0xf7)!=0);
        r.guided=guided; r.entity=field<unsigned>(guided,8);
        r.active_mode=field<unsigned>(movement,0x160)<=1 ? field<unsigned>(movement,0x160) : 0;
        r.hj8=hj8_ammunition(field<void*>(guided,0x14));
        if(custom)r.flight=launch(start,target,speed,maximum,acceleration,r.hj8 ? hj8_config() : Config{});
        void* missile=targeting::resolve(r.entity);
        r.viewer=targeting::team(missile);
        r.seeker.target=field<unsigned>(guided,0x1c);
        void* original_target=targeting::resolve(r.seeker.target);
        r.seeker.enabled=!scv_round(field<void*>(guided,0x14)) && (terminal || !air_round(field<void*>(guided,0x14)))
            && r.viewer && original_target && field<unsigned>(original_target)==0x199440c;
        r.seeker.identity=reinterpret_cast<std::uintptr_t>(original_target);
        r.seeker.last_seen=target;
        if(r.seeker.enabled && !linked)
            r.seeker.designated=targeting::designated_shot(targeting::resolve(field<unsigned>(guided,0x18)),original_target);
        TargetCandidate first;
        if(r.seeker.enabled && targeting::observe(r.seeker.target,r.viewer,first)) track_visible(r.seeker,first);
        if(log && r.autonomous && r.seeker.enabled)
            log("tgs: bound tick=%u missile=%08x ammo=%08x source=%08x target=%08x",
                tick,r.entity,field<unsigned>(ammo,12),field<unsigned>(guided,0x18),r.seeker.target);
        records_[movement]=r;
        if(!custom)return;
        if(log) log("%s: launch missile=%08x source=%08x target=%08x range=%.3f mode=%s speed=%.3f max=%.3f accel=%.3f climb_s=%.2f height_agl=%.1f dive=%s retarget=%u",
            label(r.hj8),r.entity,field<unsigned>(guided,0x18),field<unsigned>(guided,0x1c),horizontal(start,target),
            name(r.flight.phase),speed,maximum,acceleration,r.flight.config.climb_seconds,r.flight.config.height,
            r.hj8 ? "range<current-agl" : "range<300m",r.seeker.enabled?1u:0u);
    }
    void forget(void* guided) {
        for(auto it=records_.begin();it!=records_.end();) {
            if(it->second.guided==guided) it=records_.erase(it); else ++it;
        }
    }
    Record* find(void* movement) {
        unsigned tick=0;
        if(!clock(tick)) return nullptr;
        const auto it=records_.find(movement);
        if(it==records_.end()) return nullptr;
        auto& r=it->second;
        if(field<unsigned>(movement,8)!=r.entity || field<unsigned>(r.guided,8)!=r.entity
            || field<void*>(r.guided,0xa8)!=movement) { records_.erase(it); return nullptr; }
        return &r;
    }
    bool approaching(void* guided) {
        if(records_.empty() || !guided)return false;
        auto it=records_.find(field<void*>(guided,0xa8));
        if(it==records_.end())return false;
        const auto& r=it->second;
        return r.approaching && r.guided==guided && r.entity==field<unsigned>(guided,8);
    }
    bool refresh(void* guided) {
        // The initial handoff already wrote both coordinate fields. During
        // approach keep CEF6B0 from refreshing them against a former target.
        return approaching(guided) && active_guidance(guided);
    }
    bool maintain(void* guided) {
        return approaching(guided) && maintain_point(guided);
    }
    void drop_target(Record& r,const char* reason) {
        // CEF6B0 ran before this callback. Replace any unseen position it read
        // with our last visible sample before retail collision/guidance runs.
        guide_to_last(r.guided,r.seeker.last_seen);
        r.pending=false; r.seeker.enabled=false; r.guidance_lost=true; r.approaching=false;
        if(log) log("%s: retarget unavailable missile=%08x old=%08x reason=%s spent=%u; retail target-loss fallback",
            label(r.hj8),r.entity,r.seeker.target,reason,r.seeker.spent?1u:0u);
    }
    void retarget(Record& r,void* movement) {
        if(!r.seeker.enabled) return;
        const unsigned mode=field<unsigned>(movement,0x160);
        if(r.autonomous && !active_guidance(r.guided)){
            r.approaching=false;
            r.seeker.enabled=false;
            return;
        }
        if((mode!=0 && mode!=1 && mode!=5) || field<unsigned char>(r.guided,0x4c)) return;
        TargetCandidate current;
        const unsigned primary=field<unsigned>(r.guided,0x1c);
        if(!r.approaching && (r.autonomous || r.seeker.designated)) {
            const auto unit=targeting::bound_target(r.seeker,r.viewer,field<void*>(r.guided,0x14));
            const auto* reason=binding_loss(r.seeker,unit);
            if(!reason) {
                const bool visible=targeting::observe(r.seeker.target,r.viewer,current) && track_visible(r.seeker,current);
                const bool hidden=!visible;
                if(log && hidden!=r.hidden)
                    log("tgs: retained tick=%u missile=%08x target=%08x visible=%u spent=%u",
                        last_tick_,r.entity,r.seeker.target,unsigned(visible),unsigned(r.seeker.spent));
                r.hidden=hidden;
                if(mode<=1)r.active_mode=mode;
                // Leave primary/secondary UIDs, native miss and flight state
                // untouched. Only an actual replacement writes a binding.
                return;
            }
            release_invalid(r.seeker,unit);
            if(log)log("tgs: invalid tick=%u missile=%08x target=%08x reason=%s spent=%u",
                last_tick_,r.entity,r.seeker.target,reason,unsigned(r.seeker.spent));
        } else if(!r.approaching && primary==r.seeker.target
            && targeting::observe(r.seeker.target,r.viewer,current) && track_visible(r.seeker,current)) {
            if(mode<=1) r.active_mode=mode;
            return;
        }
        if(r.seeker.spent) { drop_target(r,"second-loss"); return; }
        void* position=field<void*>(r.guided,0xb0);
        const auto origin=field<Float3>(position,0x30);
        const auto forward=field<Float3>(movement,0x1a0);
        const SearchWindow window{metres(origin),{forward.x,forward.y,forward.z}};
        std::vector<TargetCandidate> options;
        if(!r.autonomous || search_overlap(r.seeker.last_seen,window))
            targeting::candidates(r.entity,r.viewer,field<void*>(r.guided,0x14),origin,
                                  r.seeker.last_seen,window,options,r.autonomous);
        // candidates() has already checked visibility, geometry and native
        // eligibility. The old UID is not an admissible replacement.
        if(r.autonomous && wait_for_search(r.seeker.last_seen,window,
            std::any_of(options.begin(),options.end(),[&](const auto& c){return c.id!=r.seeker.target;}))){
            if(!r.approaching){
                r.pending=false;
                r.approaching=true;
                guide_to_last(r.guided,r.seeker.last_seen);
                if(log)log("tgs: approach tick=%u missile=%08x old=%08x distance_m=%.1f",
                    last_tick_,r.entity,r.seeker.target,length(r.seeker.last_seen-window.missile));
            }
            return;
        }
        r.approaching=false;
        const auto choice=choose_replacement(r.seeker,options,window);
        if(choice.id==no_target) { drop_target(r,"no-legal-target-in-window"); return; }
        const auto found=std::find_if(options.begin(),options.end(),[&](const auto& c){return c.id==choice.id;});
        TargetCandidate selected;
        if(found==options.end() || !targeting::observe(choice.id,r.viewer,selected)
            || selected.identity!=found->identity) { drop_target(r,"candidate-expired"); return; }
        const unsigned old=r.seeker.target;
        const double distance=length(selected.position-r.seeker.last_seen);
        write(r.guided,0x1c,choice.id); write(r.guided,0x24,no_target);
        using AimHeight=float (__cdecl*)(unsigned);
        using Special=bool (__cdecl*)(const unsigned*);
        write(r.guided,0x58,at<AimHeight>(0xB9CBB0)(choice.id));
        write(r.guided,0x40,static_cast<unsigned char>(!at<Special>(0xB9DAF0)(&choice.id)));
        if(mode>1) write(movement,0x160,r.active_mode);
        r.pending=false;
        r.hidden=false;
        r.seeker.target=selected.id; r.seeker.identity=selected.identity;
        r.seeker.company=selected.company; r.seeker.company_identity=selected.company_identity;
        r.seeker.last_seen=selected.position;
        using Refresh=void (__thiscall*)(void*);
        at<Refresh>(0xCEF6B0)(r.guided);
        if(log) log("%s: retarget missile=%08x old=%08x new=%08x same_company=%u old_position_distance=%.3f missile_distance=%.3f spent=1",
            label(r.hj8),r.entity,old,choice.id,choice.same_company?1u:0u,distance,
            length(selected.position-window.missile));
    }
    bool prepare(Record& r,Vec3 start) {
        if(r.guidance_lost || r.flight.phase==Phase::Direct) return false;
        // A native collision sweep and its following movement event must use
        // exactly the same segment, independent of their scheduler ordering.
        // The target is refreshed by retail CEF6B0 before the collision call.
        if(r.pending && length(r.start-start)<.001 && last_tick_-r.plan_tick<=1) return true;
        r.pending=false;
        const auto target=metres(field<Float3>(r.guided,0x28));
        void* movement=field<void*>(r.guided,0xa8);
        const auto aim=metres(field<Float3>(movement,0x188));
        Flight next=r.flight;
        Step segment;
        const auto ground=[](double x,double y,double& z) {
            Float3 p=units({x,y,0});
            if(!project_ground(p)) return false;
            z=p.z/kUnitsPerMetre; return true;
        };
        if(!advance(next,start,target,aim,.2,ground,segment)) return false;
        r.start=start; r.next=next; r.segment=segment; r.pending=true; r.plan_tick=last_tick_;
        return true;
    }
    // Called at CF400E, after retail target refresh and before retail guidance.
    // CED210 sweeps Position+30 .. Position+30+velocity*0.2 against the target
    // and terrain, and CDE770 constructs damage with those actual endpoints.
    bool collision(void* guided) {
        using Original=bool (__thiscall*)(void*);
        void* movement=field<void*>(guided,0xa8);
        Record* r=find(movement);
        if(r && r->guided==guided && !scv_round(field<void*>(guided,0x14))) retarget(*r,movement);
        if(!r || r->guided!=guided || r->native_flight || field<unsigned>(movement,0x160)>1)
            return at<Original>(0xCED210)(guided);
        void* position=field<void*>(guided,0xb0);
        if(!prepare(*r,metres(field<Float3>(position,0x30))))
            return at<Original>(0xCED210)(guided);
        const auto before=field<Float3>(position,0x3c);
        write(position,0x3c,units(r->segment.velocity));
        const bool impacted=at<Original>(0xCED210)(guided);
        write(position,0x3c,before);
        if(impacted) {
            r->pending=false;
            if(log) log("%s: native contact missile=%08x phase=%s tick=%u",label(r->hj8),r->entity,name(r->next.phase),last_tick_);
        }
        return impacted;
    }
    // Qualify at the actual contact fraction, not the end of a proposed 200ms
    // segment that could finish climbing AFTER the missile has already hit.
    // An otherwise identical ammo descriptor preserves eligibility in delayed
    // native damage records, even after the flying missile has been destroyed.
    void contact(void* guided,const Float3* from,const Float3* impact,float fraction,
                 const unsigned* target,float radius,unsigned hit,unsigned flags,unsigned category=3) {
        using Original=void (__thiscall*)(void*,const Float3*,const Float3*,float,
                                          const unsigned*,float,unsigned,unsigned);
        void* before=field<void*>(guided,0x14);
        Record* r=find(field<void*>(guided,0xa8));
        const bool completed=r && r->guided==guided && ammunition(before)
            && completed_at_contact(r->flight,r->pending ? &r->segment : nullptr,
                                    .2*std::clamp(static_cast<double>(fraction),0.0,1.0));
        void* tagged=nullptr;
#ifdef RD_WEAPON_TARGETS
        // LINK can select a different unit after launch. Resolve the current
        // game target before passing one, and only one, descriptor to damage.
        if(air_round(before)) {
            // Never give an aircraft round the HJ-9 warhead or a second target.
            // Only a completed climb can opt into its own delayed roof damage.
            if(completed && global(0x203A8D0)) {
                for(const auto& pair:rd::weapon_targets::data::air_atgm) {
                    if(!rd::weapon_targets::data::matches(static_cast<const unsigned char*>(before)+0xc,pair.direct))continue;
                    using Find=void* (__cdecl*)(const void*,int);
                    alignas(4) const auto key=pair.roof;
                    tagged=at<Find>(0xB59D70)(key.data(),0);
                    if(!tagged || field<unsigned>(tagged)!=field<unsigned>(before) ||
                       !rd::weapon_targets::data::matches(static_cast<const unsigned char*>(tagged)+0xc,key))
                        tagged=nullptr;
                    break;
                }
            }
            if(log)log("air-atgm: contact completed=%u roof=%u",unsigned(completed),unsigned(tagged!=nullptr));
        }else if(scv_round(before) && global(0x203A8D0)) {
            const bool aft=aft_round(before);
            const auto* guid=static_cast<const unsigned char*>(before)+0xc;
            const bool fallback_he=rd::weapon_targets::data::matches(guid,aft ?
                rd::weapon_targets::data::aft_hj10_he : rd::weapon_targets::data::scv_hj10_he);
            const bool he=category==2 || (category>=3 && fallback_he);
            const auto& key=aft ? (he ? rd::weapon_targets::data::aft_hj10_he :
                completed ? rd::weapon_targets::data::aft_hj10_top : rd::weapon_targets::data::aft_hj10_primary)
                : (he ? rd::weapon_targets::data::scv_hj10_he :
                completed ? rd::weapon_targets::data::scv_hj10_top : rd::weapon_targets::data::scv_hj10_primary);
            using Find=void* (__cdecl*)(const void*,int);
            tagged=at<Find>(0xB59D70)(key.data(),0);
            if(!tagged || field<unsigned>(tagged)!=field<unsigned>(before) ||
               !rd::weapon_targets::data::matches(static_cast<const unsigned char*>(tagged)+0xc,key))tagged=nullptr;
            if(log)log("scv: contact category=%u completed=%u selected=%u",category,completed?1u:0u,tagged?1u:0u);
        }else
#else
        (void)category;
#endif
        if(!scv_round(before) && completed && global(0x203A8D0)) {
            using Find=void* (__cdecl*)(const void*,int);
            alignas(4) const auto guid=r->hj8 ? data::hj8_top_ammo_guid : data::top_ammo_guid;
            tagged=at<Find>(0xB59D70)(guid.data(),0);
            if(!top_ammunition(tagged) || field<unsigned>(tagged)!=field<unsigned>(before)) tagged=nullptr;
        }
        if(tagged) write(guided,0x14,tagged);
        if(r && log) log("%s: contact armor missile=%08x full_climb=%u force_top=%u fraction=%.5f completed_after=%.5f",
            label(r->hj8),r->entity,completed?1u:0u,tagged?1u:0u,fraction,
            r->pending ? r->segment.climb_completed_after : -1.0);
        at<Original>(0xCDE770)(guided,from,impact,fraction,target,radius,hit,flags);
        // Contact retires the missile. Keep the provenance on its spent module
        // if it remains alive, and never write through it after native cleanup.
    }
    // Replaces only CF2C96 -> CEE580, the active guided kinematics call. The
    // rest of CF2BA0 still publishes retail type-3/mask-7 movement/rotation.
    bool motion(void* movement) {
        Record* r=find(movement);
        if(!r || r->native_flight || field<unsigned>(movement,0x160)>1) return false;
        const auto start=metres(field<Float3>(movement,0x4c));
        if(!prepare(*r,start)) return false;
        const auto phase=r->flight.phase;
        const auto& s=r->segment;
        write(movement,0x164,units(s.position));
        write(movement,0x170,units(s.position-start));
        write(movement,0x17c,units(s.velocity));
        write(movement,0x1e8,units(s.position));
        const Float3 direction{static_cast<float>(s.direction.x),static_cast<float>(s.direction.y),
                               static_cast<float>(s.direction.z)};
        write(movement,0x1a0,direction);
        write(movement,0x1d8,static_cast<float>(s.speed*kUnitsPerMetre));
        write(movement,0x1dc,0.0f);
        r->flight=r->next; r->pending=false;
        if(log && phase!=r->flight.phase) log("%s: phase missile=%08x tick=%u %s->%s range=%.3f z=%.3f max=%.3f accel=%.3f",
            label(r->hj8),r->entity,last_tick_,name(phase),name(r->flight.phase),
            horizontal(s.position,metres(field<Float3>(r->guided,0x28))),s.position.z,s.max_speed,s.max_acceleration);
        return true;
    }
};
} // namespace rd::missile::native
