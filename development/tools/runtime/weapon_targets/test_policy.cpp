#include "policy.h"
#include <cassert>
#include <iostream>
using namespace rd::weapon_targets;
int main() {
    constexpr unsigned aa=(1u<<4)|(1u<<11)|(1u<<12);
    constexpr unsigned gun=(1u<<13)|(1u<<4)|(1u<<6)|(1u<<7)|(1u<<3)|(1u<<10);
    for(unsigned i=0;i<=14;++i){
        const Kind source=static_cast<Kind>(i);
        for(bool aps:{false,true})assert(decide(aps,source,Kind::ProtectedAPS,~0u)==Decision::Deny);
    }
    for(auto shooter:{Kind::RadarAA,Kind::RadarAAM,Kind::InfraredAA}){
        for(auto target:{Kind::SEAD,Kind::RadarAAM,Kind::FixedWingIR})
            assert(decide(false,shooter,target,aa)==Decision::NativePair);
        for(auto target:{Kind::Antiship,Kind::InfraredAA,Kind::RadarAA,Kind::Other})
            assert(decide(false,shooter,target,aa)==Decision::Legacy);
    }
    for(auto target:{Kind::FPV,Kind::SEAD,Kind::Bomb,Kind::GuidedBomb,Kind::ATGM,Kind::Loitering})
        assert(decide(false,Kind::Other,target,gun)==Decision::NativePair);
    assert(decide(false,Kind::RadarAA,Kind::FPV,aa)==Decision::Deny);
    assert(decide(false,Kind::RadarAAM,Kind::FPV,aa)==Decision::Deny);
    assert(decide(true,Kind::InfraredAA,Kind::RadarAAM,aa)==Decision::Deny);
    assert(decide(true,Kind::InfraredAA,Kind::FPV,0)==Decision::Legacy);
    assert(decide(false,Kind::Other,Kind::RPG,0)==Decision::Legacy);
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
