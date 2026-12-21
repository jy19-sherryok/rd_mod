// Camera and display coordinates are private to TShowRoomUnitSpawnManager.
// Neither the descriptor category nor the scene's two native markers change.
#include "showroom_fit.h"
namespace showroom {
#include "showroom_units.h"
#include "showroom_ships.h"
static Orbit orbit;
static Selection selected{};
static const DisplayUnit* hull=nullptr;
template<size_t N>
static const DisplayUnit* lookup(const void* unit,const std::array<DisplayUnit,N>& registry) {
    if(unit) for(const auto& entry:registry)
        if(!std::memcmp(static_cast<const unsigned char*>(unit)+12,entry.id.data(),16))
            return &entry;
    return nullptr;
}
static bool outdoor(const Selection& p) { return p.primary || p.comparison; }
// Lift the whole display, keeping tyre-to-runway clearance independent of
// terrain depth precision. The camera uses one fixed aim height for all spans.
static constexpr Point flat{2210000,1659500,50542.921875f+160.f};
static constexpr Point aim{flat.x,flat.y,flat.z+585.f};
static bool onMap(const Point& p) {
    return std::abs(p.x-2500948.25f)<4 && std::abs(p.y-1840820.125f)<4;
}
static Point* place(Point* p, unsigned boat, bool second) {
    using Marker=Point* (__cdecl*)(Point*,unsigned);
    at<Marker>(0xd07ea0)(p,boat);
    if(!boat && outdoor(selected) && onMap(*p)) {
        *p=flat;
        // The stock comparison adds/subtracts 1075 units after this call.
        if(selected.paired) {
            float gap=selected.offset();
            p->y+=(second?-1:1)*(gap-1075.f);
        }
        api->log("showroom: apron %u %u",Selection::span(selected.primary),Selection::span(selected.comparison));
    }
    return p;
}
static Point* __cdecl primary(Point* p,unsigned boat) { return place(p,boat,false); }
static Point* __cdecl comparison(Point* p,unsigned boat) { return place(p,boat,true); }

static void __fastcall update(unsigned* state,void*,void* fake,void* unit,void* pin) {
    Selection next{lookup(unit,apronUnits),lookup(pin,apronUnits),unit && pin};
    hull=lookup(unit,shipUnits);
    // The native cache keys on descriptor pointer, not location. Invalidate
    // only its comparison keys when a retained card must change parking spot.
    if((outdoor(selected) || outdoor(next)) &&
       (selected.total()!=next.total() || selected.paired!=next.paired ||
        outdoor(selected)!=outdoor(next))) {
        if(unit)state[4]=0;
        if(pin)state[5]=0;
    }
    if(!outdoor(next))orbit.reset();
    selected=next;
    using Update=void (__thiscall*)(void*,void*,void*,void*);
    at<Update>(0xd06830)(state,fake,unit,pin);
}

static bool hangar(const unsigned char* mover) {
    // NDF basecamera uses 1000 for combat tracking and 5000 for ships.
    return *reinterpret_cast<const float*>(mover+0x18c)==2000.f;
}
static bool apron(float x,float y) {
    return std::abs(x-flat.x)<30000 && std::abs(y-flat.y)<30000;
}

// The primary tracking target is the persistent showroom marker. Relocate
// only the per-frame matrix, never the world object or a unit's own transform.
static void __fastcall target(void* object,const unsigned char* mover,float* pose,float* bounds,void* a,void* b) {
    using Read=void (__thiscall*)(void*,float*,float*,void*,void*);
    (*reinterpret_cast<Read**>(object))[1](object,pose,bounds,a,b);
    if(!hangar(mover))return;
    if(outdoor(selected) && onMap({pose[3],pose[7],pose[11]})) {
        pose[3]=aim.x;
        pose[7]=aim.y;
        pose[11]=aim.z;
    }
}
__declspec(naked) static void targetBridge() {
    // Preserve the displaced store relative to the caller's stack pointer.
    __asm {
        movss dword ptr [esp+60h],xmm0
        mov edx,esi
        jmp target
    }
}

static bool harbor(const unsigned char* mover) {
    return *reinterpret_cast<const float*>(mover+0x18c)==5000.f;
}
static Point eyeOf(const float* view) { return {view[7],view[8],view[9]}; }
static void moveEye(unsigned char* mover,float* view,Point pos) {
    const Point eye=eyeOf(view);
    const Point shift{pos.x-eye.x,pos.y-eye.y,pos.z-eye.z};
    if(shift.x==0 && shift.y==0 && shift.z==0)return;
    using Get=void* (__thiscall*)(void*);
    using Move=void (__thiscall*)(void*,void*,const Point*);
    at<Move>(0x6f0360)(view,at<Get>(0x6e9d70)(mover),&shift);
}
static Point shipCenter{};
static bool trackedShip=false;
static void __fastcall frame(unsigned char* mover,void*,float* view,const float* pose,const float* box) {
    using Frame=void (__thiscall*)(void*,float*,const float*,const float*);
    const auto original=at<Frame>(0x9559d0);
    if(hull && harbor(mover) && std::abs(pose[3]-791936.9f)<4 &&
       std::abs(pose[7]-896697.8f)<4 && box[3]-box[0]>1) {
        shipCenter={pose[3],pose[7],pose[11]};
        trackedShip=true;
        return original(mover,view,pose,hull->body);
    }
    if(!hangar(mover) || !outdoor(selected) || !apron(pose[3],pose[7]))
        return original(mover,view,pose,box);
    original(mover,view,pose,selected.bounds(pose[7]-flat.y,box));
    const Point eye{view[7],view[8],view[9]}, forward{view[11],view[12],view[13]};
    const Point pos=orbit.stabilize(aim,eye,forward,selected.clearance(forward));
    moveEye(mover,view,pos);
}
// Both the hull and a zero-size marker are tracked. Apply the visual
// correction once after both, never feed the fitted distance back into zoom.
static unsigned __fastcall navalCamera(unsigned char* mover,void*,float* view,void* input,float dt,unsigned last) {
    using Tick=unsigned (__thiscall*)(void*,float*,void*,float,unsigned);
    const auto original=at<Tick>(0x957560);
    if(!harbor(mover))return original(mover,view,input,dt,last);
    static const void* owner=nullptr;
    static Point nativeEye{},rendered{};
    const auto previous=eyeOf(view);
    if(owner==mover && std::abs(previous.x-rendered.x)<.5f &&
       std::abs(previous.y-rendered.y)<.5f && std::abs(previous.z-rendered.z)<.5f)
        moveEye(mover,view,nativeEye);
    owner=nullptr;
    trackedShip=false;
    const unsigned result=original(mover,view,input,dt,last);
    if(trackedShip && hull) {
        nativeEye=eyeOf(view);
        moveEye(mover,view,fitShip(*hull,shipCenter,nativeEye,{view[11],view[12],view[13]}));
        rendered=eyeOf(view);
        owner=mover;
    }
    return result;
}
static void __fastcall height(unsigned char* mover,void*,float* view) {
    // Do not apply the indoor hangar ceiling over the runway.
    if(hangar(mover) && outdoor(selected) && apron(view[7],view[8]))return;
    at<void (__thiscall*)(void*,float*)>(0x9558d0)(mover,view);
}
}
