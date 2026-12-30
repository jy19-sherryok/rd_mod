// Offline x86 ABI fixture. No game, process access, or game assets required.
#include <cassert>
#include <cstdio>
#include <cstdint>
namespace rd::sea_purchase {
static std::uintptr_t stub(unsigned target);
template<class T> T at(unsigned target) {return reinterpret_cast<T>(stub(target));}
}
#define RD_TEST_SEA_PURCHASE
#include "sea_purchase.h"

namespace rd::sea_purchase {
struct Unit {
    unsigned char pad[0x80]{};
    unsigned setup=0;
    unsigned char more[0x24]{};
    unsigned type;
    bool amphibious,rotary;
    unsigned char flags=0;
};
struct Widget {unsigned char pad[0xc4]{};unsigned type;};
struct Menu {unsigned char pad[0x138]{};void* source;};
static unsigned phase[]{0,2}, native_count;
static bool in_campaign=true;
static Routes constructed;
static void* __fastcall current(void*,void*) {return phase;}
static void* vtable[]{nullptr,reinterpret_cast<void*>(&current)};
static void** owner=vtable;
static void* __fastcall session_owner(void*,void*) {return &owner;}
static void* source[]{nullptr,nullptr,nullptr,phase,phase};
static Menu menu{{},source};
static bool __cdecl campaign_stub(void* p) {assert(p==phase);return in_campaign;}
static unsigned __fastcall count_stub(const Deck*,void*,unsigned f,unsigned skip,unsigned pairs) {
    assert(f==7 && (skip&255)==1 && !pairs);
    return native_count;
}
static void __fastcall create_stub(void* ui,void*,unsigned f,const Routes* r) {
    assert(ui==&menu && f==10);
    constructed=*r;
}
static const unsigned char* __fastcall flags_stub(const Unit* main,void*) {return &main->flags;}
static unsigned __fastcall factory_stub(const Pack* p,void*) {return p->barge?12:factory(p->main);}
static const void* __fastcall outer_stub(const Pack* p,void*) {
    return p->barge?p->barge:(p->transport?p->transport:p->main);
}
static bool __cdecl amphib_stub(const Unit* u) {return u->amphibious;}
static bool __cdecl helo_stub(const Unit* u) {return u->rotary;}
static std::uintptr_t stub(unsigned address) {
    // Fastcall stubs for thiscall reserve a dummy EDX.
    switch(address) {
    case 0x93db30: case 0x56ba30: return reinterpret_cast<std::uintptr_t>(&current);
    case 0x12088a0: return reinterpret_cast<std::uintptr_t>(&session_owner);
    case 0x1334c80: return reinterpret_cast<std::uintptr_t>(&campaign_stub);
    case 0x13309e0: return reinterpret_cast<std::uintptr_t>(&count_stub);
    case 0xb9d370: return reinterpret_cast<std::uintptr_t>(&flags_stub);
    case 0xcbf9c0: return reinterpret_cast<std::uintptr_t>(&amphib_stub);
    case 0xcbf370: return reinterpret_cast<std::uintptr_t>(&helo_stub);
    case 0x11da7a0: return reinterpret_cast<std::uintptr_t>(&create_stub);
    case 0xbccd60: return reinterpret_cast<std::uintptr_t>(&factory_stub);
    case 0xbcead0: return reinterpret_cast<std::uintptr_t>(&outer_stub);
    default: assert(false);return 0;
    }
}
__declspec(naked) static unsigned __fastcall total(const Deck*,const Routes*) {
    __asm {
        push esi
        mov esi,edx
        push 0
        push 1
        push 7
        call count_entry
        pop esi
        ret
    }
}
__declspec(naked) static void __fastcall build(Menu*,const Deck*,const Routes*) {
    __asm {
        push ebp
        mov ebp,esp
        sub esp,30h
        mov [ebp-14h],edx
        push dword ptr [ebp+8]
        push 10
        call make_entry
        add esp,30h
        pop ebp
        ret 4
    }
}
__declspec(naked) static bool __fastcall tab(Menu*,const Routes*,const Deck*,Widget*,void*) {
    __asm {
        push ebp
        mov ebp,esp
        sub esp,30h
        mov [ebp-1ch],ecx
        mov [ebp-28h],edx
        mov eax,[ebp+8]
        mov [ebp-14h],eax
        mov eax,[ebp+0ch]
        mov [ebp-24h],eax
        push dword ptr [ebp+10h]
        call tab_entry
        add esp,34h
        pop ebp
        ret 0ch
    }
}
__declspec(naked) static unsigned __fastcall card(const Pack*,const Routes*,Menu*,unsigned) {
    __asm {
        push ebp
        mov ebp,esp
        sub esp,30h
        mov [ebp-24h],edx
        mov eax,[ebp+8]
        mov [ebp-20h],eax
        mov eax,[ebp+0ch]
        mov [ebp-10h],eax
        call card_entry
        add esp,30h
        pop ebp
        ret 8
    }
}
}
int main() {
    using namespace rd::sea_purchase;
    Unit cv{},squad{},truck{},apc{},helo{},ship{};
    cv.type=3;cv.amphibious=true;
    squad.type=10;truck.type=apc.type=8;apc.amphibious=true;
    helo.type=11;helo.rotary=true;ship.type=12;ship.amphibious=true;
    int mounted[]{-1,0,6},full[]{1},empty[]{0};
    Variant transports[]={{&truck,{},full,1},{&apc,{},mounted,3},{&ship,{},full,1}};
    Row rows[3]{};
    rows[0].direct={&cv,{},empty,1};
    rows[1].direct.unit=&squad;
    rows[1].transports=transports;
    rows[1].count=0x80000003;
    rows[2].direct={&ship,{},full,1};
    Deck stock{{},0,0x80000003,rows};
    Widget rec{{},10},log{{},3};
    Pack mounted_card{&squad,&apc,nullptr,2};
    Pack wheeled{&squad,&truck,nullptr,0},landing{&squad,&truck,&ship,0};
    for (unsigned i=0;i<1000;++i) {
        Routes r{};r.sea=r.sea_tab=1;r.land_tab=static_cast<unsigned char>(i%2);
        assert(total(&stock,&r)==1);
        assert(tab(&menu,&r,&stock,&rec,phase) && !tab(&menu,&r,&stock,&log,phase));
        assert(card(&mounted_card,&r,&menu,2)==10 && card(&wheeled,&r,&menu,2)==~0u);
        assert(card(&landing,&r,&menu,2)==12);
        build(&menu,&stock,&r);
        assert(constructed.land_tab && constructed.land && !r.land && r.land_tab==i%2);
        mounted[2]=0;
        assert(!total(&stock,&r) && !tab(&menu,&r,&stock,&rec,phase));
        stock.pending=1;assert(tab(&menu,&r,&stock,&rec,phase));stock.pending=0;
        rows[0].direct.grades=full;
        assert(total(&stock,&r)==1 && tab(&menu,&r,&stock,&log,phase));
        cv.flags=16;assert(!total(&stock,&r));cv.flags=0;
        cv.setup=3;assert(!total(&stock,&r));cv.setup=0;
        rows[0].direct.grades=empty;
        transports[0].unit=&helo;assert(total(&stock,&r)==1);transports[0].unit=&truck;
        mounted[2]=6;
        native_count=3;assert(total(&stock,&r)==3);native_count=0;
        r.land=1;assert(!total(&stock,&r) && card(&wheeled,&r,&menu,2)==10);
        r.land=r.sea=0;r.air=1;assert(!total(&stock,&r));
        r.sea=1;r.sea_tab=0;assert(!total(&stock,&r));r.sea_tab=1;
        phase[1]=1;build(&menu,&stock,&r);assert(!constructed.land);
        assert(card(&wheeled,&r,&menu,1)==10 && tab(&menu,&r,&stock,&log,phase));phase[1]=2;
        in_campaign=false;
        build(&menu,&stock,&r);assert(!constructed.land);
        assert(card(&wheeled,&r,&menu,2)==10 && !tab(&menu,&r,&stock,&rec,phase));
        in_campaign=true;
        assert(mounted[2]==6 && rows[1].count==0x80000003 && stock.count==0x80000003);
    }
    std::puts("PASS sea purchase: 4 x86 adapters, corridor ownership, real grade stock, mixed APC/helo/truck, NAV and deployment");
}
