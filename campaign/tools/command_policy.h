#pragma once
#include <cstdint>

namespace ub::command {
enum Vehicle : unsigned { Native, Zsl10, Cm32, M1286 };
struct Group {
    std::uint64_t token;
    Vehicle vehicle;
    unsigned priority;
};

// The engine orders one initial CV per player. A support wing should not
// determine the vehicle for a landing force. Keep native order within a tier.
template<unsigned N>
inline Vehicle select(const Group (&groups)[N],const std::uint64_t* names,unsigned count) {
    if(!names || !count || count>N) return Native;
    const Group* first=nullptr;
    for(unsigned i=0;i<count;++i) {
        unsigned lo=0,hi=N;
        while(lo<hi) {
            const unsigned mid=(lo+hi)/2;
            if(groups[mid].token<names[i]) lo=mid+1;
            else hi=mid;
        }
        if(lo==N || groups[lo].token!=names[i]) return Native;
        if(!first || first->priority>groups[lo].priority) first=&groups[lo];
    }
    return first ? first->vehicle : Native;
}

inline bool waterCommand(bool command,unsigned movement,unsigned factory) {
    return command && (movement==7 || movement==8 || movement==9 || factory==12);
}
enum class Roads { Unknown, None, Owned };
inline Vehicle replacement(Vehicle country,Roads roads,bool waterCV) {
    return roads==Roads::None && !waterCV ? country : Native;
}
}
