// Exercise the x86 call site without a running game.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
namespace rd::ship_movement {
static std::uintptr_t stub(unsigned target);
template<class T> T at(unsigned target) {return reinterpret_cast<T>(stub(target));}
}
#define RD_TEST_SHIP_MOVEMENT
#include "ship_movement.h"

namespace rd::ship_movement {
struct Motion {unsigned pad[2],id,rest[90],type;};
struct Descriptor {unsigned vtable,pad[2];unsigned char guid[16],rest[220];unsigned moving;};
struct Entity {unsigned vtable,pad[7],id,team;Descriptor* desc;};
static_assert(offsetof(Motion,type)==0x174 && offsetof(Descriptor,moving)==0xf8);
static_assert(offsetof(Entity,desc)==0x28);
static Descriptor desc{};
static Entity unit{};
static float old[]={-16389,-1671,-1515,-11941,1670,7401};
static const float* __fastcall get(const void* pos,void*) {assert(pos==old);return old;}
static const Entity* __fastcall find(const unsigned* id,void*) {return *id==42 ? &unit : nullptr;}
static std::uintptr_t stub(unsigned target) {
    assert(target==0xb50460 || target==0xb006d0);
    return target==0xb50460 ? reinterpret_cast<std::uintptr_t>(&get) :
                              reinterpret_cast<std::uintptr_t>(&find);
}
__declspec(naked) static const float* __fastcall invoke(const void*,const Motion*) {
    __asm {
        push edi
        mov edi,edx
        call entry
        pop edi
        ret
    }
}
}

int main() {
    using namespace rd::ship_movement;
    // Retail and the observed BlackTeaRemos 1.4.0 layout must register the
    // same single movement call. No code path patches the shared getter.
    unsigned calls=0;
    const auto check=[](unsigned site,const std::vector<std::uint8_t>&){
        assert(site!=bounds_address);
        return true;
    };
    const auto call=[&](unsigned site,unsigned target,auto callback){
        assert(site==0xb1d4c2 && target==bounds_address && callback==&entry);
        ++calls;
    };
    const BoundsBytes stock{0x8d,0x81,0x88,0,0,0,0xc3};
    assert(bounds_owner(stock,0)==BoundsOwner::retail);
    assert(collect(check,call,bounds_owner(stock,0)));
    BoundsBytes observed{0xe9,0x2b,0x21,0xae,0x7a,0,0xc3};
    assert(bounds_owner(observed,0x7b620000)==BoundsOwner::blacktea);
    assert(collect(check,call,bounds_owner(observed,0x7b620000)));
    assert(!collect(check,call,bounds_owner(observed,0)));
    assert(!collect(check,call,bounds_owner(observed,0x7b610000)));
    observed[4]=0x6a;
    assert(collect(check,call,bounds_owner(observed,0x6b620000)));
    for (auto& byte:observed) {
        byte^=1;
        assert(!collect(check,call,bounds_owner(observed,0x6b620000)));
        byte^=1;
    }
    const auto wrong_context=[](unsigned site,const std::vector<std::uint8_t>&){
        return site!=0xb1d525;
    };
    assert(!collect(wrong_context,call,BoundsOwner::blacktea) && calls==3);
    std::puts("PASS retail and relocated extension bounds, reject unknown owners and changed caller");
    Motion mover{};
    mover.type=4;
    mover.id=unit.id=42;
    unit.vtable=0x199440c;
    unit.desc=&desc;
    desc.vtable=0x19a8858;
    desc.moving=9;
    float copy[6];
    std::memcpy(copy,old,sizeof old);
    unsigned n=0,lcac=0,yema=0,ddg=0;
    assert(invoke(old,&mover)==old); // unlisted
    for (const auto& h:hulls) {
        std::memcpy(desc.guid,h.guid,16);
        const auto* box=invoke(old,&mover);
        assert(box==h.dimensions && box[0]==0 && box[1]==0);
        const float length=box[3], beam=box[4];
        assert(length>beam && beam>0);
        // Native longitudinal capsule with half-span (L-W)/2 and radius W/2.
        const float span=(length-beam)*.5f, radius=beam*.5f;
        assert(2*(span+radius)==length && 2*radius==beam);
        if(length==5512 && beam==2988) ++lcac;
        if(length==6263 && beam==3145) ++yema;
        if(length==32778 && beam==3149) ++ddg;
        ++n;
    }
    assert(n==34 && lcac==2 && yema==1 && ddg==1);
    desc.moving=8;assert(invoke(old,&mover)==old);desc.moving=9;
    mover.type=3;assert(invoke(old,&mover)==old);mover.type=4;
    unit.id=41;assert(invoke(old,&mover)==old);unit.id=42;
    mover.id=~0u;assert(invoke(old,&mover)==old);
    mover.id=0;assert(invoke(old,&mover)==old);
    assert(!std::memcmp(copy,old,sizeof old));
    std::puts("PASS 34 movement capsules, 726/LCAC axes, stale IDs, native fallback, unchanged contact box");
}
