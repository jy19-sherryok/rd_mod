// Isolated offline airport experiment. No game executable is edited on disk.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <array>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <cwchar>
#include <map>
#include <string>
#include <vector>
#include "wrg_patcher.h"
#include "banks.h"
#include "standby.h"

namespace {
const WrgApi* api=nullptr;
template<class T> T at(unsigned address) { return reinterpret_cast<T>(address); }
template<class T> T field(const void* object,unsigned offset=0) {
    return *reinterpret_cast<const T*>(static_cast<const std::uint8_t*>(object)+offset);
}
#include "panel.h"
#include "purchase.h"
void __fastcall card(void* root,void*,const void* entry) {
    const void* descriptor=field<void*>(entry,4);
    const unsigned bank=air_panel::bank_of(descriptor);
    if(bank!=air_panel::selected(root) && bank!=~0u) return;
    api->log("air-command: card root=%p bank=%u index=%u",root,bank,field<unsigned>(root,0x130));
    using Original=void (__thiscall*)(void*,const void*);
    at<Original>(0x11c5000)(root,entry);
}
int install() {
    const auto base=api->module_base("WarGame3.exe");
    if(base!=0x400000) return WRG_ERR_VERSION;
    const auto* dos=reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if(dos->e_magic!=IMAGE_DOS_SIGNATURE || dos->e_lfanew<=0 || dos->e_lfanew>0x100000)
        return WRG_ERR_VERSION;
    const auto* nt=reinterpret_cast<const IMAGE_NT_HEADERS32*>(base+dos->e_lfanew);
    if(nt->Signature!=IMAGE_NT_SIGNATURE || nt->FileHeader.Machine!=IMAGE_FILE_MACHINE_I386 ||
       nt->FileHeader.TimeDateStamp!=1725971169 || nt->OptionalHeader.SizeOfImage!=0x1e68000)
        return WRG_ERR_VERSION;
    struct Patch { unsigned address; std::vector<std::uint8_t> before,after; };
    std::vector<Patch> patches{{0xcc638c,{0x83,0x7b,0x20,9},{0x83,0x7b,0x20,9*bank_count}}};
    // The HUD already has a valid airport widget here. The empty list
    // branch clears BL even when the local team allows AIR COMM. Preserve
    // the team flag on that path so the standby rows remain reachable.
    // A disallowed team arrives here with BL already zero.
    if(bank_count==4 && air_panel::reader())
        patches.push_back({0x11cfff1,{0x32,0xdb,0x88,0x5c,0x24,0x10},
                                     {0x84,0xdb,0x88,0x5c,0x24,0x10}});
    const auto call=[&](unsigned site,unsigned original,unsigned replacement) {
        Patch p{site,{0xe8,0,0,0,0},{0xe8,0,0,0,0}};
        const auto before=original-site-5;
        const auto after=replacement-site-5;
        std::memcpy(p.before.data()+1,&before,4); std::memcpy(p.after.data()+1,&after,4);
        patches.push_back(p);
    };
    for(unsigned site:{0x11c8e3eu,0x11c8ef0u}) call(site,0x11c5000,reinterpret_cast<unsigned>(&card));
    call(0x11db5fc,0x11d7260,reinterpret_cast<unsigned>(&air_purchase::check));
    call(0x11d733d,0xcbf980,reinterpret_cast<unsigned>(&air_purchase::pending_plane));
    call(0x11d73b1,0x11c9790,reinterpret_cast<unsigned>(&air_purchase::existing));
    const auto pointer=[&](unsigned site,unsigned original,unsigned replacement) {
        Patch p{site,std::vector<std::uint8_t>(4),std::vector<std::uint8_t>(4)};
        std::memcpy(p.before.data(),&original,4); std::memcpy(p.after.data(),&replacement,4);
        patches.push_back(p);
    };
    pointer(0x19ffcd8,0x11d07b0,reinterpret_cast<unsigned>(&air_panel::draw));
    pointer(0x19ffcd0,0x11c4b10,reinterpret_cast<unsigned>(&air_panel::destroy));
    for(const auto& p:patches) {
        std::array<std::uint8_t,5> actual{};
        if(api->read_mem(p.address,actual.data(),p.before.size())!=WRG_OK ||
           std::memcmp(actual.data(),p.before.data(),p.before.size())) {
            api->log("air-command: incompatible site=%08x",p.address); return WRG_ERR_VERSION;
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
    return WRG_OK;
}
void event(WrgEvent ev,const void*,void*) {
    if(ev==WRG_EV_GAME_LOADED) api->log("air-command: bank prototype install=%d",install());
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host,WrgPlugin* self) {
    if(!host || !self || host->api_version!=0x10000) return WRG_ERR_VERSION;
    api=host; self->api_version=0x10000;
    self->name="Aircraft command banks (offline development)";
    self->version="0.4.0-airborne";
    return api->on_event(event,nullptr);
}
