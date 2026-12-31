#include "policy.h"
#include <cassert>
#include <iostream>
using namespace rd::loitering;
static void test_designation(){
    Config c;Flight f;
    f.goal={1000,0,0};
    const Target ordered{1,101,{1000,0,0}},closer{2,102,{900,0,0}};
    assert(choose(f,c,{ordered,closer},2)==2);
    assert(choose(f,c,{ordered,closer},2,1,101)==1);
    assert(choose(f,c,{closer},2,1,101)==none); // no eye on ordered target
    assert(choose(f,c,{ordered,closer},2,1,999)==none); // UID reused
    assert(choose(f,c,{ordered},0,1,101)==none);
    assert(acquire(f,c,ordered,2));
    update_track(f,true,nullptr);
    assert(f.locked && !f.lost && !visible_lock(f) && f.last.x==1000 && f.target==1);
    update_track(f,true,&closer);
    assert(!visible_lock(f) && f.last.x==1000 && choose(f,c,{closer},3)==none);
    const Target moved{1,101,{1210,0,0}};
    update_track(f,true,&moved);
    assert(visible_lock(f) && f.last.x==1210);
    update_track(f,true,nullptr);
    release_order(f);
    assert(!f.locked && f.target==none && f.goal.x==1210);
    assert(choose(f,c,{closer},3)==2);
    assert(acquire(f,c,closer,3) && visible_lock(f));update_track(f,false,nullptr);release_order(f);
    assert(f.lost && choose(f,c,{ordered},4)==none);
}
static void test_deflection(){
    Flight f;f.locked=true;f.target=9;f.last={300,50,95};
    auto ground=[](double x,double y,double& z){z=x+y;return true;};
    assert(!deflect(f,0.f,123,105,ground) && f.target==9 && !f.lost);
    unsigned misses=0;
    for(unsigned i=0;i<10000;++i){
        Flight a=f,b=f;
        const unsigned seed=i*0x9e3779b9u;
        if(deflect(a,-.2f,seed,105,ground))++misses;
        assert(deflect(b,-1.f,seed,105,ground));
        assert(b.lost && b.target==none && b.locked && b.last.z==b.last.x+b.last.y);
        assert(horizontal(b.last-f.last)>0 && horizontal(b.last-f.last)<=105);
        if(a.lost)assert(length(a.last-b.last)==0.);
        assert(!deflect(b,-1.f,seed+1,105,ground));
    }
    assert(misses>1850 && misses<2150);
}
int main(){
    test_designation();
    test_deflection();
    Config c;Flight f;const Vec original{100,0,99.5};assert(launch(f,{0,0,10},{2000,0,0},original,10,0));
    assert(std::abs(length(f.v)/length(original)-.5)<1e-12);
    assert(std::abs(std::atan2(f.v.z,f.v.x)-std::atan2(original.z,original.x))<1e-12);
    auto flat=[](double,double,double& z){z=0;return true;};
    assert(choose(f,c,{{1,1,{1800,0,0}}},0.)==none);
    assert(!sensor_ready(.999999,c)&&sensor_ready(1.,c));
    for(unsigned i=0;i<249;++i)assert(advance(f,c,.02,flat));
    assert(f.phase==Phase::Cruise);assert(std::abs(f.v.z)<=c.vertical);
    Flight drag;assert(launch(drag,{0,0,10},{2000,0,0},original,10,.01));
    assert(advance(drag,c,1.,flat));
    assert(std::abs(drag.v.x-50*std::exp(-.01))<1e-9);
    assert(std::abs(drag.v.z-((49.75+1000)*std::exp(-.01)-1000))<1e-9);
    f.p={0,0,100};f.forward={1,0,0};f.goal={2000,0,0};
    // Radius is centred on the designated point, sector on the moving eye.
    assert(choose(f,c,{{1,1,{3001,0,0}},{2,2,{2100,1500,0}},{3,3,{2000,0,0}}},1.)==3);
    assert(choose(f,c,{{1,1,{1000,0,0}}},1.)==1);
    assert(choose(f,c,{{1,1,{-10,0,0}}},1.)==none);
    assert(sector({},{1,0,0},{std::cos(pi/6)*100,std::sin(pi/6)*100,0},pi/6));
    assert(!sector({},{1,0,0},{std::cos(pi/6+.001)*100,std::sin(pi/6+.001)*100,0},pi/6));
    assert(acquire(f,c,{3,3,{2000,0,0}},1.));const Vec last=f.last;lose(f);assert(f.locked&&f.lost&&f.target==none&&f.last.x==last.x);
    assert(!acquire(f,c,{4,4,{1900,0,0}},2.));
    // Still rising at one second: the timer, rather than the apex, opens the
    // eye. An eligible target immediately interrupts ballistic ascent.
    Flight early;assert(launch(early,{0,0,10},{3000,0,0},{400,0,150},28.94231,.01,1.,2.));
    for(unsigned i=0;i<50;++i)assert(advance(early,c,.02,flat));
    assert(early.phase==Phase::Launch&&early.v.z>0);
    const Target early_target{7,7,{2500,0,0}};
    assert(choose(early,c,{early_target},.8)==none);
    assert(!acquire(early,c,early_target,.8)&&early.phase==Phase::Launch);
    assert(choose(early,c,{early_target},1.)==7);
    assert(choose(early,c,{{8,8,{4001,0,0}},{9,9,{-100,0,0}}},1.)==none);
    const Vec rising=early.v;assert(acquire(early,c,early_target,1.));
    assert(early.phase==Phase::Turn&&early.locked&&early.v.z==rising.z);
    assert(advance(early,c,.02,flat));
    assert(std::acos(std::clamp(dot(normal(rising),normal(early.v)),-1.,1.))<=length(rising)/200*.02+1e-10);
    for(unsigned i=0;i<300&&early.phase==Phase::Turn;++i)assert(advance(early,c,.02,flat));
    assert(early.phase==Phase::Strike);
    f.phase=Phase::Turn;f.v={160,0,0};f.p={0,0,100};f.last={0,1000,100};
    const auto old=f.v;assert(advance(f,c,.02,flat));
    assert(std::abs(std::acos(dot(normal(old),normal(f.v)))-160./200*.02)<1e-10);
    f.phase=Phase::Strike;f.strike_time=0;f.strike_speed=160;f.v={160,0,0};f.p={0,0,100};f.last={10000,0,100};
    for(unsigned i=0;i<25;++i)assert(advance(f,c,.02,flat));
    assert(std::abs(length(f.v)-240)<1e-8);
    // The target jumps sideways during terminal pursuit: no instant heading
    // snap, including the substep where acceleration reaches the speed cap.
    f.last=f.p+Vec{0,1000,0};const Vec terminal_before=f.v;
    assert(advance(f,c,.02,flat));
    assert(std::abs(std::acos(dot(normal(terminal_before),normal(f.v)))-240./200*.02)<1e-10);
    Flight doubled;const Vec native{400,0,100};
    assert(launch(doubled,{0,0,10},{4000,0,0},native,10,.01,1.,2.));
    assert(std::abs(length(doubled.v)-length(native))<1e-10);
    assert(std::abs(std::atan2(doubled.v.z,horizontal(doubled.v))-2*std::atan2(native.z,horizontal(native)))<1e-12);
    assert(!launch(doubled,{},{},native,10,0,1.,0.));
    Flight cruise;cruise.phase=Phase::Cruise;cruise.p={0,0,500};cruise.forward={1,0,0};
    cruise.v={160,0,0};cruise.goal=cruise.last={0,10000,0};
    assert(advance(cruise,c,.02,flat));
    assert(std::abs(std::atan2(cruise.v.y,cruise.v.x)-160./200*.02)<1e-12);
    // Near/mid/far releases can overshoot the point before opening their eye.
    // Each must still finish a terrain-contact path with bounded turning.
    const double distances[]{500,2000,4900},angles[]{3,8,18};
    for(unsigned range=0;range<3;++range){
        const double theta=angles[range]*pi/180;Flight trajectory;
        assert(launch(trajectory,{0,0,2},{distances[range],0,0},
            {484.615*std::cos(theta),0,484.615*std::sin(theta)},28.94231,.01,1.,2.));
        bool contacted=false;
        for(unsigned step=0;step<9000&&!contacted;++step){
            const Vec before=trajectory.p;assert(advance(trajectory,c,.02,flat));Vec contact;
            contacted=terrain_contact(before,trajectory.p,2,flat,contact)||passes_point(before,trajectory.p,trajectory.last,1.);
        }
        assert(contacted);
    }
    // Launch, cruise, turn and strike all use this same segment sweep.
    auto ridge=[](double x,double,double& z){z=x>=48&&x<=52?200:0;return true;};Vec hit;
    assert(terrain_contact({0,0,100},{100,0,100},2,ridge,hit)&&hit.x>=47.9&&hit.x<=48.1);
    assert(terrain_contact({0,0,1},{5,0,-1},2,flat,hit));
    assert(!terrain_contact({0,0,0},{5,0,1},2,flat,hit));
    // A high ridge is not repaired by an unlimited upward teleport.
    f={};f.phase=Phase::Cruise;f.p={0,0,100};f.goal=f.last={1000,0,0};f.v={80,0,0};
    assert(advance(f,c,.2,ridge));assert(std::abs(f.p.z-111.2)<1e-8);
    assert(passes_point({0,0,10},{20,0,10},{10,0,10},1));
    std::cout<<"PASS: 1s sensor gate, rising-phase acquisition/terminal entry, goal circle/cone, doubled elevation/speed, 200m turns, last coordinate, terrain sweep\n";
}
