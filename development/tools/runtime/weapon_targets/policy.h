#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace rd::weapon_targets {
// 12..14 are runtime-only target distinctions, not new NDF unit roles.
enum class Kind:unsigned {Other=0,RadarAA=1,InfraredAA=2,ATGM=3,SEAD=4,Indirect=5,Bomb=6,GuidedBomb=7,Antiship=8,RPG=9,Loitering=10,
    RadarAAM=11,FixedWingIR=12,FPV=13,ProtectedAPS=14,Cruise=15};
struct Point {double x=0,y=0,z=0;};
enum class Decision { Deny, NativePair, Legacy };
enum class Rank : unsigned {OwnSEAD,OwnProjectile,Helicopter,Aircraft,Unit,Projectile};
inline Rank priority(Kind target,bool aimed,bool helicopter=false,bool plane=false) {
    if(target!=Kind::Other)
        return !aimed?Rank::Projectile:target==Kind::SEAD?Rank::OwnSEAD:Rank::OwnProjectile;
    return helicopter?Rank::Helicopter:plane?Rank::Aircraft:Rank::Unit;
}
// Never lower the self-defence tier. Only break projectile ties for a
// fleet turret when another friendly weapon already covers its choice.
inline bool prefer_candidate(Rank rank,Rank next,bool fleet,bool occupied,bool taken) {
    if(next!=rank)return next<rank;
    return fleet && occupied && !taken &&
        (next==Rank::OwnSEAD || next==Rank::OwnProjectile || next==Rank::Projectile);
}
// With no free threat left, do not keep a stale reservation in preference
// to a closer legal projectile. Equal distances preserve the native choice.
inline bool distribute(bool busy,bool taken,double current,double next){
    return busy!=taken ? !taken : next<current;
}
inline bool in_range(double dx,double dy,double minimum,double maximum) {
    const double d2=dx*dx+dy*dy;
    return d2>=minimum*minimum && d2<=maximum*maximum;
}
inline bool preemptible(bool manual,unsigned state,bool active,bool released=false) {
    return !manual && ((active && state<3) || (released && state==0));
}
struct Claim {
    unsigned owner,slot,priority_key=0;
    bool same(Claim other) const {return owner==other.owner && slot==other.slot;}
    bool yields_to(Claim other,bool committed,bool other_link) const {
        if(same(other))return false;
        // If two LINK mounts are already committed, keep one on the original.
        // Preserve the more restricted missile when the gun can move to a shell.
        return !committed || !other_link || slot<other.slot || (slot==other.slot && priority_key>other.priority_key);
    }
};
inline Decision decide(bool aps,Kind target,unsigned mask,bool direct=false) {
    if(target==Kind::ProtectedAPS)return Decision::Deny;
    if(aps && target!=Kind::SEAD && target!=Kind::ATGM)return Decision::Deny;
    if(target==Kind::Other)return Decision::Legacy;
    if(target==Kind::Indirect && direct)return Decision::Deny; // rocket pods
    return (mask&(1u<<static_cast<unsigned>(target)))?Decision::NativePair:Decision::Deny;
}
inline Point ballistic_position(Point start,Point end,double duration,double elapsed,double gravity) {
    const double t=std::clamp(elapsed,0.,duration),f=duration>0?t/duration:1.;
    // Target and attached HE visual share this position. Impact remains native.
    return {start.x+(end.x-start.x)*f,start.y+(end.y-start.y)*f,
            start.z+(end.z-start.z)*f+.5*gravity*t*(duration-t)};
}
inline Point tracer_velocity(Point start,Point end,double duration,double elapsed,double gravity) {
    if(duration<=0)return {};
    return {(end.x-start.x)/duration,(end.y-start.y)/duration,
            (end.z-start.z)/duration+gravity*(duration*.5-std::clamp(elapsed,0.,duration))};
}
// Require real hostile damage. Only the designated flak round also
// accepts native splash events against nearby proxies.
inline bool proxy_damage(bool hostile,unsigned victim,unsigned aimed,unsigned type,bool flak=false) {
    return hostile && victim!=~0u && (victim==aimed || flak) && type==2;
}
inline bool cancelled(bool damaged,bool same_identity,bool alive){return damaged&&(!same_identity||!alive);}
// A dispenser has an opening event and an impact. Once opened, it can
// no longer be intercepted. Both callbacks must use the same decision.
struct ClusterPair {
    bool linked=false,stopped=false;
    unsigned seen=0;
    bool decide(bool extra,bool computed) {
        if(!seen)stopped=computed;
        seen|=extra?2u:1u;
        return stopped;
    }
    bool done()const{return !linked||seen==3;}
};
struct Selection {
    unsigned id=~0u;
    const void* identity=nullptr;
    unsigned sequence=0;
    bool matches(unsigned other,const void* ptr,unsigned serial) const {
        return ptr && identity==ptr && id==other && serial==sequence;
    }
};
// Manual orders take precedence, then a mount in use, then a selected
// target. On ties, use the main gun. APS is never on this bearing.
inline unsigned yaw_priority(bool manual,bool active,bool selected) {
    return manual && selected?3u:active && selected?2u:selected?1u:0u;
}
}
