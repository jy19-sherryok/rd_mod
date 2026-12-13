#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace rd::weapon_targets {
// 12..14 are runtime-only target distinctions, not new NDF unit roles.
enum class Kind:unsigned {Other=0,RadarAA=1,InfraredAA=2,ATGM=3,SEAD=4,Indirect=5,Bomb=6,GuidedBomb=7,Antiship=8,RPG=9,Loitering=10,
    RadarAAM=11,FixedWingIR=12,FPV=13,ProtectedAPS=14};
inline bool permits_fpv(Kind kind){return kind!=Kind::RadarAA&&kind!=Kind::RadarAAM;}
inline bool permits_aps(Kind kind,bool target_fpv) {
    return target_fpv||kind==Kind::RPG||kind==Kind::Loitering||kind==Kind::SEAD||kind==Kind::ATGM;
}
struct Point {double x=0,y=0,z=0;};
enum class Decision { Deny, NativePair, Legacy };
inline Decision decide(bool aps,Kind source,Kind target,unsigned mask) {
    if(target==Kind::ProtectedAPS)return Decision::Deny;
    if(aps)return permits_aps(target,target==Kind::FPV)?Decision::Legacy:Decision::Deny;
    if(target==Kind::FPV&&!permits_fpv(source))return Decision::Deny;
    if(mask&(1u<<static_cast<unsigned>(target)))return Decision::NativePair;
    return Decision::Legacy;
}
inline Point ballistic_position(Point start,Point end,double duration,double elapsed,double gravity) {
    const double t=std::clamp(elapsed,0.,duration),f=duration>0?t/duration:1.;
    // The native shot still owns visuals and damage. This is the independent
    // targeting surface, with the same endpoints and scheduled flight time.
    return {start.x+(end.x-start.x)*f,start.y+(end.y-start.y)*f,
            start.z+(end.z-start.z)*f+.5*gravity*t*(duration-t)};
}
inline bool cancelled(bool spawned,bool same_identity,bool alive){return spawned&&(!same_identity||!alive);}
}
