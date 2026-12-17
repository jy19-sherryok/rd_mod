#pragma once
#include "ew_data.h"
#include "../smoke_self/native_unit.h"
#ifdef RD_ILLUMINATION
#include "illumination_data.h"
#endif

namespace rd::ew::halo {
using namespace rd::smoke::native;
inline thread_local bool continuous=false;
inline float (*circle_scale)(const Float3&)=nullptr;
inline bool (*landed_source)(const Float3&)=nullptr;
inline void __fastcall evaluate(void* self,void*,void* a,void* properties,void* context) {
    const void* descriptor=field<void*>(self,0x10);
    // Build audit reserves this exact default radius for the private halo.
    const bool previous=continuous;
    const bool drawer=descriptor && field<unsigned>(descriptor)==0x19c8dc0;
    const bool cargo=drawer && landed_source && field<float>(descriptor,0x18)==data::radius_units+1.f;
    const bool ew=cargo || (drawer && field<float>(descriptor,0x18)==data::radius_units);
    continuous=ew;
#ifdef RD_ILLUMINATION
    continuous=continuous || (descriptor&&field<unsigned>(descriptor)==0x19c8dc0&&rd::illumination::data::halo_radius(field<float>(descriptor,0x18)));
#endif
    alignas(4) std::array<unsigned char,0x20> local{};
    if(ew && circle_scale) {
        alignas(16) float position[4]{};
        using Position=float* (__thiscall*)(void*,float*);
        const float* p=at<Position>(0x1495640)(properties,position);
        if(cargo && (!p || !landed_source({p[0],p[1],p[2]}))){
            continuous=previous;
            return;
        }
        const float factor=p?circle_scale({p[0],p[1],p[2]}):0.f;
        if(factor<=0.f){continuous=previous;return;}
        std::memcpy(local.data(),descriptor,local.size());
        const float radius=data::radius_units*factor;std::memcpy(local.data()+0x18,&radius,4);
        const void* temporary=local.data();std::memcpy(static_cast<unsigned char*>(self)+0x10,&temporary,4);
    }
    using Original=void (__thiscall*)(void*,void*,void*,void*);
    at<Original>(0xe0aae0)(self,a,properties,context);
    if(ew && circle_scale)std::memcpy(static_cast<unsigned char*>(self)+0x10,&descriptor,4);
    continuous=previous;
}
inline float __fastcall active(void* properties,void*,unsigned key,void* context) {
    if(continuous)return 1.0f;
    using Original=float (__thiscall*)(void*,unsigned,void*);
    return at<Original>(0x1495210)(properties,key,context);
}
}
