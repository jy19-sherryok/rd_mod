#pragma once
#include "retarget.h"
#include "../smoke_self/native_unit.h"
#include "missile_data.h"
#include <algorithm>

#ifdef RD_WEAPON_TARGETS
namespace rd::airdrop { inline bool suspended(unsigned id); }
#endif

namespace rd::missile::targeting {
using namespace rd::smoke::native;
inline void* resolve(unsigned id) {
    if(id==no_target) return nullptr;
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* u=at<Resolve>(0xB00690)(&id);
    return u && field<unsigned>(u,0x20)==id ? u : nullptr;
}
inline void* module(void* u,unsigned vtable) {
    const auto n=field<unsigned>(u,0x30)&0x7ffffff;
    auto* a=field<const std::uint8_t*>(u,0x34);
    if(!a || n>256) return nullptr;
    for(unsigned i=0;i<n;++i) {
        void* m=field<void*>(a,i*8+4);
        if(m && field<unsigned>(m)==vtable) return m;
    }
    return nullptr;
}
inline const void* team(void* u) {
    using Team=const void* (__cdecl*)(void*);
    const void* t=u ? at<Team>(0xB9C670)(u) : nullptr;
    return t && field<unsigned>(t)==kTeamVtable ? t : nullptr;
}
inline bool infantry(void* u) {
    const void* descriptor=field<void*>(u,0x28);
    if(!descriptor) return true;
    std::array<std::uint8_t,16> guid{};
    std::memcpy(guid.data(),static_cast<const std::uint8_t*>(descriptor)+0xc,16);
    return std::binary_search(data::infantry_guids.begin(),data::infantry_guids.end(),guid);
}
inline bool embarked(void* u) {
    auto* rider=module(u,0x19be678);
    return rider && field<unsigned>(rider,0x10)!=no_target;
}
inline AttackOrders attack_orders;
// B00690 only resolves units. B006D0 also resolves simulation companies.
// Never feed it the packed replay stream's object numbers or an invalid world.
inline OrderEntity order_entity(unsigned id){
    if((id>>16)>=32)return {};
    using Entity=void* (__thiscall*)(const unsigned*);
    void* p=at<Entity>(0xb006d0)(&id);
    if(!p || field<unsigned>(p,0x20)!=id)return {};
    const auto vt=field<unsigned>(p);
    if(vt!=0x199440c && vt!=0x199d9a8)return {};
    return {id,reinterpret_cast<std::uintptr_t>(p)};
}
template<class Selection,class Log>
inline void remember_order(unsigned mode,unsigned type,unsigned token,const Selection& sources,
                           const Selection* targets,unsigned tick,Log log){
    if(mode!=1 || !sources.ids || sources.size>1024 || !global(0x201d318) || !global(0x201d31c))return;
    const bool direct=type==0x27 && token==1 && targets && targets->ids && targets->size==1;
    const auto victim=direct?order_entity(targets->ids[0]):OrderEntity{};
    for(unsigned i=0;i<sources.size;++i){
        const auto issuer=order_entity(sources.ids[i]);
        attack_orders.remember(mode,type,token,issuer,victim);
        if(direct && log)log("tgs: order tick=%u source=%08x target=%08x resolved=%u",
                            tick,sources.ids[i],targets->ids[0],issuer.valid()&&victim.valid()?1u:0u);
    }
}
// At shot creation the target coordinator need not have a live selection
// context. Its D7CD00 query dereferences that context at D7CD56. Only inspect
// attack orders and forced turret state, never invoke the selection callback.
inline bool designated_shot(void* source,void* victim) {
    if(!source || !victim || field<unsigned>(source)!=0x199440c ||
       field<unsigned>(victim)!=0x199440c)return false; // excludes Fire Pos
    const auto id=field<unsigned>(victim,0x20);
    auto company=[](void* u) {
        void* member=module(u,0x19b2350);
        return member?field<unsigned>(member,0x10):no_target;
    };
    const unsigned group=company(victim);
    const auto card=order_entity(company(source));
    if(!attack_orders.pending.empty()){
        const auto target_card=order_entity(group);
        const OrderEntity fired_at{id,reinterpret_cast<std::uintptr_t>(victim)};
        if(attack_orders.matches(card,fired_at,target_card) ||
           attack_orders.matches({field<unsigned>(source,0x20),reinterpret_cast<std::uintptr_t>(source)},
                                 fired_at,target_card))return true;
    }
    auto attack=[](void* u){
        void* state=u?module(u,0x19a26b4):nullptr;
        void* order=state?field<void*>(state,0x18):nullptr;
        // TAttackOrderParameters. TShootOrderParameters also occurs on auto fire.
        return order && field<unsigned>(order)==0x19baba4 ? field<unsigned>(order,4):no_target;
    };
    if(directed_shot(id,group,attack(source),false,no_target))return true;
    // B00690 rejects non-units. Company state belongs to the card, which
    // carries aircraft orders even when the aircraft itself has no order.
    if(card.valid() && directed_shot(id,group,attack(reinterpret_cast<void*>(card.identity)),false,no_target))return true;
    void* wm=module(source,0x19bf3a8);
    if(!wm || field<unsigned>(wm,0x24)>64)return false;
    auto** list=field<void**>(wm,0x20);
    for(unsigned i=0;list && i<field<unsigned>(wm,0x24);++i) {
        void* turret=list[i];
        if(!turret || field<unsigned>(turret)!=0x19bef94 || field<void*>(turret,0xb8)!=source)continue;
        if(directed_shot(id,group,no_target,field<unsigned char>(turret,0xb4)!=0,
                         field<unsigned>(turret,0x120)))return true;
    }
    return false;
}
// Read only the identity and combat state of the bound unit. Native CEF6B0
// owns the trajectory. Do not feed hidden coordinates to the search cache.
inline BoundTarget bound_target(const RetargetState& lock,const void* viewer,void* ammo,
                                bool coordinate_strike=false) {
    BoundTarget result;
    void* u=resolve(lock.target);
    if(!u || field<unsigned>(u)!=0x199440c || reinterpret_cast<std::uintptr_t>(u)!=lock.identity)return result;
    result.identity=lock.identity;
    result.embarked=embarked(u);
#ifdef RD_WEAPON_TARGETS
    if(rd::airdrop::suspended(lock.target))result.embarked=true;
#endif
    if(result.embarked)return result;
    result.active=field<unsigned char>(u,0x40) && module(u,0x19b5b08) && module(u,0x19a1184);
    if(!result.active)return result;
    const auto* owner=team(u);
    using Enemy=bool (__thiscall*)(const void*,const void*);
    result.enemy=owner && viewer && at<Enemy>(0xB7ABF0)(owner,viewer);
    if(!result.enemy)return result;
    // Same targetable flag as DA2C70. Do not reroll eligibility against
    // the current armor facing, the launch range or a firing arc.
    using Flags=const void* (__cdecl*)(const unsigned*);
    const auto* flags=at<Flags>(0xA94230)(&lock.target);
    result.targetable=flags && (field<unsigned>(flags,4)&0x02000000u);
    if(!result.targetable)return result;
    // An auto-assigned LINK bomb steers toward coordinates. Its gun's
    // firing channels do not describe the bomb's existing tracking rules.
    if(coordinate_strike){result.channel=true;return result;}
    // CEDA45: use the current target channel (including takeoff), not the
    // unit descriptor. A positive maximum means this round supports it.
    using Channel=unsigned (__cdecl*)(const unsigned*);
    using Maximum=float (__thiscall*)(void*,unsigned);
    const auto channel=at<Channel>(0xDA5B90)(&lock.target);
    result.channel=at<Maximum>(0xC2BA70)(ammo,channel)>0.f;
    return result;
}
// Read team visibility BEFORE position; never use an unseen unit's actual
// coordinates as the remembered last position or as a replacement candidate.
inline bool observe(unsigned id,const void* viewer,TargetCandidate& out) {
    out={}; out.id=id;
#ifdef RD_WEAPON_TARGETS
    if(rd::airdrop::suspended(id))return false;
#endif
    void* u=resolve(id);
    if(!u || field<unsigned>(u)!=0x199440c || !field<unsigned char>(u,0x40)
        || !module(u,0x19b5b08) || !viewer) return false;
    out.alive=true; out.identity=reinterpret_cast<std::uintptr_t>(u);
    const void* owner=team(u);
    using Enemy=bool (__thiscall*)(const void*,const void*);
    out.enemy=owner && at<Enemy>(0xB7ABF0)(owner,viewer);
    using Visible=bool (__thiscall*)(void*,const void*);
    out.visible=out.enemy && at<Visible>(0xA737F0)(u,viewer);
    if(!out.visible) return false;
    void* location=module(u,0x19a1184);
    if(!location) return false;
    const auto p=field<Float3>(location,0x30);
    out.position={p.x/kUnitsPerMetre,p.y/kUnitsPerMetre,p.z/kUnitsPerMetre};
    if(!finite(out.position)) return false;
    void* company=module(u,0x19b2350);
    out.company=company ? field<unsigned>(company,0x10) : no_target;
    // The unit-only resolver cannot identify a company. Record the live
    // simulation card so a surviving platoon member gets its proper rank.
    out.company_identity=order_entity(out.company).identity;
    return true;
}
// Native D87CF0 uses this seven-argument predicate for weapon eligibility.
// It checks target channels/flags and the ammunition/armor table, without
// spending ammunition or requiring the original launcher to remain alive.
// An explicit NDF-derived infantry exclusion enforces this ATGM feature's
// requested restriction even if another mod changes damage-table values.
inline bool legal(void* ammo,void* missile,void* candidate,const Float3& origin) {
    if(!ammo || !missile || !candidate || infantry(candidate)) return false;
    alignas(16) std::array<std::uint8_t,0x100> snapshot{};
    const unsigned id=field<unsigned>(candidate,0x20);
    using Init=void* (__thiscall*)(void*,const unsigned*);
    using Destroy=void (__thiscall*)(void*);
    at<Init>(0xB4CFE0)(snapshot.data(),&id);
    using Legal=bool (__cdecl*)(void*,void*,void*,const Float3*,void*,bool,unsigned);
    const bool allowed=at<Legal>(0xDA2C70)(ammo,missile,candidate,&origin,snapshot.data(),false,1);
    at<Destroy>(0xB4D700)(snapshot.data());
    return allowed;
}
inline bool candidates(unsigned missile_id,const void* viewer,void* ammo,const Float3& origin,
                       Vec3 last_seen,const SearchWindow& window,std::vector<TargetCandidate>& result,
                       bool exclude_embarked=false) {
    const unsigned world=missile_id>>16;
    if(world>31 || !viewer) return false;
    const auto table=0x2037d34u+world*0x50u;
    auto* entries=field<void**>(reinterpret_cast<void*>(table));
    const auto count=field<unsigned>(reinterpret_cast<void*>(table+4));
    void* missile=resolve(missile_id);
    if(!entries || count>65536 || !missile) return false;
    for(unsigned i=0;i<count;++i) {
        void* u=entries[i];
        if(!u || field<unsigned>(u)!=0x199440c) continue;
        const unsigned id=field<unsigned>(u,0x20);
        if((id>>16)!=world || (id&0xffff)!=i || id==missile_id) continue;
        TargetCandidate c;
        if(!observe(id,viewer,c)) continue;
        if(exclude_embarked && embarked(u)) continue;
        if(!inside_search_window(last_seen,c.position,window)) continue;
        c.legal=legal(ammo,missile,u,origin);
        if(c.legal) result.push_back(c);
    }
    return true;
}
} // namespace rd::missile::targeting
