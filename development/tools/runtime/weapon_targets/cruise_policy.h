#pragma once
#include "../loitering/policy.h"

namespace rd::cruise {
using rd::loitering::Vec;
using rd::loitering::normal;
using rd::loitering::length;
using rd::loitering::horizontal;
using rd::loitering::finite;
using rd::loitering::pi;

constexpr unsigned max_flight_ticks=900;
constexpr int steps_per_tick=20;
constexpr double azimuth_limit=5.*pi/180.;

struct Config {
    double minimum, maximum, speed, radius, clearance, terminal;
    unsigned delay;
};
// Reproducible per release, independent of render rate and host random state.
inline double azimuth_error(unsigned source,unsigned tick,unsigned remaining){
    unsigned x=source*0x9e3779b9u ^ tick*0x85ebca6bu ^ remaining*0xc2b2ae35u;
    x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;
    return (x/4294967295.0*2.-1.)*azimuth_limit;
}
// The ordered and scattered points lie on the same horizontal range circle.
// Scale the existing draw to a signed chord length, in game metres.
inline double ground_azimuth_error(double draw,double range,double error_m){
    if(range<=0 || error_m<=0)return 0.;
    const double chord=(draw/azimuth_limit)*error_m;
    return 2.*std::asin(std::clamp(chord/(2.*range),-1.,1.));
}
template<class Ground>
bool release_goal(Vec origin,Vec ordered,double angle,Ground ground,Vec& goal){
    const Vec delta=ordered-origin;
    const double c=std::cos(angle),s=std::sin(angle);
    goal={origin.x+c*delta.x-s*delta.y,origin.y+s*delta.x+c*delta.y,ordered.z};
    return ground(goal.x,goal.y,goal.z) && finite(goal);
}
inline bool within(const Config& c,Vec p,Vec target){
    const double d=horizontal(target-p);
    // Game coordinates are float32. Tolerate the sub-centimetre rounding of
    // the stored range, without rounding distances to whole metres.
    return finite(p) && finite(target) && d+.005>=c.minimum && d<=c.maximum+.005;
}
struct Burst {
    Vec goal{};
    unsigned last=0;
    bool next(const Config& c,unsigned tick,Vec origin,bool same,bool enabled,unsigned count) const{
        return same && enabled && count && tick>=last && tick-last>=c.delay && within(c,origin,goal);
    }
};
struct Flight {
    Vec p{},v{},goal{};
    bool diving=false;
};
enum class Step { Airborne, Contact, Invalid };

// One coordinate is fixed at release. No entity search or midcourse messages.
// The yaw rate is limited by horizontal speed and the turn radius. The height
// controller changes pitch, never teleports over a ridge. Game metres throughout.
template<class Ground> Step advance(Flight& f,const Config& c,double dt,Ground ground) {
    if(!finite(f.p)||!finite(f.v)||!finite(f.goal)||dt<=0 || c.radius<=0 || c.speed<=0)
        return Step::Invalid;
    double floor=0;
    if(!ground(f.p.x,f.p.y,floor)||!std::isfinite(floor))return Step::Invalid;
    if(f.p.z<=floor)return Step::Contact;
    const Vec delta=f.goal-f.p;
    const double range=horizontal(delta),distance=length(delta);
    f.diving=f.diving || range<c.terminal;
    const double speed=c.speed, step=dt*speed;
    const double pitch=std::atan2(f.v.z,horizontal(f.v));
    const double desired=f.diving ? std::atan2(delta.z,range)
        : std::clamp((floor+c.clearance-f.p.z)/c.radius,-.52,.52);
    const double limit=step/c.radius;
    const double climb=pitch+std::clamp(desired-pitch,-limit,limit);
    const double horizontalSpeed=speed*std::cos(climb);
    const double yaw=std::atan2(f.v.y,f.v.x);
    const double turn=std::remainder(std::atan2(delta.y,delta.x)-yaw,2*pi);
    const double maxYaw=horizontalSpeed*dt/c.radius;
    const double heading=yaw+std::clamp(turn,-maxYaw,maxYaw);
    f.v={horizontalSpeed*std::cos(heading),horizontalSpeed*std::sin(heading),speed*std::sin(climb)};
    const Vec start=f.p;
    f.p=start+f.v*dt;
    // Do not search beyond a target crossed on the final step.
    const bool arrived=f.diving && distance<=step+1. && rd::loitering::passes_point(start,f.p,f.goal,1.);
    if(arrived)f.p=f.goal;
    bool valid=true;
    auto sample=[&](double x,double y,double& z){
        if(!ground(x,y,z)||!std::isfinite(z))valid=false;
        return valid;
    };
    Vec hit{};
    if(rd::loitering::terrain_contact(start,f.p,1.,sample,hit)){
        if(!valid)return Step::Invalid;
        f.p=hit;
        return Step::Contact;
    }
    return arrived ? Step::Contact : Step::Airborne;
}
}
