#pragma once
#include "hull_contact.h"
#include "native.h"
#include "../special_category/showroom_fit.h"

namespace rd::hull {
using namespace rd::smoke::native;
using showroom::DisplayUnit;
#include "showroom_ships.h"

// CF8490 is synchronous. Match its exact shot, including nested calls.
// Never keep a reference to a projectile or target between simulation ticks.
struct Check;
inline thread_local Check* current=nullptr;
struct Check {
    Check* previous=current;
    const void* shot;
    unsigned target=~0u;
    bool direct=false,corrected=false,physical=false;
    float distance=-1.f,damage=0.f;
    explicit Check(const void* s):shot(s){current=this;}
    ~Check(){current=previous;}
    Check(const Check&)=delete;
    Check& operator=(const Check&)=delete;
};

inline bool __cdecl collide(const unsigned* id,unsigned flags,const Float3* from,
                           const Float3* end,float phase,Float3* point,float* fraction){
    using Original=bool (__cdecl*)(const unsigned*,unsigned,const Float3*,const Float3*,float,Float3*,float*);
    const bool direct=at<Original>(0xc83900)(id,flags,from,end,phase,point,fraction);
    Check* c=current;
    if(!c || !c->shot || !id || *id==~0u ||
       static_cast<const unsigned char*>(c->shot)+4!=reinterpret_cast<const unsigned char*>(id))return direct;
    const auto* ammo=weapon_targets::native::ammunition(field<void*>(c->shot));
    if(!ammo || ammo->kind!=unsigned(weapon_targets::Kind::Antiship))return direct;
    UnitPose pose{};
    if(!resolve_entity(*id,pose,false) || !weapon_targets::native::live(pose.unit))return direct;
    const auto* owner=field<const void*>(c->shot,0xc);
    using Enemy=bool (__thiscall*)(const void*,const void*);
    if(!eligible(*id,field<unsigned>(c->shot,0x64),field<float>(c->shot,0x60),true,
                 owner && at<Enemy>(0xb7abf0)(owner,pose.team)))return direct;
    const auto* guid=static_cast<const unsigned char*>(pose.descriptor)+12;
    for(const auto& ship:shipUnits){
        if(!weapon_targets::data::matches(guid,ship.id))continue;
        c->target=*id;
        c->direct=direct;
        if(direct || !from || !end || !point || !fraction)return direct;
        void* loc=rd::awacs::native::module(pose.unit,0x19a1184);
        if(!loc)return direct;
        alignas(16) float matrix[16]{};
        at<float* (__thiscall*)(void*,float*)>(0xb50580)(loc,matrix);
        const Float3 prev=field<Float3>(loc,0x10);
        const Float3 delta{pose.position.x-prev.x,pose.position.y-prev.y,pose.position.z-prev.z};
        c->corrected=supplement(ship.body,matrix,delta,phase,*from,*end,*point,*fraction);
        return c->corrected;
    }
    return direct;
}
}
