// WRG-Patcher adapter for the 131545 strategic camera.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstring>
#include "camera_bounds.h"
#include "counter_layout.h"
#include "swim_policy.h"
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
#include "swim_adapter.inl"
// Only the visual movement replica's initial pose is varied. The strategic
// position controller, links, sector assignments and game RNG are untouched.
using Pair=ub::Pair;
unsigned __fastcall counterPose(swim::Ptr replica,void*,Pair* xy,Pair* velocity,Pair* heading) {
    static const unsigned char keys[][16]={
        {},
#if __has_include("../build/unfinished-business/day0_keys.inc")
#include "../build/unfinished-business/day0_keys.inc"
#endif
    };
    auto desc=swim::descriptor(reinterpret_cast<swim::Id>(replica-8));
    Pair pos=*xy,dir=*heading;
    if (desc && velocity->x==0 && velocity->y==0) {
        for (unsigned i=1;i<sizeof(keys)/sizeof(keys[0]);++i) {
            if (std::memcmp(keys[i],desc+12,16)) continue;
            if (pos.x>ub::offset && pos.x<ub::offset+ub::width &&
                pos.y>ub::offset && pos.y<ub::offset+ub::height)
                ub::varyCounter(keys[i],pos,dir);
            static unsigned samples=0;
            if (++samples<=3 || samples==146)
                api->log("UB counter %u visual %.0f %.0f -> %.0f %.0f facing %.3f %.3f",
                         samples,xy->x,xy->y,pos.x,pos.y,dir.x,dir.y);
            break;
        }
    }
    using Init=unsigned(__thiscall*)(swim::Ptr,Pair*,Pair*,Pair*);
    return reinterpret_cast<Init>(0xae11d0)(replica,&pos,velocity,&dir);
}
void installCounterPose() {
    constexpr unsigned at=0xcf0464;
    unsigned char call[5]={};
    if (api->read_mem(at,call,sizeof call)!=WRG_OK || call[0]!=0xe8 ||
        field<unsigned>(call,1)+at+5!=0xae11d0) return;
    field<unsigned>(call,1)=reinterpret_cast<unsigned>(counterPose)-at-5;
    if (api->write_mem(at,call,sizeof call)==WRG_OK) api->log("UB counter layout loaded");
}
// Strategic map zone labels size their income square from the title height.
// Use the existing 17px size instead of the 20px title size just for the
// numeric child. The frame, title and HUD elsewhere retain their own styles.
void scoreFont(bool entering) {
    constexpr unsigned at=0x12f602e;
    unsigned char expected[]={0xe8,0xcd,0x00,0xdf,0xff,0x6a,0x01,0x8b,0xcb,0xe8,0xa4,0x8a,0xe8,0xff,0x51};
    unsigned char actual[sizeof expected]={};
    static bool changed=false;
    if (changed==entering) return;
    if (!entering) expected[6]=0;
    if (api->read_mem(at,actual,sizeof actual)!=WRG_OK ||
        std::memcmp(actual,expected,sizeof actual)!=0) return;
    const unsigned char index=entering ? 0 : 1;
    if (api->write_mem(at+6,&index,sizeof index)==WRG_OK) {
        changed=entering;
        api->log("UB political points style %s", entering ? "selected" : "restored");
    }
}
void __fastcall selectProfile(unsigned char* mover,void*,void* view,void* ctx,unsigned last) {
    using Select=void (__thiscall*)(void*,void*,void*,unsigned);
    if (mover==active) {
        resetSwim();
        scoreFont(false);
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
            scoreFont(true);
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
    installSwim();
    installCounterPose();
    api->log("UB camera adapter loaded");
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host,WrgPlugin* self) {
    if (!host || !self || host->api_version!=0x10000) return WRG_ERR_VERSION;
    api=host;
    self->api_version=host->api_version;
    self->name="Unfinished business camera";
    self->version="1.2";
    return host->on_event(event,nullptr);
}
