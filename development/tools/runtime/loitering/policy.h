#pragma once
#include "../multiplayer/protocol.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
namespace rd::loitering {
constexpr double pi=3.14159265358979323846;
constexpr unsigned none=~0u;
struct Vec {double x=0,y=0,z=0;};
inline Vec operator+(Vec a,Vec b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline Vec operator-(Vec a,Vec b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline Vec operator*(Vec a,double s){return {a.x*s,a.y*s,a.z*s};}
inline double dot(Vec a,Vec b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline double length(Vec a){return std::sqrt(dot(a,a));}
inline double horizontal(Vec a){return std::hypot(a.x,a.y);}
inline bool finite(Vec a){return std::isfinite(a.x)&&std::isfinite(a.y)&&std::isfinite(a.z);}
inline Vec normal(Vec a,Vec fallback={1,0,0}){const double n=length(a);return n>1e-9?a*(1/n):fallback;}
enum class Phase {Launch,Cruise,Turn,Strike};
inline const char* name(Phase p){switch(p){case Phase::Launch:return "launch";case Phase::Cruise:return "cruise";case Phase::Turn:return "turn";case Phase::Strike:return "strike";}return "invalid";}
struct Config {
    double cruise=160,clearance=500,vertical=56,lookahead=120,radius=200;
    double terminal_factor=1.5,acceleration_seconds=.5,search_radius=1000,half_angle=pi/6;
    double sensor_delay=1.;
};
struct Flight {
    Vec p{},v{},goal{},last{},forward{1,0,0};Phase phase=Phase::Launch;
    bool locked=false,lost=false;unsigned target=none;std::uintptr_t identity=0;
    double gravity=0,friction=0,strike_time=0,strike_speed=0;
    bool hidden=false;
};
// Adjust speed magnitude and elevation independently, retaining the retail
// solver's range-dependent bearing/angle, drag and gravity as the baseline.
inline bool launch(Flight& f,Vec start,Vec goal,Vec native_velocity,double gravity,double friction,double factor=.5,double elevation_factor=1.){
    if(!finite(start)||!finite(goal)||!finite(native_velocity)||native_velocity.z<=0||
       !std::isfinite(gravity)||gravity<=0||!std::isfinite(friction)||friction<0||!std::isfinite(factor)||factor<=0||
       !std::isfinite(elevation_factor)||elevation_factor<=0)return false;
    const double elevation=std::atan2(native_velocity.z,horizontal(native_velocity))*elevation_factor;
    if(elevation>pi/2)return false;
    f={};f.p=start;f.goal=f.last=goal;f.gravity=gravity;f.friction=friction;
    f.forward=normal({native_velocity.x,native_velocity.y,0});
    const double speed=length(native_velocity)*factor;
    f.v=f.forward*(speed*std::cos(elevation))+Vec{0,0,speed*std::sin(elevation)};return true;
}
inline bool sector(Vec p,Vec forward,Vec target,double half_angle){
    const Vec d=target-p;const double n=horizontal(d),h=horizontal(forward);
    return finite(p)&&finite(forward)&&finite(target)&&h>1e-9&&
           (n<1e-9||(d.x*forward.x+d.y*forward.y)>=n*h*std::cos(half_angle)-1e-8);
}
struct Target {unsigned id=none;std::uintptr_t identity=0;Vec p{};};
inline bool sensor_ready(double elapsed,const Config& c){return std::isfinite(elapsed)&&elapsed>=c.sensor_delay;}
inline unsigned choose(const Flight& f,const Config& c,const std::vector<Target>& options,double elapsed,
                       unsigned designated=none,std::uintptr_t identity=0){
    unsigned best=none;double best_distance=0;Vec winner{};bool tied=false;
    if(!sensor_ready(elapsed,c)||f.locked||f.lost)return best;
    for(const auto& t:options){const double d=horizontal(t.p-f.goal);
        if(designated!=none && (t.id!=designated || t.identity!=identity))continue;
        if(t.id==none||!finite(t.p)||d>c.search_radius||!sector(f.p,f.forward,t.p,c.half_angle))continue;
        const double distance=length(t.p-f.p);
        if(best==none||distance<best_distance||(distance==best_distance&&mp::xyz(t.p)<mp::xyz(winner))){
            best=t.id;best_distance=distance;winner=t.p;tied=false;
        }else if(distance==best_distance&&mp::xyz(t.p)==mp::xyz(winner)&&t.id!=best)tied=true;
    }
    return tied?none:best;
}
inline void release_order(Flight& f){
    if(!f.locked || f.lost)return;
    // A destroyed designated target can be replaced near its last sighting.
    // Do not rewind flight time or cancel an ECM-induced miss.
    f.goal=f.last;f.locked=false;f.hidden=false;f.target=none;f.identity=0;
}
inline bool acquire(Flight& f,const Config& c,const Target& target,double elapsed){
    if(!sensor_ready(elapsed,c)||f.locked||f.lost||target.id==none)return false;
    f.locked=true;f.hidden=false;f.target=target.id;f.identity=target.identity;f.last=target.p;
    f.phase=Phase::Turn;return true;
}
inline void lose(Flight& f){f.lost=true;f.target=none;}
inline void update_track(Flight& f,bool designated,const Target* seen){
    if(!f.locked||f.lost)return;
    if(seen&&seen->id==f.target&&seen->identity==f.identity){f.last=seen->p;f.hidden=false;}
    else if(designated)f.hidden=true;
    else lose(f);
}
inline bool visible_lock(const Flight& f){return f.locked&&!f.lost&&!f.hidden;}
// Derive a replay-stable draw from the launch, without advancing the game's
// RNG or depending on process addresses, render frames or container order.
inline double sample(unsigned seed) {
    seed^=seed>>16;seed*=0x7feb352du;seed^=seed>>15;seed*=0x846ca68bu;seed^=seed>>16;
    return (double(seed)+.5)/4294967296.;
}
template<class Ground>
bool deflect(Flight& f,float ecm,unsigned seed,double radius,Ground ground){
    if(!f.locked || f.lost || !(ecm<0) || sample(seed)>=-ecm)return false;
    const double angle=2*pi*sample(seed+1);
    const double distance=radius*std::sqrt(sample(seed+2));
    Vec miss=f.last+Vec{std::cos(angle)*distance,std::sin(angle)*distance,0};
    // A round at the map boundary can scatter outside the terrain grid.
    // Shorten the offset until the point can be projected onto the map.
    for(unsigned i=0;i<12;++i){
        double z=0;
        if(ground(miss.x,miss.y,z) && std::isfinite(z)){
            miss.z=z;f.last=miss;lose(f);return true;
        }
        miss=(miss+f.last)*.5;
    }
    return false;
}
inline Vec rotate_towards(Vec direction,Vec desired,double angle){
    direction=normal(direction);desired=normal(desired,direction);
    const double difference=std::acos(std::clamp(dot(direction,desired),-1.,1.));
    if(difference<=angle)return desired;
    Vec tangent=desired-direction*dot(direction,desired);
    if(length(tangent)<1e-8){Vec axis=std::abs(direction.z)<.9?Vec{0,0,1}:Vec{0,1,0};tangent=axis-direction*dot(axis,direction);}
    return normal(direction*std::cos(angle)+normal(tangent)*std::sin(angle));
}
// Terrain is sampled around and ahead of the path. Vertical speed is bounded;
// this never teleports a munition above a ridge, so a steep ridge can kill it.
template<class Ground> inline bool advance(Flight& f,const Config& c,double dt,Ground ground){
    if(!finite(f.p)||!finite(f.v)||!std::isfinite(dt)||dt<=0)return false;
    if(f.phase==Phase::Launch){
        const double apex=f.friction>1e-9?std::log1p(f.friction*f.v.z/f.gravity)/f.friction:f.v.z/f.gravity;
        const double rising=std::min(dt,std::max(0.,apex));
        if(f.friction>1e-9){
            const double k=f.friction,e=std::exp(-k*rising),integral=-std::expm1(-k*rising)/k;
            f.p=f.p+Vec{f.v.x*integral,f.v.y*integral,(f.v.z+f.gravity/k)*integral-f.gravity*rising/k};
            f.v={f.v.x*e,f.v.y*e,(f.v.z+f.gravity/k)*e-f.gravity/k};
        }else{f.p=f.p+f.v*rising+Vec{0,0,-.5*f.gravity*rising*rising};f.v.z-=f.gravity*rising;}
        if(rising>=dt-1e-10&&f.v.z>1e-8){f.forward=normal({f.v.x,f.v.y,0},f.forward);return true;}
        // An unacquired round splits at its apex into cruise. A visible target
        // can already have taken it out of Launch after the sensor delay.
        f.phase=Phase::Cruise;f.v={f.forward.x*c.cruise,f.forward.y*c.cruise,0};
        dt-=rising;if(dt<=1e-10)return true;
    }
    if(!f.locked&&f.phase==Phase::Cruise&&horizontal(f.goal-f.p)<=std::max(c.radius,std::abs(f.p.z-f.goal.z)))
        f.phase=Phase::Turn;
    if(f.phase==Phase::Cruise){
        Vec heading=normal({f.goal.x-f.p.x,f.goal.y-f.p.y,0},f.forward);
        heading=rotate_towards(f.forward,heading,c.cruise/c.radius*dt);
        double highest=-1e30;
        for(double ahead:{0.,.5,1.})for(double side:{-20.,0.,20.}){
            double z=0;const Vec sample=f.p+heading*(ahead*c.lookahead)+Vec{-heading.y*side,heading.x*side,0};
            if(!ground(sample.x,sample.y,z)||!std::isfinite(z))return false;highest=std::max(highest,z);
        }
        const double vz=std::clamp((highest+c.clearance-f.p.z)/dt,-c.vertical,c.vertical);
        f.v={heading.x*c.cruise,heading.y*c.cruise,vz};f.p=f.p+f.v*dt;f.forward=heading;
    }else{
        const Vec desired=normal(f.last-f.p,normal(f.v));
        double speed=std::max(c.cruise,length(f.v));
        if(f.phase==Phase::Turn){
            const Vec old=normal(f.v,f.forward),next=rotate_towards(old,desired,speed/c.radius*dt);
            f.p=f.p+(old+next)*(.5*speed*dt);f.v=next*speed;
            if(dot(next,normal(f.last-f.p,next))>=std::cos(pi/180*5)){
                f.phase=Phase::Strike;f.strike_time=0;f.strike_speed=speed;
            }
        }else{
            const double before=f.strike_speed*(1+(c.terminal_factor-1)*std::min(1.,f.strike_time/c.acceleration_seconds));
            f.strike_time+=dt;
            speed=f.strike_speed*(1+(c.terminal_factor-1)*std::min(1.,f.strike_time/c.acceleration_seconds));
            const double step=(before+speed)*.5*dt;
            const Vec old=normal(f.v,f.forward),next=rotate_towards(old,desired,step/c.radius);
            // Terminal tracking obeys the same curvature bound as cruise and
            // initial turning; a moved/lost target must not snap the heading.
            const bool aligned=dot(next,desired)>=std::cos(pi/180*5);
            const double travel=aligned?std::min(step,length(f.last-f.p)):step;
            f.p=f.p+(old+next)*(.5*travel);f.v=next*speed;
        }
        const Vec h{f.v.x,f.v.y,0};if(horizontal(h)>1e-8)f.forward=normal(h);
    }
    return finite(f.p)&&finite(f.v);
}
// Sample every flight segment, including launch and turning. Return the first
// terrain contact instead of projecting the endpoint up onto the terrain.
template<class Ground> inline bool terrain_contact(Vec start,Vec end,double spacing,Ground ground,Vec& hit){
    const unsigned steps=std::max(1u,static_cast<unsigned>(std::ceil(length(end-start)/spacing)));
    double previous=0;
    for(unsigned i=0;i<=steps;++i){const double t=static_cast<double>(i)/steps;Vec p=start+(end-start)*t;double z=0;
        if(!ground(p.x,p.y,z)||!std::isfinite(z)){hit=p;return true;}
        // A shell starts at its muzzle; tolerate only exact launch-surface
        // contact while moving upward, never an entire launch grace period.
        if(p.z<=z&&(i>0||end.z<start.z)){
            double lo=previous,hi=t;
            for(unsigned j=0;j<12;++j){const double mid=(lo+hi)*.5;Vec q=start+(end-start)*mid;double h=0;
                if(!ground(q.x,q.y,h)||q.z<=h)hi=mid;else lo=mid;}
            hit=start+(end-start)*hi;return true;
        }
        previous=t;
    }
    return false;
}
inline bool passes_point(Vec start,Vec end,Vec target,double radius){
    const Vec d=end-start;const double n=dot(d,d);const double t=n>0?std::clamp(dot(target-start,d)/n,0.,1.):0.;
    return length(start+d*t-target)<=radius;
}
}
