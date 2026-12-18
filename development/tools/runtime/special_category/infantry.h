// PC 131544. The ordered pair consumes one actor from the end of the squad.
// Only the first group suppresses the cursor step. Both native insertions run.
namespace infantry {
struct SharedPair { std::array<unsigned char,16> id; unsigned first; };
#include "infantry_pairs.h"

static bool __fastcall share(const unsigned char* group, const void* current) {
    const auto* wm=*reinterpret_cast<const unsigned char* const*>(group+0x4d4);
    if(!wm) return false;
    const auto* start=*reinterpret_cast<const unsigned* const*>(wm+0x20);
    const unsigned count=*reinterpret_cast<const unsigned*>(wm+0x24);
    if(!start || count<2 || count>32) return false;
    using Resolve=const unsigned char* (__thiscall*)(const unsigned*);
    const auto* id=reinterpret_cast<const unsigned*>(group+8);
    const auto* unit=at<Resolve>(0xb00690)(id);
    if(!unit || *reinterpret_cast<const unsigned*>(unit+0x20)!=*id) return false;
    const auto* desc=*reinterpret_cast<const unsigned char* const*>(unit+0x28);
    if(!desc) return false;
    for(const auto& p:pairs)
        if(p.first+1<count && current==start+p.first && !std::memcmp(desc+12,p.id.data(),16)) {
#ifdef RD_INFANTRY_FIRE
            static LONG sampled=0;
            if(InterlockedCompareExchange(&sampled,1,0)==0)
                api->log("infantry: first shared shooter assignment, groups %u and %u",p.first+1,p.first+2);
#endif
            return true;
        }
    return false;
}

__declspec(naked) static void assignPair() {
    // ESI points to the current element in the turret vector. EAX already
    // holds the soldier, ECX the mapping to fill. Preserve both on either path.
    __asm {
        pushad
        mov ecx,[ebp-74h]
        mov edx,esi
        call share
        test al,al
        popad
        jnz shared
        dec edi
        sub dword ptr [ebp-84h],4
    shared:
        ret
    }
}
}
