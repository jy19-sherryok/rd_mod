#include "trajectory.h"
#include <cassert>
#include <iostream>
#include <limits>
using namespace rd::missile;
static bool ground(double,double,double& z) { z=0; return true; }
static bool close(double a,double b,double tolerance=1e-6) { return std::abs(a-b)<tolerance; }
int main() {
    const Vec3 start{0,0,3}, far{2975,0,0};
    Step s;
    auto direct=launch(start,{499.999,0,0},700,840,700);
    assert(direct.phase==Phase::Direct && !direct.climb_complete);
    assert(!advance(direct,start,far,far,.2,ground,s));
    assert(!completed_at_contact(direct,nullptr,1));
    // Exactly 500 attempts a climb, but dives early and keeps actual armor.
    auto near=launch(start,{500,0,0},700,840,700);
    assert(near.phase==Phase::Climb);
    assert(advance(near,start,{500,0,0},{500,0,0},.4,ground,s));
    assert(near.phase==Phase::Dive && !near.climb_complete && s.position.z<250);
    assert(!completed_at_contact(near,&s,.2));
    assert(close(s.max_speed,840*1.2) && close(s.max_acceleration,700*1.2));
    // Long shots climb immediately, including beyond the old 1500m threshold.
    auto f=launch(start,far,700,840,700);
    assert(advance(f,start,far,far,.2,ground,s));
    assert(f.phase==Phase::Climb && s.position.z>3 && s.position.z<250);
    assert(!f.climb_complete && s.climb_completed_after<0);
    Vec3 p=s.position;
    for(unsigned i=0;i<4;++i) {
        assert(advance(f,p,far,far,.2,ground,s)); p=s.position;
    }
    assert(f.climb_complete && f.phase==Phase::Cruise && close(p.z,250));
    assert(close(f.climb_elapsed,1));
    assert(completed_at_contact(f,nullptr,0));
    // Actual contact before the end of the last proposed climbing segment
    // must not qualify early, even if that segment's endpoint reaches 250m.
    auto before=launch(start,far,700,840,700);
    assert(advance(before,start,far,far,.8,ground,s)); p=s.position;
    const auto uncommitted=before;
    assert(advance(before,p,far,far,.2,ground,s));
    assert(close(s.climb_completed_after,.2));
    assert(!completed_at_contact(uncommitted,&s,.1));
    assert(!completed_at_contact(uncommitted,&s,.1999));
    assert(completed_at_contact(uncommitted,&s,.2));
    auto mid=uncommitted;
    assert(advance(mid,p,far,far,.4,ground,s));
    assert(close(s.climb_completed_after,.2) && mid.climb_complete);
    assert(!completed_at_contact(uncommitted,&s,.15));
    assert(completed_at_contact(uncommitted,&s,.25));
    // A closing target interrupts the climb immediately, below 250m.
    f=launch(start,far,700,840,700);
    assert(advance(f,start,far,far,.1,ground,s)); p=s.position;
    const Vec3 approaching{p.x+299.999,p.y,0};
    assert(advance(f,p,approaching,approaching,.01,ground,s));
    assert(f.phase==Phase::Dive && s.position.z<p.z && !f.climb_complete);
    // Being at 250m early is insufficient: the full timed climb is required.
    auto high=launch({0,0,250},far,700,840,700);
    assert(advance(high,{0,0,250},far,far,.1,ground,s));
    assert(close(s.position.z,250) && !high.climb_complete);
    auto boundary=launch(start,far,0,840,0);
    assert(advance(boundary,start,{300,0,0},{300,0,0},.001,ground,s));
    assert(boundary.phase==Phase::Climb && close(s.max_speed,840));
    // Completion survives a moving target and a dive that later exceeds 300m.
    p={0,0,250}; before.phase=Phase::Dive;
    assert(advance(before,p,{299,100,0},{299,100,0},.1,ground,s));
    assert(before.climb_complete && before.phase==Phase::Dive && s.position.y>0 && s.position.z<250);
    assert(advance(before,s.position,{2000,100,0},{2000,100,0},.1,ground,s));
    assert(before.phase==Phase::Dive && completed_at_contact(before,nullptr,0));
    // Native aim error, elevated terrain, failure rollback and swept segment.
    f=launch({0,0,250},far,700,840,700); f.phase=Phase::Dive;
    assert(advance(f,{0,0,250},{200,0,0},{200,60,0},.1,ground,s));
    assert(s.position.y>0);
    auto elevated=[](double,double,double& z) { z=60; return true; };
    f=launch({0,0,63},far,700,840,700);
    assert(advance(f,{0,0,63},far,far,1,elevated,s));
    assert(close(s.position.z,310) && f.climb_complete);
    f=launch(start,far,700,840,700);
    auto failing=[](double x,double,double& z) { z=0; return x<10; };
    assert(!advance(f,start,far,far,.2,failing,s));
    assert(!f.climb_complete && !f.climb_started && close(f.climb_elapsed,0));
    assert(!advance(f,{std::numeric_limits<double>::quiet_NaN(),0,0},far,far,.2,ground,s));
    assert(advance(f,start,far,far,.2,ground,s));
    assert(length((s.position-start)-s.velocity*.2)<1e-9);
    std::cout<<"HJ-9 trajectory passed: 500m latch, immediate 1s/250m climb, 300m preemption, contact-time top armor qualification\n";
}
