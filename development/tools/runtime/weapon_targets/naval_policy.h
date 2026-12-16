#pragma once
#include <algorithm>
#include <cmath>

namespace rd::naval {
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
template<typename V> bool above_socket(V p,V socket,float radius) {
    return std::hypot(p.x-socket.x,p.y-socket.y)<=radius;
}
// The renderer extrapolates the last sample until the next 5 Hz update.
inline void deck_floor(float deck,float& z,float& vz) {
    z=std::max(z,deck);
    vz=std::max(vz,(deck-z)*5.f);
}
inline int replenish(int current,int capacity,int budget) {
    if(current<0||capacity<=current||budget<=0)return 0;
    return std::min(budget,capacity-current);
}
}
