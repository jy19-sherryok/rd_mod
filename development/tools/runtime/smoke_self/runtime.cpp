// Native HUD integration, initially for local offline development.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <array>
#include <mutex>
#include <vector>
#include "wrg_patcher.h"
#include "ability.h"
#include "native_unit.h"
#include "bindings.h"
#ifdef RD_AWACS
#include "../awacs/native.h"
#endif
#ifdef RD_FPV
#include "../fpv/live.h"
#include "../fpv/inventory_display.h"
#include "../fpv/native_hud.h"
#include "../fpv/native_link.h"
#endif
#ifdef RD_MISSILES
#include "../missile/native.h"
#endif
#ifdef RD_EW
#include "../electronic_warfare/native.h"
#include "../electronic_warfare/halo.h"
#endif
#ifdef RD_AIR_EW
#include "../airborne_ew/native.h"
#include "../airborne_ew/circles.h"
#endif
#ifdef RD_FIREFIGHTER
#include "../firefighter/native.h"
#endif
#ifdef RD_ILLUMINATION
#include "../illumination/native.h"
#endif
#ifdef RD_DATALINK
#include "../datalink/native.h"
#endif
#ifdef RD_ENGINEER
#include "../engineer/native.h"
#endif
#ifdef RD_WEAPON_TARGETS
#include "../weapon_targets/native.h"
#include "../weapon_targets/hull_native.h"
#include "../weapon_targets/infantry_armor.h"
#include "../weapon_targets/spatial_native.h"
#include "../weapon_targets/panel.h"
#include "../weapon_targets/naval.h"
#include "../weapon_targets/salvo_approach.h"
#include "../weapon_targets/sea_purchase.h"
#if __has_include("ship_movement_data.h")
#include "../weapon_targets/ship_movement.h"
#endif
#include "../weapon_targets/landing.h"
#include "../weapon_targets/zubr.h"
#include "../weapon_targets/water_speed.h"
#include "../weapon_targets/walk_trace.h"
#include "../weapon_targets/strike_vision.h"
#endif
#ifdef RD_LOITERING
#include "../loitering/native.h"
#ifdef RD_WEAPON_TARGETS
#include "../weapon_targets/cruise.h"
#endif
#endif

namespace {
using namespace rd::smoke;
using namespace rd::smoke::native;
const WrgApi* api = nullptr;
constexpr unsigned kAction = 0x534d4b;
constexpr unsigned kQuery = kAction + 1;
#ifdef RD_ENGINEER
constexpr unsigned kEngineer=kAction+3;
rd::engineer::native::Manager engineers;
std::map<unsigned,rd::engineer::native::View> published_engineers;
void* engineer_button=nullptr;
#endif
Ability ability;
std::recursive_mutex state_lock;
#ifdef RD_LOITERING
rd::loitering::native::Manager loitering;
#endif
#ifdef RD_WEAPON_TARGETS
rd::weapon_targets::native::Manager weapon_targets;
#ifdef RD_CRUISE
rd::cruise::Manager cruise;
#endif
constexpr unsigned kFullSalvo=kAction+4;
constexpr unsigned kRelease=kAction+5;
constexpr unsigned kDeckLaunch=kAction+6;
void* deck_button=nullptr;
void* release_button=nullptr;
std::map<unsigned,unsigned> published_salvo;
void* salvo_button=nullptr;
// A null callback sets the ID to ~0u (1169474), also used by empty slots.
// Remember the disabled slot so refresh can relabel it without enabling it.
void* disabled_position_slot=nullptr;
void* scv_smoke_button=nullptr;
std::set<unsigned> published_scv;
bool scv_selection(const std::vector<unsigned>& ids){
    return !ids.empty() && std::all_of(ids.begin(),ids.end(),[](unsigned id){return published_scv.count(id)!=0;});
}
unsigned order_tick(){
    auto* sim=global(0x201d31c);
    return sim?field<unsigned>(sim,0x2bc):0u;
}
#include "../weapon_targets/walk_trace.inl"
// Resolve only the simulation-side selections. For non-unit records
// (companies and point targets) hash their presence, never a pointer.
unsigned selection_digest(const rd::salvo::Selection* list){
    if(!list||!list->ids||!list->size||list->size>1024||!global(0x201d318))return 0;
    unsigned hash=2166136261u;
    for(unsigned i=0;i<list->size;++i){
        const auto id=list->ids[i];
        auto* u=rd::missile::targeting::resolve(id);
        if(!u){hash=rd::mp::mix(hash,~0u);continue;}
        if(field<unsigned>(u)!=0x199440c){hash=rd::mp::mix(hash,0u);continue;}
        hash=rd::mp::mix(hash,field<unsigned>(u,0x3c));
        if(auto* d=field<void*>(u,0x28))
            for(unsigned off=12;off<28;off+=4)hash=rd::mp::mix(hash,field<unsigned>(d,off));
        if(auto* pos=rd::fpv::live::module(u,0x19a1184))
            hash=rd::mp::mix(hash,rd::mp::location(field<Float3>(pos,0x30)));
    }
    return hash;
}
void commit_action(const rd::salvo::Selection*,const rd::mp::Action&);
rd::salvo::Approaches approaches;
rd::salvo::Carrier salvo_carrier(unsigned source){
    if((source>>16)>=32 || !global(0x201d318) || !global(0x201d31c))return {};
    auto* member=rd::naval::single_member(source);
    UnitPose p{};
    if(!resolve_entity(member?field<unsigned>(member,0x20):source,p,false))return {};
    const auto* spec=rd::salvo::profile(p.descriptor);
    if(!spec)return {};
    const unsigned company=rd::fpv::native::company_id(p.unit);
    if(company==~0u || (member && company!=source))return {};
    const auto state=rd::salvo::current(p.unit);
    if(!state.state)return {};
    void* turret=nullptr;
    void* round=rd::salvo::find_round(p.unit,&turret);
    const unsigned stock=rd::fpv::live::stock(p.unit,spec->stock);
    const bool armed=round && stock && stock<=spec->capacity && rd::salvo::enabled(turret);
    return {p.entity,company,state,field<unsigned>(state.state,0x10),p.position,spec->minimum,
            armed?field<float>(round,0x7c):0.f};
}
void send_salvo(const rd::salvo::Selection& sources,rd::salvo::PointOrder order){
    using Selection=rd::salvo::Selection;
    using Dispatch=void (__cdecl*)(const Selection*,const Selection*,void*,void*,void*,unsigned,unsigned,unsigned,unsigned);
    const Selection empty{};
    // Call the original simulation dispatcher, never enqueue another UI/network event.
    at<Dispatch>(0xb31620)(&sources,&empty,&order.point,order.facing.data(),order.wire.data(),
                           1,order.owner,order.flags,order.extra);
}
void __cdecl salvo_order(const rd::salvo::Selection* sources,const rd::salvo::Selection* targets,
                         void* position,void* direction,void* order,unsigned mode,
                         unsigned owner,unsigned flags,unsigned extra){
    if(order){
        rd::mp::Wire wire{};
        std::memcpy(wire.data(),order,sizeof(wire));
        if(rd::mp::tagged(wire)){
            std::lock_guard<std::recursive_mutex> guard(state_lock);
            rd::mp::Action a{};
            if(mode==1 && targets && !targets->size && rd::mp::decode(wire,a))
                commit_action(sources,a);
            else api->log("mp: invalid extension command");
            return;
        }
        // Compact fingerprint of the native order actually delivered, before
        // any custom handling. Ignore process-local indices and unused data.
        const bool has_point=position&&field<unsigned char>(order,3);
        if(walk_log::enabled && sources){
            std::lock_guard<std::recursive_mutex> guard(state_lock);
            walk_log::note(*sources,wire,position,(!targets || !targets->size) &&
                           (has_point || wire[0]==0x00010100),order_tick());
        }
        const auto point=has_point?field<Float3>(position):Float3{};
        api->log("mp-event: tick=%u native type=%x token=%x mode=%u src=%u/%08x dst=%u/%08x point=%08x",
                 order_tick(),wire[4],wire[5],mode,sources?sources->size:0u,selection_digest(sources),
                 targets?targets->size:0u,selection_digest(targets),
                 has_point?rd::mp::mix(rd::mp::mix(2166136261u,rd::mp::quant(point.x)),rd::mp::quant(point.y)):0u);
    }
    if(sources && sources->size){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        if(order)rd::missile::targeting::remember_order(mode,field<unsigned>(order,0x10),field<unsigned>(order,0x14),
                                                       *sources,targets,order_tick(),api->log);
#ifdef RD_CRUISE
        cruise.interrupt(sources);
#endif
        rd::landing::order(*sources);
        rd::zubr::order(*sources);
        approaches.cancel(*sources);
        if(rd::airdrop::order(*sources,position,order,mode,owner,flags))return;
        rd::salvo::interrupt(*sources,rd::engineer::native::stop_state,api->log);
        rd::salvo::PointOrder fire{};
        if(fire.capture(targets,position,direction,order,mode)){
            fire.owner=owner;fire.flags=flags;fire.extra=extra;
            if(approaches.start(*sources,fire,order_tick(),salvo_carrier,send_salvo,api->log))return;
        }
    }
    at<decltype(&salvo_order)>(0xb31620)(sources,targets,position,direction,order,mode,owner,flags,extra);
}
unsigned __fastcall salvo_limit(void* cursor,void* edx){
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    // The shared AGL stock can advertise a longer burst than the order.
    void* mount=cursor?field<void*>(cursor,0x14):nullptr;
    if(mount && rd::illumination::native::guid(field<void*>(mount,0xc),rd::weapon_targets::data::scv_reveal))
        return 1;
#ifdef RD_CRUISE
    if(rd::cruise::mount(cursor))
        return rd::cruise::enabled(cursor)?rd::cruise::capacity(field<void*>(mount,0xc)):0;
#endif
    return rd::salvo::limit(cursor,edx);
}
void __fastcall bind_advanced(void* root,void*,const std::uint8_t* flags,void* descriptor,
                              unsigned action,void* button){
    using Bind=void (__thiscall*)(void*,const std::uint8_t*,void*,unsigned,void*);
    at<Bind>(0x11c9ee0)(root,flags,descriptor,action,button);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    if(disabled_position_slot==button)disabled_position_slot=nullptr;
    if(flags[0] && !flags[1] && descriptor && field<unsigned>(descriptor,0x30)==10)
        disabled_position_slot=button;
}
void __cdecl salvo_emit(const unsigned* id,void* snapshot,void* cursor,void* ammo,void* pose,
                        void* vector,const Float3* point,const Float3* velocity,float angle,void* rule,
                        void* tracked,unsigned flags){
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_CRUISE
    if(rd::cruise::ammo(ammo)){
        api->log("mp-event: tick=%u emit cruise ammo=%08x",order_tick(),field<unsigned>(ammo,12));
        return cruise.emit(id,snapshot,cursor,ammo,pose,vector,velocity,angle,rule,tracked,flags);
    }
#ifdef RD_MISSILES
    if(rd::missile::native::hj8_ammunition(ammo))
        api->log("mp-event: tick=%u emit hj8",order_tick());
#endif
#endif
    const bool salvo=id && cursor && rd::salvo::matches(ammo,rd::salvo::wt::salvo_command);
    rd::salvo::emit(api->log,id,snapshot,cursor,ammo,pose,vector,point,velocity,angle,rule,tracked,flags);
    if(salvo && !rd::salvo::rejected.cursor)approaches.cancel({id,1});
}
rd::naval::Manager decks;
void __fastcall deck_release(void* position,void*,const Float3* shore){
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    if(rd::zubr::releasing!=~0u&&field<unsigned>(position,8)==rd::zubr::releasing)
        shore=&rd::zubr::point;
    decks.release(position,shore);
}
void __cdecl deck_unload(const void* event){
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    if(!decks.defer(event))at<void (__cdecl*)(const void*)>(0xd8c480)(event);
}
using DeckCallback=void (__cdecl*)(const void*);
void __fastcall deck_register(void* bus,void*,void* filter,DeckCallback handler,unsigned priority){
    using Register=void (__thiscall*)(void*,void*,DeckCallback,unsigned);
    if(handler==at<DeckCallback>(0xd8c480))handler=&deck_unload;
    at<Register>(0xd84c10)(bus,filter,handler,priority);
}
unsigned __cdecl deck_flight(void* pos,void* task){
    using Initial=unsigned (__cdecl*)(void*,void*);
    const auto mode=at<Initial>(0xcd5190)(pos,task);
    // A newly activated passenger normally enters mode 2, which searches
    // for dry ground. Mode 3 starts the native hover at the supplied pose.
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    // CF0061 turns mode 2 into a native ground search and parked state.
    // Let the search finish behind the canopy before releasing movement.
    if((rd::airdrop::creating_helicopter||rd::airdrop::owns_position(pos))&&(mode==2||mode==3)){
        api->log("airdrop: helicopter ground init entity=%08x mode=%u",field<unsigned>(pos,8),mode);
        return 2u;
    }
    return mode==2&&decks.taking_off(pos)?3u:mode;
}
float* __fastcall deck_landing(void* search,void*,float* out,const float* point,float angle,const float* axis,float size){
    using Search=float* (__thiscall*)(void*,float*,const float*,float,const float*,float);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    if(decks.landing(search,out))return out;
    return at<Search>(0xae2cc0)(search,out,point,angle,axis,size);
}
float __cdecl deck_altitude(const unsigned* id,unsigned layer,const Float3* goal){
    using Sample=float (__cdecl*)(const unsigned*,unsigned,const Float3*);
    const float terrain=at<Sample>(0xb9d000)(id,layer,goal);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    return decks.altitude(id,layer,goal,terrain);
}
void* __fastcall deck_motion(void* dest,void*,const Float3* pos,const void* rotation,unsigned mode,
                             bool flag,const Float3* velocity,const void* angular){
    using Motion=void* (__thiscall*)(void*,const Float3*,const void*,unsigned,bool,const Float3*,const void*);
    auto* result=at<Motion>(0x98da10)(dest,pos,rotation,mode,flag,velocity,angular);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    decks.motion(pos,dest);
    return result;
}
#ifdef RD_CHI46
bool __fastcall tel_pitch(void* turret,void*,float dt,float goal,unsigned flags){
    return rd::weapon_targets::native::tel_pitch(turret,dt,goal,flags);
}
#endif
bool __fastcall c625_turn(void* turret,void*,float dt,float goal,float hull) {
    return rd::weapon_targets::native::shared_yaw(turret,dt,goal,hull);
}
template<bool Extra> void* __fastcall ordnance_emit_a(void* manager,void*,void* ammo,const unsigned* source,const unsigned* target,
    float duration,bool next,const Float3* start,const Float3* end,float angle,unsigned flags,float extra,bool enabled) {
    using Original=void* (__thiscall*)(void*,void*,const unsigned*,const unsigned*,float,bool,const Float3*,const Float3*,float,unsigned,float,bool);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    void* result=at<Original>(0xcf7fe0)(manager,ammo,source,target,duration,next,start,end,angle,flags,extra,enabled);
#ifdef RD_LOITERING
#ifdef RD_CRUISE
    if(rd::cruise::ammo(ammo)){
        if constexpr(!Extra)cruise.remember(manager,result);
        return result;
    }
#endif
    if(loitering.remember(manager,result))return result;
#endif
    weapon_targets.remember(result,Extra);return result;
}
void* __fastcall ordnance_emit_b(void* manager,void*,void* ammo,const void* team,unsigned target_kind,const unsigned* source,
    float duration,bool next,const Float3* start,const Float3* end,float angle,unsigned flags,float extra,bool enabled) {
    using Original=void* (__thiscall*)(void*,void*,const void*,unsigned,const unsigned*,float,bool,const Float3*,const Float3*,float,unsigned,float,bool);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    void* result=at<Original>(0xcf81f0)(manager,ammo,team,target_kind,source,duration,next,start,end,angle,flags,extra,enabled);
#ifdef RD_LOITERING
#ifdef RD_CRUISE
    if(rd::cruise::ammo(ammo)){
        cruise.remember(manager,result);
        return result;
    }
#endif
    if(loitering.remember(manager,result))return result;
#endif
    weapon_targets.remember(result);return result;
}
#endif
#ifdef RD_FIREFIGHTER
rd::firefighter::native::Manager firefighter;
#endif
#ifdef RD_ILLUMINATION
rd::illumination::native::Manager illumination;
std::map<unsigned,bool> published_reveal;
void __fastcall illumination_visibility(void* self,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);illumination.apply(self);
}
#endif
void* battle_world = nullptr;
std::uint64_t battle = 0;
std::uint32_t last_tick = 0;
struct Identity { unsigned ui; void* unit; unsigned generation; };
std::map<unsigned, Identity> identities;
unsigned next_generation = 0;
unsigned hud_epoch = 1;
std::map<unsigned, View> published;
ULONGLONG last_query = 0;
bool query_pending = false;
#ifdef RD_AWACS
rd::awacs::native::Manager awacs;
#include "../awacs/panel.h"
#endif
#ifdef RD_EW
rd::ew::native::Manager electronic_warfare;
#ifdef RD_DATALINK
float datalink_sensor(void*,const unsigned*,float);
#endif
#ifdef RD_AIR_EW
rd::air_ew::native::Manager airborne_ew;
rd::air_ew::CircleSnapshot ew_circles;
float air_suppression(const void* owner){return airborne_ew.against(owner);}
float ew_radius_scale(const void* owner){return rd::air_ew::scale(airborne_ew.against(owner));}
float ew_circle_scale(const Float3& position){return ew_circles.at(position.x,position.y);}
#endif
bool ew_fpv_blocked(const UnitPose& source) {return electronic_warfare.covers(source,true);}
bool __cdecl ew_emitter(const unsigned* target) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    return electronic_warfare.emitter(target);
}
#ifdef RD_STRIKE_VISION
bool strike_visible(void* scanner,const unsigned* target,unsigned special) {
    namespace strike=rd::weapon_targets::strike;
    if(!target || !scanner || field<unsigned>(scanner)!=0x19a1bb8 ||
       !strike::applies(field<unsigned>(scanner,0x10),special))return true;
    const auto observer=field<unsigned>(scanner,8);
    const auto* aircraft=rd::weapon_targets::native::resolve(observer);
    if(!aircraft || field<unsigned>(aircraft)!=0x199440c)return true;
    const auto* desc=field<const unsigned char*>(aircraft,0x28);
    if(!desc || !strike::configured(field<rd::weapon_targets::data::Guid>(desc,0xc)))return true;
    UnitPose pose;
    void* ground=rd::weapon_targets::native::resolve(*target);
    if(!ground || field<unsigned>(ground)!=0x199440c || !resolve_entity(observer,pose,false))return false;
    const void* module=rd::awacs::native::module(ground,0x19a1184);
    if(!module)return false;
    const auto location=field<Float3>(module,0x30);
    return strike::inside(pose.hull_forward.x,pose.hull_forward.y,
                          location.x-pose.position.x,location.y-pose.position.y);
}
#endif
float __cdecl ew_detection(const unsigned* target,unsigned kind,unsigned special,void* scanner) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
    if(scanner&&field<unsigned>(scanner)==0x19a1bb8&&rd::airdrop::suspended(field<unsigned>(scanner,8)))return 0;
#endif
    float result=electronic_warfare.detection(target,kind,special,scanner);
#ifdef RD_LOITERING
    result=loitering.detection(scanner,target,result);
#endif
#ifdef RD_DATALINK
    result=datalink_sensor(scanner,target,result);
#endif
#ifdef RD_STRIKE_VISION
    // Drop this observer's contribution only. Allied spotting remains native.
    if(result>0 && !strike_visible(scanner,target,special))return 0;
#endif
    return result;
}
#ifdef RD_WEAPON_TARGETS
// FPV retains its helicopter movement and visibility. Only the weapon
// range consumers need the native projectile channel (6, ammunition +84).
unsigned __cdecl weapon_channel(const unsigned* id) {
    using namespace rd::weapon_targets;
    if(id && tags::target_kind(rd::weapon_targets::native::target_profile(rd::weapon_targets::native::resolve(*id)))==Kind::FPV)return 6;
    return at<unsigned (__cdecl*)(const unsigned*)>(0xda5b90)(id);
}
unsigned* __fastcall automatic_choice(void* coordinator,void*,unsigned* out,const unsigned* owner,unsigned slot) {
    using Get=unsigned* (__thiscall*)(void*,unsigned*,const unsigned*,unsigned);
    auto* result=at<Get>(0xd7baf0)(coordinator,out,owner,slot);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    weapon_targets.prefer(coordinator,out,owner,slot);
    return result;
}
void __fastcall company_target(void* turret,void*,void* proposed,bool flag) {
    using Original=void (__thiscall*)(void*,void*,bool);
    if(proposed && !flag) {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        void* chosen=weapon_targets.company_choice(turret,proposed,
            [](void* ammo,void* source,void* unit,const Float3* origin,void* info,unsigned channel){
                return electronic_warfare.eligible(ammo,source,unit,origin,info,false,channel);
            });
        if(chosen!=proposed && field<unsigned>(turret,0x120)==field<unsigned>(chosen,0x20))return;
        proposed=chosen;
    }
    at<Original>(0xd8e060)(turret,proposed,flag);
}
#endif
bool __cdecl ew_eligible(void* ammo,void* source,void* target,const Float3* origin,void* snapshot,bool forced,unsigned channel) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
    if(rd::airdrop::blocked(source)||rd::airdrop::blocked(target))return false;
#endif
    const auto original=[&](void* unit,void* info){
        return electronic_warfare.eligible(ammo,source,unit,origin,info,forced,channel);
    };
#ifdef RD_WEAPON_TARGETS
#ifdef RD_CRUISE
    if(rd::cruise::ammo(ammo) && !rd::cruise::eligible(source,target,origin))return false;
#endif
    if(rd::salvo::matches(ammo,rd::salvo::wt::salvo_command)){
        Float3 point{};
        const auto* spec=source?rd::salvo::profile(field<void*>(source,0x28)):nullptr;
        if(!spec || !origin || !rd::salvo::order_point(target,*origin,point,*spec,rd::salvo::find_round(source)))return false;
    }
    return weapon_targets.eligible(ammo,source,target,origin,snapshot,forced,channel,original);
#else
    return original(target,snapshot);
#endif
}
#endif
#ifdef RD_MISSILES
rd::missile::native::Manager hj9;
#endif
#ifdef RD_DATALINK
rd::datalink::native::Manager datalink;
float datalink_sensor(void* scanner,const unsigned* target,float strength){return datalink.sensor(scanner,target,strength);}
void __cdecl datalink_observers(void* lists) {
    using Original=void (__cdecl*)(void*);at<Original>(0xD9F230)(lists);
    std::lock_guard<std::recursive_mutex> guard(state_lock);datalink.observers(lists);
#ifdef RD_LOITERING
    loitering.observers(lists);
#endif
}
void __fastcall datalink_refresh(void* guided,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_MISSILES
    if(hj9.refresh(guided))return;
#endif
    if(datalink.refresh(guided))return;
    using Original=void (__thiscall*)(void*);at<Original>(0xCEF6B0)(guided);
}
void __fastcall datalink_state(void* guided,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_MISSILES
    if(hj9.maintain(guided))return;
#endif
    if(datalink.maintain(guided))return;
    using Original=void (__thiscall*)(void*);
#ifdef RD_CHI46
    weapon_targets.vertical_state(guided,at<Original>(0xCED810));
#else
    at<Original>(0xCED810)(guided);
#endif
}
#endif
#if defined(RD_MISSILES) || defined(RD_DATALINK)
void __fastcall hj9_shot(void* guided,void*,const void* rule) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    using Original=void (__thiscall*)(void*,const void*);
    at<Original>(0xCEDD10)(guided,rule);
#ifdef RD_WEAPON_TARGETS
    weapon_targets.guided_event(guided,"launch");
#endif
#ifdef RD_MISSILES
    hj9.remember(guided);
#endif
#ifdef RD_DATALINK
    datalink.remember(guided);
#endif
}
void* __fastcall hj9_destroy(void* guided,void*,unsigned flags) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
    weapon_targets.guided_event(guided,"destroy");
#endif
#ifdef RD_MISSILES
    hj9.forget(guided);
#endif
#ifdef RD_DATALINK
    datalink.forget(guided);
#endif
    using Original=void* (__thiscall*)(void*,unsigned);
    return at<Original>(0xCD0A10)(guided,flags);
}
bool __fastcall hj9_collision(void* guided,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_DATALINK
#if defined(RD_WEAPON_TARGETS) && defined(RD_MISSILES)
    if(rd::missile::native::scv_round(field<void*>(guided,0x14)))return hj9.collision(guided);
#endif
    if(rd::datalink::native::ammunition(field<void*>(guided,0x14)))return datalink.collision(guided);
#endif
#ifdef RD_MISSILES
    return hj9.collision(guided);
#else
    using Original=bool (__thiscall*)(void*);return at<Original>(0xCED210)(guided);
#endif
}
void __fastcall hj9_motion(void* movement,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_CHI46
    if(weapon_targets.vertical_motion(movement))return;
#endif
#ifdef RD_DATALINK
    if(datalink.motion(movement))return;
#endif
#ifdef RD_MISSILES
    if(hj9.motion(movement)) return;
#endif
    using Original=void (__thiscall*)(void*);
    at<Original>(0xCEE580)(movement);
}
#ifdef RD_MISSILES
void __fastcall hj9_contact(void* guided,void*,const Float3* from,const Float3* impact,float fraction,
                            const unsigned* target,float radius,unsigned hit,unsigned flags) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
    weapon_targets.guided_event(guided,"contact",target ? *target : ~0u);
#endif
    unsigned category=3;
#if defined(RD_WEAPON_TARGETS) && defined(RD_DATALINK)
    if(rd::missile::native::scv_round(field<void*>(guided,0x14))) {
        void* unit=rd::missile::targeting::resolve(target ? *target : field<unsigned>(guided,0x1c));
        if(unit && field<unsigned>(unit)==0x199440c)category=rd::datalink::native::category(unit);
    }
#endif
    hj9.contact(guided,from,impact,fraction,target,radius,hit,flags,category);
}
#endif
#endif
#ifdef RD_FPV
constexpr unsigned kDrone = kAction + 2;
rd::fpv::live::Manager drones;
rd::fpv::drawing::Links drone_links;
#if defined(RD_DATALINK) && !defined(RD_NATIVE_LINK_TRAIL)
rd::fpv::drawing::Links datalink_trails{"rd_datalink_drop",0xff359effu,.65f};
#endif
void reset_flight_paths() {
    drones.invalidate_links();
    drone_links.reset();
#if defined(RD_DATALINK) && !defined(RD_NATIVE_LINK_TRAIL)
    datalink_trails.reset();
#endif
}
void __fastcall fpv_path_frame(void* manager,void*,float elapsed) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    // Run visual construction on the native drawing-manager callback, using
    // immutable endpoint snapshots published by the simulation task.
    if (!battle_world || global(0x201D31C)!=battle_world || !drones.current_scene()) {
        reset_flight_paths();
    } else {
        drone_links.update(manager,drones.links(),api->log);
#if defined(RD_DATALINK) && !defined(RD_NATIVE_LINK_TRAIL)
        datalink_trails.update(manager,datalink.trails(),nullptr);
#endif
    }
    using Original=void (__thiscall*)(void*,float);
    at<Original>(0xB47330)(manager,elapsed);
}
std::map<unsigned,rd::fpv::live::View> published_drones;
void* drone_button = nullptr;
void __fastcall fpv_experience_changed(void* experience,void*,unsigned before,unsigned after) {
    const unsigned entity=field<unsigned>(experience,8);
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* unit=at<Resolve>(0xB00690)(&entity);
    void* descriptor=unit ? field<void*>(unit,0x28) : nullptr;
    if (unit && field<unsigned>(unit)==0x19a99a0 && rd::fpv::native::is_drone_descriptor(descriptor)) {
        // Orders create TUniteGhost previews without a movement module. A free
        // carrier's ghost recalculates its grade from zero-price thresholds;
        // C9D140 would pass nullptr to the helicopter movement modifier.
        // Publish the preview grade through the base handler, retaining the
        // full native callback for actual FPV units and every other unit.
        using Base=void (__thiscall*)(void*,unsigned,unsigned);
        at<Base>(0xA94D00)(experience,before,after);
        api->log("fpv: ghost experience published without physics entity=%08x",entity);
        return;
    }
    using Original=void (__thiscall*)(void*,unsigned,unsigned);
    at<Original>(0xC9D2E0)(experience,before,after);
}
float __fastcall fpv_experience_threshold(void* experience,void*,unsigned level) {
    void* calculation=experience;
    const unsigned entity=field<unsigned>(experience,8);
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* unit=at<Resolve>(0xB00690)(&entity);
    void* descriptor=unit ? field<void*>(unit,0x28) : nullptr;
    if (rd::fpv::native::is_drone_descriptor(descriptor)) {
        void* owner=rd::fpv::native::spawning_operator;
        const unsigned source=drones.shot_source(entity);
        if (!owner && source!=entity) owner=at<Resolve>(0xB00690)(&source);
        if (owner) {
            void* native_experience=rd::fpv::native::module_by_vtable(owner,0x19b5a98);
            if (native_experience) calculation=native_experience;
        }
    }
    // The carrier is free to spawn, so its own price-derived thresholds are
    // all zero. Reuse its operator's native thresholds instead of promoting
    // every inherited positive XP balance immediately to Elite.
    using Original=float (__thiscall*)(void*,unsigned);
    return at<Original>(0xC9B920)(calculation,level);
}
void __fastcall fpv_experience_init(void* experience,void*,unsigned context) {
    const auto* training=rd::fpv::native::spawning_training;
    if (training) {
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x10,&training->level,4);
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x14,&training->modifier,4);
    }
    using Original=void (__thiscall*)(void*,unsigned);
    at<Original>(0xA96FC0)(experience,context);
    if (training) {
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x18,&training->experience,4);
        using Publish=void (__thiscall*)(void*);
        at<Publish>(0xA969E0)(experience);
    } else if (rd::fpv::native::remember_initial_training(experience)) {
        api->log("fpv: hunter initial training source=%08x level=%u modifier=%d xp=%.3f",field<unsigned>(experience,8),
            field<unsigned>(experience,0x10),field<int>(experience,0x14),field<float>(experience,0x18));
    }
}
void __fastcall fpv_position(void* position,void*,const Float3* requested,const void* rotation) {
    Float3 value{};
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
        if(rd::airdrop::owns_position(position))return;
#endif
        value=drones.constrain_position(position,*requested);
    }
    using Original=void (__thiscall*)(void*,const Float3*,const void*);
    at<Original>(0xB53E90)(position,&value,rotation);
#ifdef RD_WEAPON_TARGETS
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    decks.moved(position);
    rd::landing::moved(position);
#endif
}
void __fastcall fpv_movement_event(void* writer,void*,const void* event) {
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_WEAPON_TARGETS
        // The handler publishes a second movement queue independent of
        // Position. It can contain terrain-snapped samples on sloped cells.
        if(rd::airdrop::owns_writer(writer,true))return;
#endif
        if (drones.managed_movement_event(writer)) return;
    }
    using Original=void (__thiscall*)(void*,const void*);
    at<Original>(0x9782E0)(writer,event);
}
#ifdef RD_WEAPON_TARGETS
__declspec(noinline) float __fastcall water_speed_factor(const void* terrain,const unsigned* uid,unsigned moving) {
    using Original=float (__thiscall*)(const void*,unsigned);
    const float stock=at<Original>(0xab0600)(terrain,moving);
    if(walk_log::enabled && uid && terrain && moving==1)
        walk_log::terrain[*uid%walk_log::terrain.size()]={*uid,field<unsigned>(terrain,0x6c),stock};
    if(!uid || !terrain || stock!=0.5f)return stock;
    const auto mask=field<unsigned>(terrain,0x6c);
    if(!rd::water::eligible(mask,moving,stock))return stock;
    // Same simulation ID lookup as the caller. Never use selection, visibility
    // or player ownership to decide simulation speed.
    using Resolve=void* (__thiscall*)(const unsigned*);
    const auto* unit=at<Resolve>(0xb00690)(uid);
    if(!unit || field<unsigned>(unit)!=0x199440c || field<unsigned>(unit,0x20)!=*uid)return stock;
    const auto* desc=field<const unsigned char*>(unit,0x28);
    if(!desc)return stock;
    const float value=rd::water::adjust(rd::water::profiles,desc+0xc,mask,moving,stock);
    if(value!=stock)api->log("water-speed: uid=%08x mask=%u terrain=%.4f -> %.6f",*uid,mask,stock,value);
    return value;
}
#include "../weapon_targets/water_speed_entry.h"

void __fastcall cargo_terrain_cover(void* visibility,void*,float value){
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    rd::airdrop::terrain_cover(visibility,value);
}
// B50E90 also writes velocity and terrain state after the inner position
// setter returns. Stop that full update while the parachute owns the pose.
void __fastcall native_mobile_pose(void* loc,void*,const Float3* point,unsigned surface,const Float3* velocity,
                                   float rate,const void* rotation,float ground,unsigned publish){
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        if(rd::airdrop::owns_position(loc))return;
    }
    using Native=void (__thiscall*)(void*,const Float3*,unsigned,const Float3*,float,const void*,float,unsigned);
    at<Native>(0xb50e90)(loc,point,surface,velocity,rate,rotation,ground,publish);
}
void __fastcall ground_motion(void* writer,void*,const void* event) {
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        if(rd::airdrop::owns_writer(writer))return;
    }
    at<void (__thiscall*)(void*,const void*)>(0x9782e0)(writer,event);
}
#endif
#ifdef RD_WEAPON_TARGETS
// C8F861 only sees a shared target descriptor. Pass an entity ID through
// nested hit rolls only for ammunition that uses the native ECM term.
thread_local unsigned roll_target=~0u;
struct RollTarget {
    unsigned previous=roll_target;
    RollTarget(const void* ammo,const void* target) {
        using namespace rd::weapon_targets;
        roll_target=target && tags::native_ecm(rd::weapon_targets::native::ammunition(ammo))
            ?field<unsigned>(target,0x60):~0u;
    }
    ~RollTarget(){roll_target=previous;}
};
float effective_ecm(unsigned victim,const void* descriptor) {
    if(victim==~0u || !descriptor)return 0.f;
    using Original=float (__thiscall*)(const void*);
    const float base=at<Original>(0xb9c0d0)(descriptor);
    return electronic_warfare.target_ecm(victim,descriptor,base);
}
float __fastcall roll_ecm(const void* descriptor,void*) {
    return effective_ecm(roll_target,descriptor);
}
#endif
void __fastcall fpv_hit_roll(void* rule,void*,const void* ammo,const unsigned* shooter,
                            const void* target,float distance,void* result) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    unsigned owner=shooter ? *shooter : ~0u;
    const bool fpv=rd::fpv::live::collision_ammo(ammo);
    if (fpv) owner=drones.shot_source(owner);
    using Original=void (__thiscall*)(void*,const void*,const unsigned*,const void*,float,void*);
#ifdef RD_WEAPON_TARGETS
    if(ammo && field<unsigned>(ammo)==0x19b00ac){
        const auto guid=field<rd::spectrum::Guid>(ammo,12);
        if(guid==rd::salvo::wt::salvo_command && shooter){
            void* plane=rd::salvo::targeting::resolve(*shooter);
            if(plane && field<unsigned>(plane)==0x199440c && rd::salvo::profile(field<void*>(plane,0x28)))
                rd::salvo::roll_inputs(ammo,rule,rd::salvo::find_round(plane));
        }else if(const auto* row=rd::spectrum::base(guid);row && row->defence && target){
            // Dual-purpose radar guns retain the base roll against surface
            // targets and projectiles. Their AA range channels are separate.
            void* victim=rd::salvo::targeting::resolve(field<unsigned>(target,0x60));
            if(!victim || field<unsigned>(victim)!=0x199440c ||
               rd::weapon_targets::native::unit_rank(victim)==rd::weapon_targets::Rank::Unit){
                using Find=void* (__cdecl*)(const void*,int);
                alignas(4) const auto original=row->guid;
                rd::salvo::roll_inputs(ammo,rule,at<Find>(0xb59d70)(original.data(),0));
            }
        }
    }
    RollTarget context(ammo,target);
#endif
    // Let retail calculate all modifiers, including the effective target ECM.
    at<Original>(0xC8F700)(rule,ammo,fpv ? &owner : shooter,target,distance,result);
    if (fpv && shooter && owner!=*shooter && result) {
        static unsigned previous_source=~0u;
        static float previous_probability=-1;
        const float probability=field<float>(result,4);
        if (previous_source!=owner || previous_probability!=probability) {
            previous_source=owner; previous_probability=probability;
            api->log("fpv: native accuracy drone=%08x hunter=%08x base=%.4f final=%.4f",*shooter,owner,
                     field<float>(result,0xc),probability);
        }
    }
}
bool __fastcall fpv_weapon_blocked(void* weapon,void*) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_AWACS
    const void* mount=weapon ? field<void*>(weapon,0x14) : nullptr;
    const void* ammo=mount ? field<void*>(mount,0xc) : nullptr;
    if(ammo && !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,
                            rd::awacs::data::radar_guid.data(),16))return true;
#ifdef RD_WEAPON_TARGETS
    if(ammo)for(const auto& reserve:rd::weapon_targets::data::evac_reserves)
        if(rd::weapon_targets::data::matches(static_cast<const unsigned char*>(ammo)+0xc,reserve))return true;
#endif
#endif
#ifdef RD_AIR_EW
    if(rd::air_ew::native::radar(ammo))return true;
#endif
#ifdef RD_WEAPON_TARGETS
    if (rd::fpv::live::collision_ammo(ammo) && drones.weapon_locked(weapon))return true;
#else
    if (drones.weapon_locked(weapon)) return true;
#endif
    using Original=bool (__thiscall*)(void*);
    return at<Original>(0xCE1E80)(weapon);
}
void __fastcall fpv_impact(void* engine,void*,void* shot) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
#ifdef RD_LOITERING
#ifdef RD_CRUISE
    if(shot && rd::cruise::ammo(field<void*>(shot)))return;
#endif
    if(loitering.suppress(shot))return;
#endif
#ifdef RD_WEAPON_TARGETS
    if(!weapon_targets.impact(shot))return;
#endif
#ifdef RD_ILLUMINATION
    if(shot&&rd::illumination::native::command(field<void*>(shot))) {
        illumination.impact(engine,shot);return;
    }
#endif
    if (shot && rd::fpv::live::collision_ammo(field<void*>(shot))) {
        drones.defer_impact(engine,shot);
        return;
    }
    using Original=void (__thiscall*)(void*,void*);
#ifdef RD_WEAPON_TARGETS
    rd::hull::Check hull(shot);
#endif
    at<Original>(0xCF8490)(engine,shot);
#ifdef RD_WEAPON_TARGETS
    if(hull.target!=~0u)
        api->log("mp-hull: tick=%u shot=%u target=%08x native=%u corrected=%u physical=%u offset=%.2f damage=%.4f",
            order_tick(),field<unsigned>(shot,0x5c),hull.target,unsigned(hull.direct),unsigned(hull.corrected),
            unsigned(hull.physical),hull.distance,hull.damage);
#endif
#if defined(RD_ILLUMINATION) && defined(RD_PCL_IMPACT)
    illumination.observe(shot);
#endif
#ifdef RD_FIREFIGHTER
    // CF8490 applies the unchanged native damage and computes the actual
    // scattered impact at shot+2C before our fire cleanup. +0C is the native
    // team pointer used by the retail smoke-spawn branch CF935A/CF945F.
    const auto* spec=shot?rd::firefighter::native::bomb(field<void*>(shot)):nullptr;
    if(spec)firefighter.impact(*spec,field<const void*>(shot,0xc),field<Float3>(shot,0x2c),api->log);
#endif
}
#ifdef RD_ILLUMINATION
unsigned __cdecl illumination_fx_environment(void* shot,const void* impact,unsigned type,unsigned hit,unsigned* material) {
    if(shot&&rd::illumination::native::impact_ammo(field<void*>(shot))) {
        if(material)*material=1;
        return 5; // Retail cluster FarGround branch; OnGround sticks to terrain.
    }
    using Original=unsigned (__cdecl*)(void*,const void*,unsigned,unsigned,unsigned*);
    return at<Original>(0xcfd4f0)(shot,impact,type,hit,material);
}
#endif
void __fastcall fpv_impact_fx(void* engine,void*,void* shot,const void* impact,unsigned hit,float scale) {
    const void* ammo=shot ? field<void*>(shot) : nullptr;
    using Original=void (__thiscall*)(void*,void*,const void*,unsigned,float);
#ifdef RD_ILLUMINATION
    if(rd::illumination::native::impact_ammo(ammo)) {
        alignas(4) std::array<unsigned char,0x68> visual{};std::memcpy(visual.data(),shot,visual.size());
        Float3 position=field<Float3>(shot,0x2c);project_ground(position);position.z+=rd::illumination::data::extra_height;
        std::memcpy(visual.data()+0x2c,&position,sizeof(position));
        const unsigned terrain=~0u;std::memcpy(visual.data()+4,&terrain,4);
        // FarGround's local flash is 500 units along its up vector. Keep that
        // vector vertical, then add another 500 only to the cosmetic origin.
        alignas(4) std::array<unsigned char,0xa4> visual_impact{};std::memcpy(visual_impact.data(),impact,visual_impact.size());
        const Float3 down{0,0,-1},zero{0,0,0};
        std::memcpy(visual_impact.data(),&down,sizeof(down));std::memcpy(visual_impact.data()+0xc,&zero,sizeof(zero));
        at<Original>(0xcfb220)(engine,visual.data(),visual_impact.data(),0,scale);
        api->log("illumination: elevated cluster FX extra_z=%.2f xyz=%.2f,%.2f,%.2f",rd::illumination::data::extra_height,position.x,position.y,position.z);
        return;
    }
#endif
    if (rd::fpv::live::collision_ammo(ammo) &&
        !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,rd::fpv::data::he_guid.data(),16)) {
        // Keep the damage record untouched. Only the native visual event uses
        // the terrain/airburst branch, as a tank HE shell does on a miss.
        // Retail CFD4F0 chooses ground material or air from the impact height;
        // CFB220 then emits the original explosion happening and its sound.
        alignas(4) std::array<std::uint8_t,0x68> visual{};
        std::memcpy(visual.data(),shot,visual.size());
        const unsigned terrain=~0u;
        std::memcpy(visual.data()+4,&terrain,4);
        at<Original>(0xCFB220)(engine,visual.data(),impact,0,scale);
        const auto position=field<Float3>(shot,0x2c);
        api->log("fpv: native HE explosion xyz=%.3f,%.3f,%.3f",position.x,position.y,position.z);
        return;
    }
    at<Original>(0xCFB220)(engine,shot,impact,hit,scale);
}
void* __cdecl fpv_damage(void* result,const void* ammo,const void* victim,const void* shot,
                        unsigned side,unsigned type,float distance,const void* position) {
    const bool fpv=rd::fpv::live::collision_ammo(ammo);
    // C842C0's top-attack branch returns side 4. DA3A20 passes the side
    // unchanged to C9B800, which reads the victim's native armor array.
#ifdef RD_WEAPON_TARGETS
    // The two strike payloads always use roof armour on a native hit. Leave
    // the light payload's hit side and the retail accuracy roll untouched.
    bool force_top=rd::fpv::live::scv_collision_ammo(ammo);
#else
    bool force_top=fpv;
#endif
#ifdef RD_MISSILES
    force_top=force_top || rd::missile::native::top_ammunition(ammo);
#endif
    const unsigned applied=rd::fpv::impact_side(force_top,side);
    using Original=void* (__cdecl*)(void*,const void*,const void*,const void*,unsigned,unsigned,float,const void*);
#ifdef RD_WEAPON_TARGETS
    const auto heat=rd::weapon_targets::native::heat_check(ammo,victim,shot,type,distance);
    const float separation=distance;
    if(heat.core)distance=0;
#endif
    void* value=at<Original>(0xCFA120)(result,ammo,victim,shot,applied,type,distance,position);
#ifdef RD_WEAPON_TARGETS
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        weapon_targets.damage(result,const_cast<void*>(victim),ammo,shot,type);
        if(heat.tracked && result)api->log("mp-heat: tick=%u shot=%u direct-core=%u offset=%.2f radius=%.2f side=%u armor=%u damage=%.4f",
            order_tick(),field<unsigned>(shot,0x5c),unsigned(heat.core),separation,heat.radius,
            applied,field<unsigned>(result,0x18),field<float>(result,0xc));
        if(victim && field<unsigned>(victim)==0x199440c) {
            const void* descriptor=field<void*>(victim,0x28);
            if(type==1)rd::weapon_targets::unman::filter_damage(result,type,descriptor);
            else if(type==2)rd::weapon_targets::armor::filter_damage(result,type,descriptor);
            auto* hull=rd::hull::current;
            if(type==2 && result && hull && hull->shot==shot && hull->target!=~0u &&
               hull->target==field<unsigned>(victim,0x20)){
                hull->physical=true;
                hull->distance=distance;
                hull->damage=field<float>(result,0xc);
            }
        }
    }
#endif
#ifdef RD_ILLUMINATION
    if(rd::illumination::native::impact_ammo(ammo)&&result) {
        const void* owner=shot?field<const void*>(shot,0xc):nullptr;
        const bool hostile=rd::illumination::native::enemy(owner,const_cast<void*>(victim));
        // C2C650's jump table: type 1 reads SuppressDamages (+B4),
        // type 2 reads PhysicalDamages (+AC). Preserve enemy suppression only.
        if(!hostile||type!=1) {const float zero=0;std::memcpy(static_cast<unsigned char*>(result)+0xc,&zero,4);}
        api->log("illumination: native damage target=%08x type=%u hostile=%u amount=%.5f",victim?field<unsigned>(victim,0x20):~0u,type,hostile?1u:0u,field<float>(result,0xc));
    }
#endif
    if (fpv && result) api->log("fpv: native damage target=%08x side_before=%u side=%u type=%u arme=%u armor=%u damage=%.4f",
        victim ? field<unsigned>(victim,0x20) : ~0u,side,applied,type,field<unsigned>(result,0x14),
        field<unsigned>(result,0x18),field<float>(result,0xc));
#ifdef RD_MISSILES
    if((rd::missile::native::ammunition(ammo) || rd::missile::native::top_ammunition(ammo)) && result) api->log(
        "%s: native damage target=%08x side_before=%u side=%u full_climb=%u type=%u arme=%u armor=%u damage=%.4f",
        rd::missile::native::label(rd::missile::native::hj8_ammunition(ammo)),
        victim ? field<unsigned>(victim,0x20) : ~0u,side,applied,
        rd::missile::native::top_ammunition(ammo)?1u:0u,type,field<unsigned>(result,0x14),
        field<unsigned>(result,0x18),field<float>(result,0xc));
#endif
    return value;
}
#endif

template<class T> void put(void* p, std::size_t offset, const T& value) {
    std::memcpy(static_cast<std::uint8_t*>(p) + offset, &value, sizeof(value));
}
void reset() {
    ability.end_battle(); identities.clear(); published.clear(); battle_world = nullptr; last_tick = 0;
    query_pending = false;
#ifdef RD_ENGINEER
    engineers.reset();published_engineers.clear();engineer_button=nullptr;
#endif
#ifdef RD_FIREFIGHTER
    firefighter.reset();
#endif
#ifdef RD_ILLUMINATION
    illumination.reset();published_reveal.clear();
#endif
#ifdef RD_AIR_EW
    airborne_ew.reset();
    ew_circles.publish({},13.f,0.f);
#endif
#ifdef RD_EW
    electronic_warfare.reset();
#endif
#ifdef RD_AWACS
    awacs.reset();awacs_panel::selected.clear();
#endif
#ifdef RD_MISSILES
    hj9.reset();
#endif
#ifdef RD_DATALINK
    datalink.reset();
#endif
#ifdef RD_WEAPON_TARGETS
    if(walk_log::enabled)walk_log::clear();
    weapon_targets.reset();decks.reset();rd::salvo::bursts.clear();approaches.clear();
    rd::missile::targeting::attack_orders.pending.clear();
    rd::airdrop::reset();rd::landing::reset();release_button=deck_button=nullptr;
    rd::zubr::reset();
    published_salvo.clear();salvo_button=disabled_position_slot=nullptr;
    published_scv.clear();scv_smoke_button=nullptr;
#endif
#ifdef RD_LOITERING
    loitering.reset();
#ifdef RD_CRUISE
    cruise.reset();
#endif
#endif
#ifdef RD_FPV
    reset_flight_paths();
    drones.reset(); published_drones.clear(); drone_button=nullptr;
#endif
}
bool clock(std::uint64_t& ms,bool advance=false) {
    void* world = global(0x201D31C);
    if (!world || !global(0x201D318)) { reset(); return false; }
    const auto tick = field<std::uint32_t>(world, 0x2bc);
    if (world != battle_world || tick < last_tick) {
        reset(); battle_world = world; ability.begin_battle(++battle);
    }
    last_tick = tick;
#ifdef RD_WEAPON_TARGETS
    // Query tasks may run repeatedly during a single step, or not at all.
    if(!advance){ms=static_cast<std::uint64_t>(tick)*200;return true;}
#else
    (void)advance;
#endif
#ifdef RD_DATALINK
    datalink.prune();
#endif
#ifdef RD_WEAPON_TARGETS
    decks.pump(tick,api->log);
    rd::airdrop::pump(tick);
    rd::landing::pump(tick,decks);
    rd::zubr::pump(tick);
    weapon_targets.pump(tick,[](void* ammo,void* source,void* unit,const Float3* origin,void* info,unsigned channel){
        return electronic_warfare.eligible(ammo,source,unit,origin,info,false,channel);
    });
#endif
#ifdef RD_LOITERING
    loitering.pump(tick);
#ifdef RD_CRUISE
    cruise.pump();
#endif
#endif
#ifdef RD_ENGINEER
    engineers.pump(tick);
#endif
#ifdef RD_ILLUMINATION
    illumination.pump(tick);
#endif
#ifdef RD_AIR_EW
#ifndef RD_WEAPON_TARGETS
    airborne_ew.pump(tick,api->log);
#endif
#endif
#ifdef RD_EW
    electronic_warfare.pump(tick);
#ifdef RD_AIR_EW
    std::vector<rd::air_ew::Circle> circles;
#ifdef RD_WEAPON_TARGETS
    rd::airdrop::sync_auras(electronic_warfare.airborne_trucks(),tick);
#endif
    for(const auto& c:electronic_warfare.circles())circles.push_back({c.first.x,c.first.y,c.second});
#ifdef RD_WEAPON_TARGETS
    // Transported vehicles can keep a live depiction even when absent
    // from simulation. Allow interpolation around the nearest live source.
    ew_circles.publish(std::move(circles),25.f*static_cast<float>(kUnitsPerMetre),0.f);
#else
    ew_circles.publish(std::move(circles));
#endif
#endif
#endif
#ifdef RD_AWACS
    awacs.pump(tick,api->log);
#endif
#ifdef RD_WEAPON_TARGETS
    approaches.pump(tick,salvo_carrier,send_salvo,rd::engineer::native::stop_state,api->log);
#endif
    ms = static_cast<std::uint64_t>(tick) * 200;
    return true;
}
UnitSnapshot snapshot(unsigned ui, const UnitPose& pose, const Binding& binding, bool commit=true) {
    auto found = identities.find(pose.entity);
    const bool known=found!=identities.end() && found->second.ui==ui && found->second.unit==pose.unit;
    if (commit && !known) {
        if (found != identities.end())
            ability.forget({battle, pose.entity, found->second.generation});
        identities[pose.entity] = {ui, pose.unit, ++next_generation};
    }
    const auto scale = [](const Float3& p) {
        return Vec3{p.x / kUnitsPerMetre, p.y / kUnitsPerMetre, p.z / kUnitsPerMetre};
    };
    UnitSnapshot unit;
    unit.key = {battle, pose.entity, (known||commit)?identities.at(pose.entity).generation:0};
    unit.descriptor = binding.config.descriptor;
    unit.position = scale(pose.position);
    unit.hull_forward = {pose.hull_forward.x, pose.hull_forward.y, pose.hull_forward.z};
    unit.alive = true; unit.locally_owned = true;
    return unit;
}
class Sink final : public SpawnSink {
    const void* team_;
public:
    explicit Sink(const void* team) : team_(team) {}
    std::uintptr_t context() const override {
        return reinterpret_cast<std::uintptr_t>(team_);
    }
    bool unit_pose(std::uint32_t entity, Vec3& position, Vec3& forward) override {
        UnitPose pose;
        if (!resolve_entity(entity, pose,false)) return false;
        const auto found=identities.find(entity);
        if(found==identities.end() || found->second.unit!=pose.unit ||
           found->second.ui!=field<unsigned>(pose.unit,0x1c))return false;
        position = Vec3{pose.position.x / kUnitsPerMetre,
                        pose.position.y / kUnitsPerMetre,
                        pose.position.z / kUnitsPerMetre};
        forward = Vec3{pose.hull_forward.x, pose.hull_forward.y, pose.hull_forward.z};
        return true;
    }
    bool ground_height(double x, double y, double& z) override {
        Float3 p{static_cast<float>(x * kUnitsPerMetre), static_cast<float>(y * kUnitsPerMetre),
                 static_cast<float>(z * kUnitsPerMetre)};
        if (!project_ground(p)) return false;
        z = p.z / kUnitsPerMetre; return true;
    }
    bool spawn(const SpawnRequest& request) override {
        const Binding* selected_binding = nullptr;
        for (const auto* binding : kBindings)
            if (binding->config.smoke_descriptor == request.smoke_descriptor) { selected_binding = binding; break; }
        if (!selected_binding) return false;
        const void* owner = request.context
                            ? reinterpret_cast<const void*>(request.context) : team_;
        Float3 p{static_cast<float>(request.position.x * kUnitsPerMetre),
                 static_cast<float>(request.position.y * kUnitsPerMetre),
                 static_cast<float>(request.position.z * kUnitsPerMetre)};
        void* created = rd::smoke::native::spawn(owner, selected_binding->smoke_guid, p);
#ifdef RD_WEAPON_TARGETS
        api->log("mp-event: tick=%u smoke=%u pos=%08x",order_tick(),created?1u:0u,rd::mp::location(p));
#endif
        api->log("smoke self: spawn=%p position=(%.2f,%.2f,%.2f)", created, p.x, p.y, p.z);
        return created != nullptr;
    }
};

#ifdef RD_WEAPON_TARGETS
// Only native replay/command delivery may mutate a selected unit. UI queries
// remain local, even when an order from the same player comes back.
void commit_action(const rd::salvo::Selection* selection,const rd::mp::Action& a){
    using rd::mp::Op;
    std::uint64_t ms=0;
    UnitPose p{};
    if(!clock(ms)||!selection||selection->size!=1||!selection->ids||
       !resolve_entity(selection->ids[0],p,false)||!rd::mp::valid_team(p.team)||
       !field<unsigned char>(p.unit,0x40)){
        api->log("mp: missing actor tick=%u serial=%u op=%u",last_tick,a.serial,static_cast<unsigned>(a.op));
        return;
    }
    const unsigned owner=field<unsigned>(p.unit,0x3c);
    if(!rd::mp::receipts.first(owner,a.serial))return;
    const auto actor=selection_digest(selection);
    bool ok=false;
    switch(a.op){
        case Op::Add:case Op::Undo:ok=rd::airdrop::edit_manifest(p.team,a);break;
        case Op::Board:ok=rd::landing::board(p,a.serial);break;
        case Op::Deck:
            ok=rd::zubr::ships.count(p.entity)?rd::zubr::start(p):decks.unload_single(p);
            break;
        case Op::Release:{
            rd::landing::start(p);
            const auto it=rd::landing::ships.find(p.entity);
            ok=it!=rd::landing::ships.end()&&it->second.ramp.requested;
            break;
        }
        case Op::Engineer:case Op::EngineerOff:
            ok=rd::engineer::native::supported(p.descriptor);
            if(ok)engineers.activate(p,last_tick,a.op==Op::Engineer);
            break;
        case Op::Drone:ok=drones.launch(p,last_tick);break;
        case Op::Smoke:{
            const auto* binding=binding_for(p.descriptor);
            if(!binding)break;
            const auto u=snapshot(field<unsigned>(p.unit,0x1c),p,*binding);
            constexpr unsigned slot=rd::weapon_targets::data::smoke_stock;
            const bool native_stock=rd::fpv::live::stock_capacity(p.unit,slot)==binding->config.capacity;
            if(native_stock)ability.sync_stock(u,rd::fpv::live::stock(p.unit,slot));
            Sink sink(p.team);
            const auto result=ability.activate(u,ms,sink);
            ok=result==Result::Fired;
            if(native_stock && ok){
                void* wm=rd::fpv::live::module(p.unit,0x19bf3a8);
                const unsigned cost=at<unsigned (__thiscall*)(void*,unsigned)>(0xda3570)(wm,slot);
                at<void (__thiscall*)(void*,unsigned,float)>(0xdaf890)(wm,slot,-static_cast<float>(cost));
                at<void (__thiscall*)(void*)>(0xdaf8f0)(wm);
            }
            api->log("smoke self: entity=%08x tick=%u result=%u remaining=%u",p.entity,last_tick,
                     static_cast<unsigned>(result),ability.view(u,ms).remaining);
            break;
        }
    }
    const auto payload=rd::mp::encode(a);
    api->log("mp: commit tick=%u owner=%u serial=%u op=%u accepted=%u args=%08x,%08x actor=%08x",last_tick,owner,a.serial,
             static_cast<unsigned>(a.op),ok?1u:0u,payload[7],payload[8],actor);
}

// Only the three private MUNA-derived supply modules get a replenishing
// reservoir. Preserve native range, movement, priorities and transfer costs.
// CF33CA initialises both stock fields from the same descriptor capacity.
void refill_oiler(void* u,const void* descriptor){
    using namespace rd::weapon_targets;
    const auto* key=static_cast<const unsigned char*>(descriptor)+12;
    if(!std::any_of(std::begin(data::oilers),std::end(data::oilers),
       [&](const auto& guid){return data::matches(key,guid);}))return;
    auto* supply=rd::fpv::live::module(u,0x19b9f60);
    if(!supply)return;
    const auto* spec=field<const unsigned char*>(supply,4);
    if(!spec || field<float>(spec,0x18)!=15000.f)return;
    const float capacity=field<float>(spec,0x18);
    for(unsigned offset:{0x14u,0x18u}){
        const float current=field<float>(supply,offset);
        if(current>=0.f && current<capacity)
            std::memcpy(static_cast<unsigned char*>(supply)+offset,&capacity,sizeof(capacity));
    }
}

// Order-independent diagnostics. Hash native gameplay modules, not render
// children, pointers, selection IDs or their registry allocation order.
void service_and_audit_step(){
    using rd::mp::mix;
    std::vector<unsigned> units,poses,values;
    for(unsigned w=0;w<32;++w){
        auto* table=reinterpret_cast<const void*>(0x2037d34+w*0x50);
        auto** entries=field<void**>(table);
        const unsigned n=field<unsigned>(table,4);
        if(!entries||n>65536)continue;
        for(unsigned j=0;j<n;++j){
            void* u=entries[j];
            if(!u||field<unsigned>(u)!=0x199440c||field<unsigned>(u,0x20)!=((w<<16)|j)||!field<unsigned char>(u,0x40))continue;
            auto* desc=field<void*>(u,0x28);
            auto* damage=rd::fpv::live::module(u,0x19b5b08);
            auto* loc=rd::fpv::live::module(u,0x19a1184);
            if(!damage||!loc||!desc)continue;
            refill_oiler(u,desc);
            unsigned key=field<unsigned>(u,0x3c);
            for(unsigned off=12;off<28;off+=4)key=mix(key,field<unsigned>(desc,off));
            units.push_back(key);
            const auto pos=field<Float3>(loc,0x30);
            if(walk_log::enabled)walk_log::observe(last_tick,(w<<16)|j,u,desc,damage,pos);
            const unsigned placed=mix(key,rd::mp::location(pos));
            poses.push_back(placed);
            unsigned h=mix(placed,rd::mp::quant(field<float>(damage,0x19c)));
            if(auto* wm=rd::fpv::live::module(u,0x19bf3a8)){
                auto* stocks=field<unsigned char*>(wm,0xc4);
                const unsigned count=field<unsigned>(wm,0xc8);
                if(stocks&&count<=256)for(unsigned k=0;k<count;++k){
                    h=mix(h,field<unsigned>(stocks,k*0x50));
                    h=mix(h,field<unsigned>(stocks,k*0x50+8));
                }
            }
            values.push_back(h);
        }
    }
    auto digest=[](std::vector<unsigned>& v){
        std::sort(v.begin(),v.end());
        unsigned h=2166136261u;
        for(unsigned x:v)h=rd::mp::mix(h,x);
        return h;
    };
    api->log("mp-state: tick=%u count=%u units=%08x poses=%08x combat=%08x",last_tick,
             static_cast<unsigned>(units.size()),digest(units),digest(poses),digest(values));
}
void __fastcall simulation_step(void* engine,void*){
    at<void (__thiscall*)(void*)>(0xab4990)(engine);
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    std::uint64_t ms=0;
    if(!clock(ms,true))return;
    drones.pump(last_tick);
    if(ability.has_pending()){
        Sink sink(nullptr);
        const auto n=ability.pump(ms,sink);
        if(n)api->log("smoke self: spread released=%u tick=%u",n,last_tick);
    }
    service_and_audit_step();
}
#endif
// The same engine task and scheduler used by Stop. A private marker is consumed
// at its simulation execute call, before it can become a native vehicle order.
bool enqueue(const std::vector<unsigned>& ids, unsigned action) {
    if (ids.empty() || ids.size() > 256 || !global(0x2006000)) return false;
    using Allocate = void* (__cdecl*)(unsigned, unsigned, unsigned, unsigned);
    using AllocateIds = void* (__thiscall*)(void*, unsigned);
    using Init = void* (__thiscall*)(void*);
    using Schedule = void (__thiscall*)(void*);
    auto* task = at<Allocate>(0x528C00)(1, 0x24, 1, field<unsigned>(reinterpret_cast<void*>(0x1d6b084)));
    if (!task) return false;
    std::memset(task, 0, 0x24);
    at<Init>(0x588A40)(task);
    put(task, 0, std::uintptr_t{0x1a1433c});
    put(task, 0xc, action);
    auto* list = reinterpret_cast<PropertyList32*>(static_cast<std::uint8_t*>(task) + 0x10);
    list->capacity = list->count = static_cast<unsigned>(ids.size()) + 1;
    list->data = reinterpret_cast<unsigned>(at<AllocateIds>(0x51F2E0)(list, list->count));
    if (!list->data) {
        list->capacity = list->count = 0;
        using Destroy = void* (__thiscall*)(void*, unsigned);
        at<Destroy>(0x1357430)(task, 1); return false;
    }
    put(reinterpret_cast<void*>(list->data), 0, hud_epoch);
    std::memcpy(reinterpret_cast<void*>(list->data + 4), ids.data(), ids.size() * sizeof(unsigned));
    at<Schedule>(0x58DA80)(task);
    return true;
}
void __cdecl execute(unsigned action, PropertyList32* ids, unsigned queued) {
    if (action != kAction && action != kQuery
#ifdef RD_WEAPON_TARGETS
        && action != kRelease && action != kDeckLaunch
#endif
#ifdef RD_ENGINEER
        && action != kEngineer
#endif
#ifdef RD_FPV
        && action != kDrone
#endif
       ) {
#ifndef RD_WEAPON_TARGETS
        // Native tasks still service due barrage puffs, so a long naval
        // barrage keeps running even when the selection changes.
        {
            std::lock_guard<std::recursive_mutex> guard(state_lock);
            if (ability.has_pending()) {
                std::uint64_t ms = 0;
                if (clock(ms)) {
                    Sink backlog(nullptr);
                    const auto released = ability.pump(ms, backlog);
                    if (released)
                        api->log("smoke self: spread released=%u tick=%u", released, last_tick);
                }
            }
        }
#endif
        using Original = void (__cdecl*)(unsigned, PropertyList32*, unsigned);
        at<Original>(0xCFE1D0)(action, ids, queued); return;
    }
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    std::uint64_t ms = 0;
    if (!ids || ids->count < 2 || ids->count > 257 || !ids->data ||
        field<unsigned>(reinterpret_cast<void*>(ids->data)) != hud_epoch) return;
    if (action == kQuery) query_pending = false;
#ifdef RD_WEAPON_TARGETS
    // Local HUD tasks may run on one peer only. Never reset the battle or
    // advance its clock while displaying an ability or submitting an order.
    if (!battle_world || global(0x201D31C)!=battle_world || !global(0x201D318)) return;
    ms=static_cast<std::uint64_t>(last_tick)*200;
#else
    if (!clock(ms)) return;
#endif
#ifdef RD_FPV
#ifndef RD_WEAPON_TARGETS
    drones.pump(last_tick);
#endif
    if (action == kQuery) published_drones.clear();
#endif
#ifdef RD_WEAPON_TARGETS
    if(action!=kQuery){
        using rd::mp::Op;
        const auto op=action==kAction?Op::Smoke:action==kEngineer?Op::Engineer:
                      action==kDrone?Op::Drone:action==kRelease?Op::Release:Op::Deck;
        bool enable=true;
        std::vector<UnitPose> actors;
        for(unsigned i=1;i<ids->count;++i){
            UnitPose p{};
            if(!resolve_ui_unit(field<unsigned>(reinterpret_cast<void*>(ids->data),i*4),p))continue;
            if(op==Op::Engineer&&engineers.view(p).active)enable=false;
            actors.push_back(p);
        }
        for(const auto& p:actors){
            const auto intent=op==Op::Engineer&&!enable?Op::EngineerOff:op;
            if(!rd::mp::submit(p,{intent,rd::mp::next()}))
                api->log("mp-send: invalid actor op=%u",static_cast<unsigned>(intent));
        }
        return;
    }
#else
    if (ability.has_pending()) {
        Sink backlog(nullptr);
        const auto released = ability.pump(ms, backlog);
        if (released) api->log("smoke self: spread released=%u tick=%u", released, last_tick);
    }
#endif
    if (action == kQuery) published.clear();
#ifdef RD_WEAPON_TARGETS
    if(action==kQuery){published_salvo.clear();published_scv.clear();rd::airdrop::published.clear();}
#endif
#ifdef RD_ENGINEER
    if(action==kQuery)published_engineers.clear();
#endif
#ifdef RD_ILLUMINATION
    if(action==kQuery)published_reveal.clear();
#endif
#ifdef RD_AWACS
    if(action==kQuery)awacs_panel::selected.clear();
#endif
#ifdef RD_ENGINEER
    bool engineer_enable=true;
    if(action==kEngineer)for(unsigned i=1;i<ids->count;++i){UnitPose p;
        if(resolve_ui_unit(field<unsigned>(reinterpret_cast<void*>(ids->data),i*4),p)&&engineers.view(p).active){engineer_enable=false;break;}}
#endif
    for (unsigned i = 1; i < ids->count; ++i) {
        const auto id = field<unsigned>(reinterpret_cast<void*>(ids->data), i * 4);
#ifdef RD_AWACS
        if(action==kQuery && id!=~0u)awacs_panel::publish(id);
#endif
        UnitPose pose;
        const Binding* binding = resolve_ui_unit(id, pose) ? binding_for(pose.descriptor) : nullptr;
#ifdef RD_WEAPON_TARGETS
        if(action==kQuery && binding && rd::illumination::native::guid(pose.descriptor,rd::weapon_targets::data::scv_unit))
            published_scv.insert(id);
        if(action==kQuery && pose.unit)
            if(const auto* spec=rd::salvo::profile(pose.descriptor))
                published_salvo[id]=rd::fpv::live::stock(pose.unit,spec->stock);
        if(action==kQuery && (rd::airdrop::carrier(pose.descriptor)||rd::naval::dual_deck(pose.unit)
            ||rd::naval::is(pose.unit,rd::weapon_targets::data::lst_ship)||rd::naval::is(pose.unit,rd::weapon_targets::data::zubr_ship)))
            rd::airdrop::published[id]=pose.entity;
#endif
#ifdef RD_ENGINEER
        if(pose.unit&&rd::engineer::native::supported(pose.descriptor)){
            if(action==kEngineer)engineers.activate(pose,last_tick,engineer_enable);
            published_engineers[id]=engineers.view(pose);
        }
        if(action==kEngineer)continue;
#endif
#ifdef RD_ILLUMINATION
        if(action==kQuery)published_reveal[id]=pose.descriptor&&illumination.supported(pose.descriptor);
#endif
#ifdef RD_FPV
        if (binding) {
            if (action == kDrone) drones.launch(pose,last_tick);
            published_drones[id]=drones.view(pose);
        }
        if (action == kDrone) continue;
#endif
        if (!binding) {
            published[id] = {};
            continue;
        }
#ifdef RD_WEAPON_TARGETS
        const auto unit = snapshot(field<unsigned>(pose.unit,0x1c), pose, *binding, false);
        constexpr unsigned slot=rd::weapon_targets::data::smoke_stock;
        const bool native_stock=pose.unit && rd::fpv::live::stock_capacity(pose.unit,slot)==binding->config.capacity;
        published[id]=ability.view(unit,ms,native_stock?rd::fpv::live::stock(pose.unit,slot):~0u);
#else
        auto unit = snapshot(field<unsigned>(pose.unit,0x1c), pose, *binding);
        Result result = Result::Ready;
        if (action == kAction) {
            Sink sink(pose.team);
            result = ability.activate(unit, ms, sink);
        }
        const auto view = ability.view(unit, ms);
        published[id] = view;
        if (action == kAction)
            api->log("smoke self: entity=%08x tick=%u result=%u remaining=%u thread=%lu",
                     pose.entity, last_tick, static_cast<unsigned>(result), view.remaining, GetCurrentThreadId());
#endif
    }
}

// SmartText owns a managed UTF-16 string. Keep all native refcount operations in
// native constructors/assignments/destructors, including saved original labels.
struct Text { unsigned type = 3, token = 0, string = 0, object = 0; };
using AssignText = void* (__thiscall*)(Text*, const Text*);
using DestroyText = void (__thiscall*)(Text*);
#ifdef RD_FPV
// Adapt the native information panel's rows, without giving the hunter a
// fireable weapon or changing simulation descriptors for presentation.
void __fastcall fpv_card_row(void* self,void*,void** slot,const void* name,const void* hint,
                             float value,float maximum,const Text* display) {
    using Original=void (__thiscall*)(void*,void**,const void*,const void*,float,float,const Text*);
    void* list=field<void*>(self,0xf0);
    void* mount=list && field<unsigned>(self,0xf4) ? field<void*>(list) : nullptr;
    void* ammo=mount ? field<void*>(mount,0xc) : nullptr;
    const bool inventory=ammo && field<std::uintptr_t>(ammo)==0x19b00ac &&
        !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,rd::fpv::data::inventory_guid.data(),16);
    const bool light_inventory=ammo && field<std::uintptr_t>(ammo)==0x19b00ac &&
        !std::memcmp(static_cast<const std::uint8_t*>(ammo)+0xc,rd::fpv::light_inventory.data(),16);
    const bool fpv=inventory || light_inventory || rd::fpv::live::collision_ammo(ammo);
    const auto offset=reinterpret_cast<std::uintptr_t>(slot)-reinterpret_cast<std::uintptr_t>(self);
#ifdef RD_WEAPON_TARGETS
    value=rd::weapon_targets::panel::range_bar(mount,offset,value,maximum);
#endif
    const wchar_t* literal=nullptr;
    if (fpv) {
        if (offset==0xc0 || offset==0xc4) { literal=L"750 m"; value=33.3333f; }
#ifdef RD_WEAPON_TARGETS
        else if (offset==0xd0 && (inventory || rd::fpv::live::scv_collision_ammo(ammo))) { literal=L"15"; value=50.0f; }
        else if (offset==0xd4 && (inventory || rd::fpv::live::scv_collision_ammo(ammo))) { literal=L"7"; value=70.0f; }
#endif
        else if (offset==0xd0) { literal=L"10"; value=33.3333f; }
        else if (offset==0xd4) { literal=L"5"; value=50.0f; }
        else if (offset==0xd8) { literal=L"109"; value=36.3333f; }
        else if (offset==0xdc) { literal=L"100 km"; value=100.0f; }
    }
    if (!literal) { at<Original>(0x11ebc00)(self,slot,name,hint,value,maximum,display); return; }
    struct BorrowedWide { const wchar_t* data; unsigned padding[3]; unsigned size,capacity; };
    const unsigned length=static_cast<unsigned>(lstrlenW(literal));
    // MSVC's native wstring uses inline storage below capacity 8. This
    // borrowed layout contains an external pointer, even for short numbers.
    BorrowedWide source{literal,{},length,std::max(length,8u)};
    unsigned shared=0;
    using MakeString=void* (__thiscall*)(unsigned*,const void*);
    at<MakeString>(0x4D7C80)(&shared,&source);
    Text text;
    using MakeText=void* (__thiscall*)(Text*,const unsigned*,unsigned);
    at<MakeText>(0x731050)(&text,&shared,0);
    std::array<unsigned,2> label{},tooltip{};
    if (offset==0xdc) {
        using Name=void* (__thiscall*)(void*,const char*);
        // Existing localized unit-panel keys, not newly registered UI objects.
        at<Name>(0x4F7420)(label.data(),"AUTONOMY");
        at<Name>(0x4F7420)(tooltip.data(),"HAUTONOMY");
        name=label.data(); hint=tooltip.data();
    }
    at<Original>(0x11ebc00)(self,slot,name,hint,value,maximum,&text);
    at<DestroyText>(0x732230)(&text);
    using DestroyString=void (__thiscall*)(void*);
    at<DestroyString>(0x4F92A0)(&shared);
    // 4F7420 creates an eight-byte value token, not a shared string.
    // Its hash words have no refcount or destructor. Calling 4F9270 on
    // them treats the hash as an address and corrupts unrelated memory.
    api->log("fpv: native weapon card row=%x inventory=%u",static_cast<unsigned>(offset),inventory?1u:0u);
}
#endif
void set_label(void* button, const char* label) {
    wchar_t wide[64]{};
    const auto length = MultiByteToWideChar(CP_UTF8, 0, label, -1, wide, 64) - 1;
    if (length <= 0) return;
    struct BorrowedWide { const wchar_t* data; unsigned padding[3]; unsigned size, capacity; };
    // A borrowed buffer always uses external storage. Keep its logical length
    // exact so centering a short caption doesn't include trailing spaces.
    BorrowedWide source{wide, {}, static_cast<unsigned>(length), std::max(8u,static_cast<unsigned>(length))};
    unsigned shared = 0;
    using MakeString = void* (__thiscall*)(unsigned*, const void*);
    at<MakeString>(0x4D7C80)(&shared, &source);
    Text text;
    using MakeText = void* (__thiscall*)(Text*, const unsigned*, unsigned);
    at<MakeText>(0x731050)(&text, &shared, 0);
    using SetText = void (__thiscall*)(void*, const Text*);
    at<SetText>(0x11737A0)(static_cast<std::uint8_t*>(button) + 8, &text);
    at<DestroyText>(0x732230)(&text);
    using DestroyString = void (__thiscall*)(unsigned*);
    at<DestroyString>(0x4F92A0)(&shared);
}
#if defined(RD_ENGINEER) || defined(RD_WEAPON_TARGETS)
void set_action_help(void* button,const char* title,const char* help) {
    Text texts[3];
    const char* captions[]{title,help,""};
    for(unsigned i=0;i<3;++i){
        wchar_t wide[256]{};
        const auto length=MultiByteToWideChar(CP_UTF8,0,captions[i],-1,wide,256)-1;
        struct BorrowedWide {const wchar_t* data;unsigned padding[3];unsigned size,capacity;};
        BorrowedWide source{wide,{},static_cast<unsigned>(length),std::max(8u,static_cast<unsigned>(length))};
        unsigned shared=0;
        using MakeString=void* (__thiscall*)(unsigned*,const void*);
        at<MakeString>(0x4d7c80)(&shared,&source);
        using MakeText=void* (__thiscall*)(Text*,const unsigned*,unsigned);
        at<MakeText>(0x731050)(&texts[i],&shared,0);
        using DestroyString=void (__thiscall*)(unsigned*);
        at<DestroyString>(0x4f92a0)(&shared);
    }
    using Help=void (__thiscall*)(void*,const Text*,const Text*,const Text*);
    at<Help>(0x1173860)(static_cast<std::uint8_t*>(button)+8,&texts[0],&texts[1],&texts[2]);
    for(auto& text:texts)at<DestroyText>(0x732230)(&text);
}
#endif
struct Label { Text original, desired; unsigned remaining = ~0u, capacity = 0; bool replaced = false; };
std::map<void*, Label> labels;
void clear_labels() {
    for (auto& item : labels) {
        at<DestroyText>(0x732230)(&item.second.original);
        at<DestroyText>(0x732230)(&item.second.desired);
    }
    labels.clear();
}
std::vector<unsigned> selected(void* root) {
    using GetWorld = void* (__thiscall*)(void*);
    void* world = at<GetWorld>(0x93DB30)(field<void*>(root, 0xc0));
    if (!world) return {};
    void* selection = field<void*>(world, 0x24);
    if (!selection) return {};
    auto n = field<unsigned>(selection, 0x1c);
    auto* p = field<const unsigned*>(selection, 0x18);
    if (field<unsigned>(selection, 0x3c)) {
        n = field<unsigned>(selection, 0x3c); p = field<const unsigned*>(selection, 0x38);
    }
    if (!n || n > 256 || !p) return {};
    return {p, p + n};
}
bool supported(const std::vector<unsigned>& ids) {
    if (ids.empty()) return false;
    for (auto id : ids) {
        auto value = published.find(id);
        if (value == published.end() || value->second.result == Result::Unsupported) return false;
    }
    return true;
}
void bind_smoke(void* root, void* button, bool show = true) {
    // Fixed action rows contain three reusable native buttons, including empty
    // slots. Bind an unused slot through the same routine as the native HUD.
    void* orders = field<void*>(field<void*>(field<void*>(field<void*>(root, 0xc0), 0x14), 0x18), 0x8c);
    const auto count = field<unsigned>(orders, 0x48);
    auto* descriptors = field<void**>(orders, 0x44);
    if (count > 64 || !descriptors) return;
    for (unsigned i = 0; i < count; ++i) {
        if (field<unsigned>(descriptors[i], 0x30) != 10) continue;
        using Bind = void (__thiscall*)(void*, const std::uint8_t*, void*, unsigned, void*);
        const std::uint8_t flags[2]{static_cast<std::uint8_t>(show),static_cast<std::uint8_t>(show)};
        at<Bind>(0x11C9EE0)(root, flags, descriptors[i], 0x20, button);
        return;
    }
}
void refresh(void* root) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    const auto ids = selected(root);
    // Only the native simulation task resolves live entities and reads its
    // clock. UI polling uses wall time solely to limit query traffic.
    const auto wall = GetTickCount64();
    if ((!ids.empty()
#ifdef RD_AWACS
         || (global(0x201D31C) && global(0x201D318))
#endif
#ifdef RD_FPV
         || drones.active()
#endif
        ) && !query_pending && wall - last_query >= 100) {
        last_query = wall;
        query_pending = enqueue(ids.empty() ? std::vector<unsigned>{~0u} : ids, kQuery);
    }
    bool reveal=false;
#ifdef RD_ILLUMINATION
    reveal=!ids.empty()&&std::all_of(ids.begin(),ids.end(),[](unsigned id){const auto p=published_reveal.find(id);return p!=published_reveal.end()&&p->second;});
#endif
    bool salvo=false;
#ifdef RD_WEAPON_TARGETS
    salvo=!ids.empty() && std::all_of(ids.begin(),ids.end(),[](unsigned id){return published_salvo.count(id)!=0;});
#endif
    const bool use = supported(ids)&&!reveal&&!salvo;
    bool separate_smoke=false;
#ifdef RD_WEAPON_TARGETS
    separate_smoke=reveal && scv_selection(ids) && supported(ids);
#endif
    unsigned remaining = ~0u;
    unsigned capacity = 0;
    bool ready = false;
    if (use || separate_smoke) {
        for (auto id : ids) {
            const auto v = published.at(id);
            if (v.remaining < remaining) { remaining = v.remaining; capacity = v.capacity; }
            ready |= v.result == Result::Ready;
        }
    }
    const auto count = field<unsigned>(root, 0x120);
    auto* buttons = field<void**>(root, 0x11c);
    if (count > 16 || !buttons) return;
#ifdef RD_WEAPON_TARGETS
    const auto selected_aircraft=ids.size()==1?rd::airdrop::published.find(ids.front()):rd::airdrop::published.end();
    if(release_button && (std::find(buttons,buttons+count,release_button)==buttons+count||
       field<unsigned>(release_button,0xc0)!=kRelease))release_button=nullptr;
    const bool zubr=selected_aircraft!=rd::airdrop::published.end()&&rd::zubr::ships.count(selected_aircraft->second);
    if(selected_aircraft==rd::airdrop::published.end()||zubr){
        if(release_button){bind_smoke(root,release_button,false);release_button=nullptr;}
    }else{
        auto plane=rd::airdrop::planes.find(selected_aircraft->second);
        auto ship=rd::landing::ships.find(selected_aircraft->second);
        const bool sea=ship!=rd::landing::ships.end();
        const auto n=sea?ship->second.cargo.size():(plane==rd::airdrop::planes.end()?0:plane->second.loads.size());
        for(unsigned i=3;!release_button&&i<count;++i){
            auto* b=buttons[i];
            if(!b||b==disabled_position_slot||field<unsigned>(b)!=0x19fa75c||field<unsigned>(b,0xc0)!=~0u)continue;
            bind_smoke(root,b);
            if(field<unsigned>(b,0xc0)!=10)continue;
            at<void (__thiscall*)(void*,void*,unsigned)>(0x1169460)(static_cast<unsigned char*>(b)+8,
                static_cast<unsigned char*>(root)+0xb0,kRelease);

            release_button=b;
        }
        if(release_button){
            set_action_help(release_button,"RELEASE ",sea?"Stop, open the stern gate and launch all landing units.":"Select a ground point to fly over and drop cargo.");
            set_label(release_button,("RELEASE "+std::to_string(n)).c_str());
            at<void (__thiscall*)(void*,unsigned)>(0x1169360)(static_cast<unsigned char*>(release_button)+8,n&&(!sea||!ship->second.ramp.requested)?1u:0u);
        }
    }
    // With only the forward berth occupied the stock slot must stay
    // free to accept a second helicopter. Supply UNLOAD for this case.
    if(deck_button&&(std::find(buttons,buttons+count,deck_button)==buttons+count||
       field<unsigned>(deck_button,0xc0)!=kDeckLaunch))deck_button=nullptr;
    const bool single=zubr||(selected_aircraft!=rd::airdrop::published.end()&&decks.single(selected_aircraft->second));
    if(!single&&deck_button){bind_smoke(root,deck_button,false);deck_button=nullptr;}
    if(single){
        for(unsigned i=3;!deck_button&&i<count;++i){
            auto* b=buttons[i];
            if(!b||b==disabled_position_slot||field<unsigned>(b)!=0x19fa75c||field<unsigned>(b,0xc0)!=~0u)continue;
            bind_smoke(root,b);
            if(field<unsigned>(b,0xc0)!=10)continue;
            at<void (__thiscall*)(void*,void*,unsigned)>(0x1169460)(static_cast<unsigned char*>(b)+8,
                static_cast<unsigned char*>(root)+0xb0,kDeckLaunch);
            deck_button=b;
        }
        if(deck_button){
            set_action_help(deck_button,"UNLOAD",zubr?"Unload on land. At sea, launch amphibians and take others to shore.":"Stop and launch the helicopter on deck.");
            set_label(deck_button,"UNLOAD");
            const bool enabled=!zubr||rd::zubr::can_unload(selected_aircraft->second);
            at<void (__thiscall*)(void*,unsigned)>(0x1169360)(static_cast<unsigned char*>(deck_button)+8,enabled?1u:0u);
        }
    }
    if(salvo_button && (std::find(buttons,buttons+count,salvo_button)==buttons+count ||
       field<unsigned>(salvo_button,0xc0)!=kFullSalvo))salvo_button=nullptr;
    if(!salvo && salvo_button){
        bind_smoke(root,salvo_button,false);
        salvo_button=nullptr;
    }
    if(salvo){
        // Use the private order's native slot when present. Never commandeer Fire Pos.
        for(unsigned i=0;i<count;++i){
            auto* b=buttons[i];
            if(!b || field<unsigned>(b)!=0x19fa75c)continue;
            if(b==disabled_position_slot && field<unsigned>(b,0xc0)==~0u){
                set_label(b,"Full Salvo");
                continue;
            }
            if(field<unsigned>(b,0xc0)!=10)continue;
            if(salvo_button)bind_smoke(root,salvo_button,false);
            salvo_button=b;
            break;
        }
        if(salvo_button){
            auto* control=static_cast<std::uint8_t*>(salvo_button)+8;
            if(field<unsigned>(salvo_button,0xc0)!=kFullSalvo){
                using Callback=void (__thiscall*)(void*,void*,unsigned);
                at<Callback>(0x1169460)(control,static_cast<std::uint8_t*>(root)+0xb0,kFullSalvo);
                set_action_help(salvo_button,"Full Salvo","Pick a point beyond twice the turn radius. Fly closer if needed, then fire remaining radar missiles within 1.5x current air range.");
            }
            set_label(salvo_button,"Full Salvo");
            const bool loaded=std::any_of(ids.begin(),ids.end(),[](unsigned id){return published_salvo.at(id)>0;});
            at<void (__thiscall*)(void*,unsigned)>(0x1169360)(control,loaded?1u:0u);
        }
    }
#endif
#ifdef RD_FPV
    // Callback argument one is an event-context pointer, NOT the button.
    // Give the drone its own callback action so it cannot alias Smoke Pos.
    if (drone_button && std::find(buttons,buttons+count,drone_button)==buttons+count)
        drone_button=nullptr;
#endif
#ifdef RD_WEAPON_TARGETS
    // The SCV keeps native order 10 for Reveal Pos. Self smoke has its
    // own callback and may only claim a free upper slot.
    if(scv_smoke_button && (std::find(buttons,buttons+count,scv_smoke_button)==buttons+count ||
       field<unsigned>(scv_smoke_button,0xc0)!=kAction))scv_smoke_button=nullptr;
    if(!separate_smoke && scv_smoke_button){
        bind_smoke(root,scv_smoke_button,false);
        scv_smoke_button=nullptr;
    }
    if(separate_smoke){
        for(unsigned i=3;!scv_smoke_button && i<count;++i){
            auto* b=buttons[i];
            if(!b || b==disabled_position_slot || field<unsigned>(b)!=0x19fa75c ||
               field<unsigned>(b,0xc0)!=~0u)continue;
            bind_smoke(root,b);
            if(field<unsigned>(b,0xc0)!=10)continue;
            using Callback=void (__thiscall*)(void*,void*,unsigned);
            at<Callback>(0x1169460)(static_cast<std::uint8_t*>(b)+8,static_cast<std::uint8_t*>(root)+0xb0,kAction);
            set_action_help(b,"Smoke Self","Deploy the vehicle's own smoke screen.");
            scv_smoke_button=b;
        }
        if(scv_smoke_button){
            set_label(scv_smoke_button,View{Result::Ready,remaining,capacity,0}.label().c_str());
            at<void (__thiscall*)(void*,unsigned)>(0x1169360)(static_cast<std::uint8_t*>(scv_smoke_button)+8,ready?1u:0u);
        }
    }
#endif
    bool bound = false;
    for (unsigned i = 0; i < count; ++i) {
        void* button = buttons[i];
        if (!button || field<std::uintptr_t>(button) != 0x19fa75c) continue;
#ifdef RD_WEAPON_TARGETS
        if(reveal && button==disabled_position_slot && field<unsigned>(button,0xc0)==~0u){
            set_label(button,"REVEAL POS");
            continue;
        }
#endif
        // Reserve the bottom three slots for retail commands. Extra actions
        // use the upper row even when a retail slot is currently empty.
        if (use && !bound && (count != 6 || i >= 3) && field<unsigned>(button, 0xc0) == ~0u) bind_smoke(root, button);
        if (field<unsigned>(button, 0xc0) != 10 || bound) continue;
        bound = true;
        auto found = labels.find(button);
        if (use||reveal) {
            if (found == labels.end()) {
                auto& l = labels[button];
                at<AssignText>(0x7329F0)(&l.original, reinterpret_cast<const Text*>(static_cast<std::uint8_t*>(button) + 0x100));
                found = labels.find(button);
                api->log("smoke self: HUD connected button=%p thread=%lu", button, GetCurrentThreadId());
            }
            auto& label = found->second;
            if (!label.replaced || (!reveal && label.capacity!=capacity) || label.remaining != (reveal?0x5245564cu:remaining)) {
                const auto caption=reveal?std::string("REVEAL POS"):View{Result::Ready, remaining, capacity, 0}.label();
                set_label(button, caption.c_str());
                at<AssignText>(0x7329F0)(&label.desired, reinterpret_cast<const Text*>(static_cast<std::uint8_t*>(button) + 0x100));
                label.capacity = capacity; label.remaining = reveal?0x5245564cu:remaining; label.replaced = true;
            }
            using EqualText = bool (__thiscall*)(const Text*, const Text*);
            if (!at<EqualText>(0x732A80)(&label.desired, reinterpret_cast<const Text*>(static_cast<std::uint8_t*>(button) + 0x100))) {
                using SetText = void (__thiscall*)(void*, const Text*);
                at<SetText>(0x11737A0)(static_cast<std::uint8_t*>(button) + 8, &label.desired);
            }
            using Enable = void (__thiscall*)(void*, unsigned);
            if(!reveal)at<Enable>(0x1169360)(static_cast<std::uint8_t*>(button) + 8, ready ? 1 : 0);
        } else if (found != labels.end() && found->second.replaced) {
            using EqualText = bool (__thiscall*)(const Text*, const Text*);
            using SetText = void (__thiscall*)(void*, const Text*);
            if (at<EqualText>(0x732A80)(&found->second.desired, reinterpret_cast<const Text*>(static_cast<std::uint8_t*>(button) + 0x100)))
                at<SetText>(0x11737A0)(static_cast<std::uint8_t*>(button) + 8, &found->second.original);
            found->second.replaced = false;
        }
    }
#ifdef RD_ENGINEER
    const bool engineer_use=!ids.empty()&&std::all_of(ids.begin(),ids.end(),[](unsigned id){
        const auto p=published_engineers.find(id);return p!=published_engineers.end()&&p->second.supported;});
    const bool engineer_on=engineer_use&&std::any_of(ids.begin(),ids.end(),[](unsigned id){return published_engineers.at(id).active;});
    if(engineer_button&&std::find(buttons,buttons+count,engineer_button)==buttons+count)engineer_button=nullptr;
    if(engineer_button&&field<unsigned>(engineer_button,0xc0)!=kEngineer){
        // Retail rebinds this shared slot when selection changes. Release our
        // latch before returning the button to another unit's native command.
        using Flag=void (__thiscall*)(void*,unsigned);
        at<Flag>(0x11693e0)(engineer_button,0);
        at<Flag>(0x1169490)(engineer_button,0);
        engineer_button=nullptr;
    }
    if(!engineer_use&&engineer_button){
        using Flag=void (__thiscall*)(void*,unsigned);
        at<Flag>(0x11693e0)(engineer_button,0);
        at<Flag>(0x1169490)(engineer_button,0);
        bind_smoke(root,engineer_button,false);engineer_button=nullptr;
    }
    if(engineer_use){
        for(unsigned i=count==6?3u:0u;!engineer_button&&i<count;++i){
            void* b=buttons[i];if(!b||field<std::uintptr_t>(b)!=0x19fa75c||field<unsigned>(b,0xc0)!=~0u)continue;
            bind_smoke(root,b);if(field<unsigned>(b,0xc0)!=10)continue;
            using Callback=void (__thiscall*)(void*,void*,unsigned);
            at<Callback>(0x1169460)(static_cast<std::uint8_t*>(b)+8,static_cast<std::uint8_t*>(root)+0xb0,kEngineer);
            set_action_help(b,"ENGINEER","Toggle automatic wreck clearance. Search 500 m; work within 25 m, aim 1 s, reload 10 s per squad. A new order cancels the task.");
            engineer_button=b;api->log("engineer: HUD connected button=%p",b);
        }
        if(engineer_button){
            set_label(engineer_button,engineer_on?"ENGINEER ON":"ENGINEER");
            using Enable=void (__thiscall*)(void*,unsigned);
            at<Enable>(0x1169360)(static_cast<std::uint8_t*>(engineer_button)+8,1);
            // Native latched button sequence, also used by retail 11CA5B6.
            at<Enable>(0x11693e0)(engineer_button,0);
            at<Enable>(0x1169490)(engineer_button,engineer_on?1u:0u);
            at<Enable>(0x11693e0)(engineer_button,engineer_on?1u:0u);
        }
    }
#endif
#ifdef RD_FPV
    bool drone_use = !ids.empty();
    bool drone_ready = false;
    rd::fpv::InventoryDisplay inventory;
    for (auto id:ids) {
        const auto it=published_drones.find(id);
        if (it==published_drones.end() || !it->second.supported) { drone_use=false; break; }
        inventory.include(it->second.remaining,it->second.capacity);
        drone_ready |= it->second.ready;
    }
    if (drone_button && field<unsigned>(drone_button,0xc0)!=kDrone) drone_button=nullptr;
    if (!drone_use && drone_button) {
        bind_smoke(root,drone_button,false); drone_button=nullptr;
    }
    if (drone_use) {
        for (unsigned i=count==6 ? 3u : 0u; !drone_button && i<count; ++i) {
            void* b=buttons[i];
            if (!b || field<std::uintptr_t>(b)!=0x19fa75c) continue;
            // Keep the Smoke Self button and all original commands. Reuse
            // another genuinely empty native slot, or our previous slot.
#ifdef RD_WEAPON_TARGETS
            if(b==disabled_position_slot)continue;
#endif
            if (field<unsigned>(b,0xc0)!=~0u) continue;
            bind_smoke(root,b);
            if (field<unsigned>(b,0xc0)!=10) continue;
            using Callback=void (__thiscall*)(void*,void*,unsigned);
            at<Callback>(0x1169460)(static_cast<std::uint8_t*>(b)+8,
                                  static_cast<std::uint8_t*>(root)+0xb0,kDrone);
            drone_button=b;
            api->log("fpv: HUD connected button=%p action=%x",b,kDrone);
        }
        if (drone_button) {
            const auto label=inventory.label();
            set_label(drone_button,label.c_str());
            using Enable=void (__thiscall*)(void*,unsigned);
            at<Enable>(0x1169360)(static_cast<std::uint8_t*>(drone_button)+8,drone_ready?1u:0u);
        }
    }
#endif
}
void __fastcall update(void* root, void*, void* frame) {
    using Original = void (__thiscall*)(void*, void*);
    at<Original>(0x11D0A60)(root, frame);
#ifdef RD_FPV
    if (rd::fpv::hud::ensure_six_buttons(root)) api->log("fpv: advanced orders expanded to 2x3");
#endif
    refresh(root);
}
void __fastcall click(void* self, void*, void* button, unsigned action) {
#ifdef RD_WEAPON_TARGETS
    if(action==kDeckLaunch){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto ids=selected(static_cast<std::uint8_t*>(self)-0xb0);
        if(ids.size()!=1)return;
        const auto it=rd::airdrop::published.find(ids.front());
        if(it==rd::airdrop::published.end())return;
        if(rd::zubr::ships.count(it->second) && !rd::zubr::can_unload(it->second))return;
        enqueue(ids,kDeckLaunch);return;
    }
    if(action==kRelease){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto ids=selected(static_cast<std::uint8_t*>(self)-0xb0);
        if(ids.size()!=1||!rd::airdrop::published.count(ids.front()))return;
        const auto id=rd::airdrop::published.at(ids.front());
        if(rd::landing::ships.count(id)){enqueue(ids,kRelease);return;}
        rd::airdrop::selected_plane=id;
        api->log("airdrop: selecting drop point aircraft=%08x",id);
        // Fire Position supplies a point cursor. This unarmed plane has no
        // eligible turret, so start the point picker directly (120917C).
        auto* hud=field<void*>(self,0xc0);
        auto* orders=at<void* (__thiscall*)(void*)>(0x51a500)(field<void*>(hud,0x10));
        at<void (__thiscall*)(void*,unsigned)>(0x1358d50)(orders,2);
        return;
    }
    if(action==kAction){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto ids=selected(static_cast<std::uint8_t*>(self)-0xb0);
        if(scv_selection(ids) && supported(ids))enqueue(ids,kAction);
        return;
    }
    if(action==kFullSalvo){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto ids=selected(static_cast<std::uint8_t*>(self)-0xb0);
        if(ids.empty() || !std::all_of(ids.begin(),ids.end(),[](unsigned id){return published_salvo.count(id)!=0;}))return;
        api->log("full salvo: select point aircraft=%u",static_cast<unsigned>(ids.size()));
        at<void (__thiscall*)(void*,void*,unsigned)>(0x11cb3b0)(self,button,10);
        return;
    }
#endif
#ifdef RD_ENGINEER
    if(action==kEngineer){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        enqueue(selected(static_cast<std::uint8_t*>(self)-0xb0),kEngineer);return;
    }
#endif
#ifdef RD_FPV
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        if (action==kDrone) {
            const auto ids=selected(static_cast<std::uint8_t*>(self)-0xb0);
            api->log("fpv: click selected=%u",static_cast<unsigned>(ids.size()));
            enqueue(ids,kDrone); return;
        }
    }
#endif
    if (action == 10) {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto ids = selected(static_cast<std::uint8_t*>(self) - 0xb0);
        bool reveal=false;
#ifdef RD_ILLUMINATION
        reveal=!ids.empty()&&std::all_of(ids.begin(),ids.end(),[](unsigned id){const auto p=published_reveal.find(id);return p!=published_reveal.end()&&p->second;});
#endif
        if (supported(ids)&&!reveal) { enqueue(ids, kAction); return; }
    }
    using Original = void (__thiscall*)(void*, void*, unsigned);
    at<Original>(0x11CB3B0)(self, button, action);
}
void* destroy(void* self, unsigned flags, std::uintptr_t original) {
    {
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        clear_labels();
#ifndef RD_WEAPON_TARGETS
        reset();
#else
        // HUD teardown is not a synchronized end-of-battle signal.
        query_pending=false;
        if(!global(0x201D31C))reset();
#endif
        ++hud_epoch; last_query = 0;
#ifdef RD_FPV
        rd::fpv::hud::forget();
#endif
    }
    using Original = void* (__thiscall*)(void*, unsigned);
    return at<Original>(original)(self, flags);
}
void* __fastcall destroy0(void* self, void*, unsigned flags) { return destroy(self, flags, 0x11c4f20); }
void* __fastcall destroy68(void* self, void*, unsigned flags) { return destroy(self, flags, 0x11c45f9); }
void* __fastcall destroyb8(void* self, void*, unsigned flags) { return destroy(self, flags, 0x11c4601); }

bool read(const void* address, void* out, std::size_t size) {
    SIZE_T got = 0;
    return ReadProcessMemory(GetCurrentProcess(), address, out, size, &got) && got == size;
}
int install() {
    const auto base = api->module_base("WarGame3.exe");
    if (base != kImageBase) {
        api->log("runtime: unsupported image base actual=%08x expected=%08x",static_cast<unsigned>(base),static_cast<unsigned>(kImageBase));
        return WRG_ERR_VERSION;
    }
    IMAGE_DOS_HEADER dos{}; IMAGE_NT_HEADERS32 nt{};
    if (!read(reinterpret_cast<void*>(base), &dos, sizeof(dos)) || dos.e_magic != IMAGE_DOS_SIGNATURE ||
        !read(reinterpret_cast<void*>(base + dos.e_lfanew), &nt, sizeof(nt)) ||
        nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.TimeDateStamp != 1725971169 ||
        nt.OptionalHeader.SizeOfImage != 0x1e68000) return WRG_ERR_VERSION;
#ifdef RD_ENGINEER
    struct EngineerSignature{unsigned address;std::array<std::uint8_t,5> bytes;};
    const EngineerSignature engineer_checks[]{
        {0xb71550,{0x8b,0x44,0x24,0x04,0x56}},
        {0xb6d010,{0xa1,0x20,0xaf,0x03,0x02}},
        {0xb6d520,{0xa1,0x20,0xaf,0x03,0x02}},
        {0xcfa730,{0x55,0x8b,0xec,0x6a,0xff}},
        {0xa75d30,{0x55,0x8b,0xec,0x6a,0xff}},
        {0xb12640,{0x55,0x8b,0xec,0x6a,0xff}},
        {0xb1b400,{0x53,0x55,0x8b,0x6c,0x24}},
        {0xb15c70,{0x83,0xec,0x0c,0xa1,0x18}},
        {0x11693e0,{0x8a,0x44,0x24,0x04,0x88}},
        {0x1169490,{0x80,0x79,0x05,0x00,0x74}},
        {0x1173860,{0x55,0x8b,0xec,0x6a,0xff}},
    };
    for(const auto& check:engineer_checks){std::array<std::uint8_t,5> actual{};
        if(!read(reinterpret_cast<void*>(check.address),actual.data(),actual.size())||actual!=check.bytes)return WRG_ERR_VERSION;}
#endif
    struct Patch { unsigned address; std::vector<std::uint8_t> expected, replacement; };
    std::vector<Patch> patches;
    const auto pointer = [&](unsigned address, unsigned expected, auto replacement) {
        Patch p{address, std::vector<std::uint8_t>(4), std::vector<std::uint8_t>(4)};
        const auto value = reinterpret_cast<unsigned>(replacement);
        std::memcpy(p.expected.data(), &expected, 4); std::memcpy(p.replacement.data(), &value, 4);
        patches.push_back(std::move(p));
    };
    pointer(0x19ffef4, 0x11d0a60, &update);
    pointer(0x19fff38, 0x11cb3b0, &click);
    pointer(0x19ffeec, 0x11c4f20, &destroy0);
    pointer(0x19fff2c, 0x11c45f9, &destroy68);
    pointer(0x19fff40, 0x11c4601, &destroyb8);
    Patch order{0x1359d1f, {0xe8, 0xac, 0x44, 0x9a, 0xff}, {0xe8, 0, 0, 0, 0}};
    const auto displacement = reinterpret_cast<unsigned>(&execute) - order.address - 5;
    std::memcpy(order.replacement.data() + 1, &displacement, 4);
    patches.push_back(std::move(order));
#ifdef RD_FPV
    pointer(0x19b4834,0xC8F700,&fpv_hit_roll);
    pointer(0x19b5ad0,0xA96FC0,&fpv_experience_init);
    pointer(0x19b5af8,0xC9B920,&fpv_experience_threshold);
    pointer(0x19b5b00,0xC9D2E0,&fpv_experience_changed);
    const auto call=[&](unsigned site,unsigned original,auto replacement) {
        Patch p{site,{0xe8,0,0,0,0},{0xe8,0,0,0,0}};
        const unsigned before=original-site-5;
        const unsigned after=reinterpret_cast<unsigned>(replacement)-site-5;
        std::memcpy(p.expected.data()+1,&before,4);
        std::memcpy(p.replacement.data()+1,&after,4);
        patches.push_back(std::move(p));
    };
    call(0xCFF663,0xCF8490,&fpv_impact);
    call(0xD87D57,0xCE1E80,&fpv_weapon_blocked);
    call(0xD87DF1,0xCE1E80,&fpv_weapon_blocked);
    call(0xCF9549,0xCFB220,&fpv_impact_fx);
#ifdef RD_ILLUMINATION
    call(0xcfb306,0xcfd4f0,&illumination_fx_environment);
#endif
    call(0xCF96D0,0xCFA120,&fpv_damage);
#ifdef RD_WEAPON_TARGETS
    call(0xCF8672,0xC83900,&rd::hull::collide);
    api->log("mp: MP045 wire=1 step-audit=1");
    walk_log::init();
    rd::mp::log=api->log;
    rd::spatial::report=api->log;
    call(0xb559b3,0xab2990,&rd::spatial::unregister_position);
    call(0xba70de,0xb99710,&rd::spatial::visible);
    call(0xc66f68,0xab0020,&rd::spatial::nearby);
    call(0xbb3c7c,0xab4990,&simulation_step);
    rd::naval::logger=api->log;
    rd::naval::zubr_full=[](unsigned id){
        std::lock_guard<std::recursive_mutex> guard(state_lock);
        const auto it=rd::zubr::ships.find(id);
        return it!=rd::zubr::ships.end()&&it->second.hold.size()>=rd::landing::zubr_capacity;
    };
    rd::naval::forward_available=[](unsigned id){return decks.forward(id);};
    rd::airdrop::log_event=api->log;
    rd::ew::halo::landed_source=&rd::airdrop::landed_source;
    call(0xae52e9,0xba94f0,&cargo_terrain_cover);
    // Also check caller context, not just the shared terrain lookup target.
    const auto water_context=[](unsigned address,const std::vector<std::uint8_t>& expected){
        std::vector<std::uint8_t> actual(expected.size());
        if(read(reinterpret_cast<void*>(address),actual.data(),actual.size()) && actual==expected) return true;
        api->log("runtime: water context mismatch site=%08x",address);
        return false;
    };
    if(!rd::sea_purchase::collect(water_context,call)) return WRG_ERR_VERSION;
#if __has_include("ship_movement_data.h")
    rd::ship_movement::log_event=api->log;
    {
        namespace movement=rd::ship_movement;
        movement::BoundsBytes bytes{};
        const auto ext=reinterpret_cast<unsigned>(GetModuleHandleW(L"blacktearemos_extensions.dll"));
        const auto owner=read(reinterpret_cast<void*>(movement::bounds_address),bytes.data(),bytes.size())
            ? movement::bounds_owner(bytes,ext) : movement::BoundsOwner::unsupported;
        if(owner==movement::BoundsOwner::unsupported) {
            api->log("ship-movement: unsupported position bounds owner");
            return WRG_ERR_VERSION;
        }
        api->log("ship-movement: position bounds owner=%s",
                 owner==movement::BoundsOwner::blacktea ? "BlackTeaRemos" : "retail");
        if(!movement::collect(water_context,call,owner)) return WRG_ERR_VERSION;
    }
#endif
    if(!water_context(0xae528f,{0x8b,0xce,0xe8,0xfa,0xb3,0x01,0x00}) ||
       !water_context(0xae534d,{0x8b,0x45,0xe8,0x8b,0x4d,0xe0,0x8b,0x40,0x04,0xff,0x70,0x1c}) ||
       !water_context(0xae535e,{0xd9,0x5d,0xe0}) ||
       !water_context(0xab06a8,{0x3b,0x06,0xab,0,0x5d,0x06,0xab,0}) ||
       !water_context(0xab063b,{0xf3,0x0f,0x10,0x41,0x2c}) ||
       !water_context(0xab065d,{0xf3,0x0f,0x10,0x41,0x34}) ||
       !water_context(0xab2903,{0x6a,0x6c,0x6a,0x00,0x68,0x50,0xb0,0x99,0x01}))return WRG_ERR_VERSION;
    call(0xae5359,0xab0600,&water_speed_entry);
    pointer(0x19c9038,0xe0e530,&rd::airdrop::movement_fx);
    for(unsigned site:{0xb1d0a7u,0xce61b6u})call(site,0xb50e90,&native_mobile_pose);
    for(unsigned site:{0xb50f3cu,0xb54487u,0xb54566u,0xb54632u})
        call(site,0x9782e0,&ground_motion);
    call(0x11db751,0xbc3030,&rd::airdrop::list_packs);
    call(0x11db5a9,0x11dbff0,&rd::airdrop::choose);
    call(0x11db65d,0x11dda40,&rd::airdrop::undo);
    pointer(0x1a008d8,0x11dfc50,&rd::airdrop::refresh_wallet);
    for(unsigned site:{0x11d7531u,0x11dc1fbu,0x11dfe15u})
        call(site,0x1318d00,&rd::airdrop::spendable);
    for(auto address:{0x11dbdf5,0x11dbe12,0x11e2c2b,0x11e2c93})
        call(address,0x1330910,&rd::airdrop::display_count);
    call(0x11dba1d,0x1200940,&rd::airdrop::make_card);
    pointer(0x1a028d0,0x120fd60,&rd::airdrop::draw_card);
    call(0x11cee9b,0x11c9ee0,&bind_advanced);
    call(0x11cecf6,0x11c9ee0,&bind_advanced);
    call(0xcdf11c,0xce1830,&salvo_emit);
    call(0xcdf148,0xcd7580,&rd::salvo::charge);
    call(0x11f0670,0xcbe370,&rd::weapon_targets::panel::traits);
    for(unsigned site:{0x11f0790u,0x11f093fu,0x11f0976u})
        call(site,0x731110,&rd::weapon_targets::panel::text);
    call(0xd8df86,0xce3440,&salvo_limit);
    call(0xb3157e,0xb31620,&salvo_order);
    call(0x1037d50,0x103a780,&rd::naval::snapshot_order);
    call(0xc08cb7,0xc0a330,&rd::naval::deploy);
    call(0xd1cc23,0xc82720,&rd::naval::rendezvous);
    call(0xd8c724,0xb543d0,&deck_release);
    call(0xd86b18,0xd84c10,&deck_register);
    call(0xcf0059,0xcd5190,&deck_flight);
    call(0xcd5830,0xb9d000,&deck_altitude);
    call(0xcf2b3e,0x98da10,&deck_motion);
    for(unsigned site:{0xcd5791u,0xce30ccu,0xcea2c5u})call(site,0xae2cc0,&deck_landing);
    call(0xc8f861,0xb9c0d0,&roll_ecm);
    loitering.target_ecm=&effective_ecm;
    // CDE829/CDE8B4 are guided-contact calls owned by the signed extension.
    // Ballistic proxies only need the independent shell/bomb emission paths.
    call(0xcdf2e3,0xcf7fe0,&ordnance_emit_a<true>);
    call(0xce1b50,0xcf7fe0,&ordnance_emit_a<false>);
    for(unsigned site:{0xc71ad5u,0xc821d8u})call(site,0xcf81f0,&ordnance_emit_b);
    // Tracking, return-to-rest and the two native idle sweep paths.
    for(unsigned site:{0xdab81du,0xdb2f6au,0xdb3038u,0xdb3198u})call(site,0xdab9c0,&c625_turn);
#ifdef RD_CHI46
    for(unsigned site:{0xdab99eu,0xdb2f8cu,0xdb31bau})call(site,0xdab1c0,&tel_pitch);
#endif
    call(0xd89ccc,0xd8e060,&company_target);
    call(0xd89b60,0xd7baf0,&automatic_choice);
    for(unsigned site:{0xb54c13u,0xc2bacbu,0xd87d05u,0xd8cfc9u})
        call(site,0xda5b90,&weapon_channel);
    rd::weapon_targets::native::special_destination=[](void* unit){
        const auto victim=loitering.destination(unit);
        return victim!=~0u?victim:weapon_targets.proxy_target(unit);
    };
#endif
    call(0xBB3E56,0xB47330,&fpv_path_frame);
    call(0xB1D205,0x9782E0,&fpv_movement_event);
    call(0xB1D31B,0x9782E0,&fpv_movement_event);
#if defined(RD_MISSILES) || defined(RD_DATALINK)
    // Both shot-rule initialization calls, native collision/kinematics and
    // lifecycle cleanup. Every site is checked before any patch is written.
    pointer(0x19b9e44,0xCD0A10,&hj9_destroy);
    call(0xCE199E,0xCEDD10,&hj9_shot);
    call(0xCEE19F,0xCEDD10,&hj9_shot);
    call(0xCF400E,0xCED210,&hj9_collision);
    call(0xCF2C96,0xCEE580,&hj9_motion);
#ifdef RD_MISSILES
    call(0xCED5B8,0xCDE770,&hj9_contact);
#endif
#ifdef RD_DATALINK
    call(0xCF4007,0xCEF6B0,&datalink_refresh);
    call(0xCF4019,0xCED810,&datalink_state);
    call(0xDB3A49,0xD9F230,&datalink_observers);
#endif
    // CED72D is the signed extension's ground-impact hook. Retain it;
    // direct unit contacts use CED5B8 and carry our armor provenance there.
#endif
    for (const unsigned site:{0x11eee33u,0x11eeefau,0x11eefbdu,0x11ef114u,0x11ef2dau,
                             0x11ef3b4u,0x11ef5d4u,0x11ef6dbu,0x11ef7e6u,0x11ef9b9u,0x11efa8au})
        call(site,0x11ebc00,&fpv_card_row);
    // The four real call instructions targeting the native Position setter.
    // Check every original displacement before patching any of them.
    for (const unsigned site:{0xB50EB5u,0xB543FEu,0xB544DDu,0xB545BDu}) {
        Patch pose{site,{0xe8,0,0,0,0},{0xe8,0,0,0,0}};
        const unsigned before=0xB53E90u-site-5;
        const unsigned after=reinterpret_cast<unsigned>(&fpv_position)-site-5;
        std::memcpy(pose.expected.data()+1,&before,4);
        std::memcpy(pose.replacement.data()+1,&after,4);
        patches.push_back(std::move(pose));
    }
#endif
#ifdef RD_AWACS
    for(unsigned site:{0x120af28u,0x120cc66u,0x11f1fa6u,0x11f1fd3u,
                       0x12c0a6bu,0x12c0b63u,0x12c11d0u,0x12c12c0u})
        call(site,0x11ec740,&awacs_panel::info);
    call(0x11ece6a,0x11ee650,&awacs_panel::weapons);
    call(0x11ed517,0x135f0f0,&awacs_panel::air_optics);
    pointer(0x1a01758,0x11f9ec0,&awacs_panel::draw);
    pointer(0x1a01750,0x11eb4d0,&awacs_panel::destroy);
#endif
#ifdef RD_EW
    call(0xcef6ff,0xdb0610,&ew_emitter);
    for(unsigned site:{0xc44143u,0xd87e24u,0xd8bb6du,0xd8d8e4u,0xdaee0bu})
        call(site,0xda2c70,&ew_eligible);
    pointer(0xcaaa75,0xcaaad0,&ew_detection);
    pointer(0x19c8e04,0xe0aae0,&rd::ew::halo::evaluate);
    call(0xe0ab3e,0x1495210,&rd::ew::halo::active);
#endif
#ifdef RD_ILLUMINATION
    for(unsigned site:{0xb7ca8du,0xba6f58u,0xba6f7au,0xba81beu,0xba94fbu,0xba9f45u,0xbb0ddau})
        call(site,0xba9df0,&illumination_visibility);
#endif
    bool compatible=true;
    for (const auto& p : patches) {
        std::uint8_t bytes[5]{};
        if (!read(reinterpret_cast<void*>(p.address), bytes, p.expected.size()) ||
            std::memcmp(bytes, p.expected.data(), p.expected.size())) {
            compatible=false;
            char expected[16]{},actual[16]{};
            for(unsigned i=0;i<p.expected.size();++i) {
                sprintf_s(expected+i*2,sizeof(expected)-i*2,"%02x",p.expected[i]);
                sprintf_s(actual+i*2,sizeof(actual)-i*2,"%02x",bytes[i]);
            }
            api->log("runtime: patch mismatch site=%08x expected=%s actual=%s",p.address,expected,actual);
        }
    }
    if(!compatible) return WRG_ERR_VERSION;
    std::size_t done = 0;
    for (; done < patches.size(); ++done) {
        const auto& p = patches[done];
        const auto result = api->write_mem(p.address, p.replacement.data(), p.replacement.size());
        if (result != WRG_OK) {
            while (done) { const auto& undo = patches[--done]; api->write_mem(undo.address, undo.expected.data(), undo.expected.size()); }
            FlushInstructionCache(GetCurrentProcess(), nullptr, 0); return result;
        }
    }
    FlushInstructionCache(GetCurrentProcess(), nullptr, 0);
    return WRG_OK;
}
void on_event(WrgEvent event, const void*, void*) {
    if (event != WRG_EV_GAME_LOADED) return;
    api->log("smoke self: HUD/task integration install=%d", install());
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host, WrgPlugin* self) {
    if (!host || !self || host->api_version != 0x10000) return WRG_ERR_VERSION;
#ifdef RD_ENGINEER
    engineers.log=host->log;
#endif
    api = host;
#ifdef RD_WEAPON_TARGETS
    weapon_targets.log=host->log;
#endif
#ifdef RD_ILLUMINATION
    illumination.log=host->log;
#endif
#ifdef RD_AIR_EW
#ifdef RD_WEAPON_TARGETS
    rd::awacs::native::covered=[](const UnitPose& pose){return electronic_warfare.covers(pose,false);};
#else
    rd::awacs::native::suppression_against=&air_suppression;
    rd::awacs::native::attenuation_tier=&rd::air_ew::native::tier;
    rd::awacs::native::attenuated_ammunition=&rd::air_ew::native::ammunition;
    rd::ew::native::radius_scale=&ew_radius_scale;
#endif
    rd::ew::halo::circle_scale=&ew_circle_scale;
#endif
#ifdef RD_EW
    electronic_warfare.log=host->log;
    rd::fpv::live::electromagnetic_blocked=&ew_fpv_blocked;
#endif
#ifdef RD_MISSILES
    hj9.log=host->log;
#endif
#ifdef RD_DATALINK
    datalink.log=host->log;
#endif
#ifdef RD_LOITERING
    loitering.log=host->log;
#ifdef RD_CRUISE
    cruise.log=host->log;
#endif
#endif
#ifdef RD_FPV
    drones.log(host->log);
#endif
    for (const auto* binding : kBindings) ability.configure(binding->config);
    self->api_version = 0x10000;
    self->name =
#ifdef RD_WEAPON_TARGETS
        "Integrated Smoke Self + FPV + AWACS + EW + datalink + engineer + top-attack + weapon taxonomy";
#elif defined(RD_ENGINEER)
        "Smoke Self + FPV + EW + datalink + engineer (offline development)";
#elif defined(RD_DATALINK)
        "Smoke Self + FPV + AWACS + EW + firefighter + illumination + datalink (offline development)";
#elif defined(RD_ILLUMINATION)
        "Smoke Self + FPV + AWACS + EW + firefighter + illumination (offline development)";
#elif defined(RD_FIREFIGHTER)
        "Smoke Self + FPV + AWACS + electronic warfare + firefighter (offline development)";
#elif defined(RD_AIR_EW)
        "Smoke Self + FPV + AWACS + bilateral airborne electronic warfare (offline development)";
#elif defined(RD_EW)
        "Smoke Self + FPV + AWACS + electronic suppression (offline development)";
#elif defined(RD_AWACS)
        "Smoke Self + FPV + allied AWACS aura (offline development)";
#elif defined(RD_MISSILES)
        "Smoke Self + FPV + HJ-9/HJ-8 (offline development)";
#else
        "ZTZ-100 Smoke Self (offline development)";
#endif
    self->version =
#ifdef RD_WEAPON_TARGETS
        rd::weapon_targets::data::version;
#elif defined(RD_FPV_VARIANTS)
        "0.18.0-fpv-variants-dev";
#elif defined(RD_DATALINK_REVISION)
        "0.17.0-datalink-revision-dev";
#elif defined(RD_ENGINEER)
        "0.16.0-engineer-dev";
#elif defined(RD_DATALINK)
        "0.15.0-datalink-dev";
#elif defined(RD_ILLUMINATION)
        "0.14.0-illumination-dev";
#elif defined(RD_FIREFIGHTER)
        "0.13.0-firefighter-dev";
#elif defined(RD_AIR_EW)
        "0.12.0-air-ew-dev";
#elif defined(RD_EW)
        "0.11.0-ew-dev";
#elif defined(RD_AWACS)
        "0.10.0-awacs-dev";
#elif defined(RD_MISSILES)
        "0.9.0-missile-dev";
#elif defined(RD_FPV)
        "0.6.0-fpv-dev";
#else
        "0.5.4-dev";
#endif
    return api->on_event(on_event, nullptr);
}
