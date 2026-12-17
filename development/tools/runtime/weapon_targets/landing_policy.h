#pragma once
#include <algorithm>
#include <cmath>

namespace rd::landing {
// Game-space bounds measured in mesh_all.spk. Local X points forward.
// Distances below are positive toward the stern from the ship's origin.
constexpr float hinge=21128.4f, hinge_z=75.16f, birth=15100.f;
constexpr float stern=23700.f; // fully lowered gate included
constexpr float gap=260.f;
struct Envelope {float bow,tail,speed,braking_margin;};
inline constexpr Envelope barge{2751.f,2751.f,19500.f*.30f,3000.f};
inline constexpr Envelope amphibian{948.f,556.f,3640.f*.50f,0.f};
inline Envelope dimensions(bool swims){return swims?amphibian:barge;}
inline bool clear_birth(float ahead,Envelope lead,Envelope next){
    // Native 068 deceleration (2210 units/s²) can cost 2829 units
    // over the first 1.6 s. Keep that space between successive boats.
    return ahead>=lead.tail+next.bow+gap+std::min(lead.braking_margin,next.braking_margin);
}
inline bool clear_hull(float centre,Envelope load){
    return centre-load.tail>=stern+gap;
}
// First simulated position where even the trailing edge is free.
inline float handoff(Envelope load){
    const float step=load.speed*.2f;
    return birth+std::ceil((stern+gap+load.tail-birth)/step)*step;
}
// The simulation can create an entity only on whole ticks. Round up so
// the tail spends at least half a second past the lowered gate.
constexpr unsigned extra_ticks=3;
inline float registration(Envelope load){
    return handoff(load)+extra_ticks*.2f*load.speed;
}
// Five simulation ticks make one second. Mix the release event locally
// so replays do not depend on the engine's shared random stream.
inline bool spread_due(unsigned now,unsigned freed){return now-freed>=5u;}
inline float spread_angle(unsigned id,unsigned freed,unsigned attempt){
    unsigned x=id+freed*0x9e3779b9u+attempt*0x85ebca6bu;
    x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;
    return (x>>8)*(120.f/16777216.f)-60.f;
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
