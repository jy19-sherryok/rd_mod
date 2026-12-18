#include "cruise_policy.h"
#include <cassert>
#include <cstdio>
using namespace rd::cruise;
constexpr Config cfg{5000,30000,700,400,300,1000,5};

template<class Ground>
Flight simulate(double range,double bearing,Ground ground){
    Flight f{{0,0,1050},{cfg.speed*std::cos(bearing),cfg.speed*std::sin(bearing),0},{range,0,0}};
    for(int n=0;n<10000;++n){
        const auto prev=f;
        Step state=advance(f,cfg,.01,ground);
        assert(state!=Step::Invalid);
        if(state==Step::Contact)return f;
        if(!prev.diving && f.diving)assert(horizontal(f.goal-prev.p)<1000);
        assert(std::abs(length(f.v)-cfg.speed)<1e-6);
        double yaw=std::atan2(f.v.y,f.v.x)-std::atan2(prev.v.y,prev.v.x);
        assert(std::abs(std::remainder(yaw,2*pi))<=horizontal(f.v)*.01/cfg.radius+1e-7);
        if(n==0)assert(f.p.z<1050);
    }
    assert(false);return f;
}
int main(){
    Burst b{{10000,0,0},0};
    for(unsigned i=0;i<6;++i){
        const unsigned tick=i*5+5;
        assert(!b.next(cfg,tick-1,{0,0,500},true,true,6-i));
        assert(b.next(cfg,tick,{0,0,500},true,true,6-i));
        b.last=tick;
    }
    assert(!b.next(cfg,35,{},true,true,0));
    assert(!b.next(cfg,35,{},false,true,2));
    assert(!b.next(cfg,35,{},true,false,2));
    assert(!b.next(cfg,35,{5000.1,0,1050},true,true,2));
    assert(b.next(cfg,35,{5000,0,1050},true,true,2));
    assert(b.next(cfg,35,{-20000,0,1050},true,true,2));
    assert(!b.next(cfg,35,{-20001,0,1050},true,true,2));
    auto level=[](double,double,double& z){z=0;return true;};
    for(double distance:{5000.,10000.,30000.})for(int angle=-180;angle<=180;angle+=10){
        auto f=simulate(distance,angle*pi/180,level);
        assert(f.diving && length(f.goal-f.p)<1.1);
    }
    for(double x:{40.,4200.,9600.}){
        auto ridge=[=](double p,double,double& z){z=p>=x && p<=x+2 ? 1600.:0.;return true;};
        auto f=simulate(10000.,0.,ridge);
        assert(std::abs(f.p.x-x)<.01);
    }
    Flight f{{0,0,1050},{700,0,0},{30000,0,0}};
    auto slope=[](double x,double,double& z){z=std::clamp((x-7500)*.04,0.,200.);return true;};
    for(int i=0;i<3000;++i){
        assert(advance(f,cfg,.01,slope)==Step::Airborne);
        if(i==900)assert(std::abs(f.p.z-300)<.1);
    }
    assert(std::abs(f.p.z-500)<.1);
    std::puts("PASS cruise: 111 headings/ranges, 3 early contacts, terrain, 5-tick cadence and aborts");
}
