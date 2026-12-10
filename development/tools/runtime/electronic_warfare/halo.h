#pragma once
#include "ew_data.h"
#include "../smoke_self/native_unit.h"

namespace rd::ew::halo {
using namespace rd::smoke::native;
inline thread_local bool continuous=false;
inline void __fastcall evaluate(void* self,void*,void* a,void* properties,void* context) {
    const void* descriptor=field<void*>(self,0x10);
    // Build audit reserves this exact default radius for the private halo.
    const bool previous=continuous;
    continuous=descriptor && field<unsigned>(descriptor)==0x19c8dc0 &&
        field<float>(descriptor,0x18)==data::radius_units;
    using Original=void (__thiscall*)(void*,void*,void*,void*);
    at<Original>(0xe0aae0)(self,a,properties,context);
    continuous=previous;
}
inline float __fastcall active(void* properties,void*,unsigned key,void* context) {
    if(continuous)return 1.0f;
    using Original=float (__thiscall*)(void*,unsigned,void*);
    return at<Original>(0x1495210)(properties,key,context);
}
}
