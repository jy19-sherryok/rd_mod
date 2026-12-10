#pragma once
#include "policy.h"
#include "air_ew_data.h"
#include "../awacs/native.h"
namespace rd::air_ew::native {
using namespace rd::smoke::native;
class Manager {
    struct Source {unsigned entity;void* identity;const void* owner;unsigned model;float x;};
    std::vector<Source> sources_;
    std::map<const void*,std::pair<float,float>> traced_;
    void* world_=nullptr;unsigned tick_=~0u;
public:
    using Log=void (__cdecl*)(const char*,...);
    void reset(){sources_.clear();traced_.clear();world_=nullptr;tick_=~0u;}
    bool live(const Source& source) const {
        UnitPose pose;return resolve_entity(source.entity,pose,false) && pose.unit==source.identity && field<unsigned char>(pose.unit,0x40);
    }
    std::pair<float,float> strengths(const void* owner) const {
        std::vector<Contribution> ours,theirs;
        for(const auto& s:sources_) {
            if(!live(s))continue;
            if(rd::awacs::native::allied(owner,s.owner))ours.push_back({s.model,s.x});
            else {
                using Enemy=bool (__thiscall*)(const void*,const void*);
                if(owner && s.owner && at<Enemy>(0xb7abf0)(owner,s.owner))theirs.push_back({s.model,s.x});
            }
        }
        return {strongest(ours),strongest(theirs)};
    }
    float against(const void* owner) const {const auto s=strengths(owner);return net(s.second,s.first);}
    void pump(unsigned tick,Log log) {
        void* world=global(0x201d31c);
        if(!world || !global(0x201d318)){reset();return;}
        if(world_!=world || tick<tick_){reset();world_=world;}
        if(tick==tick_)return;tick_=tick;sources_.clear();
        for(unsigned w=0;w<32;++w) {
            const auto table=reinterpret_cast<void*>(0x2037d34+w*0x50);
            auto** entries=field<void**>(table);const auto count=field<unsigned>(table,4);
            if(!entries || count>65536)continue;
            for(unsigned i=0;i<count;++i) {
                void* u=entries[i];if(!u || field<unsigned>(u)!=0x199440c || !field<unsigned char>(u,0x40) || field<unsigned>(u,0x20)!=(w<<16|i))continue;
                const void* descriptor=field<void*>(u,0x28);if(!descriptor)continue;
                if(!rd::awacs::native::module(u,0x19a1184) || !rd::awacs::native::module(u,0x19b0844))continue;
                for(const auto& spec:data::aircraft)if(!std::memcmp(static_cast<const unsigned char*>(descriptor)+0xc,spec.guid.data(),16)) {
                    const auto owner=rd::awacs::native::team(u);
                    if(owner)sources_.push_back({field<unsigned>(u,0x20),u,owner,spec.model,spec.x});
                }
            }
        }
        // Trace both sides, including the side which has no aircraft left.
        for(const auto& s:sources_)traced_.emplace(s.owner,std::make_pair(-1.0f,-1.0f));
        for(auto& t:traced_) {
            const auto now=strengths(t.first);
            if(now!=t.second) {
                t.second=now;
                if(log)log("air-ew: team=%u raw=%.6f enemy=%.6f net=%.6f incoming=%.6f aura_scale=%.6f aircraft=%u tick=%u",
                    field<unsigned>(t.first,0x5c),now.first,now.second,net(now.first,now.second),net(now.second,now.first),scale(net(now.second,now.first)),static_cast<unsigned>(sources_.size()),tick);
            }
        }
    }
};
inline unsigned tier(float coefficient) {
    unsigned nearest=0;float distance=1e30f;
    for(unsigned i=0;i<data::tiers.size();++i) {
        const float d=std::fabs(data::tiers[i].coefficient-coefficient);if(d<distance){distance=d;nearest=i;}
    }
    return nearest;
}
inline const void* ammunition(unsigned index,unsigned level) {
    if(index>=data::ammo_count || level>=data::tiers.size())return nullptr;
    const auto& guid=data::tiers[level].ammunition[index];
    using Find=void* (__cdecl*)(const void*,int);
    void* result=at<Find>(0xb59d70)(guid.data(),0);
    return result && field<unsigned>(result)==0x19b00ac && !std::memcmp(static_cast<unsigned char*>(result)+0xc,guid.data(),16)?result:nullptr;
}
inline bool radar(const void* ammo) {
    if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return false;
    for(const auto& spec:data::aircraft)if(!std::memcmp(static_cast<const unsigned char*>(ammo)+0xc,spec.radar.data(),16))return true;
    return false;
}
}
