#include "policy.h"
#include "walk_trace.h"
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
    for(Rank tier:{Rank::OwnSEAD,Rank::OwnProjectile,Rank::Projectile}){
        assert(prefer_candidate(tier,tier,true,true,false));
        assert(!prefer_candidate(tier,tier,false,true,false));
        assert(!prefer_candidate(tier,tier,true,true,true));
        assert(!prefer_candidate(tier,tier,true,false,false));
    }
    assert(!prefer_candidate(Rank::OwnSEAD,Rank::OwnProjectile,true,true,false));
    assert(prefer_candidate(Rank::OwnProjectile,Rank::OwnSEAD,true,false,true));
    assert(!prefer_candidate(Rank::Unit,Rank::Unit,true,true,false));
    assert(distribute(true,false,1.,100.));
    assert(!distribute(false,true,100.,1.));
    assert(distribute(true,true,100.,1.));
    assert(!distribute(true,true,100.,100.));
    assert(distribute(false,false,100.,1.));
    const Rank order[]={priority(Kind::SEAD,true),priority(Kind::ATGM,true),
        priority(Kind::Other,false,true),priority(Kind::Other,false,false,true),
        priority(Kind::Other,false),priority(Kind::SEAD,false)};
    for(unsigned i=1;i<6;++i)assert(order[i-1]<order[i]);
    for(unsigned i=0;i<=14;++i){
        const Kind k=static_cast<Kind>(i);
        assert(decide(true,k,~0u)==((k==Kind::SEAD||k==Kind::ATGM)?Decision::NativePair:Decision::Deny));
        assert(decide(false,k,0)==(i?Decision::Deny:Decision::Legacy));
    }
    assert(decide(false,Kind::Indirect,~0u,true)==Decision::Deny);
    assert(decide(false,Kind::Indirect,~0u)==Decision::NativePair);
    assert(decide(false,Kind::ProtectedAPS,~0u)==Decision::Deny);
    assert(in_range(3,4,0,5) && !in_range(3,4,0,4.99) && !in_range(3,4,6,8));
    const Claim first{1,0,15},second{1,1,15},third{2,0,25};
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
    rd::walk::Progress walk{};
    assert(!walk.step(-3,0,100,0,1));
    assert(!walk.step(-6,0,100,0,1));
    assert(!walk.step(-9,0,100,0,1));
    assert(walk.step(-12,0,100,0,1));
    assert(!walk.step(-10,0,100,0,1) && walk.away==0);
    assert(!walk.step(-10,12,100,0,1));
    assert(!walk.step(-200,12,100,0,1));
    std::cout<<"PASS: allowlist, six priority levels, range, LINK ties, FPV, proxies and movement diagnostics\n";
}
