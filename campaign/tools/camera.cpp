// WRG-Patcher adapter for the 131545 strategic camera.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstring>
#include "camera_bounds.h"
#include "ai_deploy.h"
#include "stage_policy.h"
#include "spatial_nodes.h"
#include "loss_policy.h"
#include "fleet_policy.h"
#include "swim_policy.h"
#include "wrg_patcher.h"

namespace {
const WrgApi* api;
// Retail briefing titles are part of the video. Read only the text locale,
// and only redirect this campaign's private two-video pack on the append tier.
void briefingLocale() {
    wchar_t profile[MAX_PATH]{}, ini[MAX_PATH]{}, language[16]{};
    const DWORD len=GetEnvironmentVariableW(L"USERPROFILE",profile,MAX_PATH);
    if (!len || len>=MAX_PATH || _snwprintf_s(ini,MAX_PATH,_TRUNCATE,
        L"%ls\\Saved Games\\EugenSystems\\WarGame3\\Option.ini",profile)<0) return;
    GetPrivateProfileStringW(L"language",L"Text",L"US",language,16,ini);
    if (_wcsicmp(language,L"SC") && _wcsicmp(language,L"TC")) return;
    HMODULE module=nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
        GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,reinterpret_cast<LPCWSTR>(&api),&module)) return;
    wchar_t path[MAX_PATH]{};
    const DWORD count=GetModuleFileNameW(module,path,MAX_PATH);
    if (!count || count>=MAX_PATH) return;
    auto slash=wcsrchr(path,L'\\');
    if (!slash || wcscpy_s(slash+1,MAX_PATH-(slash+1-path),L"Briefing\\SC.dat") ||
        GetFileAttributesW(path)==INVALID_FILE_ATTRIBUTES) return;
    char utf8[MAX_PATH*4]{};
    if (!WideCharToMultiByte(CP_UTF8,0,path,-1,utf8,sizeof utf8,nullptr,nullptr)) return;
    // WRG assigns virtual revision 131545 to our sole append pack over 131544.
    if (api->redirect_pack("131544\\131545\\Data.dat",utf8)==WRG_OK)
        api->log("UB briefing SC selected");
}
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
bool holdOrder(const unsigned*);
int pieceFor(const unsigned*);
#include "swim_adapter.inl"
#include "ai_deploy.inl"
// Work only with visual targets. No game object survives a sample pass.
using Pair=ub::Pair;
namespace grid=ub::grid;
grid::Layout layout;
grid::Stage stage;
int pieceFor(swim::Id id) {
    auto desc=swim::descriptor(id);
    if (desc) for(int i=0;i<grid::count;++i)
        if(!std::memcmp(grid::pieces[i].guid,desc+12,16)) return i;
    return -1;
}
int pieceIndex(swim::Ptr handler) {
    return pieceFor(reinterpret_cast<swim::Id>(handler+8));
}
#include "unity_adapter.inl"
#include "loss_adapter.inl"
#ifdef UB_FLEET
#include "command_adapter.inl"
#include "rebase_adapter.inl"
#include "fleet_adapter.inl"
#include "air_contact.inl"
#endif
bool holdOrder(swim::Id id) {
    if(!active) return false;
    int i=pieceFor(id);
    if(grid::unitySector[0] && i>=0 && (grid::status[i]&unity::taiwan) && unity::player(id)) return false;
#ifdef UB_FLEET
    if(i>=0 && orders::resting(i,id)) return true;
#endif
    return i>=0 && stage.hold(grid::status[i],layout.seats[i].area);
}
// A purchase can create its replica between two movement passes. Reserve a
// slot immediately, even if the movement handler is still being initialised.
void reservePose(int i,swim::Ptr handler,Pair& pos) {
    auto& seat=layout.seats[i];
    if(!seat.seated) {
        int z=grid::locate(pos);
#ifdef UB_FLEET
        if(active && orders::state.mapSectors()) {
            int area=orders::state.location(reinterpret_cast<swim::Id>(handler+8));
            if(area>=0 && grid::arrival(pos,area)>=0) z=area;
        }
#endif
        if(z>=0) {
            layout.note(i,z,pos);
            int moved=0;
            float scale=0;
            layout.arrange(z,moved,scale,true);
        }
    }
    if(seat.seated) pos=seat.target;
    if(active) {
        static unsigned lines=0;
        if(++lines<=100)
            api->log("UB placement form %d zone %d state %u native %.0f %.0f draw %.0f %.0f",
                i,seat.area,field<unsigned>(handler,0x6c),seat.native.x,seat.native.y,pos.x,pos.y);
    }
}
unsigned __fastcall counterPose(swim::Ptr replica,void*,Pair* xy,Pair* velocity,Pair* heading) {
    Pair pos=*xy,dir=*heading;
    int i=pieceIndex(replica-0x10);
    if(i>=0 && velocity->x==0 && velocity->y==0) {
        reservePose(i,replica-0x10,pos);
        if(grid::pieces[i].varied) ub::varyCounter(grid::pieces[i].guid,pos,dir);
    }
    using Init=unsigned(__thiscall*)(swim::Ptr,Pair*,Pair*,Pair*);
    return reinterpret_cast<Init>(0xae11d0)(replica,&pos,velocity,&dir);
}
enum class Query { Spawn,Move,Overlay };
template<Query query>
Pair* __fastcall counterTarget(swim::Ptr handler,void*,Pair* out) {
    using Target=Pair* (__thiscall*)(swim::Ptr,Pair*);
    Pair* result=reinterpret_cast<Target>(0xce1090)(handler,out);
    unsigned state=field<unsigned>(handler,0x6c);
    if(state!=1 && state!=3 && query!=Query::Overlay) return result;
    int i=pieceIndex(handler);
    if(i<0) return result;
#ifdef UB_FLEET
    if constexpr(query==Query::Move)
        orders::releaseOldDeck(i,reinterpret_cast<swim::Id>(handler+8));
#endif
    auto& seat=layout.seats[i];
    bool same=grid::dist(seat.native,*result)<16;
    if constexpr(query!=Query::Overlay) {
        int z=same ? seat.area : grid::locate(*result);
#ifdef UB_FLEET
        // Do not pull an in-flight waypoint into a sector. For an unrecognised
        // target, wait for two consecutive identical samples, then use the
        // position controller, never the nearest neighbouring sector.
        if constexpr(query==Query::Move) {
            if(active && z<0 && same && seat.seen+1==layout.pass && orders::state.mapSectors()) {
                int area=orders::state.location(reinterpret_cast<swim::Id>(handler+8));
                z=grid::arrival(*result,area);
                if(z>=0) {
                    same=false;
                    static unsigned rescued=0;
                    if(++rescued<=60)
                        api->log("UB distant arrival form %d zone %d at %.0f %.0f",i,z,result->x,result->y);
                }
            }
        }
#endif
        layout.note(i,z,*result);
        if(z>=0 && !same) {
            int moved=0;
            float scale=0;
            int n=layout.arrange(z,moved,scale,query==Query::Spawn || layout.added[z]);
            static unsigned logs=0;
            if((query==Query::Move || n>=16 || grid::pieces[i].kind>=grid::Ship) && ++logs<=75)
                api->log("UB %s zone %d pieces %d shifted %d spacing %.2f",
                    query==Query::Spawn?"start":"arrival",z,n,moved,scale);
        }
        if constexpr(query==Query::Spawn) {
            if(!same) stage.arrive(i,z);
            static unsigned starts=0,placed=0;
            ++starts;
            if(seat.seated) ++placed;
            if(starts%50==0 || starts==grid::openingSize || z<0)
                api->log("UB start %u placed %u last %d zone %d at %.0f %.0f",starts,placed,i,z,result->x,result->y);
        }
    } else if(!same) return result;
    if(seat.seated) {
        *result=seat.target;
        if constexpr(query!=Query::Spawn) if(grid::pieces[i].varied) {
            Pair dir{1,0};
            ub::varyCounter(grid::pieces[i].guid,*result,dir);
        }
    }
    return result;
}
void __cdecl updateCounters() {
    layout.begin();
    reinterpret_cast<void(__cdecl*)()>(0xce3110)();
    layout.finish([](int z,int n,int moved,float scale){
        static unsigned lines=0;
        if(++lines<=120)
            api->log("UB layout pass %u zone %d pieces %d shifted %d spacing %.2f",layout.pass,z,n,moved,scale);
    });
    stage.observe(layout);
    if(layout.pass==2 || layout.pass==60) {
        int seen=0,placed=0;
        for(auto& seat:layout.seats) {
            if(seat.seen==layout.pass) ++seen;
            if(seat.seated) ++placed;
        }
        api->log("UB layout pass %u stationary %d placed %d",layout.pass,seen,placed);
    }
}
// Only the strategic arrow colour pass. Keep HasTacticalZone, the link
// registrations and the tactical start lists intact for amphibious assaults.
namespace arrows {
constexpr unsigned native=0xd6a690;
using Tint=void (__thiscall*)(unsigned char*,unsigned,unsigned,const unsigned*);
void __fastcall tint(unsigned char* manager,unsigned char* link,unsigned from,unsigned to,
                     const unsigned* color) {
    static constexpr unsigned transparent=0; // same as the stock no-entrance branch
    if(ub::hideStrategicArrow(field<float>(manager,0x20),field<float>(manager,0x24),
                              field<const unsigned*>(link,0x24),field<unsigned>(link,0x28)))
        color=&transparent;
    reinterpret_cast<Tint>(native)(manager,from,to,color);
}
// ESI is the current 0x2c-byte adjacency record. Pass it as the spare
// fastcall argument, leaving ECX and the three original stack arguments in place.
__declspec(naked) void entry() {
    __asm {
        mov edx, esi
        jmp tint
    }
}
void install() {
    constexpr unsigned site=0x116c3c1;
    const unsigned char expected[]={0x8d,0x44,0x24,0x10,0x8b,0xcd,0x50,0xff,0x76,0x14,0x53,
                                    0xe8,0xca,0xe2,0xbf,0xff,0x8b,0x44,0x24,0x14,0x83,0xc6,0x2c};
    unsigned char actual[sizeof expected];
    if(api->read_mem(site-11,actual,sizeof actual)!=WRG_OK ||
       std::memcmp(actual,expected,sizeof expected)) {
        api->log("UB strategic arrows: incompatible layout");
        return;
    }
    unsigned char call[5]={0xe8};
    field<unsigned>(call,1)=reinterpret_cast<unsigned>(entry)-site-5;
    if(api->write_mem(site,call,sizeof call)==WRG_OK)
        api->log("UB air-only strategic arrows filtered");
}
}
// The strategic roster groups cards by purchase key, not by factory id.
// Retail iterates keys 0..9 in a sparse map. special_category supplies
// ANTIAIR and AIRBORNE as keys 11 and 12. Keep unused key 10 empty.
void installRoster() {
    constexpr unsigned loop=0x12db124;
    constexpr unsigned char expected[]={0x83,0xc0,0x10,0x41,0x89,0x4d,0x28,0x89,0x45,0x24,
        0x3d,0xa0,0,0,0,0x0f,0x85,0x17,0xee,0xff,0xff};
    unsigned char actual[sizeof expected]={};
    constexpr unsigned end=(12+1)*16;
    if(api->read_mem(loop,actual,sizeof actual)==WRG_OK &&
       !std::memcmp(actual,expected,sizeof actual) &&
       api->write_mem(loop+11,&end,sizeof end)==WRG_OK)
        api->log("UB strategic roster keys 0..12");
}
// Only the two calls in SpatialDB's per-object link resize routine.
// Objects may outlive a camera switch. Always free by origin, even
// during teardown, and leave all native links with the original pool.
ub::SpatialNodes<65536> spatialNodes;
SRWLOCK spatialLock=SRWLOCK_INIT;
volatile LONG spatialActive=0;
void* __cdecl newLink(unsigned size) {
    if(size==16 && InterlockedCompareExchange(&spatialActive,0,0)) {
        AcquireSRWLockExclusive(&spatialLock);
        void* p=spatialNodes.take();
        bool first=spatialNodes.created==1;
        ReleaseSRWLockExclusive(&spatialLock);
        if(first) api->log("UB strategic spatial links active");
        if(p) return p;
    }
    return reinterpret_cast<void*(__cdecl*)(unsigned)>(0x7e3740)(size);
}
void __cdecl deleteLink(void* p) {
    if(!spatialNodes.owns(p)) {
        reinterpret_cast<void(__cdecl*)(void*)>(0x7e3fc0)(p);
        return;
    }
    AcquireSRWLockExclusive(&spatialLock);
    bool released=spatialNodes.release(p);
    ReleaseSRWLockExclusive(&spatialLock);
    if(!released) api->log("UB duplicate spatial link retirement");
}
void installCounterPose() {
    struct Call {unsigned at,original,hook;};
    const Call sites[]={
        {0x7ed875,0x7e3740,reinterpret_cast<unsigned>(newLink)},
        {0x7ed8e9,0x7e3fc0,reinterpret_cast<unsigned>(deleteLink)},
#ifdef UB_FLEET
        {0x103adaa,0xfac120,reinterpret_cast<unsigned>(orders::orderSlot)},
        {0x106284a,0xfc1c40,reinterpret_cast<unsigned>(orders::objective)},
        {0x103c134,0xfb3200,reinterpret_cast<unsigned>(orders::update)},
        {0x9d0578,0x9d3590,reinterpret_cast<unsigned>(contact::notify)},
        {0xfb3411,0xfd8ce0,reinterpret_cast<unsigned>(orders::execute)},
#endif
        {0x9e4432,0xd5f8d0,reinterpret_cast<unsigned>(unity::take)},
        {0xc2ece9,0xafe8c0,reinterpret_cast<unsigned>(unity::lostBase)},
        {0xc2ed08,0xafed90,reinterpret_cast<unsigned>(unity::clearLink)},
        {0xcf0464,0xae11d0,reinterpret_cast<unsigned>(counterPose)},
        {0xcf03e1,0xce1090,reinterpret_cast<unsigned>(counterTarget<Query::Spawn>)},
        {0xce323f,0xce1090,reinterpret_cast<unsigned>(counterTarget<Query::Move>)},
        {0xce05a3,0xce1090,reinterpret_cast<unsigned>(counterTarget<Query::Overlay>)},
        {0xbdb1b3,0xce3110,reinterpret_cast<unsigned>(updateCounters)}
    };
    unsigned char old[sizeof sites/sizeof sites[0]][5]={};
    unsigned n=0;
    for(auto& s:sites) {
        auto p=old[n++];
        if(api->read_mem(s.at,p,5)!=WRG_OK || p[0]!=0xe8 ||
           field<unsigned>(p,1)+s.at+5!=s.original) return;
    }
    n=0;
    for(auto& s:sites) {
        unsigned char patch[5]={0xe8};
        field<unsigned>(patch,1)=s.hook-s.at-5;
        if(api->write_mem(s.at,patch,5)!=WRG_OK) {
            while(n) {--n;api->write_mem(sites[n].at,old[n],5);}
            return;
        }
        ++n;
    }
    api->log("UB counter layout loaded %d forms %d zones",grid::count,grid::zones);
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
        stage=grid::Stage{};
        // The opening briefing temporarily detaches the camera between the
        // 224 initial poses and the first order. Keep those visible seats.
        if(layout.pass) layout=grid::Layout{};
        resetSwim();
        unity::resetProtection();
#ifdef UB_FLEET
        orders::state=orders::State{};
#endif
        scoreFont(false);
        InterlockedExchange(&spatialActive,0);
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
            InterlockedExchange(&spatialActive,1);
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
    if(active==mover) stage.aim(v,dt);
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
    arrows::install();
    installRoster();
    casualties::install();
#ifdef UB_FLEET
    initial_cv::install();
    rebase::install();
#endif
    installCounterPose();
    ai_deploy::install();
    api->log("UB camera adapter loaded");
}
}
extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* host,WrgPlugin* self) {
    if (!host || !self || host->api_version!=0x10000) return WRG_ERR_VERSION;
    api=host;
    self->api_version=host->api_version;
    self->name="Unfinished business camera";
    self->version="1.4";
    briefingLocale();
    return host->on_event(event,nullptr);
}
