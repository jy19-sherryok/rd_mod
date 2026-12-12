#include "policy.h"
#include <cassert>
#include <iostream>
using namespace rd::loitering;
int main(){
    Config c;Flight f;const Vec original{100,0,99.5};assert(launch(f,{0,0,10},{2000,0,0},original,10,0));
    assert(std::abs(length(f.v)/length(original)-.5)<1e-12);
    assert(std::abs(std::atan2(f.v.z,f.v.x)-std::atan2(original.z,original.x))<1e-12);
    auto flat=[](double,double,double& z){z=0;return true;};
    assert(choose(f,c,{{1,1,{1800,0,0}}})==none);
    for(unsigned i=0;i<249;++i)assert(advance(f,c,.02,flat));
    assert(f.phase==Phase::Cruise);assert(std::abs(f.v.z)<=c.vertical);
    Flight drag;assert(launch(drag,{0,0,10},{2000,0,0},original,10,.01));
    assert(advance(drag,c,1.,flat));
    assert(std::abs(drag.v.x-50*std::exp(-.01))<1e-9);
    assert(std::abs(drag.v.z-((49.75+1000)*std::exp(-.01)-1000))<1e-9);
    f.p={0,0,100};f.forward={1,0,0};f.goal={2000,0,0};
    // Radius is centred on the designated point, sector on the moving eye.
    assert(choose(f,c,{{1,1,{3001,0,0}},{2,2,{2100,1500,0}},{3,3,{2000,0,0}}})==3);
    assert(choose(f,c,{{1,1,{1000,0,0}}})==1);
    assert(choose(f,c,{{1,1,{-10,0,0}}})==none);
    assert(sector({},{1,0,0},{std::cos(pi/6)*100,std::sin(pi/6)*100,0},pi/6));
    assert(!sector({},{1,0,0},{std::cos(pi/6+.001)*100,std::sin(pi/6+.001)*100,0},pi/6));
    acquire(f,{3,3,{2000,0,0}});const Vec last=f.last;lose(f);assert(f.locked&&f.lost&&f.target==none&&f.last.x==last.x);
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
    std::cout<<"PASS: doubled elevation/speed, apex gate, goal circle/cone, last coordinate, 200m turn including terminal, 240mps strike, terrain sweep\n";
}
