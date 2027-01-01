#pragma once
#include "../smoke_self/native_spawn.h"
#include <cstring>

namespace rd::ship_movement {
using rd::smoke::native::field;
#ifndef RD_TEST_SHIP_MOVEMENT
using rd::smoke::native::at;
#endif
struct Footprint {
    unsigned char guid[16];
    float dimensions[6]; // Only Xmax-Xmin and Ymax-Ymin are read here.
};
#include "ship_movement_data.h"
inline void (__cdecl *log_event)(const char*,...)=nullptr;

// BlackTeaRemos 1.4.0 owns Position::bounds before GAME_LOADED. The loader
// verifies the extension. Match its exact callback relative to its load base,
// never an arbitrary branch or a process-specific absolute address.
inline constexpr unsigned bounds_address=0xb50460;
using BoundsBytes=std::array<std::uint8_t,7>;
enum class BoundsOwner { unsupported, retail, blacktea };
inline BoundsOwner bounds_owner(const BoundsBytes& bytes,unsigned module) {
    constexpr BoundsBytes retail{0x8d,0x81,0x88,0,0,0,0xc3};
    if (bytes==retail) return BoundsOwner::retail;
    if (!module || bytes[0]!=0xe9 || bytes[5]!=0 || bytes[6]!=0xc3)
        return BoundsOwner::unsupported;
    unsigned relative;
    std::memcpy(&relative,bytes.data()+1,sizeof relative);
    return bounds_address+5+relative==module+0x12590
        ? BoundsOwner::blacktea : BoundsOwner::unsupported;
}

// This runs while the mobile obstacle is being initialized. B006D0 also
// resolves newly created units before B00690's active-state test can pass.
// Never write Position+88: other readers include native projectile contact.
__declspec(noinline) const float* __fastcall dimensions(const void* position,const void* motion) {
    using Get=const float* (__thiscall*)(const void*);
    const auto* original=at<Get>(bounds_address)(position);
    if (!position || !motion || field<unsigned>(motion,0x174)!=4) return original;
    const unsigned id=field<unsigned>(motion,8);
    if (id==~0u) return original;
    using Find=const void* (__thiscall*)(const unsigned*);
    const auto* unit=at<Find>(0xb006d0)(&id);
    if (!unit || field<unsigned>(unit)!=0x199440c || field<unsigned>(unit,0x20)!=id) return original;
    const auto* desc=field<const unsigned char*>(unit,0x28);
    if (!desc || field<unsigned>(desc)!=0x19a8858 || field<unsigned>(desc,0xf8)!=9) return original;
    for (const auto& hull:hulls) {
        if (std::memcmp(desc+12,hull.guid,sizeof hull.guid)) continue;
        const auto* size=hull.dimensions;
        if (log_event) log_event("ship-movement: uid=%08x old=%.1fx%.1f hull=%.1fx%.1f",
            id,original[3]-original[0],original[4]-original[1],size[3],size[4]);
        return size;
    }
    return original;
}

__declspec(naked) static void entry() {
    __asm {
        mov edx,edi
        jmp dimensions
    }
}

template<class Check,class Call>
bool collect(const Check& check,const Call& call,BoundsOwner owner) {
    if (owner==BoundsOwner::unsupported) return false;
    // Pin EDI, the position getter, both dimension reads, the vessel subtype
    // test, and the native capsule constructor. No global getter replacement.
    if (!check(0xb1d451,{0x8b,0xf9,0x83,0xbf,0x70,1,0,0,0}) ||
        !check(0xb1d4a4,{0x0f,0xb7,0x4f,8}) ||
        !check(0xb1d4c7,{0xf3,0x0f,0x10,0x60,12,0xf3,0x0f,0x10,0x48,16,
                        0xf3,0x0f,0x5c,0x20,0xf3,0x0f,0x5c,0x48,4}) ||
        !check(0xb1d525,{0x83,0xbf,0x74,1,0,0,4}) ||
        !check(0xb1d5b0,{0xe8,0x0b,0xb6,0xfc,0xff})) return false;
    call(0xb1d4c2,0xb50460,&entry);
    return true;
}
}
