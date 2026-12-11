#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace rd::weapon_targets {
enum class Kind:unsigned {Other=0,RadarAA=1,InfraredAA=2,ATGM=3,SEAD=4,Indirect=5,Bomb=6,GuidedBomb=7,Antiship=8,RPG=9,Loitering=10};
inline bool permits_fpv(Kind kind){return kind!=Kind::RadarAA;}
inline bool permits_aps(Kind kind,bool target_fpv) {
    return target_fpv||kind==Kind::RPG||kind==Kind::Loitering||kind==Kind::SEAD||kind==Kind::ATGM;
}
struct Point {double x=0,y=0,z=0;};
inline Point ballistic_position(Point start,Point end,double duration,double elapsed,double gravity) {
    const double t=std::clamp(elapsed,0.,duration),f=duration>0?t/duration:1.;
    // The native shot still owns visuals and damage. This is the independent
    // targeting surface, with the same endpoints and scheduled flight time.
    return {start.x+(end.x-start.x)*f,start.y+(end.y-start.y)*f,
            start.z+(end.z-start.z)*f+.5*gravity*t*(duration-t)};
}
inline bool cancelled(bool spawned,bool same_identity,bool alive){return spawned&&(!same_identity||!alive);}
}
