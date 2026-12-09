#pragma once
#include "trajectory.h"
#include "../smoke_self/native_unit.h"
#include "missile_data.h"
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
inline bool ammunition(const void* ammo) {
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_ammo_guid.data(),16));
}
inline bool top_ammunition(const void* ammo) {
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::top_ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_top_ammo_guid.data(),16));
}
inline bool hj8_ammunition(const void* ammo) {
    return ammo && (!std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_ammo_guid.data(),16)
        || !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,data::hj8_top_ammo_guid.data(),16));
}
inline const char* label(bool hj8) { return hj8 ? "hj8" : "hj9"; }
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
        if (!clock(tick) || !guided || field<unsigned>(guided)!=0x19b9e40
            || !ammunition(field<void*>(guided,0x14))) return;
        void* movement=field<void*>(guided,0xa8);
        void* position=field<void*>(guided,0xb0);
        if (!movement || !position || field<unsigned>(movement)!=0x19b9da4
            || field<unsigned>(position)!=0x19a1184) return;
        const auto start=metres(field<Float3>(position,0x30));
        const auto target=metres(field<Float3>(guided,0x28));
        const auto maximum=field<float>(movement,0x130)/kUnitsPerMetre;
        const auto acceleration=field<float>(movement,0x1c8)/kUnitsPerMetre;
        const auto speed=field<float>(movement,0x1d8)/kUnitsPerMetre;
        if (!finite(start)||!finite(target)||!std::isfinite(maximum)||maximum<=0
            ||!std::isfinite(acceleration)||acceleration<0||!std::isfinite(speed)||speed<0) return;
        Record r;
        r.guided=guided; r.entity=field<unsigned>(guided,8);
        r.hj8=hj8_ammunition(field<void*>(guided,0x14));
        r.flight=launch(start,target,speed,maximum,acceleration,r.hj8 ? hj8_config() : Config{});
        records_[movement]=r;
        if(log) log("%s: launch missile=%08x source=%08x target=%08x range=%.3f mode=%s speed=%.3f max=%.3f accel=%.3f climb_s=%.2f height_agl=%.1f dive=%s",
            label(r.hj8),r.entity,field<unsigned>(guided,0x18),field<unsigned>(guided,0x1c),horizontal(start,target),
            name(r.flight.phase),speed,maximum,acceleration,r.flight.config.climb_seconds,r.flight.config.height,
            r.hj8 ? "range<current-agl" : "range<300m");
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
    bool prepare(Record& r,Vec3 start) {
        if(r.flight.phase==Phase::Direct) return false;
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
        if(!r || r->guided!=guided || field<unsigned>(movement,0x160)>1)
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
                 const unsigned* target,float radius,unsigned hit,unsigned flags) {
        using Original=void (__thiscall*)(void*,const Float3*,const Float3*,float,
                                          const unsigned*,float,unsigned,unsigned);
        void* before=field<void*>(guided,0x14);
        Record* r=find(field<void*>(guided,0xa8));
        const bool completed=r && r->guided==guided && ammunition(before)
            && completed_at_contact(r->flight,r->pending ? &r->segment : nullptr,
                                    .2*std::clamp(static_cast<double>(fraction),0.0,1.0));
        void* tagged=nullptr;
        if(completed && global(0x203A8D0)) {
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
        if(!r || field<unsigned>(movement,0x160)>1) return false;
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
