// WRG-Patcher adapter for the 131545 strategic camera.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include "camera_bounds.h"
#include "wrg_patcher.h"

namespace {
const WrgApi* api;
constexpr unsigned moverTable = 0x19ce5c8, helperTable = 0x195a6cc;
constexpr unsigned update = 0xe51820, activate = 0xe537b0;
using Tick = unsigned (__thiscall*)(void*,float*,void*,float,unsigned);
template<typename T> T& field(unsigned char* obj, unsigned offset) {
    return *reinterpret_cast<T*>(obj + offset);
}

unsigned char* mapProfile(unsigned char* mover) {
    auto proxy = field<unsigned char*>(mover,0xcc);
    auto helper = proxy ? field<unsigned char*>(proxy,0xc) : nullptr;
    if (!helper || field<unsigned>(helper,0)!=helperTable ||
        field<float>(helper,0x1c)!=ub::terrain || field<float>(helper,0x20)!=ub::terrain)
        return nullptr;
    auto profile = field<unsigned char*>(helper,0x14);
    if (!profile || field<unsigned>(profile,0)!=moverTable || field<float>(profile,0x118)!=9001.f)
        return nullptr;
    return profile;
}

// The manager selects the shared mover even with a private map helper.
// Swap profile references for its active lifetime, including wheel input.
unsigned char *active=nullptr, *source=nullptr;
void __fastcall selectProfile(unsigned char* mover,void*,void* view,void* ctx,unsigned last) {
    using Select=void (__thiscall*)(void*,void*,void*,unsigned);
    if (mover==active) {
        std::swap(field<void*>(mover,0xd8),field<void*>(source,0xd8));
        active=source=nullptr;
        api->log("UB camera restored");
    }
    if (mover[0xd] && !active) {
        auto profile=mapProfile(mover);
        if (profile && profile!=mover) {
            std::swap(field<void*>(mover,0xd8),field<void*>(profile,0xd8));
            active=mover;
            source=profile;
            api->log("UB camera selected");
        }
    }
    reinterpret_cast<Select>(activate)(mover,view,ctx,last);
}

unsigned __fastcall camera(unsigned char* mover,void*,float* v,void* input,float dt,unsigned last) {
    unsigned result = reinterpret_cast<Tick>(update)(mover,v,input,dt,last);
    if (!mapProfile(mover)) return result;
    static float aspect=float(GetSystemMetrics(SM_CXSCREEN))/std::max(1,GetSystemMetrics(SM_CYSCREEN));
    RECT rect;
    if (GetClientRect(GetActiveWindow(),&rect) && rect.bottom>0 && rect.right>0)
        aspect=float(rect.right)/rect.bottom;
    ub::constrain(v,aspect);
    return result;
}
void event(WrgEvent ev,const void*,void*) {
    if (ev!=WRG_EV_GAME_LOADED) return;
    constexpr unsigned slot = moverTable+16*4, state=moverTable+10*4;
    unsigned current=0;
    if (api->read_mem(slot,&current,sizeof current)!=WRG_OK || current!=update ||
        api->read_mem(state,&current,sizeof current)!=WRG_OK || current!=activate) return;
    auto tick = &camera;
    auto select = &selectProfile;
    if (api->write_mem(slot,&tick,sizeof tick)!=WRG_OK) return;
    if (api->write_mem(state,&select,sizeof select)!=WRG_OK) {
        api->write_mem(slot,&update,sizeof update);
        return;
    }
    api->log("UB camera adapter loaded");
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host,WrgPlugin* self) {
    if (!host || !self || host->api_version!=0x10000) return WRG_ERR_VERSION;
    api=host;
    self->api_version=host->api_version;
    self->name="Unfinished business camera";
    self->version="1.0";
    return host->on_event(event,nullptr);
}
