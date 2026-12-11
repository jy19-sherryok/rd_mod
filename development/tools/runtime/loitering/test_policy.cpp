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
    f.phase=Phase::Turn;f.v={80,0,0};f.p={0,0,100};f.last={0,1000,100};
    const auto old=f.v;assert(advance(f,c,.02,flat));
    assert(std::abs(std::acos(dot(normal(old),normal(f.v)))-80./100*.02)<1e-10);
    f.phase=Phase::Strike;f.strike_time=0;f.strike_speed=80;f.p={0,0,100};f.last={10000,0,100};
    for(unsigned i=0;i<25;++i)assert(advance(f,c,.02,flat));
    assert(std::abs(length(f.v)-120)<1e-8);
    // Launch, cruise, turn and strike all use this same segment sweep.
    auto ridge=[](double x,double,double& z){z=x>=48&&x<=52?200:0;return true;};Vec hit;
    assert(terrain_contact({0,0,100},{100,0,100},2,ridge,hit)&&hit.x>=47.9&&hit.x<=48.1);
    assert(terrain_contact({0,0,1},{5,0,-1},2,flat,hit));
    assert(!terrain_contact({0,0,0},{5,0,1},2,flat,hit));
    // A high ridge is not repaired by an unlimited upward teleport.
    f={};f.phase=Phase::Cruise;f.p={0,0,100};f.goal=f.last={1000,0,0};f.v={80,0,0};
    assert(advance(f,c,.2,ridge));assert(f.p.z<=105.600001);
    assert(passes_point({0,0,10},{20,0,10},{10,0,10},1));
    std::cout<<"PASS: native-angle ratio, apex gate, goal circle, forward cone, last coordinate, 100m turn, 0.5s acceleration, terrain sweep\n";
}
