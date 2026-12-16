#include "policy.h"
#include "salvo_policy.h"
#include <cassert>
#include <iostream>
using namespace rd::weapon_targets;
static void test_salvo() {
    using namespace rd::salvo;
    struct Point {float x,y,z;};
    const Point plane{50,100,1700},point{650,100,-35},far{1050,100,25};
    assert(!valid_point(plane,point,600));
    assert(!valid_point(plane,Point{50,100,99999},600));
    assert(valid_point(plane,far,600));
    assert(valid_point(plane,Point{1e7f,0,0},600));
    assert(at_altitude(plane,far).z==1700 && at_altitude(Point{50,100,800},far).z==800);
    auto initial=aim(plane,far,plane,200,5000);
    assert(initial.x==far.x && initial.y==far.y && initial.z==plane.z);
    for(float x:{850.f,1050.f,1600.f}){
        auto extended=aim(plane,far,Point{x,100,1700},200,5000);
        assert(extended.x>x+200 && extended.y==100 && extended.z==plane.z);
    }
    const Point origin{},east{1,0,0};
    assert(inside(origin,east,Point{100,0,0}));
    assert(!inside(origin,east,Point{-100,0,0}));
    assert(!inside(origin,east,origin) && !inside(origin,origin,east));
    assert(inside(origin,east,Point{100,57,0}) && !inside(origin,east,Point{100,58,0}));
    assert(!inside(origin,east,Point{100,0,58}) && inside(origin,Point{1,0,1},Point{100,0,100}));
    assert(inside(origin,Point{1,1,0},Point{1,2,1})); // exactly 30 degrees
    for(unsigned n=1;n<=6;++n){
        unsigned reserve=(n-1)*17,loaded=17;
        for(unsigned left=n;left;--left){
            assert(stage_next(reserve,loaded,17,left,6)==(left>1));
            assert(reserve+loaded==left*17 && loaded>=17);
            loaded-=17; // one native charge
            assert(loaded==(left>1?17u:0u));
        }
        assert(!reserve);
    }
    unsigned reserve=5,loaded=1;
    assert(!stage_next(reserve,loaded,0,6,6) && !stage_next(reserve,loaded,1,7,6));
    assert(!stage_next(reserve,loaded,1,4,6) && reserve==5 && loaded==1);
    State first,second;
    assert(first.owns_point(4999,5000) && !first.owns_point(5000,5000));
    assert(!first.acquire(~0u) && first.acquire(7) && !first.acquire(8));
    assert(!first.owns_point(1000,5000) && first.lose() && !first.lose());
    assert(!first.acquire(9) && second.acquire(7));
    std::cout<<"PASS: Full Salvo altitude, radius, forward cone, extension, rack and native handover\n";
}
int main() {
    test_salvo();
    constexpr unsigned aa=(1u<<4)|(1u<<11)|(1u<<12);
    constexpr unsigned land=(1u<<4)|(1u<<11)|(1u<<3);
    for(unsigned i=1;i<=14;++i)for(bool threat:{false,true}) {
        const auto k=static_cast<Kind>(i);
        const bool allow=k==Kind::SEAD || k==Kind::RadarAAM || (threat && k==Kind::ATGM);
        assert(decide(false,Kind::RadarAA,k,land,true,threat)==(allow?Decision::NativePair:Decision::Deny));
        assert(decide(false,Kind::RadarAA,k,~0u,true,threat)==(allow?Decision::NativePair:Decision::Deny));
        assert(decide(false,Kind::RadarAA,k,0,true,threat)==Decision::Deny);
        assert(extended(k,false)==(i==5||i==6||i==7));
        assert(extended(k,true)==(i==6||i==7));
    }
    assert(decide(false,Kind::RadarAA,Kind::Other,land,true)==Decision::Legacy);
    assert(covers(0,~0u,0,~0u) && covers(1,0,2,0) && covers(1,3,3,~0u));
    assert(!covers(1,~0u,2,~0u) && !covers(1,2,~0u,2) && !covers(1,2,3,4));
    assert(in_range(3,4,0,5) && !in_range(3,4,0,4.99) && !in_range(3,4,6,8));
    const Claim first{1,0},second{1,1},third{2,0};
    assert(!first.yields_to(first,false,false));
    assert(second.yields_to(first,false,true) && !second.yields_to(first,true,true));
    assert(first.yields_to(second,true,true) && third.yields_to(second,true,true));
    assert(third.yields_to(first,true,true) && !first.yields_to(third,true,true));
    assert(preemptible(false,2,true) && !preemptible(false,3,true));
    assert(!preemptible(true,1,true) && !preemptible(false,0,false));
    assert(preemptible(false,0,false,true));
    assert(!preemptible(true,0,false,true) && !preemptible(false,1,false,true));
    assert(!preemptible(false,3,true,true));
    assert(first.yields_to(third,true,false));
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
    assert(!proxy_damage(false,10,10,2) && !proxy_damage(true,10,11,2));
    assert(!proxy_damage(true,10,10,1) && !proxy_damage(true,~0u,~0u,2));
    assert(proxy_damage(true,10,10,2));
    assert(proxy_damage(true,10,11,2,true) && !proxy_damage(false,10,11,2,true));
    assert(!proxy_damage(true,10,11,1,true));
    assert(!cancelled(false,false,false));
    assert(!cancelled(false,true,false) && !cancelled(false,false,true));
    assert(!cancelled(true,true,true));
    assert(cancelled(true,false,true));
    assert(cancelled(true,true,false));
    for(bool extraFirst:{true,false})for(bool intercepted:{true,false}) {
        ClusterPair pair;
        pair.linked=true;
        assert(pair.decide(extraFirst,intercepted)==intercepted && !pair.done());
        assert(pair.decide(!extraFirst,!intercepted)==intercepted && pair.done());
        ClusterPair single;
        assert(single.decide(false,intercepted)==intercepted && single.done());
    }
    const Selection saved{42,&first,73};
    assert(saved.matches(42,&first,73) && !saved.matches(42,&first,74));
    assert(!saved.matches(42,&third,73) && !saved.matches(41,&first,73));
    assert(yaw_priority(true,false,true)>yaw_priority(false,true,true));
    assert(yaw_priority(false,true,true)>yaw_priority(false,false,true));
    assert(yaw_priority(false,false,true)>yaw_priority(false,true,false));
    const Point a{0,0,100},b{100,50,0};
    const auto start=ballistic_position(a,b,10,0,20);
    const auto middle=ballistic_position(a,b,10,5,20);
    const auto end=ballistic_position(a,b,10,10,20);
    assert(start.x==a.x&&start.z==a.z&&end.x==b.x&&end.z==b.z);
    assert(middle.x==50&&middle.y==25&&middle.z==300);
    const auto v=tracer_velocity(a,b,10,5,20);
    assert(v.x==10 && v.y==5 && v.z==-10);
    assert(tracer_velocity(a,b,10,0,20).z==90 && tracer_velocity(a,b,10,10,20).z==-110);
    const auto rpg=ballistic_position(a,b,10,5,0);
    assert(rpg.z==50); // Direct-shot RPG proxies must not use artillery gravity.
    std::cout<<"PASS: land matrix, company coverage, range, LINK ties, FPV, proxies\n";
}
