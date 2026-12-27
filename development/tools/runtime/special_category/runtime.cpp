// Factory 14 hosts AntiAir in the unified build and SPECIAL in the legacy probe.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <cwchar>
#include <iterator>
#include <vector>
#include <algorithm>
#include "wrg_patcher.h"

namespace {
const WrgApi* api=nullptr;
template<class T> T at(unsigned address) { return reinterpret_cast<T>(address); }
struct Text { unsigned type,token,string,object; };
struct Category { unsigned factory, purchase, queue; const wchar_t* name; };
constexpr Category extra[]{
#ifdef RD_ANTIAIR
    {14,11,13,L"ANTIAIR"},
#else
    {14,11,10,L"SPECIAL"},
#endif
#ifdef RD_AIRBORNE
    {15,12,7,L"AIRBORNE"},
#endif
};
const unsigned categories[]{3,6,13,
#ifdef RD_ANTIAIR
    14,9,10,
#else
    9,10,14,
#endif
#ifdef RD_AIRBORNE
    15,
#endif
    8,11,7,12};
static_assert(std::size(categories)==9+std::size(extra));
Text* category_text(Text* output,const wchar_t* name) {
    // Retail wide strings use inline storage only up to seven characters.
    struct Wide { union { wchar_t small[8]; const wchar_t* pointer; }; unsigned size,capacity; };
    Wide source{};
    source.size=static_cast<unsigned>(std::wcslen(name));
    source.capacity=std::max(7u,source.size);
    if(source.size>7) source.pointer=name;
    else std::memcpy(source.small,name,(source.size+1)*sizeof(wchar_t));
    unsigned shared=0;
    using String=void* (__thiscall*)(unsigned*,const void*);
    using Make=void* (__thiscall*)(Text*,const unsigned*,unsigned);
    using Destroy=void (__thiscall*)(unsigned*);
    at<String>(0x4d7c80)(&shared,&source);
    at<Make>(0x731050)(output,&shared,0);
    at<Destroy>(0x4f92a0)(&shared);
    return output;
}
Text* __cdecl short_name(Text* output,unsigned factory) {
    using Original=Text* (__cdecl*)(Text*,unsigned);
    for(const auto& c:extra) if(factory==c.factory) return category_text(output,c.name);
    return at<Original>(0xc9f630)(output,factory);
}
Text* __cdecl long_name(Text* output,unsigned factory) {
    using Original=Text* (__cdecl*)(Text*,unsigned);
    for(const auto& c:extra) if(factory==c.factory) return category_text(output,c.name);
    return at<Original>(0xc95c60)(output,factory);
}
unsigned __cdecl production_category(unsigned factory) {
    using Original=unsigned (__cdecl*)(unsigned);
    // Production category 10 is the retail ALL sentinel; preserve it.
    for(const auto& c:extra) if(factory==c.factory) return c.purchase;
    return at<Original>(0xbcbff0)(factory);
}
unsigned __cdecl production_factory(unsigned category) {
    using Original=unsigned (__cdecl*)(unsigned);
    for(const auto& c:extra) if(category==c.purchase) return c.factory;
    return at<Original>(0xbcc990)(category);
}
struct Availability {unsigned category;unsigned status;};
static_assert(sizeof(Availability)==8);
#ifdef RD_ANTIAIR
void __fastcall alignCategoryLabel(unsigned char* button,void*) {
    using Layout=void (__thiscall*)(void*);
    at<Layout>(0x1176990)(button);
    // The HUD stores the factory at +C4 and selects right alignment (2).
    // Retail also subtracts half the text width from the right edge.
    // Match the inset of the three-letter tabs, scaled with the button.
    const auto factory=*reinterpret_cast<const unsigned*>(button+0xc4);
    if((factory!=14 && factory!=15) || *reinterpret_cast<const unsigned*>(button+0x2b4)!=2)return;
    const auto rect=reinterpret_cast<const float*>(button+0x14);
    *reinterpret_cast<float*>(button+0x2b8)=rect[2]-(rect[2]-rect[0])*(15.f/156.f);
}
#endif
void __fastcall ordered_availability(void* self,void*,void* output,bool multiple) {
    using Original=void (__thiscall*)(void*,void*,bool);
    at<Original>(0x132ffe0)(self,output,multiple);
    // This is the purchase panel's temporary list, not its category identities
    // or availability map. The inserted category 11 otherwise sorts first.
    const auto count=*static_cast<const unsigned*>(output)&0x7ffffffu;
    auto* rows=*reinterpret_cast<Availability**>(static_cast<unsigned char*>(output)+4);
    if(!rows||count>32)return;
    const auto rank=[](unsigned category){
        const unsigned factory=production_factory(category);
        const auto it=std::find(std::begin(categories),std::end(categories),factory);
        return static_cast<unsigned>(it-std::begin(categories));
    };
    std::stable_sort(rows,rows+count,[&](const auto& a,const auto& b){return rank(a.category)<rank(b.category);});
}
bool __fastcall seed_production_category(void* map,void*,const unsigned* key,unsigned** result) {
    using Insert=bool (__thiscall*)(void*,const unsigned*,unsigned**);
    // 132FFE0 looks up each pack before marking availability. Its initial map
    // contains only 1..9, so insert extra rows before that first lookup. Category
    // 10 remains the ALL sentinel and must not become a purchase tab.
    if(*key==1) for(const auto& c:extra) {
        unsigned* entry=nullptr;
        at<Insert>(0xd59850)(map,&c.purchase,&entry);
        entry[0]=c.purchase;
        reinterpret_cast<unsigned char*>(entry)[4]=0;
    }
    return at<Insert>(0xd59850)(map,key,result);
}
unsigned __fastcall spawn_queue(void* manager,void*,unsigned factory) {
    using Original=unsigned (__thiscall*)(void*,unsigned);
    // Keep card identities separate from the existing ground and air services.
    for(const auto& c:extra) if(factory==c.factory) return at<Original>(0xc17440)(manager,c.queue);
    return at<Original>(0xc17440)(manager,factory);
}
#ifdef RD_SHOWROOM
#include "showroom.h"
#include "purchase.h"

// The original NAV comparison is followed by JNE to the country path.
// The three renderers keep the descriptor in EAX, EDX and ECX respectively.
// Preserve the registers and return ZF set for the retail alliance fallback.
__declspec(noinline) bool __stdcall countryArtwork(const unsigned char* descriptor) {
    return purchase::useCountryFlag(descriptor);
}
__declspec(naked) void checkNavalArtwork() {
    __asm {
        pushad
        push dword ptr [esp + 36]
        call countryArtwork
        test al, al
        popad
        ret 4
    }
}
// The caller has already inserted the explicit vehicle. It normally appends
// its entire upgrade chain, duplicating other listed rides and treating armed
// variants without a Transporter module as candidates for the barge filter.
static_assert(sizeof(purchase::UpgradeList)==16);
template<bool Deck>
static const purchase::UpgradeList* __fastcall purchaseUpgrades(const unsigned char* vehicle,void*) {
    using Get=const purchase::UpgradeList* (__thiscall*)(const void*);
    const auto* list=purchase::additional(vehicle,at<Get>(0xb9ce00));
    if(list==&purchase::none) {
        static const bool noted=[] {
            api->log("special-category: explicit transport list in %s",Deck?"deck":"armory");
            return true;
        }();
        (void)noted;
    }
    return list;
}
#endif
#ifdef RD_INFANTRY_FIRE
#include "infantry.h"
#endif
#ifdef RD_SHOWROOM
// If the output device stops taking samples, a full ring also starves
// the retail command queue. Waiting until voice destruction is too late.
// Apply the worker's native 20 ms discard path (006d31ed) only when the
// read cursor hasn't moved for a full second despite a blocked writer.
void __fastcall finishAudioFrame(unsigned char* lock) {
    static unsigned last=~0u, blocked=0;
    auto sound=lock-0x34;
    const unsigned hz=*reinterpret_cast<unsigned short*>(sound+0x16);
    auto ring=*reinterpret_cast<unsigned**>(sound+0x140);
    const unsigned n=hz/50;
    if(ring && n && ring[2]>=2*n && ring[3]<=ring[2] && ring[4]<ring[2] &&
       ring[2]-ring[3]<2*n && ring[3]>=n) {
        if(last!=ring[4]) blocked=0;
        if(++blocked>=50) {
            if(blocked==50) api->log("audio: stalled output ring, enabling native discard cadence");
            ring[4]=(ring[4]+n)%ring[2];
            ring[3]-=n;
        }
        last=ring[4];
    } else if(!ring || ring[4]!=last) blocked=0;
    at<void (__thiscall*)(void*)>(0x6c89f0)(lock);
}
#endif
int install() {
    if(api->module_base("WarGame3.exe")!=0x400000) return WRG_ERR_VERSION;
    struct Patch { unsigned address; std::vector<std::uint8_t> before,after; };
    std::vector<Patch> patches;
    const auto word=[&](unsigned site,unsigned before,unsigned after) {
        Patch p{site,std::vector<std::uint8_t>(4),std::vector<std::uint8_t>(4)};
        std::memcpy(p.before.data(),&before,4); std::memcpy(p.after.data(),&after,4);
        patches.push_back(p);
    };
#ifdef RD_INFANTRY_FIRE
    Patch actor{0xc734b6,{0x4f,0x83,0xad,0x7c,0xff,0xff,0xff,0x04},
                         {0xe8,0,0,0,0,0x90,0x90,0x90}};
    const auto delta=reinterpret_cast<unsigned>(&infantry::assignPair)-actor.address-5;
    std::memcpy(actor.after.data()+1,&delta,4);
    patches.push_back(actor);
#endif
    word(0xc94f16,0x19b6414,reinterpret_cast<unsigned>(categories));
#ifdef RD_ANTIAIR
    word(0x19fa710,0x1176990,reinterpret_cast<unsigned>(&alignCategoryLabel));
#endif
    word(0xc94f1d,9,static_cast<unsigned>(std::size(categories)));
    const auto call=[&](unsigned site,unsigned original,unsigned replacement) {
        Patch p{site,{0xe8,0,0,0,0},{0xe8,0,0,0,0}};
        const auto before=original-site-5, after=replacement-site-5;
        std::memcpy(p.before.data()+1,&before,4); std::memcpy(p.after.data()+1,&after,4);
        patches.push_back(p);
    };
#ifdef RD_SHOWROOM
    call(0x6d322d,0x6c89f0,reinterpret_cast<unsigned>(&finishAudioFrame));
    const auto chooseArt=[&](unsigned site, std::uint8_t reg, std::uint8_t distance) {
        Patch p{site,{0x83,static_cast<std::uint8_t>(0xb8+reg),0xa8,0,0,0,12,0x75,distance},
                    {static_cast<std::uint8_t>(0x50+reg),0xe8,0,0,0,0,0x90,0x75,distance}};
        const auto offset=reinterpret_cast<unsigned>(&checkNavalArtwork)-site-6;
        std::memcpy(p.after.data()+2,&offset,4);
        patches.push_back(p);
    };
    chooseArt(0x11ec947,0,0x26);
    chooseArt(0x120d1f3,2,0x28);
    chooseArt(0x12e12c2,1,0x3a);
    // Both TUIWargame2ShowRoomDeckLine constructors need the same column
    // count as the rule manager. Each allocates its slot arrays from arg 2.
    // The category count and the in-battle aircraft bank are independent.
    constexpr std::uint8_t columns=12;
    patches.push_back({0x12cc805,{0x6a,1,0x6a,0,0x6a,9},{0x6a,1,0x6a,0,0x6a,columns}});
    patches.push_back({0x12b222b,{0x6a,1,0x6a,1,0x6a,9},{0x6a,1,0x6a,1,0x6a,columns}});
    // Overview and active row refresh independently, in 16-byte pack strides.
    word(0x12cf872,9*16,columns*16);
    word(0x12be15d,9*16,columns*16);
    // 156 -> 133 logical pixels per slot. Keep the last card clear of Quit.
    word(0x12c91fc,0x431c0000,0x43050000);
    // Armory and deck builder run separate copies of the same enumeration.
    call(0x12bee41,0xb9ce00,reinterpret_cast<unsigned>(&purchaseUpgrades<false>));
    call(0x12bfda3,0xb9ce00,reinterpret_cast<unsigned>(&purchaseUpgrades<true>));
    call(0xd0b018,0xd06830,reinterpret_cast<unsigned>(&showroom::update));
    call(0xd0693b,0xd07ea0,reinterpret_cast<unsigned>(&showroom::primary));
    call(0xd069b3,0xd07ea0,reinterpret_cast<unsigned>(&showroom::comparison));
    word(0x1980e88,0x9559d0,reinterpret_cast<unsigned>(&showroom::frame));
    word(0x1980e7c,0x957560,reinterpret_cast<unsigned>(&showroom::navalCamera));
    call(0x958495,0x9558d0,reinterpret_cast<unsigned>(&showroom::height));
    Patch pose{0x9576db,{0xf3,0x0f,0x11,0x44,0x24,0x5c,0xff,0x50,0x04},
                       {0xe8,0,0,0,0,0x90,0x90,0x90,0x90}};
    const auto offset=reinterpret_cast<unsigned>(&showroom::targetBridge)-pose.address-5;
    std::memcpy(pose.after.data()+1,&offset,4);
    patches.push_back(pose);
#endif
    for(unsigned site:{0x11da885u,0x12b5c77u})
        call(site,0xc9f630,reinterpret_cast<unsigned>(&short_name));
    for(unsigned site:{0x118ea02u,0x118ea8au,0x118eb1au,0x12be281u,0x12cf66du,0x12e073bu})
        call(site,0xc95c60,reinterpret_cast<unsigned>(&long_name));
    for(unsigned site:{0x11d9f0cu,0x11db837u,0x12e07a9u,0x1330080u,0x13309bdu,0x1330d65u,0x1331fa2u})
        call(site,0xbcbff0,reinterpret_cast<unsigned>(&production_category));
    call(0x11dbcda,0xbcc990,reinterpret_cast<unsigned>(&production_factory));
    call(0x11dbcac,0x132ffe0,reinterpret_cast<unsigned>(&ordered_availability));
    call(0x1330010,0xd59850,reinterpret_cast<unsigned>(&seed_production_category));
    for(unsigned site:{0xb237e7u,0xb238ccu,0xb252f7u,0xb5195au,0xb53550u,
                       0xba4c15u,0xbce1f0u,0xc0bf0eu,0xc0bfb8u,0x1349f03u})
        call(site,0xc17440,reinterpret_cast<unsigned>(&spawn_queue));
    for(const auto& p:patches) {
        if (p.before.empty() || p.before.size()!=p.after.size()) return WRG_ERR;
        std::vector<std::uint8_t> actual(p.before.size());
        if(api->read_mem(p.address,actual.data(),p.before.size())!=WRG_OK ||
           std::memcmp(actual.data(),p.before.data(),p.before.size())) {
            api->log("special-category: incompatible site=%08x",p.address); return WRG_ERR_VERSION;
        }
    }
    std::size_t done=0;
    for(const auto& p:patches) {
        if(api->write_mem(p.address,p.after.data(),p.after.size())!=WRG_OK) {
            while(done) { const auto& undo=patches[--done];
                api->write_mem(undo.address,undo.before.data(),undo.before.size()); }
            FlushInstructionCache(GetCurrentProcess(),nullptr,0); return WRG_ERR;
        }
        ++done;
    }
    FlushInstructionCache(GetCurrentProcess(),nullptr,0);
#ifdef RD_INFANTRY_FIRE
    api->log("infantry: shared shooter pairs=%u",static_cast<unsigned>(infantry::pairs.size()));
#endif
    return WRG_OK;
}
void event(WrgEvent ev,const void*,void*) {
    if(ev==WRG_EV_GAME_LOADED) api->log("special-category: independent category install=%d rows=%u",install(),static_cast<unsigned>(std::size(categories)));
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host,WrgPlugin* self) {
    if(!host || !self || host->api_version!=0x10000) return WRG_ERR_VERSION;
    api=host; self->api_version=0x10000; self->name="Independent purchase categories";
    self->version="0.3.0-category-rows"; return api->on_event(event,nullptr);
}
