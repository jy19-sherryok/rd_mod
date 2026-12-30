#include "cruise_policy.h"
#include "vertical.h"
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
void ground_profiles(){
    constexpr double scale=520./7.,error_m=35.;
    constexpr Config cj1000{5250,105000,104000/scale,400,300,1000,150};
    constexpr Config cj100{5250,105000,78000/scale,400,300,1000,10};
    constexpr Config phl16{8400,105000,78000/scale,400,300,1000,10};
    const Vec source{835729/scale,1214944/scale,38350/scale};
    const Vec clicked{742666/scale,798861/scale,31950/scale};
    const double recorded=horizontal(clicked-source);
    assert(std::abs(recorded-5739.508)<.01);
    assert(within(cj1000,source,clicked) && within(cj100,source,clicked));
    assert(!within(phl16,source,clicked));
    const double draw568=azimuth_error(7,7658,2);
    Vec actual{};
    auto sea=[&](double,double,double& z){z=clicked.z;return true;};
    assert(release_goal(source,clicked,ground_azimuth_error(draw568,recorded,error_m),sea,actual));
    assert(within(cj1000,source,actual) && actual.z==clicked.z);
    assert(std::abs(horizontal(actual-clicked)-error_m*std::abs(draw568/azimuth_limit))<1e-7);
    assert(ground_azimuth_error(azimuth_limit,0,error_m)==0.);
    assert(ground_azimuth_error(azimuth_limit,recorded,0.)==0.);
    auto level=[](double,double,double& z){z=0;return true;};
    for(const Config& c:{cj1000,cj100,phl16}){
        assert(!within(c,{},{c.minimum-1,0,0}) && !within(c,{},{c.maximum+1,0,0}));
        for(double distance:{c.minimum,recorded,c.maximum}){
            if(distance<c.minimum)continue;
            const Vec origin{0,0,11};
            const Vec target{distance*.6,distance*.8,0};
            assert(within(c,origin,target));
            const double range=horizontal(target-origin);
            Vec goal{};
            for(double draw:{-azimuth_limit,0.,azimuth_limit,azimuth_error(7,7658,2),azimuth_error(7,7658+c.delay,1)}){
                const double angle=ground_azimuth_error(draw,range,error_m);
                assert(release_goal(origin,target,angle,level,goal));
                assert(std::abs(horizontal(goal-origin)-range)<1e-7 && within(c,origin,goal));
                assert(std::abs(horizontal(goal-target)-error_m*std::abs(draw/azimuth_limit))<1e-7);
            }
            Burst pair{target,6};
            assert(!pair.next(c,5+c.delay,origin,true,true,1));
            assert(pair.next(c,6+c.delay,origin,true,true,1));
            assert(!pair.next(c,6+c.delay,origin,true,true,0));
            Flight shot{origin,normal({goal.x,goal.y,.55*range})*c.speed,goal};
            Step state=Step::Airborne;
            unsigned ticks=0;
            while(ticks<max_flight_ticks && state==Step::Airborne){
                ++ticks;
                for(int j=0;j<steps_per_tick && state==Step::Airborne;++j){
                    state=advance(shot,c,.01,level);
                    assert(std::abs(length(shot.v)-c.speed)<1e-6);
                }
            }
            assert(state==Step::Contact && shot.diving && length(shot.p-goal)<1.1);
            assert(ticks<max_flight_ticks && ticks>=distance*5./c.speed);
        }
    }
    std::puts("PASS ground cruise: 35m error, 105km envelope, launch cadence and flight lifetime");
}
int main(){
    ground_profiles();
    Vec origin{3000,1250,900},ordered{6000,5250,0},goal{};
    auto ground=[](double x,double y,double& z){z=.05*x+.02*y;return true;};
    double last=0,sum=0;
    for(unsigned i=0;i<6000;++i){
        const double a=azimuth_error(158,87+5*i,6-i%6);
        assert(a==azimuth_error(158,87+5*i,6-i%6));
        assert(a!=last && std::abs(a)<=5*pi/180);
        last=a;sum+=a;
        assert(release_goal(origin,ordered,a,ground,goal));
        assert(std::abs(horizontal(goal-origin)-5000)<1e-7);
        assert(std::abs(std::atan2(goal.y-origin.y,goal.x-origin.x)-std::atan2(4.,3.)-a)<1e-9);
        assert(goal.z==.05*goal.x+.02*goal.y);
    }
    assert(std::abs(sum/6000)<.003);
    for(double a:{-5*pi/180,0.,5*pi/180}){
        assert(release_goal(origin,origin+Vec{30000,0,0},a,ground,goal));
        assert(std::abs(horizontal(goal-origin)-30000)<1e-7);
    }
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
    // Gunboat Diplomacy, order 568. Only x/y were recorded for the goal.
    // Exercise lower, sea-level and higher surfaces separately.
    const Config cj{3500,10500,525,400,300,1000,150};
    constexpr double scale=52000./700.;
    const Vec source{835729/scale,1214944/scale,38350/scale};
    for(double z:{31950.,37000.,44000.}){
        Vec clicked{742666/scale,798861/scale,z/scale};
        assert(within(cj,source,clicked) && std::abs(horizontal(clicked-source)-5739.508)<.01);
        auto surface=[&](double,double,double& h){h=clicked.z;return true;};
        Vec actual{};
        assert(release_goal(source,clicked,azimuth_error(7,7658,2),surface,actual));
        assert(actual.z==clicked.z && within(cj,source,actual));
    }
    for(auto c:{Config{1400,7000,525,400,300,1000,10},Config{3500,10500,525,400,300,1000,150}}){
        assert(!within(c,{0,0,0},{c.minimum-1,0,0}));
        assert(!within(c,{0,0,0},{c.maximum+1,0,0}));
        for(double distance:{c.minimum,c.maximum}){
            Flight shot{{0,0,11},normal({1,0,.55})*c.speed,{distance,0,0}};
            Step state=Step::Airborne;
            for(int i=0;i<3000 && state==Step::Airborne;++i)state=advance(shot,c,.01,level);
            assert(state==Step::Contact && shot.diving && length(shot.p-shot.goal)<1.1);
            Burst pair{shot.goal,6};
            assert(!pair.next(c,5+c.delay,{},true,true,1));
            assert(pair.next(c,6+c.delay,{},true,true,1));
        }
    }
    assert(rd::vertical::pitch(rd::vertical::driving(0,0))>1.57f);
    assert(rd::vertical::pitch(rd::vertical::driving(-20,8))==0.f);
    struct Pose {float x,y,z;};
    for(float bearing:{0.f,1.57f,3.14f,4.71f}){
        Pose up{0,0,1},heading{},ship{90000*std::cos(bearing),90000*std::sin(bearing),0};
        for(unsigned i=1;i<=rd::vertical::steps;++i){
            Pose p{0,0,rd::vertical::height(0,i)};
            ship.y+=180;
            assert(rd::vertical::launch_heading(i,p,ship,up,heading));
            assert(heading.x*ship.x+heading.y*ship.y-heading.z*p.z>0);
            assert(!rd::vertical::launch_heading(i,p,ship,heading,heading));
            assert(!rd::vertical::launch_heading(i,p,p,up,heading));
            assert(!rd::vertical::launch_heading(rd::vertical::steps+1,p,ship,up,heading));
        }
    }
    for(float deck:{0.f,931.2f,1310.f}){
        for(unsigned i=1;i<=rd::vertical::steps;++i){
            float dz=rd::vertical::height(deck,i)-rd::vertical::height(deck,i-1);
            assert(std::abs(dz-rd::vertical::dt*rd::vertical::speed())<.01f);
        }
        assert(std::abs((rd::vertical::height(deck,3)-deck)/rd::vertical::units-500.f)<.001f);
    }
    std::puts("PASS ground cruise envelopes and intervals, vertical rise to 500m");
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
