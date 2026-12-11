#include "policy.h"
#include <cassert>
#include <iostream>
using namespace rd::weapon_targets;
int main() {
    assert(!permits_fpv(Kind::RadarAA));
    for(auto k:{Kind::InfraredAA,Kind::Other,Kind::ATGM})assert(permits_fpv(k));
    for(auto k:{Kind::RPG,Kind::ATGM,Kind::SEAD,Kind::Loitering})assert(permits_aps(k,false));
    for(auto k:{Kind::Other,Kind::RadarAA,Kind::InfraredAA,Kind::Indirect,Kind::Bomb,Kind::GuidedBomb,Kind::Antiship})
        assert(!permits_aps(k,false));
    assert(permits_aps(Kind::Other,true)); // FPV units retain helicopter movement.
    // Only a successfully spawned, then destroyed/reused proxy cancels a shot.
    assert(!cancelled(false,false,false));
    assert(!cancelled(true,true,true));
    assert(cancelled(true,false,true));
    assert(cancelled(true,true,false));
    const Point a{0,0,100},b{100,50,0};
    const auto start=ballistic_position(a,b,10,0,20);
    const auto middle=ballistic_position(a,b,10,5,20);
    const auto end=ballistic_position(a,b,10,10,20);
    assert(start.x==a.x&&start.z==a.z&&end.x==b.x&&end.z==b.z);
    assert(middle.x==50&&middle.y==25&&middle.z==300);
    const auto rpg=ballistic_position(a,b,10,5,0);
    assert(rpg.z==50); // Direct-shot RPG proxies must not use artillery gravity.
    std::cout<<"PASS: FPV radar gate, lifecycle cancellation, ballistic endpoints\n";
}
