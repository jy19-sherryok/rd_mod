#pragma once
#include <algorithm>
#include <array>
#include <cmath>

namespace rd::naval {
// Gate and parked-aircraft markers have neither damage nor spatial indexing.
// Mask only the pose sent to the renderer. Never vary their entity lifetime.
template<class V> V marker_view(V point,bool visible){
    if(!visible)point.z=-65536.f;
    return point;
}
inline bool launching(unsigned id,unsigned launch,unsigned tick,unsigned released){
    return id!=~0u && id==launch && tick-released<2;
}
// The tactical snapshot uses 0x27 for an incomplete transport order.
// The input can have two IDs but lose the other party during AI mapping.
inline constexpr unsigned tactic_order(unsigned kind,unsigned count,const unsigned* targets){
    return (kind==12||kind==13)&&(!count||!targets)?0x27u:kind;
}
// Model-local centres of the two removed aircraft, in game units.
// BUSAN flight deck is level at 10.5 m from the transom to the hangar.
inline constexpr float san_front[]{-12527.f,520.f,2192.f};
inline constexpr float san_aft[]{-18164.f,-520.f,2192.f};
inline constexpr float forward_pad[]{-12395.f,758.f,2350.85f};
inline constexpr float aft_pad[]{-19270.f,-495.f,2350.85f};
inline constexpr bool free_forward(bool dual,unsigned parked){
    return dual&&parked==~0u;
}
template<typename V>
V deck_point(V origin,const float* matrix,const float* offset) {
    // Retail Position returns rows of a 3x4 local-to-world transform.
    auto component=[&](int i){
        return matrix[i]*offset[0]+matrix[i+1]*offset[1]+matrix[i+2]*offset[2];
    };
    return {origin.x+component(0),origin.y+component(4),origin.z+component(8)};
}
template<typename V>
V deck_velocity(V linear,V previous,V current,float dt) {
    if(dt<=0.f)return linear;
    return {linear.x+(current.x-previous.x)/dt,linear.y+(current.y-previous.y)/dt,
            linear.z+(current.z-previous.z)/dt};
}
template<typename V> bool stationary(V speed) {
    return std::hypot(speed.x,speed.y)<1.f;
}
// Rendezvous creates the native brake and approach orders together.
// Only the later landing search requires a stationary deck.
enum class ReturnStage { Approach, Landing };
template<typename V> bool deck_available(unsigned cargo,V speed,ReturnStage stage) {
    return cargo==~0u&&(stage==ReturnStage::Approach||stationary(speed));
}
template<typename V> bool above_socket(V p,V socket,float radius) {
    return std::hypot(p.x-socket.x,p.y-socket.y)<=radius;
}
// The renderer extrapolates the last sample until the next 5 Hz update.
inline void deck_floor(float deck,float& z,float& vz) {
    z=std::max(z,deck);
    vz=std::max(vz,(deck-z)*5.f);
}
using Rotation=std::array<float,4>;
inline float dot_rotation(const Rotation& a,const Rotation& b) {
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];
}
// Keep one approach attitude, so native hover oscillations cannot reverse
// the turn halfway through a nearly head-on arrival.
struct DeckTurn {
    unsigned heli=~0u,start=0;
    Rotation from{};
    Rotation sample(unsigned id,unsigned tick,Rotation flight,Rotation deck,bool landed) {
        if(heli!=id){
            heli=id;start=tick;from=flight;
        }
        if(dot_rotation(from,deck)<0.f)for(float& x:deck)x=-x;
        const unsigned elapsed=tick-start;
        if(landed||elapsed>=15)return deck;
        float t=elapsed/15.f; // Three seconds at five ticks per second.
        t=t*t*(3.f-2.f*t);
        Rotation q{};
        for(unsigned i=0;i<4;++i)q[i]=from[i]+t*(deck[i]-from[i]);
        const float norm=std::sqrt(dot_rotation(q,q));
        if(!(norm>0.f))return flight;
        for(float& x:q)x/=norm;
        return q;
    }
};
inline int replenish(int current,int capacity,int budget) {
    if(current<0||capacity<=current||budget<=0)return 0;
    return std::min(budget,capacity-current);
}
}
