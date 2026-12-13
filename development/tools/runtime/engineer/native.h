#pragma once
#include "policy.h"
#include "engineer_data.h"
#include "../fpv/live.h"
#include "../awacs/native.h"
namespace rd::engineer::native {
using namespace rd::smoke::native;
inline bool supported(const void* descriptor){
    if(!descriptor)return false;
    const auto* id=static_cast<const unsigned char*>(descriptor)+0xc;
#ifdef RD_WEAPON_TARGETS
    for(const auto& unit:rd::weapon_targets::data::chi_engineer_units)
        if(rd::weapon_targets::data::matches(id,unit))return true;
#endif
    return !std::memcmp(id,data::unit.data(),16);
}
inline void* entity_object(unsigned id){
    using Resolve=void* (__thiscall*)(const unsigned*);return at<Resolve>(0xb00690)(&id);
}
inline bool wreck(void* u){
    // Death creates a distinct corpse entity; the original combat UID dies.
    if(!u||field<unsigned>(u)!=0x1995ac0||!field<unsigned char>(u,0x40))return false;
    void* c=rd::awacs::native::module(u,0x19b5330);if(!c)return false;
    const unsigned state=field<unsigned>(c,0x10);if(state!=2&&state!=3&&state!=5)return false;
    const void* spec=field<void*>(c,4);if(!spec||field<unsigned>(spec)!=0x19b52e0)return false;
    if(!field<unsigned char>(spec,0x19)&&!field<unsigned char>(spec,0x1a)&&!field<unsigned char>(spec,0x1b)&&!field<unsigned char>(spec,0x1c))return false;
    const void* desc=field<void*>(u,0x28);if(!desc)return false;
    data::Guid guid{};std::memcpy(guid.data(),static_cast<const unsigned char*>(desc)+0xc,16);
    return !std::binary_search(data::naval.begin(),data::naval.end(),guid);
}
inline void* company_state(unsigned company){
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* card=at<Resolve>(0xb006d0)(&company);
    return card?rd::awacs::native::module(card,0x19a26b4):nullptr;
}
inline void stop_state(void* state){
    if(!state)return;
    // Simulation Stop path D04E59..D04E6A. HUD Stop enqueues a later order
    // and would overwrite a Move issued in the next simulation pump.
    unsigned token=0;using Token=unsigned* (__cdecl*)(unsigned*);at<Token>(0xb6d010)(&token);
    using Order=void (__thiscall*)(void*,const unsigned*,void*);at<Order>(0xb71550)(state,&token,nullptr);
}
inline void stop(unsigned company){stop_state(company_state(company));}
inline void stop_unit(void* unit){
    using Handler=void* (__cdecl*)(void*);void* h=at<Handler>(0xb9cba0)(unit);
    if(h){using Stop=void (__thiscall*)(void*);at<Stop>(0xb15c70)(h);}
    stop_state(rd::awacs::native::module(unit,0x19a26b4));
}
inline bool move(void* unit,Float3 destination){
    void* state=rd::awacs::native::module(unit,0x19a26b4);if(!state)return false;
    using Handler=void* (__cdecl*)(void*);void* h=at<Handler>(0xb9cba0)(unit);if(!h)return false;
    // Retail BEF45B..BEF4CD: create a point movement task, then transfer
    // ownership to the movement handler. An order marker alone has no route.
    using Make=void* (__thiscall*)(void*,const Float3*,unsigned,unsigned);
    void* path=at<Make>(0xb12640)(h,&destination,1,1);if(!path)return false;
    using TaskId=unsigned (__cdecl*)();const auto task=at<TaskId>(0xb15d10)();
    const float direction[2]{};
    using Install=void (__thiscall*)(void*,void*,unsigned,const float*,unsigned);
    at<Install>(0xb1b400)(h,path,2,direction,task);
    using Allocate=void* (__cdecl*)();void* params=at<Allocate>(0xcfa730)();if(!params)return false;
    // Native Move parameters and ownership transfer, as in A7722E..A77287.
    std::memcpy(static_cast<unsigned char*>(params)+4,&destination,sizeof(destination));
    // B3F450: 1 means an immediate user-style order. The allocator's default
    // 2 is not the mode produced by a normal right-click Move.
    *reinterpret_cast<unsigned*>(static_cast<unsigned char*>(params)+0x14)=1;
    unsigned token=0;using Token=unsigned* (__cdecl*)(unsigned*);at<Token>(0xb6d520)(&token);
    using Order=void (__thiscall*)(void*,const unsigned*,void*);at<Order>(0xb71550)(state,&token,params);
    return true;
}
struct View {bool supported=false,active=false;};
class Manager {
    struct State {void* identity=nullptr;void* target_identity=nullptr;Channel channel;unsigned company=~0u,generation=0;void* order_state=nullptr;bool walking=false;};
    std::map<unsigned,State> states_;unsigned tick_=~0u;
    std::vector<Candidate> candidates(){std::vector<Candidate> out;
        for(unsigned w=0;w<32;++w){
            void* table=reinterpret_cast<void*>(0x2037d34+w*0x50);auto** entries=field<void**>(table);const unsigned n=field<unsigned>(table,4);
            if(!entries||n>65536)continue;
            for(unsigned i=0;i<n;++i){void* u=entries[i];const unsigned id=(w<<16)|i;
                if(!u||field<unsigned>(u,0x20)!=id||!wreck(u))continue;
                void* p=rd::awacs::native::module(u,0x19a1184);if(!p)continue;const auto pos=field<Float3>(p,0x30);
                if(std::isfinite(pos.x)&&std::isfinite(pos.y))out.push_back({id,{pos.x,pos.y}});
            }
        }
        return out;
    }
    void remember_order(State& s){s.order_state=company_state(s.company);s.generation=s.order_state?field<unsigned>(s.order_state,0x14):0;}
    void remember_company(unsigned company){for(auto& pair:states_)if(pair.second.company==company)remember_order(pair.second);}
    void stop_walk(State& s){if(s.walking){stop_unit(s.identity);s.walking=false;}}
public:
    using Log=void (__cdecl*)(const char*,...);Log log=nullptr;
    void reset(){states_.clear();tick_=~0u;}
    View view(const UnitPose& p){if(!supported(p.descriptor))return {};const auto it=states_.find(p.entity);
        return {true,it!=states_.end()&&it->second.identity==p.unit&&it->second.channel.active};}
    void activate(const UnitPose& p,unsigned tick,bool enabled){if(!supported(p.descriptor))return;
        auto& s=states_[p.entity];if(s.identity!=p.unit){s={};s.identity=p.unit;}
        if(!enabled){stop_walk(s);s.channel.stop();}
        else if(!s.channel.active&&rd::fpv::live::stock(p.unit,0)&&nearest({p.position.x,p.position.y},data::radius,candidates())!=~0u){
            s.company=rd::fpv::native::company_id(p.unit);
            if(company_state(s.company)){stop_unit(p.unit);remember_company(s.company);s.channel.start();}
        }
        tick_=~0u;
        if(log)log("engineer: toggle source=%08x active=%u tick=%u",p.entity,s.channel.active?1u:0u,tick);
    }
    void pump(unsigned tick){if(tick==tick_)return;tick_=tick;
        if(states_.empty())return;
        auto options=candidates();
        for(auto it=states_.begin();it!=states_.end();){UnitPose pose;
            if(!resolve_entity(it->first,pose,false)||pose.unit!=it->second.identity||!supported(pose.descriptor)){it=states_.erase(it);continue;}
            void* corpse=rd::awacs::native::module(pose.unit,0x19b5330);
            if(corpse&&field<unsigned>(corpse,0x10)){it=states_.erase(it);continue;}
            auto& s=it->second;auto& channel=s.channel;if(!channel.active){++it;continue;}
            if(!rd::fpv::live::stock(pose.unit,0)){stop_walk(s);channel.stop();++it;continue;}
            void* order=company_state(s.company);
            // Preserve the player's new command; our own orders are remembered.
            if(order!=s.order_state||!order||field<unsigned>(order,0x14)!=s.generation){
                channel.stop();s.walking=false;
                if(log)log("engineer: stopped source=%08x reason=manual-order tick=%u",pose.entity,tick);
                ++it;continue;
            }
            const Point here{pose.position.x,pose.position.y};
            auto target=std::find_if(options.begin(),options.end(),[&](const auto& c){return c.id==channel.target;});
            // Native UID slots can be recycled after Disappear. Compare the
            // freshly resolved object; never dereference a saved target pointer.
            if(target!=options.end()&&entity_object(channel.target)!=s.target_identity)target=options.end();
            if(target==options.end()){
                const unsigned id=nearest(here,data::radius,options);
                target=std::find_if(options.begin(),options.end(),[&](const auto& c){return c.id==id;});
                if(target==options.end()){
                    stop_walk(s);channel.stop();
                    if(log)log("engineer: stopped source=%08x reason=empty tick=%u",pose.entity,tick);
                    ++it;continue;
                }
                if(log&&channel.target!=~0u)log("engineer: retarget source=%08x lost=%08x next=%08x tick=%u",pose.entity,channel.target,id,tick);
                // Cancel the old native route even if the replacement is
                // already within tool range; do not leave a stale path alive.
                stop_walk(s);channel.acquire(id);s.target_identity=entity_object(id);
                if(log)log("engineer: approaching source=%08x wreck=%08x distance_m=%.2f tick=%u",pose.entity,id,std::sqrt(distance2(here,target->position))/kUnitsPerMetre,tick);
            }
            channel.observe(tick,here,target->position,data::contact,data::aim);
            const bool contact=distance2(here,target->position)<=data::contact*data::contact;
            if(contact)stop_walk(s);
            else if(!s.walking){Float3 destination{static_cast<float>(target->position.x),static_cast<float>(target->position.y),pose.position.z};
                project_ground(destination);s.walking=move(pose.unit,destination);remember_company(s.company);}
            if(channel.ready(tick,here,target->position,data::contact)){
                const unsigned id=channel.target;void* u=entity_object(id);
                if(u==s.target_identity&&wreck(u)){
                    // Only successful clearance consumes one native tool round.
                    void* wm=rd::awacs::native::module(pose.unit,0x19bf3a8);
                    using Cost=unsigned (__thiscall*)(void*,unsigned);
                    const auto cost=at<Cost>(0xda3570)(wm,0);
                    using Delta=void (__thiscall*)(void*,unsigned,float);at<Delta>(0xdaf890)(wm,0,-static_cast<float>(cost));
                    using Publish=void (__thiscall*)(void*);at<Publish>(0xdaf8f0)(wm);
                    // Retail corpse-expiry call C86F74..C86F7D, including module,
                    // collision and render cleanup, without a second kill.
                    using Expire=void (__thiscall*)(void*);at<Expire>(0xa75d30)(u);
                    const double metres=std::sqrt(distance2(here,target->position))/kUnitsPerMetre;
                    channel.completed(tick,data::interval);channel.target=~0u;
                    options.erase(target);
                    if(log)log("engineer: cleared source=%08x wreck=%08x distance_m=%.2f tick=%u",pose.entity,id,metres,tick);
                }
            }
            ++it;
        }
    }
};
}
