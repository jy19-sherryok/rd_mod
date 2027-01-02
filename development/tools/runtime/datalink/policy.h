#pragma once
#include "../multiplayer/protocol.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
namespace rd::datalink {
constexpr unsigned none=~0u;
struct Vec {double x=0,y=0,z=0;};
inline bool finite(Vec p){return std::isfinite(p.x)&&std::isfinite(p.y)&&std::isfinite(p.z);}
struct Target {unsigned id=none,kind=2;std::uintptr_t identity=0;Vec position{};unsigned reserved=0;};
// An automatic ATGM may inherit a native UID before its first reverse
// scan. It must pass the same channel check even while visible.
inline bool provisional_lock(bool registered,bool reserved,bool ballistic,unsigned target){
    return !registered && !reserved && !ballistic && target!=none;
}
// A reservation survives temporary loss of team visibility. Only a visible
// observation can update the guidance point or the saved company identity.
enum class Contact { Sample, Hold, Release };
inline Contact contact(bool retained,bool valid,bool visible){
    if(!valid)return Contact::Release;
    if(visible)return Contact::Sample;
    return retained?Contact::Hold:Contact::Release;
}
// The initial LINK sector is a search area, not a range extension. Use
// native world units and the remaining flight budget of the actual missile.
inline bool reachable(Vec missile,Vec candidate,double travelled,double budget){
    if(!finite(missile)||!finite(candidate)||!std::isfinite(budget)||travelled<0||!(travelled<budget))return false;
    return std::hypot(candidate.x-missile.x,candidate.y-missile.y,candidate.z-missile.z)<=budget-travelled;
}
enum class Refresh { BombPoint, Native, Bind, Release };
inline Refresh refresh_action(bool ballistic,unsigned native_id,unsigned selected,unsigned previous){
    if(ballistic)return Refresh::BombPoint;
    if(native_id==selected)return Refresh::Native;
    if(selected==none)return Refresh::Release;
    // A native miss or end-of-life transition can clear the UID.
    // Only a new LINK assignment may bind it again.
    return previous==selected?Refresh::Native:Refresh::Bind;
}
struct Acquisition {
    unsigned last_tick=none;bool locked=false;
    bool due(bool registered,unsigned tick) const {return registered&&!locked&&last_tick!=tick;}
    void sampled(unsigned tick,bool acquired){last_tick=tick;locked=acquired;}
    // A direct attack takes the initial slot before the first reverse scan.
    // On invalidation, genuine TGS rounds keep their single replacement
    // attempt. Search-only LINK rounds resume their normal first acquisition.
    void release_order(unsigned tick,bool registered,bool tgs){
        sampled(tick,registered && tgs);
    }
    bool can_reselect(bool enabled,bool spent) const {return locked && enabled && !spent;}
};
inline bool in_sector(Vec origin,Vec forward,Vec position,double radius,double cosine=-1){
    if(!finite(origin)||!finite(forward)||!finite(position)||!std::isfinite(radius)||radius<0||!std::isfinite(cosine)||cosine < -1||cosine>1)return false;
    const double x=position.x-origin.x,y=position.y-origin.y,d=std::hypot(x,y),n=std::hypot(forward.x,forward.y);
    if(d>radius)return false;
    if(cosine<=-1||d<.001)return true;
    return n>.001&&(x*forward.x+y*forward.y)>=d*n*cosine-1e-6;
}
inline unsigned choose(Vec origin,double radius,const std::array<unsigned,3>& limits,const std::vector<Target>& options,Vec forward={1,0,0},double cosine=-1){
    unsigned best=none,kind=3;double distance=0;Vec winner{};bool tied=false;
    if(!finite(origin)||!std::isfinite(radius)||radius<0)return best;
    for(const auto& t:options){
        const double dx=t.position.x-origin.x,dy=t.position.y-origin.y,d=dx*dx+dy*dy;
        if(!in_sector(origin,forward,t.position,radius,cosine)||t.id==none||t.kind>=3||t.reserved>=limits[t.kind])continue;
        if(t.kind<kind||(t.kind==kind&&(d<distance||(d==distance&&mp::xyz(t.position)<mp::xyz(winner))))){
            best=t.id;kind=t.kind;distance=d;winner=t.position;tied=false;
        }else if(t.kind==kind&&d==distance&&mp::xyz(t.position)==mp::xyz(winner)&&t.id!=best)tied=true;
    }
    return tied?none:best;
}
struct Segment {Vec position{},velocity{};};
// All arguments use native world units. Gravity is read from the same retail
// per-tick decrement used by CEEDB0, rather than a guessed Earth-gravity value.
inline Segment advance(Vec p,Vec v,Vec target,double ground,double speed_cap,double acceleration,double turn_rate,double gravity_step){
    constexpr double dt=.2;
    const double g=gravity_step/dt,height=std::max(0.0,p.z-ground);
    const double fall=std::max(dt,(v.z+std::sqrt(v.z*v.z+2*g*height))/g);
    double tx=(target.x-p.x)/fall,ty=(target.y-p.y)/fall;
    const double desired=std::hypot(tx,ty);
    if(desired>speed_cap){tx*=speed_cap/desired;ty*=speed_cap/desired;}
    const double old_speed=std::hypot(v.x,v.y),new_speed=std::hypot(tx,ty);
    double angle=std::atan2(ty,tx),old_angle=std::atan2(v.y,v.x);
    double difference=std::remainder(angle-old_angle,2*3.141592653589793);
    if(old_speed>1)angle=old_angle+std::clamp(difference,-turn_rate*dt,turn_rate*dt);
    const double speed=old_speed+std::clamp(new_speed-old_speed,-acceleration*dt,acceleration*dt);
    const double vx=std::cos(angle)*speed,vy=std::sin(angle)*speed,vz=v.z-gravity_step;
    return {{p.x+(v.x+vx)*dt*.5,p.y+(v.y+vy)*dt*.5,p.z+(v.z+vz)*dt*.5},{vx,vy,vz}};
}
}
