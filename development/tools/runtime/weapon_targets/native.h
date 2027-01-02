#pragma once
#include "../multiplayer/protocol.h"
#include "guided_damage.h"
#include "vertical.h"
#include "vls_maneuver.h"
#include "heat_contact.h"
#include "../fpv/native_factory.h"
#include "../awacs/native.h"
#include <map>
#include <set>
namespace rd::weapon_targets::native {
using namespace rd::smoke::native;
inline const data::Target* target_profile(void* unit) {
    if(!unit||field<unsigned>(unit)!=0x199440c)return nullptr;
    const void* d=field<void*>(unit,0x28);if(!d)return nullptr;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(d)+0xc,16);
    return tags::find(data::targets,guid);
}
inline bool aps_ammunition(void* ammo) {
    return ammo&&field<unsigned>(ammo)==0x19b00ac&&
           !std::memcmp(static_cast<const unsigned char*>(ammo)+0xc,data::aps_ammo.data(),16);
}
inline void* resolve(unsigned id) {
    if(id==~0u)return nullptr;
    using Get=void* (__thiscall*)(const unsigned*);
    void* u=at<Get>(0xb00690)(&id);return u&&field<unsigned>(u,0x20)==id?u:nullptr;
}
inline void publish_motion(void* p,const Float3& value,const std::array<float,4>& rotation,const Float3& velocity) {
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
        at<Send>(0x9782e0)(writer,event.data());const unsigned type=3;
        std::memcpy(static_cast<unsigned char*>(p)+0xd0,&type,sizeof(type));
    }
}
inline bool play_attached_fx(void* u,const char* action="fx_propulsion_on") {
    void* app=rd::fpv::native::module_by_vtable(u,0x199599c);if(!app||!field<void*>(app,0x14)||field<unsigned>(app,0x1c)==~0u)return false;
    // Same action dispatch as CEA755, using the body's own propulsion action.
    // No TCosmeticLaunchActionDesc (which requires the absent dead property).
    unsigned key=0;using Key=void* (__thiscall*)(void*,const char*);
    using Init=void* (__thiscall*)(void*);using Play=void (__thiscall*)(void*,const void*,const void*);
    using Destroy=void (__thiscall*)(void*);
    // ActionId elements are registry-index names (4E8800), NOT shared
    // string pointers (4E6B00, used for map path styles). Mixing them
    // crashes the render-side ActionId comparison in 4FDEB0/4FE070.
    at<Key>(0x4e8800)(&key,action);
    const std::array<unsigned,5> names{key,0,0,0,1};
    alignas(4) std::array<unsigned char,0x18> args{};at<Init>(0x148aee0)(args.data());
    at<Play>(0xa73970)(app,names.data(),args.data());
    at<Destroy>(0x662680)(args.data());return true;
}
inline void* spawn_owned(const void* team,const data::Guid& guid,const Float3& position,unsigned source,Float3 forward={1,0,0}) {
    if(!team||field<unsigned>(team)!=kTeamVtable)return nullptr;
    void* descriptor=rd::fpv::native::find_descriptor(guid,0x19a8cc8);if(!descriptor)return nullptr;
    void* owner=resolve(source);
    void* link=owner?rd::fpv::native::module_by_vtable(owner,0x199cb64):nullptr;
    if(!link||field<unsigned>(link,0x10)==~0u)return nullptr;
    detail::NativeProperties props(position);const unsigned team_entity=field<unsigned>(link,0x10);
    rd::fpv::native::add_property(props.list,3,-1,&team_entity,sizeof(team_entity));
    // Smoke kind=1 allocates a generic entity, absent from the unit registry
    // during Experience initialization. Kind=9 creates a real owned unit.
    detail::NativeParams params;UnitPose context{};context.team=team;context.hull_forward=forward;
    rd::fpv::native::fill_params(params,context,position,9);
    return at<Create>(kCreateUnit)(&params.params,&props.list,descriptor,1,0);
}
inline const data::Permission* permission(void* ammo) {
    if(!ammo||field<unsigned>(ammo)!=0x19b00ac)return nullptr;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(ammo)+0xc,16);
    return tags::find(data::permissions,guid);
}
inline bool live(void* unit) {
    return unit && field<unsigned>(unit)==0x199440c && field<unsigned char>(unit,0x40);
}
struct HeatCheck {bool tracked=false,core=false;float radius=0;};
inline HeatCheck heat_check(const void* ammo,const void* victim,const void* shot,unsigned type,float distance){
    if(type!=2 || !shot || !victim || !ammo || field<unsigned>(victim)!=0x199440c ||
       field<unsigned>(shot,4)!=field<unsigned>(victim,0x20))return {};
    const auto* a=ammunition(ammo);
    if(!a || a->kind!=unsigned(Kind::ATGM) || !tags::has(a->tags,data::Tag::T_HEAT))return {};
    auto* d=field<const unsigned char*>(victim,0x28);
    if(!d)return {};
    bool z100=data::matches(d+12,data::landing_loads[0]);
    if(!z100)for(const auto& cargo:data::cargo_catalog)
        if(data::matches(d+12,cargo.guid) && !std::strcmp(cargo.label,"ZTZ-100")){z100=true;break;}
    if(!z100)return {};
    const unsigned id=field<unsigned>(victim,0x20);
    const float radius=at<float (__thiscall*)(const void*,unsigned)>(0xc2c940)(ammo,type);
    HeatCheck result{true,false,radius};
    if(!heat::candidate(id,field<unsigned>(shot,4),field<unsigned>(shot,0x64),
                        field<float>(shot,0x60),distance,radius))return result;
    UnitPose pose{};
    if(!resolve_entity(id,pose,false) || pose.unit!=victim)return result;
    auto* owner=field<const void*>(shot,0xc);
    if(!owner || !at<bool (__thiscall*)(const void*,const void*)>(0xb7abf0)(owner,pose.team))return result;
    void* loc=rd::awacs::native::module(pose.unit,0x19a1184);
    if(!loc)return result;
    alignas(16) float matrix[16]{};
    at<float* (__thiscall*)(void*,float*)>(0xb50580)(loc,matrix);
    // Use the actual terminal sweep, never the extrapolated aim point.
    result.core=heat::z100_core(heat::local(matrix,field<Float3>(shot,0x14)),
                                heat::local(matrix,field<Float3>(shot,0x2c)));
    return result;
}
inline bool is_c625(const unsigned char* desc) {
    if(desc)for(const auto& guid:data::c625_units)if(data::matches(desc+0xc,guid))return true;
    return false;
}
#ifdef RD_CHI46
inline bool tel_pitch(void* turret,float dt,float goal,unsigned flags){
    using Elevate=bool (__thiscall*)(void*,float,float,unsigned);
    const auto elevate=at<Elevate>(0xdab1c0);
    void* unit=field<void*>(turret,0xb8);
    auto* desc=live(unit)?field<const unsigned char*>(unit,0x28):nullptr;
    if(desc)for(const auto& key:data::chi_tel)if(data::matches(desc+12,key)){
        void* location=rd::awacs::native::module(unit,0x19a1184);
        if(!location)break;
        const auto v=field<Float3>(location,0x3c);
        // The cosmetic yaw is locked; retain the native hydraulic slew and
        // pitch publication for tracking, recentering and idle updates alike.
        const bool moving=vertical::driving(v.x,v.y);
        const bool aligned=elevate(turret,dt,vertical::pitch(moving),flags);
        return !moving && aligned;
    }
    return elevate(turret,dt,goal,flags);
}
#endif
inline bool shared_yaw(void* turret,float dt,float goal,float hull) {
    using Turn=bool (__thiscall*)(void*,float,float,float);
    auto rotate=at<Turn>(0xdab9c0);
    void* u=field<void*>(turret,0xb8);
    auto* desc=live(u)?field<const unsigned char*>(u,0x28):nullptr;
    if(!is_c625(desc))return rotate(turret,dt,goal,hull);
    void* wm=rd::awacs::native::module(u,0x19bf3a8);
    auto** t=wm && field<unsigned>(wm,0x24)==3?field<void**>(wm,0x20):nullptr;
    if(!t || (turret!=t[0] && turret!=t[1]))return rotate(turret,dt,goal,hull);
    for(unsigned i=0;i<2;++i)
        if(!t[i] || field<unsigned>(t[i])!=0x19bef94 || field<void*>(t[i],0xb8)!=u)
            return rotate(turret,dt,goal,hull);
    const auto priority=[](void* m){
        return yaw_priority(field<unsigned char>(m,0xb4)!=0,field<void*>(m,0x80)!=nullptr,
                            field<unsigned>(m,0x120)!=~0u);
    };
    const unsigned driver=priority(t[1])>priority(t[0])?1u:0u;
    // The non-driving mount still needs a real alignment test. The native
    // routine subtracts hull delta from the previous yaw before slewing.
    // Apply that delta and the turn budget exactly once, on the driver.
    if(turret!=t[driver])return rotate(turret,0.f,goal,0.f);
    const bool aligned=rotate(turret,dt,goal,hull);
    void* follower=t[driver^1u];
    const float yaw=field<float>(turret,0x20c);
    std::memcpy(static_cast<unsigned char*>(follower)+0x20c,&yaw,sizeof(yaw));
    // Also publish tourelle1 when the AA slot is driving and the gun is idle.
    rotate(follower,0.f,yaw,0.f);
    return aligned;
}
inline unsigned company(void* unit) {
    void* m=rd::awacs::native::module(unit,0x19b2350);
    return m?field<unsigned>(m,0x10):~0u;
}
inline unsigned destination(void* unit) {
    void* m=rd::awacs::native::module(unit,0x19b9e40);
    return m?field<unsigned>(m,0x1c):~0u;
}
inline Decision policy(void* ammo,void* target,Kind k,const data::Permission* p) {
    const auto* t=target_profile(target);
    return decide(aps_ammunition(ammo),k,p?p->mask:0,t && tags::has(t->tags,data::Tag::T_DIRECT));
}
inline bool inside(void* source,void* target,const Float3* origin,const data::Target&,
                   const data::Permission& p) {
    if(!live(target))return false;
    void* location=rd::awacs::native::module(target,0x19a1184);
    if(!location)return false;
    Float3 fallback{};
    if(!origin && live(source)) {
        void* position=rd::awacs::native::module(source,0x19a1184);
        if(position){fallback=field<Float3>(position,0x30);origin=&fallback;}
    }
    if(!origin)return false;
    const auto xy=field<Float3>(location,0x30);
    return in_range(xy.x-origin->x,xy.y-origin->y,p.minimum,p.maximum);
}

// Only cache identities, never a target decision. Read current orders every
// time so another mount in the same simulation tick sees the latest claim.
inline thread_local bool probing=false;
inline unsigned (*special_destination)(void*)=nullptr;
inline unsigned incoming_target(void* u,Kind k){
    if(k==Kind::FPV)return rd::fpv::live::attack_target(u);
    const auto guided=destination(u);
    return guided!=~0u || !special_destination?guided:special_destination(u);
}
inline Rank unit_rank(void* u){
    data::Guid key{};
    const auto* desc=field<const unsigned char*>(u,0x28);
    if(!desc)return Rank::Unit;
    std::memcpy(key.data(),desc+0xc,key.size());
    return priority(Kind::Other,false,
        std::binary_search(data::helicopters.begin(),data::helicopters.end(),key),
        std::binary_search(data::planes.begin(),data::planes.end(),key));
}
inline Rank ranked(void* u,unsigned self){
    const auto k=tags::target_kind(target_profile(u));
    return k==Kind::Other?unit_rank(u):priority(k,incoming_target(u,k)==self);
}
class Assignments {
    struct Handle {
        unsigned id;
        void* identity;
        unsigned key=order_key(identity);
        void* get() const {
            void* u=resolve(id);
            return u==identity && live(u)?u:nullptr;
        }
    };
    unsigned sampled_=~0u;
    std::vector<Handle> incoming_,owners_,air_,surface_;
public:
    static unsigned order_key(void* u){
        auto* base=rd::awacs::native::module(u,0x19a1184);
        const auto* desc=field<void*>(u,0x28);
        unsigned key=base?mp::location(field<Float3>(base,0x30)):0;
        if(desc)for(unsigned off=12;off<28;off+=4)key=mp::mix(key,field<unsigned>(desc,off));
        return key;
    }
private:
    void collect(unsigned tick) {
        if(sampled_==tick)return;
        sampled_=tick;
        reservations_.clear();
        incoming_.clear();owners_.clear();air_.clear();surface_.clear();
        for(unsigned w=0;w<32;++w) {
            auto* table=reinterpret_cast<void*>(0x2037d34u+w*0x50u);
            auto** entries=field<void**>(table);
            const unsigned count=field<unsigned>(table,4);
            if(!entries || count>65536)continue;
            for(unsigned i=0;i<count;++i) {
                void* u=entries[i];
                const unsigned id=(w<<16)|i;
                if(!live(u)||field<unsigned>(u,0x20)!=id)continue;
                const auto k=tags::target_kind(target_profile(u));
                if(k!=Kind::Other && k!=Kind::ProtectedAPS)incoming_.push_back({id,u});
                if(k==Kind::Other && field<void*>(u,0x28) && rd::awacs::native::module(u,0x19b2350))
                    (unit_rank(u)==Rank::Unit?surface_:air_).push_back({id,u});
                if(rd::awacs::native::module(u,0x19bf3a8)||rd::awacs::native::module(u,0x19b9e40))
                    owners_.push_back({id,u});
            }
        }
        for(auto* list:{&incoming_,&owners_,&air_,&surface_})
            std::sort(list->begin(),list->end(),[](const Handle& a,const Handle& b){return a.key<b.key;});
    }
    struct Order {unsigned target;Claim mount;bool link;};
    std::vector<Order> orders_,reservations_;
    bool covered(unsigned target,Claim me) const {
        return std::any_of(orders_.begin(),orders_.end(),[&](const Order& o){
            return o.target==target && !me.same(o.mount);
        });
    }
    void observe(const void* viewer) {
        orders_.clear();
        for(const auto& o:reservations_){
            auto* u=resolve(o.mount.owner);
            if(live(u) && rd::awacs::native::allied(viewer,rd::awacs::native::team(u)))
                orders_.push_back(o);
        }
        for(const auto& h:owners_) {
            void* u=h.get();
            if(!u || !rd::awacs::native::allied(viewer,rd::awacs::native::team(u)))continue;
            const unsigned to=destination(u);
            if(to!=~0u)orders_.push_back({to,{h.id,~0u},false});
            void* wm=rd::awacs::native::module(u,0x19bf3a8);
            if(!wm)continue;
            void** mounts=field<void**>(wm,0x20);
            const unsigned n=field<unsigned>(wm,0x24);
            if(!mounts || n>64)continue;
            auto* d=field<const unsigned char*>(u,0x28);
            const bool link=is_c625(d);
            for(unsigned j=0;j<n;++j) {
                void* turret=mounts[j];
                if(!turret || field<void*>(turret,0xb8)!=u)continue;
                // The turret owns a native target snapshot at +C0, ID at +60.
                const unsigned id=field<unsigned>(turret,0x120);
                if(id!=~0u)orders_.push_back({id,{h.id,j,order_key(u)},link && j<2});
            }
        }
    }
public:
    void clear(){sampled_=~0u;incoming_.clear();owners_.clear();air_.clear();surface_.clear();orders_.clear();reservations_.clear();}
    // Called only for an automatic company choice. Probe the real turret
    // with a temporary target snapshot, so stock, arcs, LOS, weapon switches
    // and availability are checked before substituting the selected ID.
    unsigned prefer(unsigned tick,void* turret,void* source,void* proposed,unsigned index,bool fleet) {
        const auto self=field<unsigned>(source,0x20);
        unsigned best=field<unsigned>(proposed,0x20);
        Rank rank=ranked(proposed,self);
        if(!fleet && rank==Rank::OwnSEAD)return best;
        const auto* viewer=rd::awacs::native::team(source);
        void* pos=rd::awacs::native::module(source,0x19a1184);
        if(!pos || !viewer)return best;
        const auto here=field<Float3>(pos,0x30);
        const auto count=field<unsigned>(turret,0x24);
        auto* cursors=field<unsigned char*>(turret,0x20);
        if(!cursors || !count || count>64)return best;
        float range=0;
        unsigned mask=0;
        for(unsigned i=0;i<count;++i){
            void* ammo=at<void* (__thiscall*)(void*)>(0x629650)(cursors+i*0x70);
            if(!ammo || field<unsigned>(ammo)!=0x19b00ac)continue;
            if(const auto* p=permission(ammo)){
                mask|=p->mask;
                range=std::max(range,p->maximum);
            }
            for(unsigned offset:{0x6cu,0x74u,0x7cu,0x84u,0x8cu})
                range=std::max(range,field<float>(ammo,offset));
        }
        collect(tick);
        const Claim me{self,index};
        if(fleet && mask)observe(viewer);
        bool occupied=fleet && mask && covered(best,me);
        bool allocate=false;
#ifdef RD_TIDES
        const auto* desc=field<const unsigned char*>(source,0x28);
        allocate=fleet && mask && desc && std::any_of(std::begin(data::assigned_hulls),
            std::end(data::assigned_hulls),[&](const auto& key){return data::matches(desc+12,key);});
#endif
        if(!allocate && !occupied && rank==Rank::OwnSEAD)return best;
        const auto distance=[&](const Float3& xyz){
            const double x=xyz.x-here.x,y=xyz.y-here.y,z=xyz.z-here.z;
            return x*x+y*y+z*z;
        };
        const auto* initial=rd::awacs::native::module(proposed,0x19a1184);
        double nearest=initial?distance(field<Float3>(initial,0x30)):1.e30;
        bool intercept=allocate && tags::target_kind(target_profile(proposed))!=Kind::Other;
        using Enemy=bool (__thiscall*)(const void*,const void*);
        using Visible=bool (__thiscall*)(void*,const void*);
        const auto try_target=[&](const Handle& h,bool projectile){
            if(h.id==self || h.id==best)return;
            void* u=h.get();if(!u)return;
            void* p=rd::awacs::native::module(u,0x19a1184);if(!p)return;
            const auto xy=field<Float3>(p,0x30);
            if(!in_range(xy.x-here.x,xy.y-here.y,0,range))return;
            if(projectile){
                const auto k=tags::target_kind(target_profile(u));
                if(!(mask&(1u<<unsigned(k))))return;
            }
            const auto candidate=ranked(u,self);
            const bool taken=fleet && projectile && covered(h.id,me);
            if(intercept && projectile){
                if(!distribute(occupied,taken,nearest,distance(xy)))return;
            }else if(!prefer_candidate(rank,candidate,fleet,occupied,taken))return;
            const auto* team=rd::awacs::native::team(u);
            if(!team || !at<Enemy>(0xb7abf0)(team,viewer) || !at<Visible>(0xa737f0)(u,viewer))return;
            alignas(16) std::array<std::uint8_t,0x100> info{};
            at<void* (__thiscall*)(void*,const unsigned*)>(0xb4cfe0)(info.data(),&h.id);
            // D8B6C0 first boolean bypasses the distance check at DAEEAC.
            probing=true;
            void* ready=at<void* (__thiscall*)(void*,void*,bool,bool)>(0xd8b6c0)(turret,info.data(),false,false);
            probing=false;
            at<void (__thiscall*)(void*)>(0xb4d700)(info.data());
            if(ready){
                rank=candidate;best=h.id;occupied=taken;
                nearest=distance(xy);
                intercept=allocate && projectile;
            }
        };
        if(mask)for(const auto& h:incoming_){
            try_target(h,true);
            if(!allocate && rank==Rank::OwnSEAD && !occupied)break;
        }
        if(intercept)return best;
        if(rank>Rank::Helicopter)for(const auto& h:air_){
            try_target(h,false);
            if(rank<=Rank::Helicopter)break;
        }
        if(rank==Rank::Projectile)for(const auto& h:surface_){
            try_target(h,false);
            if(rank==Rank::Unit)break;
        }
        return best;
    }
    // The next turret may run before the native assignment becomes visible.
    void book(unsigned tick,unsigned id,unsigned index,unsigned target) {
        collect(tick);
        const Claim me{id,index};
        for(auto& o:reservations_)if(me.same(o.mount)){o.target=target;return;}
        reservations_.push_back({target,me,false});
    }
    template<class Eligible>
    unsigned alternative(unsigned tick,void* ammo,void* source,void* current,const Float3* origin,
                         const data::Permission& p,Eligible original) {
        if(!live(source)||!live(current))return ~0u;
        collect(tick);
        if(incoming_.empty())return ~0u;
        const void* viewer=rd::awacs::native::team(source);
        if(!viewer)return ~0u;
        observe(viewer);
        const Claim me{field<unsigned>(source,0x20),p.gun?0u:1u,order_key(source)};
        const unsigned id=field<unsigned>(current,0x20);
        const bool committed=std::any_of(orders_.begin(),orders_.end(),[&](const Order& o){
            return o.target==id && me.same(o.mount);
        });
        if(std::none_of(orders_.begin(),orders_.end(),[&](const Order& o){
            return o.target==id && me.yields_to(o.mount,committed,o.link);
        }))return ~0u;
        // Keep the existing choice if it is still legal and unclaimed.
        // Re-evaluate range, visibility, ownership and the native gate below.
        const auto held=std::find_if(orders_.begin(),orders_.end(),[&](const Order& o){
            return me.same(o.mount) && o.target!=id;
        });
        const unsigned preferred=held==orders_.end()?~0u:held->target;
        Rank ceiling=ranked(current,me.owner);
        unsigned best=~0u;
        for(unsigned pass=preferred==~0u?1u:0u;pass<2;++pass)for(const auto& h:incoming_) {
            if((h.id==preferred)!=(pass==0))continue;
            if(h.id==id || std::any_of(orders_.begin(),orders_.end(),[&](const Order& o){
                return o.target==h.id && !me.same(o.mount);
            }))continue;
            void* u=h.get();if(!u)continue;
            const void* team=rd::awacs::native::team(u);
            using Enemy=bool (__thiscall*)(const void*,const void*);
            using Visible=bool (__thiscall*)(void*,const void*);
            if(!team || !at<Enemy>(0xb7abf0)(team,viewer) || !at<Visible>(0xa737f0)(u,viewer))continue;
            const auto* t=target_profile(u);
            const Kind k=tags::target_kind(t);
            const auto rank=ranked(u,me.owner);
            if(rank>ceiling || (rank==ceiling && best!=~0u))continue;
            if(!t || policy(ammo,u,k,&p)==Decision::Deny ||
               !inside(source,u,origin,*t,p))continue;
            // Run the same EW/native gate as the original candidate. No orders,
            // targeting side effects or ammunition consumption during probing.
            alignas(16) std::array<std::uint8_t,0x100> snapshot{};
            using Init=void* (__thiscall*)(void*,const unsigned*);
            using Destroy=void (__thiscall*)(void*);
            at<Init>(0xb4cfe0)(snapshot.data(),&h.id);
            const bool allowed=original(u,snapshot.data());
            at<Destroy>(0xb4d700)(snapshot.data());
            if(allowed){
                best=h.id;
                ceiling=rank;
                if(rank==Rank::OwnSEAD)break;
            }
        }
        return best;
    }
};
class Manager {
    Assignments assignments_;
    struct Watch {
        void* source;
        unsigned slot,channel,seen;
        void* yielded=nullptr;
        unsigned when=0;
        Selection last{};
    };
    std::map<std::pair<unsigned,unsigned>,Watch> watched_;
    template<class Check> void recheck(Check check) {
        // Only revisit mounts seen in a recent automatic eligibility pass.
        // This runs on the simulation callback, never inside a target search.
        // Reassigning a turret immediately affects the next one's claims.
        // Resolve in the same order as the LINK priority rule, not entity ID.
        std::map<std::pair<unsigned,unsigned>,decltype(watched_)::iterator> pending;
        for(auto it=watched_.begin();it!=watched_.end();) {
            auto& w=it->second;
            void* source=resolve(it->first.first);
            if(tick_-w.seen>8 || source!=w.source || !live(source)) {
                it=watched_.erase(it);continue;
            }
            const auto key=std::make_pair(Assignments::order_key(source),w.slot);
            const auto inserted=pending.emplace(key,it);
            // Two indistinguishable sources retain their native orders.
            if(!inserted.second)inserted.first->second=watched_.end();
            ++it;
        }
        for(const auto& entry:pending){
            const auto it=entry.second;
            if(it==watched_.end())continue;
            auto& w=it->second;
            void* source=resolve(it->first.first);
            if(source!=w.source || !live(source))continue;
            void* wm=rd::awacs::native::module(source,0x19bf3a8);
            void* pos=rd::awacs::native::module(source,0x19a1184);
            if(!wm || !pos || field<unsigned>(wm,0x24)!=3)continue;
            auto** list=field<void**>(wm,0x20);
            void* turret=list?list[w.slot]:nullptr;
            if(!turret || field<unsigned>(turret)!=0x19bef94 || field<void*>(turret,0xb8)!=source)continue;
            const unsigned id=field<unsigned>(turret,0x120);
            void* current=resolve(id);
            if(!live(current) || !target_profile(current))continue;
            // A company order can leave the duplicate target on the idle
            // follower after it yielded. Only recover that exact auto order.
            void* active=field<void*>(turret,0x80);
            void* cursor=field<void*>(turret,0x20);
            if(!cursor || field<unsigned>(turret,0x24)!=1)continue;
            const bool released=!active && current==w.yielded && tick_-w.when<=2;
            if(!preemptible(field<unsigned char>(turret,0xb4)!=0,field<unsigned>(turret,0x84),
                            active==cursor,released))continue;
            void* mount=field<void*>(cursor,0x14);
            void* ammo=mount?field<void*>(mount,0xc):nullptr;
            const auto* p=permission(ammo);
            if(!p || !p->link || p->gun!=(w.slot==0))continue;
            const auto origin=field<Float3>(pos,0x30);
            const auto original=[&](void* unit,void* info){
                return check(ammo,source,unit,&origin,info,w.channel);
            };
            const auto other=assignments_.alternative(tick_,ammo,source,current,&origin,*p,original);
            if(other==~0u)continue;
            void* next=resolve(other);
            if(!live(next) || field<unsigned>(turret,0x120)!=id)continue;
            const unsigned serial=sequence(next);
            if(released && w.last.matches(other,next,serial))continue;
            // Set the native order on this turret alone. Do not write cursor
            // timers, reload progress, stock buckets or projectile targets.
            using Order=void (__thiscall*)(void*,void*,bool);
            at<Order>(0xd8f970)(turret,next,false);
            if(field<unsigned>(turret,0x120)==other)w.last={other,next,serial};
            if(log)log("weapon-targets: LINK preempt group=%s tick=%u unit=%08x from=%08x to=%08x actual=%08x idle=%u",
                p->group,tick_,field<unsigned>(source,0x20),id,other,field<unsigned>(turret,0x120),unsigned(released));
        }
    }
    struct Record {void* ammo=nullptr;unsigned sequence=0,entity=~0u;void* identity=nullptr;
        unsigned victim=~0u;Point start{},end{};unsigned born=0,due=0;double duration=0;bool damaged=false,lost=false,straight=false;
        bool artillery=false,bomb=false,playing=false;unsigned source=~0u;ClusterPair pair{};};
    // Applying simultaneous proxy moves/expiry in descriptor address order
    // would make the simulation depend on each client's heap layout.
    std::map<std::pair<data::Guid,unsigned>,Record> shots_;
    std::map<void*,unsigned> guided_bombs_;
#ifdef RD_CHI46
    struct Rise {
        unsigned id,step;
        Float3 launch;
        float speed;
#ifdef RD_LAND_VLS
        unsigned land_target=~0u;
        bool handed_off=false;
#endif
    };
    std::map<void*,Rise> rises_;
    template<typename T> static void store_rise(void* m,unsigned offset,const T& value){
        std::memcpy(static_cast<unsigned char*>(m)+offset,&value,sizeof(value));
    }
    void vertical_event(void* g,const char* event,unsigned contact){
        if(!g || field<unsigned>(g)!=0x19b9e40)return;
        auto* m=field<void*>(g,0xa8);
        if(!m)return;
        if(std::strcmp(event,"launch")){
            auto it=rises_.find(m);
            if(it!=rises_.end() && it->second.id==field<unsigned>(g,8)){
                if(log)log("mp-event: tick=%u vls %s id=%08x step=%u target=%08x contact=%08x",
                    tick_,event,it->second.id,it->second.step,field<unsigned>(g,0x1c),contact);
                rises_.erase(it);
            }
            return;
        }
        rises_.erase(m);
        auto* ammo=field<const unsigned char*>(g,0x14);
        if(!ammo || !clock())return;
        auto id=rd::spectrum::canonical(field<data::Guid>(ammo,12));
        const bool naval=id==data::chi_asm || id==data::yj18a;
#ifdef RD_LAND_VLS
        const auto* land=land_vls::profile(id);
        if(!naval && !land)return;
#else
        if(!naval)return;
#endif
        void* source=resolve(field<unsigned>(g,0x18));
        if(!live(source))return;
        const auto* desc=field<const unsigned char*>(source,0x28);
        auto* pos=field<void*>(g,0xb0);
        if(!desc || !pos || field<unsigned>(pos)!=0x19a1184 || field<unsigned>(m)!=0x19b9da4)return;
#ifdef RD_LAND_VLS
        if(land){
            const unsigned target=field<unsigned>(g,0x1c);
            if(!data::matches(desc+12,land->unit) || target==~0u ||
               (land->check_pitch && !land_vls::upright(field<Float3>(m,0x1a0))))return;
            const unsigned uid=field<unsigned>(g,8);
            rises_[m]={uid,0,field<Float3>(pos,0x30),field<float>(m,0x1d8),target};
            if(log)log("mp-event: tick=%u vls land-launch id=%08x target=%08x ammo=%08x",
                       tick_,uid,target,field<unsigned>(id.data()));
            return;
        }
#endif
        for(const auto& key:data::chi_vertical)if(data::matches(desc+12,key)){
            const Float3 start=field<Float3>(pos,0x30);
            rises_[m]={field<unsigned>(g,8),0,start,field<float>(m,0x1d8)};
            if(log)log("mp-event: tick=%u vls launch=%08x id=%08x target=%08x ammo=%s",
                tick_,mp::location(start),field<unsigned>(g,8),field<unsigned>(g,0x1c),
                id==data::yj18a?"YJ18A":"YJ82");
            return;
        }
    }
#endif
    unsigned sequence(void* unit) const {
        for(const auto& row:shots_)if(row.second.identity==unit && !row.second.lost)return row.second.sequence;
        return 0;
    }
    std::set<std::pair<const void*,unsigned>> observed_;
    void* world_=nullptr;unsigned tick_=0,pumped_=~0u;
    bool clock() {
        void* world=global(0x201d31c);if(!world||!global(0x201d318)){reset();return false;}
        const unsigned tick=field<unsigned>(world,0x2bc);
        if(world_!=world||tick<tick_){reset();world_=world;}tick_=tick;return true;
    }
    static void expire(Record& r) {
        void* unit=resolve(r.entity);
        if(unit==r.identity&&unit&&field<unsigned char>(unit,0x40)) {
            const unsigned reason=~0u;using Expire=void (__cdecl*)(const unsigned*,const unsigned*);
            at<Expire>(0xafeb30)(&r.entity,&reason);
        }
    }
public:
    using Log=void (__cdecl*)(const char*,...);Log log=nullptr;
    unsigned proxy_target(void* u) const {
        for(const auto& pair:shots_)if(pair.second.identity==u && !pair.second.lost)return pair.second.victim;
        return ~0u;
    }
    void prefer(void* coordinator,unsigned* choice,const unsigned* owner,unsigned slot){
        if(!choice || !owner || *choice==~0u || probing || !clock())return;
        void* source=resolve(*owner);
        void* proposed=resolve(*choice);
        if(!live(source)||!live(proposed))return;
        using Manual=bool (__thiscall*)(void*,const unsigned*);
        if(at<Manual>(0xd7cd00)(coordinator,choice))return;
        void* wm=rd::awacs::native::module(source,0x19bf3a8);
        if(!wm || field<unsigned>(wm,0x24)>64)return;
        auto** mounts=field<void**>(wm,0x20);
        if(!mounts)return;
        for(unsigned i=0;i<field<unsigned>(wm,0x24);++i){
            auto* t=mounts[i];
            if(!t || field<void*>(t,0xb8)!=source || field<unsigned>(t,0x150)!=slot)continue;
            if(field<unsigned char>(t,0xb4) || field<unsigned>(t,0x1ac)!=0 || field<unsigned>(t,0x84)>=3)return;
            const auto* desc=field<const unsigned char*>(source,0x28);
            const bool fleet=desc && std::any_of(std::begin(data::fleet_smoke),std::end(data::fleet_smoke),
                [&](const auto& key){return data::matches(desc+12,key);});
            const auto best=assignments_.prefer(tick_,t,source,proposed,i,fleet);
            if(best!=*choice && !at<Manual>(0xd7cd00)(coordinator,&best)){
                if(log && observed_.insert({t,300u}).second)
                    log("weapon-targets: priority unit=%08x slot=%u from=%08x to=%08x",*owner,slot,*choice,best);
                *choice=best;
            }
            if(fleet){
                void* chosen=resolve(*choice);
                if(live(chosen) && target_profile(chosen))assignments_.book(tick_,*owner,i,*choice);
            }
            return;
        }
    }
    // Only the native automatic company selection path passes through here.
    // Returning the held target lets the caller skip the destructive reset.
    template<class Check> void* company_choice(void* turret,void* proposed,Check check) {
        if(!live(proposed) || !target_profile(proposed) || !turret ||
           field<unsigned>(turret)!=0x19bef94 || field<unsigned char>(turret,0xb4) ||
           field<unsigned>(turret,0x24)!=1)return proposed;
        void* source=field<void*>(turret,0xb8);
        void* cursor=field<void*>(turret,0x20);
        void* mount=cursor?field<void*>(cursor,0x14):nullptr;
        void* ammo=mount?field<void*>(mount,0xc):nullptr;
        const auto* p=permission(ammo);
        if(!p || !p->link || !live(source) || !clock())return proposed;
        const unsigned uid=field<unsigned>(source,0x20);
        auto it=watched_.find({uid,p->gun?0u:1u});
        if(it==watched_.end() || it->second.source!=source || tick_-it->second.seen>8)return proposed;
        const unsigned channel=it->second.channel;
        void* pos=rd::awacs::native::module(source,0x19a1184);
        if(!pos)return proposed;
        const auto origin=field<Float3>(pos,0x30);
        const auto original=[&](void* u,void* info){return check(ammo,source,u,&origin,info,channel);};
        const unsigned other=assignments_.alternative(tick_,ammo,source,proposed,&origin,*p,original);
        void* next=resolve(other);
        if(!live(next))return proposed;
        const bool kept=field<unsigned>(turret,0x120)==other;
        // A company refresh during a burst may keep its already valid
        // selection, but must never initiate a LINK retarget mid-burst.
        if(!kept && field<unsigned>(turret,0x84)>=3)return proposed;
        if(log && (!kept || observed_.insert({ammo,201u}).second))
            log("weapon-targets: LINK company tick=%u unit=%08x proposed=%08x chosen=%08x keep=%u",
                tick_,uid,field<unsigned>(proposed,0x20),other,unsigned(kept));
        return next;
    }
#ifdef RD_CHI46
    template<class Original> void vertical_state(void* g,Original original){
        if(rises_.empty() || !g || !clock())return original(g);
        auto* m=field<void*>(g,0xa8);
        auto it=rises_.find(m);
        if(it==rises_.end() || it->second.id!=field<unsigned>(g,8))return original(g);
        auto* pos=field<void*>(g,0xb0);
        if(!pos || field<unsigned>(pos)!=0x19a1184)return original(g);
        const unsigned step=it->second.step,id=it->second.id,target=field<unsigned>(g,0x1c);
#ifdef RD_LAND_VLS
        if(it->second.land_target!=~0u){
            // Do not steer a lost or retargeted shot, or suppress a genuine
            // passed-target check once the launch turn has completed.
            if(it->second.handed_off || target!=it->second.land_target || field<unsigned char>(g,0x4c)){
                it->second.handed_off=true;
                return original(g);
            }
        }
#endif
        const auto p=field<Float3>(pos,0x30),aim=field<Float3>(g,0x28),forward=field<Float3>(pos,0x70);
        Float3 heading{};
        // CEDACA..CEDB0D tests the dot product against the pose that was
        // published last tick. Keep CED810's target and range checks intact.
        const bool guard=target!=~0u && field<unsigned>(m,0x160)<=1 &&
            vertical::launch_heading(step,p,aim,forward,heading);
        if(guard)store_rise(pos,0x70,heading);
        original(g);
        if(guard)store_rise(pos,0x70,forward);
        const unsigned mode=field<unsigned>(m,0x160);
        if(log && (guard || mode>1 || step==vertical::steps+1 || step==vertical::steps+4)){
            const float x=aim.x-p.x,y=aim.y-p.y;
            log("mp-event: tick=%u vls track id=%08x step=%u mode=%u guard=%u target=%08x range=%.1f z=%.1f",
                tick_,id,step,mode,unsigned(guard),field<unsigned>(g,0x1c),
                std::sqrt(x*x+y*y)/vertical::units,p.z/vertical::units);
        }
        if(mode>1)rises_.erase(m);
    }
#endif
    bool vertical_motion(void* m){
#ifdef RD_CHI46
        if(!m || rises_.empty() || !clock())return false;
        auto it=rises_.find(m);
        if(it==rises_.end())return false;
        auto& r=it->second;
        if(field<unsigned>(m,8)!=r.id || field<unsigned>(m,0x160)>1){
            if(log)log("mp-event: tick=%u vls stopped id=%08x step=%u mode=%u",tick_,r.id,r.step,field<unsigned>(m,0x160));
            rises_.erase(it);return false;
        }
#ifdef RD_LAND_VLS
        if(r.land_target!=~0u){
            const double fraction=land_vls::active_fraction(r.step++);
            if(r.handed_off || fraction==0.)return false;
            // Run the normal movement once, retaining acceleration, guidance,
            // aim error and range accounting. Only bend the initial departure.
            const auto vector=[](Float3 p){return rd::missile::Vec3{p.x,p.y,p.z};};
            const auto floats=[](rd::missile::Vec3 p){return Float3{float(p.x),float(p.y),float(p.z)};};
            const auto start=vector(field<Float3>(m,0x1e8));
            at<void (__thiscall*)(void*)>(0xCEE580)(m);
            const auto end=vector(field<Float3>(m,0x1e8));
            land_vls::Bend bend{};
            if(field<unsigned>(m,0x160)>1 ||
               !land_vls::bend(start,end,vector(field<Float3>(m,0x188)),fraction,bend)){
                r.handed_off=true;
                return true;
            }
            for(unsigned slot:{0x164u,0x170u,0x1e8u})
                store_rise(m,slot,floats(vector(field<Float3>(m,slot))+bend.offset));
            const auto before=vector(field<Float3>(m,0x1a0));
            const auto change=(bend.direction-before)*field<float>(m,0x1d8);
            store_rise(m,0x17c,floats(vector(field<Float3>(m,0x17c))+change));
            store_rise(m,0x1a0,floats(bend.direction));
            r.handed_off=bend.aligned;
            if(log)log("mp-event: tick=%u vls land-turn id=%08x step=%u fraction=%.2f aligned=%u",
                       tick_,r.id,r.step,fraction,unsigned(bend.aligned));
            return true;
        }
#endif
        if(r.step>vertical::steps){++r.step;return false;}
        const auto p=field<Float3>(m,0x4c);
        if(r.step==vertical::steps){
            // Route the original seeker towards its current aim point. Do not
            // change owner, target, damage, stock or the interception record.
            const auto q=field<Float3>(m,0x188);
            const float x=q.x-p.x,y=q.y-p.y,z=q.z-p.z;
            const float n=std::sqrt(x*x+y*y+z*z);
            if(n>1.f){
                const Float3 dir{x/n,y/n,z/n};
                store_rise(m,0x1a0,dir);
                const Float3 velocity{dir.x*r.speed,dir.y*r.speed,dir.z*r.speed};
                store_rise(m,0x17c,velocity);
            }
            store_rise(m,0x1d8,r.speed);
            ++r.step;
            if(log)log("mp-event: tick=%u vls turn=%08x id=%08x rise=%.1f range=%.1f",tick_,
                mp::location(p),r.id,(p.z-r.launch.z)/vertical::units,std::sqrt(x*x+y*y)/vertical::units);
            return false;
        }
        const Float3 q{r.launch.x,r.launch.y,vertical::height(r.launch.z,++r.step)};
        store_rise(m,0x164,q);
        store_rise(m,0x170,Float3{q.x-p.x,q.y-p.y,q.z-p.z});
        store_rise(m,0x17c,Float3{0,0,vertical::speed()});
        store_rise(m,0x1e8,q);
        store_rise(m,0x1a0,Float3{0,0,1});
        // Leave the retail scalar speed intact for its next acceleration calculation.
        return true;
#else
        (void)m;return false;
#endif
    }
    void guided_event(void* guided,const char* event,unsigned contact=~0u) {
#ifdef RD_CHI46
        vertical_event(guided,event,contact);
#else
        (void)contact;
#endif
        if(!log || !guided)return;
        if(!std::strcmp(event,"launch")) {
            if(!clock() || field<unsigned>(guided)!=0x19b9e40)return;
            const auto* a=ammunition(field<void*>(guided,0x14));
            if(!a || static_cast<Kind>(a->kind)!=Kind::GuidedBomb)return;
            guided_bombs_[guided]=field<unsigned>(guided,8);
        }
        auto it=guided_bombs_.find(guided);
        if(it==guided_bombs_.end())return;
        log("weapon-targets: guided bomb %s entity=%08x tick=%u",event,it->second,tick_);
        if(!std::strcmp(event,"destroy"))guided_bombs_.erase(it);
    }
    void damage(void* result,void* victim,const void* ammo,const void* shot,unsigned type) {
        if(!result || !live(victim) || !(field<float>(result,0xc)>0))return;
        // Ordinary helicopters have no projectile profile. Recheck before
        // the profile early return, even when the launcher has since left.
        const auto blocked=filter_atgm_damage(result,ammo,shot,type,field<unsigned>(victim,0x20),
            [victim](unsigned id){
                using Channel=unsigned (__cdecl*)(const unsigned*);
                return resolve(id)==victim ? at<Channel>(0xda5b90)(&id) : 0u;
            });
        if(blocked){
            if(log)log("weapon-targets: blocked ATGM direct damage tick=%u shot=%u ammo=%08x target=%08x channel=%u",
                       tick_,field<unsigned>(shot,0x5c),field<unsigned>(ammo,0xc),field<unsigned>(shot,4),blocked);
            return;
        }
        const auto* t=target_profile(victim);
        if(!t)return;
        const auto kind=tags::target_kind(t);
        if(kind==Kind::ProtectedAPS || (type==2 && kind!=Kind::Other &&
            policy(const_cast<void*>(ammo),victim,kind,permission(const_cast<void*>(ammo)))==Decision::Deny)){
            const float zero=0;
            std::memcpy(static_cast<unsigned char*>(result)+0xc,&zero,sizeof(zero));
            return;
        }
        if(type==2){
            if(log && kind==Kind::ATGM && tags::has(t->tags,data::Tag::T_DATALINK))
                log("weapon-targets: LINK ATGM damage entity=%08x tick=%u",field<unsigned>(victim,0x20),tick_);
        }
        if(!shot || (shots_.empty() && guided_bombs_.empty()))return;
        if(log && type==2 && tags::target_kind(t)==Kind::GuidedBomb && field<unsigned>(shot,4)==field<unsigned>(victim,0x20))
            log("weapon-targets: guided bomb damage entity=%08x tick=%u",field<unsigned>(victim,0x20),tick_);
        if(!tags::has(t->tags,data::Tag::T_PROXY))return;
        const unsigned id=field<unsigned>(victim,0x20),aim=field<unsigned>(shot,4);
        const void* owner=field<const void*>(shot,0xc);
        const void* team=rd::awacs::native::team(victim);
        using Enemy=bool (__thiscall*)(const void*,const void*);
        const bool hostile=owner && team && at<Enemy>(0xb7abf0)(owner,team);
        for(auto& row:shots_) {
            auto& r=row.second;
            if(r.identity!=victim || r.entity!=id || r.lost)continue;
            const auto* p=permission(field<void*>(shot));
            const bool flak=p && p->gun && !std::strcmp(p->group,"C625_GUN");
            const bool valid=proxy_damage(hostile,id,aim,type,flak);
            if(valid)r.damaged=true;
            else {
                // Do not let earlier impacts in a salvo kill later proxies.
                const float zero=0;
                std::memcpy(static_cast<unsigned char*>(result)+0xc,&zero,sizeof(zero));
            }
            if(log && type==2 && (valid || observed_.insert({r.ammo,202u}).second))
                log("weapon-targets: proxy damage shot=%u victim=%08x aim=%08x hostile=%u direct=%u splash=%u",
                    r.sequence,id,aim,unsigned(hostile),unsigned(valid && aim==id),unsigned(valid && aim!=id));
            return;
        }
    }
    void reset(){
#ifdef RD_CHI46
        rises_.clear();
#endif
        watched_.clear();assignments_.clear();shots_.clear();guided_bombs_.clear();observed_.clear();world_=nullptr;tick_=0;pumped_=~0u;}
    template<class Eligible> bool eligible(void* ammo,void* source,void* target,const Float3* origin,
                                           void* snapshot,bool forced,unsigned channel,Eligible original) {
        const bool aps=aps_ammunition(ammo);
        const auto* profile=target_profile(target);
        const Kind kind=tags::target_kind(profile);
        if(kind==Kind::Other && snapshot && field<unsigned>(snapshot,0x64)==6)return false;
        if(kind==Kind::Other&&!aps)return original(target,snapshot);
        const auto* p=permission(ammo);
        auto choice=policy(ammo,target,kind,p);
        // The database sets the search radius. Enforce the individual cap
        // here for every projectile, including FPVs and native DEF.
        if(p && profile && !inside(source,target,origin,*profile,*p))
            choice=Decision::Deny;
        const bool result=choice!=Decision::Deny&&original(target,snapshot);
        if(kind==Kind::Cruise && p && p->radar && !probing && log){
            const auto code=choice==Decision::Deny?0u:result?2u:1u;
            if(observed_.insert({ammo,300u+code}).second)
                log("mp-cruise: tick=%u group=%s radar=%s channel=%u",tick_,p->group,
                    code==0?"policy-or-range":code==1?"native-reject":"allowed",channel);
        }
        if(result && !probing && p && p->link && !forced && live(source) && clock()) {
            const unsigned slot=p->gun?0u:1u;
            auto& watch=watched_[{field<unsigned>(source,0x20),slot}];
            if(watch.source!=source || watch.channel!=channel)watch={source,slot,channel,tick_};
            watch.seen=tick_;
            const auto other=assignments_.alternative(tick_,ammo,source,target,origin,*p,original);
            if(other!=~0u) {
                watch.yielded=target;watch.when=tick_;
                if(log && observed_.insert({ammo,100u+unsigned(kind)}).second)
                    log("weapon-targets: LINK yield group=%s tick=%u unit=%08x duplicate=%08x available=%08x",
                        p->group,tick_,field<unsigned>(source,0x20),field<unsigned>(target,0x20),other);
                return false;
            }
        }
        const unsigned k=static_cast<unsigned>(kind);
        if(log&&choice!=Decision::Legacy&&observed_.insert({ammo,k*2u+unsigned(result)}).second)
            log("weapon-targets: %s group=%s target_class=%u eligible=%u",
                choice==Decision::Deny?"denied":"native-pair",aps?"APS":p?p->group:"legacy",k,unsigned(result));
        return result;
    }
    void remember(void* shot,bool extra=false) {
        if(!clock()||!shot)return;
        void* ammo=field<void*>(shot);const auto* a=ammunition(ammo);
        if(!a||!tags::has(a->tags,data::Tag::T_PROXY))return;
        const auto key=std::make_pair(a->guid,field<unsigned>(shot,0x5c));
        if(shots_.count(key))return;
        const unsigned source=field<unsigned>(shot,8);
        const bool bomb=static_cast<Kind>(a->kind)==Kind::Bomb;
        if(extra && bomb && tags::has(a->tags,data::Tag::T_CLUSTER)) {
            // Retail emits the opening record immediately after the primary.
            // Queue storage moves, so retain only the serial and source.
            auto it=shots_.find({key.first,key.second-1u});
            if(it!=shots_.end() && it->second.source==source && it->second.born==tick_ && !it->second.pair.linked) {
                it->second.pair.linked=true;
                if(log)log("weapon-targets: cluster primary=%u extra=%u source=%08x",it->second.sequence,key.second,source);
            } else if(log)log("weapon-targets: cluster unpaired extra=%u source=%08x",key.second,source);
            return;
        }
        const Float3 start=field<Float3>(shot,0x14),end=field<Float3>(shot,0x20);
        const double duration=field<float>(shot,0x60);
        const unsigned due=field<unsigned>(shot,0x4c);
        if(!std::isfinite(duration)||duration<=0||duration>600||
           !std::isfinite(start.x)||!std::isfinite(start.y)||!std::isfinite(start.z)||
           !std::isfinite(end.x)||!std::isfinite(end.y)||!std::isfinite(end.z))return;
        void* unit=spawn_owned(field<const void*>(shot,0xc),a->projectile,start,field<unsigned>(shot,8));
        if(!unit||field<unsigned>(unit)!=0x199440c) {
            if(log)log("weapon-targets: proxy spawn FAILED kind=%u shot=%u",a->kind,key.second);
            return;
        }
        Record r;r.ammo=ammo;r.sequence=key.second;r.entity=field<unsigned>(unit,0x20);r.identity=unit;
        r.start={start.x,start.y,start.z};r.end={end.x,end.y,end.z};r.duration=duration;
        r.straight=a->projectile==data::naval_shell || static_cast<Kind>(a->kind)==Kind::RPG ||
            (tags::has(a->tags,data::Tag::T_ROCKET)&&tags::has(a->tags,data::Tag::T_DIRECT));
        r.born=tick_;r.due=due;
        r.artillery=data::artillery_proxy(a->projectile);
        r.bomb=bomb && a->projectile!=data::bare_bomb_proxy;
        r.victim=field<unsigned>(shot,4);r.source=source;
        shots_.emplace(key,r);
        if(log)log("weapon-targets: proxy kind=%u shot=%u entity=%08x flight=%.3f born=%u due=%u",a->kind,key.second,r.entity,duration,tick_,r.due);
    }
    template<class Check> void pump(unsigned tick,Check check) {
        if(!clock())return;
        (void)tick;
        if(pumped_==tick_)return;pumped_=tick_;
        const double gravity=field<float>(reinterpret_cast<void*>(0x19ba9e0));
        if(!std::isfinite(gravity)||gravity<=0)return;
        for(auto it=shots_.begin();it!=shots_.end();) {
            auto& r=it->second;
            void* unit=resolve(r.entity);
            if(!r.lost && (unit!=r.identity || !live(unit))) {
                r.lost=true;
                if(log)log("weapon-targets: proxy lost shot=%u entity=%08x damaged=%u tick=%u",r.sequence,r.entity,unsigned(r.damaged),tick_);
            }
            if(!r.lost) {
                const auto p=ballistic_position(r.start,r.end,r.duration,(tick_-r.born)*.2,r.straight?0.:gravity);
                if(void* position=rd::fpv::native::module_by_vtable(unit,0x19a1184)) {
                    const Float3 value{static_cast<float>(p.x),static_cast<float>(p.y),static_cast<float>(p.z)};
                    using Set=void (__thiscall*)(void*,const Float3*,const void*);
                    auto rotation=field<std::array<float,4>>(position,0x60);
                    Float3 velocity{};
                    if(r.artillery || r.bomb) {
                        const auto v=tracer_velocity(r.start,r.end,r.duration,(tick_-r.born)*.2,gravity);
                        velocity={static_cast<float>(v.x),static_cast<float>(v.y),static_cast<float>(v.z)};
                        const Float3 angles{static_cast<float>(std::atan2(v.y,v.x)),
                            static_cast<float>(-std::atan2(v.z,std::hypot(v.x,v.y))),0};
                        using Rotation=void* (__cdecl*)(void*,const Float3*);
                        at<Rotation>(0x540620)(rotation.data(),&angles);
                    }
                    at<Set>(0xb53e90)(position,&value,rotation.data());
                    if(r.artillery || r.bomb) {
                        publish_motion(position,value,rotation,velocity);
                        if(!r.playing && play_attached_fx(unit)) {
                            r.playing=true;
                            if(log)log("weapon-targets: attached %s shot=%u entity=%08x tick=%u",r.bomb?"bomb":"HE",r.sequence,r.entity,tick_);
                        }
                    }
                }
            }
            // Normally erased by impact(). Bound the tombstone's lifetime if
            // retail discards a shot without producing an impact callback.
            if(tick_>r.born+static_cast<unsigned>(std::ceil(r.duration*5))+100) {if(!r.lost)expire(r);it=shots_.erase(it);}
            else ++it;
        }
        recheck(check);
    }
    bool impact(void* shot) {
        if(!shot||!clock())return true;
        const auto* a=ammunition(field<void*>(shot));
        if(!a || !tags::has(a->tags,data::Tag::T_PROXY))return true;
        const auto key=std::make_pair(a->guid,field<unsigned>(shot,0x5c));
        auto it=shots_.find(key);
        const bool extra=it==shots_.end();
        if(extra) {
            it=shots_.find({key.first,key.second-1u});
            if(it==shots_.end() || !it->second.pair.linked)return true;
        }
        auto& r=it->second;
        void* unit=r.lost?nullptr:resolve(r.entity);
        const bool stopped=r.pair.decide(extra,cancelled(r.damaged,!r.lost && unit==r.identity,live(unit)));
        if(log)log("weapon-targets: impact shot=%u proxy=%08x cancelled=%u primary=%u",key.second,r.entity,stopped?1u:0u,r.sequence);
        if(!r.lost){expire(r);r.lost=true;}
        if(r.pair.done())shots_.erase(it);
        return !stopped;
    }
};
}
