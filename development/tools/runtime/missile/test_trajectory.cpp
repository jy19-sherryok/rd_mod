#include "trajectory.h"
#include <cassert>
#include <iostream>
#include <limits>
using namespace rd::missile;
static bool ground(double,double,double& z) { z=0; return true; }
static bool close(double a,double b,double tolerance=1e-6) { return std::abs(a-b)<tolerance; }
int main() {
    const Vec3 start{0,0,3};
    Step s;
    auto direct=launch(start,{1499.999,0,0},700,840,700);
    assert(direct.phase==Phase::Direct);
    assert(!advance(direct,start,{2000,0,0},{2000,0,0},.2,ground,s));
    // Exactly 1500 qualifies; short-launch mode can never become a top attack.
    auto f=launch(start,{1500,0,0},700,840,700);
    assert(f.phase==Phase::Flat);
    assert(advance(f,start,{1500,0,0},{1500,0,0},.75,ground,s));
    assert(close(s.position.z,120));
    assert(f.phase!=Phase::Dive && horizontal(s.position,{1500,0,0})>500);
    auto flat=launch(start,{2975,0,0},700,840,700);
    assert(advance(flat,start,{2975,0,0},{2975,0,0},.2,ground,s));
    assert(flat.phase==Phase::Flat && close(s.position.z,3));
    // Crossing both phases with retail 200ms frames must finish the climb.
    Vec3 p=start;
    f=launch(start,{2975,0,0},700,840,700);
    bool climbed=false,dived=false;
    for(unsigned i=0;i<25;++i) {
        assert(advance(f,p,{2975,0,0},{2975,0,0},.2,ground,s));
        p=s.position;
        if(f.phase==Phase::Cruise) { climbed=true; assert(close(p.z,120)); }
        if(f.phase==Phase::Dive) { dived=true; assert(p.z<120); break; }
    }
    assert(climbed && dived);
    // A closing target forces a dive immediately, even near launch altitude.
    f=launch(start,{1800,0,0},700,840,700);
    assert(advance(f,start,{1400,0,0},{1400,0,0},.1,ground,s));
    assert(f.phase==Phase::Climb && s.position.z<120);
    p=s.position;
    const Vec3 near{p.x+499.999,p.y,0};
    assert(advance(f,p,near,near,.01,ground,s));
    assert(f.phase==Phase::Dive && s.position.z<p.z);
    assert(close(s.max_speed,840*1.2) && close(s.max_acceleration,700*1.2));
    assert(s.speed<=840*1.2 && s.speed>=f.max_speed*.5);
    // At exactly 500 there is no early boost; the next moving step crosses it.
    auto boundary=launch(start,{2000,0,0},0,840,0);
    boundary.phase=Phase::Climb;
    assert(advance(boundary,start,{500,0,0},{500,0,0},.001,ground,s));
    assert(boundary.phase==Phase::Climb && close(s.max_speed,840));
    // Dive is latched and follows the target's new lateral position.
    p=s.position;
    f.phase=Phase::Dive;
    assert(advance(f,p,{p.x+1000,p.y+500,0},{p.x+1000,p.y+500,0},.1,ground,s));
    assert(f.phase==Phase::Dive && s.position.y>p.y && s.position.z<p.z);
    // Accuracy error is preserved separately from distance-to-target gates.
    f=launch({0,0,120},{2000,0,0},700,840,700); f.phase=Phase::Dive;
    assert(advance(f,{0,0,120},{400,0,0},{400,60,0},.1,ground,s));
    assert(s.position.y>0);
    // Terrain-relative climb endpoint, failed queries and invalid input.
    auto elevated=[](double,double,double& z) { z=60; return true; };
    f=launch({0,0,63},{1500,0,60},700,840,700);
    assert(advance(f,{0,0,63},{1500,0,60},{1500,0,60},.75,elevated,s));
    assert(close(s.position.z,180));
    const auto saved=f;
    auto missing=[](double,double,double&) { return false; };
    assert(!advance(f,s.position,{1500,0,60},{1500,0,60},.2,missing,s));
    assert(f.climb_elapsed==saved.climb_elapsed && f.phase==saved.phase);
    assert(!advance(f,{std::numeric_limits<double>::quiet_NaN(),0,0},{0,0,0},{0,0,0},.2,ground,s));
    // Segment velocity is the exact line swept by retail, including a turn.
    f=launch(start,{2000,0,0},700,840,700); f.phase=Phase::Dive;
    assert(advance(f,start,{400,200,0},{400,200,0},.2,ground,s));
    assert(length((s.position-start)-s.velocity*.2)<1e-9);
    std::cout<<"HJ-9 trajectory passed: launch latch, 0.75s/120m, terminal preemption, 1.2x, moving aim, native sweep segment\n";
}
