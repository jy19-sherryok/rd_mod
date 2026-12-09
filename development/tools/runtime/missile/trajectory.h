#pragma once
#include <algorithm>
#include <cmath>

namespace rd::missile {
struct Vec3 { double x=0, y=0, z=0; };
inline Vec3 operator+(Vec3 a,Vec3 b) { return {a.x+b.x,a.y+b.y,a.z+b.z}; }
inline Vec3 operator-(Vec3 a,Vec3 b) { return {a.x-b.x,a.y-b.y,a.z-b.z}; }
inline Vec3 operator*(Vec3 a,double b) { return {a.x*b,a.y*b,a.z*b}; }
inline double length(Vec3 a) { return std::sqrt(a.x*a.x+a.y*a.y+a.z*a.z); }
inline double horizontal(Vec3 a,Vec3 b) { return std::hypot(a.x-b.x,a.y-b.y); }
inline bool finite(Vec3 a) { return std::isfinite(a.x)&&std::isfinite(a.y)&&std::isfinite(a.z); }
enum class Phase { Direct, Climb, Cruise, Dive };
inline const char* name(Phase p) {
    switch(p) {
    case Phase::Direct:return "direct";
    case Phase::Climb:return "climb"; case Phase::Cruise:return "cruise";
    default:return "dive";
    }
}
struct Config {
    double direct_range=500, dive_range=300, climb_seconds=2.5, height=250;
    double terminal_multiplier=1.2;
    bool dive_below_current_height=false;
};
inline Config hj8_config() {
    Config c;
    c.direct_range=0; c.climb_seconds=4; c.height=450;
    c.dive_below_current_height=true;
    return c;
}
struct Flight {
    Phase phase=Phase::Direct;
    double speed=0, climb_elapsed=0, climb_from_agl=0, launch_z=0;
    double max_speed=0, acceleration=0;
    bool climb_started=false, climb_complete=false;
    Config config{};
};
inline Flight launch(Vec3 position,Vec3 target,double speed,double maximum,double acceleration,
                     Config config={}) {
    Flight f;
    f.phase=horizontal(position,target)<config.direct_range ? Phase::Direct : Phase::Climb;
    f.speed=speed; f.max_speed=maximum; f.acceleration=acceleration;
    f.launch_z=position.z; f.config=config;
    return f;
}
struct Step {
    Vec3 position{}, velocity{}, direction{};
    double speed=0, max_speed=0, max_acceleration=0;
    // Offset in this swept segment; -1 means the climb never finished.
    double climb_completed_after=-1;
};
inline bool completed_at_contact(const Flight& flight,const Step* planned,double contact_seconds) {
    return flight.climb_complete || (planned && planned->climb_completed_after>=0
        && contact_seconds+1e-9>=planned->climb_completed_after);
}
// Metres and simulation seconds. The direct branch belongs entirely to retail.
// Work on a copy so a failed terrain query never partly advances a missile.
// Target is the current target position; aim additionally includes retail's
// hit-roll error. Completed climb eligibility is latched per individual missile.
template<class Ground>
bool advance(Flight& state,Vec3 start,Vec3 target,Vec3 aim,double seconds,Ground ground,Step& result) {
    if (state.phase==Phase::Direct || !finite(start)||!finite(target)||!finite(aim)
        || !std::isfinite(seconds)||seconds<=0||seconds>1
        || !std::isfinite(state.max_speed)||state.max_speed<=0
        || !std::isfinite(state.acceleration)||state.acceleration<0||!std::isfinite(state.speed)
        || state.config.climb_seconds<=0||!std::isfinite(state.config.climb_seconds)) return false;
    Flight f=state;
    Vec3 position=start, direction{};
    double remaining=seconds, max_speed=f.max_speed, max_acceleration=f.acceleration;
    double completed_after=f.climb_complete ? 0 : -1;
    while(remaining>1e-10) {
        const double range=horizontal(position,target);
        double terrain=0;
        if (!ground(position.x,position.y,terrain)||!std::isfinite(terrain)) return false;
        // Terminal proximity has priority over reaching the nominal altitude.
        // HJ-8 compares range with current local AGL, not the launcher's
        // altitude or the nominal 450m summit. Terminal entry is irreversible.
        const double dive_range=f.config.dive_below_current_height
            ? std::max(0.0,position.z-terrain) : f.config.dive_range;
        if (range<dive_range && f.phase!=Phase::Dive) f.phase=Phase::Dive;
        if (f.phase==Phase::Climb && !f.climb_started) {
            f.climb_started=true;
            f.climb_from_agl=position.z-terrain;
        }
        if (f.phase==Phase::Climb && f.climb_elapsed>=f.config.climb_seconds-1e-10)
            f.phase=Phase::Cruise;
        const double multiplier=f.phase==Phase::Dive ? f.config.terminal_multiplier : 1;
        max_speed=f.max_speed*multiplier; max_acceleration=f.acceleration*multiplier;
        double dt=std::min(.005,remaining);
        if (f.phase==Phase::Climb) dt=std::min(dt,f.config.climb_seconds-f.climb_elapsed);
        // Same drag-shaped acceleration as the native guided movement update.
        const double acceleration=max_acceleration*std::max(0.0,1-f.speed*f.speed/(max_speed*max_speed));
        f.speed=std::min(max_speed,std::max(0.0,f.speed+acceleration*dt));
        Vec3 delta=aim-position;
        if (f.phase==Phase::Dive) {
            const double distance=length(delta);
            direction=distance>1e-10 ? delta*(1/distance) : Vec3{0,0,-1};
            // Continue through the contact point. Retail sweeps this segment;
            // stopping at its center would invent a new proximity detonation.
            position=position+direction*(f.speed*dt);
            if(distance<f.speed*dt) {
                // Do not turn back towards the same aim point inside a single
                // native sweep. Continue the incoming segment through contact.
                position=position+direction*(f.speed*(remaining-dt));
                remaining=dt;
            }
        } else {
            const double xy=std::hypot(delta.x,delta.y);
            const double ux=xy>1e-10 ? delta.x/xy : 0, uy=xy>1e-10 ? delta.y/xy : 0;
            double next_z=f.launch_z;
            if (f.phase==Phase::Climb) {
                const double t=std::min(1.0,(f.climb_elapsed+dt)/f.config.climb_seconds);
                const double smooth=t*t*(3-2*t);
                next_z=terrain+f.climb_from_agl+(f.config.height-f.climb_from_agl)*smooth;
                f.climb_elapsed+=dt;
            } else if (f.phase==Phase::Cruise) next_z=terrain+f.config.height;
            const double vz=(next_z-position.z)/dt;
            const double lateral=std::sqrt(std::max(0.0,f.speed*f.speed-vz*vz));
            Vec3 next{position.x+ux*lateral*dt,position.y+uy*lateral*dt,next_z};
            if(f.phase==Phase::Climb || f.phase==Phase::Cruise) {
                double next_ground=terrain;
                if(!ground(next.x,next.y,next_ground)||!std::isfinite(next_ground)) return false;
                next.z+=next_ground-terrain;
            }
            direction=next-position;
            const double distance=length(direction);
            if (distance>1e-10) direction=direction*(1/distance);
            position=next;
            if(f.phase==Phase::Climb && f.climb_elapsed>=f.config.climb_seconds-1e-10) {
                f.climb_complete=true; f.phase=Phase::Cruise;
                completed_after=seconds-remaining+dt;
            }
        }
        remaining-=dt;
    }
    result={position,(position-start)*(1/seconds),direction,f.speed,max_speed,max_acceleration,completed_after};
    if (!finite(result.position)||!finite(result.velocity)) return false;
    state=f;
    return true;
}
} // namespace rd::missile
