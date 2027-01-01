#pragma once
#include "../smoke_self/native_spawn.h"
#ifndef RD_TEST_SEA_PURCHASE
#include "airdrop.h"
#endif

// The retail HUD uses Factory counts to gate the entire purchase panel.
// A passenger's factory, however, says nothing about the vehicle it rides.
// Read the same UI-side inventory that the panel enumerates at BC3030.
// No simulation objects, scratch copies of decks or additional stock.
namespace rd::sea_purchase {
#ifndef RD_TEST_SEA_PURCHASE
using rd::smoke::native::at;
#endif
using rd::smoke::native::field;

struct Routes {
    unsigned char reserved[0x4c];
    unsigned char land,air,sea,unused,land_tab,sea_tab;
};
struct Variant {
    const void* unit;
    unsigned reserved[2];
    const int* grades;
    unsigned count;
    bool stocked() const {
        if (!unit || !grades || count>32) return false;
        for (unsigned i=0;i<count;++i) if (grades[i]>0) return true;
        return false;
    }
};
struct Row {
    Variant direct;
    unsigned count;
    const Variant* transports;
    unsigned nested[2], reserved[8];
};
struct Deck {
    unsigned reserved[11],pending,count;
    const Row* rows;
};
struct Pack {const void *main,*transport,*barge; unsigned grade;};
static_assert(sizeof(Routes)==0x52 && sizeof(Variant)==0x14 && sizeof(Row)==0x44);
static_assert(offsetof(Deck,rows)==0x34 && sizeof(Pack)==16);

// The campaign's naval-only roster admits only 12, 11 and 7. A real stock
// entry in one of the other combat factories is required even on a mixed
// island map with no land arrow anywhere (land_tab == 0). AIRBORNE retains
// its own air-drop UI. NAV, PLANE and standalone HELO already work natively.
inline bool ground(unsigned factory) {
    switch (factory) {
    case 3: case 6: case 8: case 9: case 10: case 13: case 14: return true;
    default: return false;
    }
}
inline bool offshore(const Routes* r) {
    return r && !r->land && r->sea && r->sea_tab;
}
inline unsigned factory(const void* unit) {return unit ? field<unsigned>(unit,0xa8) : 0;}
inline bool deploy_only(const void* main) {
    if (field<unsigned>(main,0x80)==3) return true; // 11DB787
    const auto* flags=at<const unsigned char* (__thiscall*)(const void*)>(0xb9d370)(main);
    return !flags || (*flags & 0x10)!=0; // 1330A29
}
inline bool can_enter(const void* unit,const Routes& r) {
    // 13449D1..1344ADE uses the outermost descriptor. A fixed wing in
    // REC/SUP still needs the air corridor, even in a coastal sector.
    using Is=bool (__cdecl*)(const void*);
    if (!unit || factory(unit)==12) return false;
    if (at<Is>(0xcbf980)(unit)) return r.air!=0;
    return r.sea && (at<Is>(0xcbf9c0)(unit) || at<Is>(0xcbf370)(unit));
}

// During reinforcement the ghost cursor only asks for a naval arrow for
// NAV. Carry a third value between the two adjacent HUD calls. The native
// zone lookup still receives only 0 or 1, and keeps its own access rules.
inline unsigned __cdecl cursor_route(const void* outer) {
    using Is=bool (__cdecl*)(const void*);
    if (at<Is>(0xcbfa80)(outer)) return 1;
    return outer && (at<Is>(0xcbf9c0)(outer) || at<Is>(0xcbf370)(outer)) ? 2u : 0u;
}
inline unsigned __fastcall highlight(void* zones,void*,const void* point,const void* player,
                                     unsigned air,unsigned route) {
    using Select=unsigned (__thiscall*)(void*,const void*,const void*,unsigned,unsigned);
    const auto select=at<Select>(0xbc3560);
    // Only AL/BL are defined by the caller.
    air&=255;
    route&=255;
    const auto initial=select(zones,point,player,air,route==1);
    if (initial!=~0u || air || route!=2) return initial;
    return select(zones,point,player,0,1);
}
inline bool available(const Deck* deck,unsigned wanted,const Routes& r,bool deploying) {
    if (!deck || !deck->rows) return false;
    const unsigned n=deck->count & 0x7ffffffu;
    if (n>65536) return false;
    for (unsigned i=0;i<n;++i) {
        const Row& row=deck->rows[i];
        const auto* main=row.direct.unit;
        const unsigned f=factory(main);
        if ((wanted && f!=wanted) || !ground(f) || (!deploying && deploy_only(main))) continue;
        if (row.direct.stocked() && can_enter(main,r)) return true;
        const unsigned choices=row.count & 0x7ffffffu;
        if (!row.transports || choices>4096) continue;
        for (unsigned j=0;j<choices;++j) {
            const auto& v=row.transports[j];
            if (v.stocked() && can_enter(v.unit,r)) return true;
        }
        // Three-part landing packs are already counted by NAV (1330C44).
    }
    return false;
}

using Get=void* (__thiscall*)(void*);
using Campaign=bool (__cdecl*)(const void*);
inline bool campaign(void* menu) {
    auto* source=field<void*>(menu,0x138);
    if (!source || !field<void*>(source,0x10)) return false;
    auto* owner=at<Get>(0x12088a0)(source);
    if (!owner) return false;
    auto* session=field<Get>(field<void*>(owner),4)(owner);
    return session && at<Campaign>(0x1334c80)(session);
}
inline bool phase_of(void* menu,bool& deploying) {
    auto* source=field<void*>(menu,0x138);
    if (!source || !field<void*>(source,0xc)) return false;
    auto* state=at<Get>(0x93db30)(source);
    auto* phase=state ? at<Get>(0x56ba30)(state) : nullptr;
    if (!phase) return false;
    deploying=field<unsigned>(phase,4)==1;
    return true;
}

// 11E1CE4 is the single campaign-only post-deployment sum term evaluated
// with a land OR sea entrance. The result is used solely as a nonzero test;
// leave all native counts intact and never change 13309E0 globally.
__declspec(noinline) unsigned __fastcall count_ready(const Deck* deck,const Routes* r,
        unsigned category,unsigned exclude_setup,unsigned exclude_pairs) {
    using Count=unsigned (__thiscall*)(const Deck*,unsigned,unsigned,unsigned);
    const auto n=at<Count>(0x13309e0)(deck,category,exclude_setup,exclude_pairs);
    if (n || category!=7 || !(exclude_setup&255) || (exclude_pairs&255) || !offshore(r)) return n;
    return available(deck,0,*r,false) ? 1u : 0u;
}

// 11DA7A0 reads only +4C..+51 of this argument. Supply a temporary view to
// the tab constructor for an eligible factory. Never set a team's land flag.
__declspec(noinline) void __fastcall make_tab(void* menu,const Deck* deck,unsigned f,const Routes* r) {
    using Create=void (__thiscall*)(void*,unsigned,const Routes*);
    const auto create=at<Create>(0x11da7a0);
    bool deploying=false;
    if (offshore(r) && ground(f) && campaign(menu) && phase_of(menu,deploying) &&
            available(deck,f,*r,deploying)) {
        Routes view=*r;
        view.land_tab=view.land=1;
        create(menu,f,&view);
    } else create(menu,f,r);
}

// The caller already handles AIR and NAV separately. In the remaining
// branch true means land OR sea, false means land only. Keep access to
// queued orders even when the final card is already reserved.
__declspec(noinline) bool __fastcall tab_campaign(void* menu,const Routes* r,
        const void* session,const Deck* deck,const void* button) {
    const bool native=at<Campaign>(0x1334c80)(session);
    if (!native || !offshore(r) || !button || !deck || deck->pending) return native;
    const unsigned f=field<unsigned>(button,0xc4);
    bool deploying=false;
    if (!ground(f) || !phase_of(menu,deploying)) return native;
    // On a mixed map a dry starting zone may support setup even before
    // this player owns a road. Preserve the original setup tabs there.
    if (deploying && r->land_tab) return native;
    return available(deck,f,*r,deploying);
}

// Filter the native menu's temporary list only. Do not let a valid APC
// enable the truck option for the same squad. Queued orders have a separate
// list (11DB843). Native order validation and inventory debit are untouched.
__declspec(noinline) unsigned __fastcall card_factory(const Pack* pack,const Routes* r,
        void* menu,unsigned phase) {
    // 11DB792 is shared with the well-deck menu. Keep a single owner of
    // the call, giving a mirrored cargo card precedence on the NAV tab.
    if (rd::airdrop::mirrored(pack)) return 12u;
    const unsigned f=at<unsigned (__thiscall*)(const Pack*)>(0xbccd60)(pack);
    if (!offshore(r) || (phase==1 && r->land_tab) || !ground(f) || !campaign(menu)) return f;
    const auto* outer=at<const void* (__thiscall*)(const Pack*)>(0xbcead0)(pack);
    return can_enter(outer,*r) ? f : ~0u;
}

// The adapters consume exactly the retail stack arguments. All references
// are borrowed from the current call frame and expire before it returns.
__declspec(naked) static void count_entry() {
    __asm {
        mov edx, esi
        jmp count_ready
    }
}
__declspec(naked) static void make_entry() {
    __asm {
        mov edx, [ebp-14h]
        jmp make_tab
    }
}
__declspec(naked) static void tab_entry() {
    __asm {
        push dword ptr [ebp-24h]
        push dword ptr [ebp-14h]
        push dword ptr [esp+0ch]
        mov ecx, [ebp-1ch]
        mov edx, [ebp-28h]
        call tab_campaign
        ret
    }
}
__declspec(naked) static void card_entry() {
    __asm {
        push dword ptr [ebp-10h]
        push dword ptr [ebp-20h]
        mov edx, [ebp-24h]
        call card_factory
        ret
    }
}

template<class Check,class Call>
bool collect(const Check& check,const Call& call) {
    // On top of the PE and E8 target checks, pin the frame slots, branch
    // direction and descriptor tests. The special-category plugin owns
    // 11DBCDA and 1330D65, so do not assume those calls are unmodified.
    if (!check(0x11e1c57,{0xe8,0x24,0x30,0x15,0,0x83,0xc4,4,0x84,0xc0,0x0f,0x84,0xd7,0,0,0}) ||
        !check(0x11e1cda,{0x8b,0x4d,0xec,0x6a,0,0xff,0x75,0xe8,0x6a,7}) ||
        !check(0x11e1ce9,{0x80,0x7e,0x4c,0,0x89,0x45,0xd4,0x74,0xca}) ||
        !check(0x11dbc8b,{0x89,0x45,0xec}) ||
        !check(0x11dbcdf,{0x8b,0x4d,0xe8,0x83,0xc4,4,0x50}) ||
        !check(0x11da869,{0x83,0xc0,8,0x89,0x45,0xf0}) ||
        !check(0x11da876,{0x89,0xb0,0xc4,0,0,0}) ||
        !check(0x11e17d9,{0x89,0x7d,0xe4}) ||
        !check(0x11e191d,{0x89,0x75,0xd8}) ||
        !check(0x11e1bc8,{0x89,0x45,0xec,0x85,0xc0}) ||
        !check(0x11e1eb1,{0x89,0x45,0xdc,0x8d,0x42,8,0x89,0x45,0xcc}) ||
        !check(0x11e1f21,{0xff,0xd0,0x50}) ||
        !check(0x11e1f29,{0x83,0xc4,4,0x84,0xc0,0x74,0x17}) ||
        !check(0x11db69a,{0x8b,0xf9,0x89,0x7d,0xe0}) ||
        !check(0x11db712,{0x89,0x45,0xdc,0x85,0xc0}) ||
        !check(0x11db735,{0x89,0x45,0xf0}) ||
        !check(0x11db790,{0x8b,0xce}) ||
        !check(0x11db797,{0x8b,0x4d,0xe0,0x3b,0x81,0x2c,1,0,0}) ||
        !check(0x13309f1,{0x8b,0x79,0x34,0x8b,0x49,0x30,0x81,0xe1,0xff,0xff,0xff,7}) ||
        !check(0x1330a24,{0xe8,0x47,0xc9,0x86,0xff,0xf6,0,0x10}) ||
        !check(0x1331087,{0x83,0xc7,0x44}) ||
        !check(0xcbf9a9,{0x83,0xf8,4,0x75,4}) ||
        !check(0xc02a0d,{0x83,0x7f,4,2,0x75,0x6f,0x8d,0x4b,0x34,0xe8,0xb5,0xc0,0xfc,0xff,0x50}) ||
        !check(0xc02a21,{0xff,0x73,0x34,0x88,0x45,0xdc,0xe8,0x54,0xcf,0x0b,0}) ||
        !check(0xc02a3c,{0xff,0x75,0xdc,0x8b,0xcf,0x53,0x50,0xff,0x75,0xe0}) ||
        !check(0xbc376b,{0xc2,0x10,0}) ||
        !check(0xcbf9cb,{0x8b,0x80,0xf8,0,0,0,0x83,0xf8,7,0x74,5,0x83,0xf8,8}) ||
        !check(0xcbf370,{0x51,0x83,0x7c,0x24,8,0,0x74,0x2a})) return false;
    call(0x11e1ce4,0x13309e0,&count_entry);
    call(0x11dbce6,0x11da7a0,&make_entry);
    call(0x11e1f24,0x1334c80,&tab_entry);
    call(0x11db792,0xbccd60,&card_entry);
    call(0xc02a1c,0xcbfa80,&cursor_route);
    call(0xc02a46,0xbc3560,&highlight);
    return true;
}
}
