#include "water_speed.h"
#include <cassert>
#include <cmath>
#include <cstdio>

namespace {
using namespace rd::water;
constexpr unsigned char ztd[16]={0xae,0xc9,0xc4,0x5b,0x2a,0x76,0xf6,0x7b,0xfb,0x91,0x11,0xd7,0xd0,0x0a,0x7f,0x90};
constexpr unsigned char zubr[16]={0xdb,0x47,0x66,0x27,0xed,0xff,0x39,0xc3,0x66,0xc5,0x2c,0x88,0x5d,0x89,0xca,0x53};
constexpr unsigned char ticket[16]={0xf6,0x97,0x10,0xf6,0x4b,0x2e,0x43,0xd7,0x7a,0xbd,0x15,0x0a,0xb9,0x58,0xbc,0x2f};
struct Surface {unsigned mask;float factor;};
__declspec(noinline) float __fastcall water_speed_factor(const Surface* ground,const unsigned* id,unsigned moving) {
    return adjust(profiles,*id==17 ? ztd : *id==18 ? zubr : nullptr,ground->mask,moving,ground->factor);
}
#include "water_speed_entry.h"

// Reproduce the native stack and ESI contract, with a deliberately empty EDX.
__declspec(naked) float __fastcall lookup(const Surface*,const unsigned*,unsigned) {
    __asm {
        push esi
        mov esi,edx
        xor edx,edx
        push dword ptr [esp+8]
        call water_speed_entry
        pop esi
        ret 4
    }
}
}
int main() {
    unsigned id=17,other=19;
    const Surface route[]={{2,1.f},{10,.5f},{54,.5f},{22,.5f},{34,.5f},{38,.3f},{2,1.f}};
    const float expected[]={65,32.5f,45,45,45,19.5f,65};
    for(int pass=0;pass<1000;++pass){
        for(unsigned i=0;i<7;++i){
            const auto& s=route[i];
            assert(std::abs(lookup(&s,&id,8)*65-expected[i])<.0001f);
            assert(lookup(&s,&other,8)==s.factor);
            assert(lookup(&s,&id,7)==s.factor);
        }
    }
    std::array<unsigned char,16> original{};
    std::memcpy(original.data(),ztd,16);
    auto another=original;
    ++another[15];
    assert(adjust(profiles,another.data(),54,8,.5f)==.5f);
    for(float f:{0.f,-1.f,.3f,1.f})assert(adjust(profiles,ztd,54,8,f)==f);
    const Profile independent[]={{original,8,60.f,24.f},{another,7,40.f,48.f}};
    assert(adjust(independent,another.data(),54,7,.5f)==1.2f);
    assert(adjust(independent,another.data(),54,8,.5f)==.5f);
    assert(adjust(independent,ztd,54,8,.5f)==.4f);
    if constexpr(sizeof(profiles)/sizeof(Profile)>1){
        unsigned hull=18;
        const float speed[]={70.f,35.f,112.5f,112.5f,112.5f,21.f,70.f};
        for(int pass=0;pass<1000;++pass)for(unsigned i=0;i<7;++i){
            const auto& s=route[i];
            assert(std::abs(lookup(&s,&hull,8)*70-speed[i])<.0001f);
            assert(lookup(&s,&hull,9)==s.factor);
            assert(adjust(profiles,ticket,s.mask,8,s.factor)==s.factor);
        }
        std::puts("PASS Zubr: deployed hull only, 70 land, 112.5 water, return to land");
    }
    std::puts("PASS x86 water-speed: ESI identity, terrain transitions, stock fallback and independent profiles");
}
