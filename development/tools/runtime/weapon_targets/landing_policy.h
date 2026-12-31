#pragma once
#include <algorithm>
#include <cmath>

namespace rd::landing {
// Game-space bounds measured in mesh_all.spk. Local X points forward.
// Distances below are positive toward the stern from the ship's origin.
constexpr float hinge=21128.4f, hinge_z=75.16f, birth=15100.f;
constexpr float stern=23700.f; // fully lowered gate included
constexpr float gap=260.f;
struct Envelope {float bow,tail,speed;};
inline constexpr Envelope barge{3133.f,3133.f,19500.f*.30f};
constexpr float bow_birth=8900.f,bow_clear=13100.f;
inline constexpr Envelope amphibian{948.f,556.f,3640.f*.50f};
inline Envelope dimensions(bool swims){return swims?amphibian:barge;}
inline bool clear_birth(float ahead,Envelope lead,Envelope next){
    return ahead>=lead.tail+next.bow+gap;
}
inline bool clear_hull(float centre,Envelope load,bool front=false){
    return centre-load.tail>=(front?bow_clear:stern)+gap;
}
// First simulated position where even the trailing edge is free.
inline float handoff(Envelope load,bool front=false){
    const float step=load.speed*.2f;
    const float origin=front?bow_birth:birth;
    return origin+std::ceil(((front?bow_clear:stern)+gap+load.tail-origin)/step)*step;
}
// The simulation can create an entity only on whole ticks. Round up so
// the tail spends at least half a second past the lowered gate.
constexpr unsigned extra_ticks=3;
inline float registration(Envelope load,bool front=false){
    return handoff(load,front)+extra_ticks*.2f*load.speed;
}
// Five simulation ticks make one second. Mix the release event locally
// so replays do not depend on the engine's shared random stream.
inline bool spread_due(unsigned now,unsigned freed){return now-freed>=5u;}
inline float spread_angle(unsigned id,unsigned freed,unsigned attempt){
    unsigned x=id+freed*0x9e3779b9u+attempt*0x85ebca6bu;
    x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;
    return (x>>8)*(120.f/16777216.f)-60.f;
}
// One native boarding slot and three temporarily parked riders. A nested
// infantry squad remains on its IFV and has no slot of its own here.
constexpr unsigned zubr_capacity=4;
inline constexpr bool unload_enabled(unsigned parked,bool public_slot,bool approaching){
    return !approaching && (parked!=0 || public_slot);
}
inline constexpr bool can_park(unsigned parked,bool opening){
    return parked<(opening?zubr_capacity:zubr_capacity-1);
}
inline constexpr bool unload_here(bool swims,bool water,bool in_range){
    return swims?water:(!water&&in_range);
}
// B55CB0 reports a floor layer, not a movement terrain. 1 is ground,
// 2 is water, 4 is an object (including bridges), ~0u is out of bounds.
inline constexpr bool on_land(unsigned layer){return layer==1 || layer==4;}
inline constexpr bool dry_terrain(unsigned layer,unsigned terrain){
    // Use the terrain query identifiers (A72AF0), not raw SDBMask values.
    // Insist on a ground floor. Do not drop on water, roofs, rocks, the
    // map border, a blocker, or an unknown terrain.
    if(layer!=1)return false;
    switch(terrain){
        case 1: // DefaultTerrain
        case 0x200: case 0x400: // woods
        case 0x2000: case 0x4000: case 0x8000: // hedgerows
        case 0x10000: case 0x20000: case 0x40000: // fields
            return true;
        default:return false;
    }
}
// The 57.3 x 25.6 m hull spans about 6,553 world units from centre to
// corner. Leave room for a vehicle and stay inside the 11,440 transfer limit.
constexpr float dry_gap=4200.f;
template<class Point,class Locations,class Ground,class Floor>
bool dry_site(Point origin,Point& q,const Locations& occupied,Ground ground,Floor floor_at){
    if(!ground(q))return false;
    for(const auto& other:occupied)
        if(std::abs(q.z-other.z)<2600.f && std::hypot(q.x-other.x,q.y-other.y)<dry_gap)return false;
    // Keep the vehicle footprint on dry, reasonably level ground.
    for(unsigned j=0;j<4;++j){
        auto edge=q;
        (j<2?edge.x:edge.y)+=(j%2?1040.f:-1040.f);
        if(!ground(edge)||std::abs(edge.z-q.z)>520.f)return false;
    }
    // Do not jump across a river or inlet to a disconnected shore.
    for(unsigned j=1;j<8;++j){
        auto sample=origin;
        sample.x+=(q.x-origin.x)*(j/8.f);
        sample.y+=(q.y-origin.y)*(j/8.f);
        if(!on_land(floor_at(sample)))return false;
    }
    return true;
}
template<class Point,class Check>
bool dry_exit(Point origin,unsigned index,Point& dest,Check check){
    for(const float r:{9000.f,11000.f}){
        for(unsigned n=0;n<16;++n){
            // Try four different quadrants before filling smaller gaps.
            const unsigned sector=((index+n)*4+n/4)%16;
            const float a=sector*.3926990817f;
            auto p=origin;
            p.x+=r*std::cos(a);
            p.y+=r*std::sin(a);
            if(check(p)){dest=p;return true;}
        }
    }
    return false;
}
struct Ramp {
    bool requested=false,opened=false;
    unsigned step=0;
    static constexpr unsigned duration=16;
    void start(){requested=true;}
    void cancel(){requested=false;opened=false;}
    bool advance(bool stationary,bool occupied,bool loaded,unsigned elapsed){
        if(!loaded||(opened&&!stationary))cancel();
        if(requested&&stationary)opened=true;
        if(opened||occupied)step=std::min(duration,step+elapsed);
        else step-=std::min(step,elapsed);
        return opened && stationary && step==duration;
    }
    float angle() const{
        float t=static_cast<float>(step)/duration;
        return -1.70f*t*t*(3.f-2.f*t);
    }
};
}
