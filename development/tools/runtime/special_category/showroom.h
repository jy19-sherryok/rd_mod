// Camera and display coordinates are private to TShowRoomUnitSpawnManager.
// Neither the descriptor category nor the scene's two native markers change.
#include "showroom_fit.h"
namespace showroom {
struct DisplayUnit { std::array<unsigned char,16> id; unsigned extent; };
#include "showroom_units.h"
static Orbit orbit;
struct Selection { unsigned primary,comparison; bool paired; };
static Selection selected{};
static unsigned extent(const void* unit) {
    if(unit) for(const auto& entry:apronUnits)
        if(!std::memcmp(static_cast<const unsigned char*>(unit)+12,entry.id.data(),16))
            return entry.extent;
    return 0;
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
            float gap=(selected.primary+selected.comparison)*.25f+2200.f;
            p->y+=(second?-1:1)*(gap-1075.f);
        }
        api->log("showroom: apron %u %u",selected.primary,selected.comparison);
    }
    return p;
}
static Point* __cdecl primary(Point* p,unsigned boat) { return place(p,boat,false); }
static Point* __cdecl comparison(Point* p,unsigned boat) { return place(p,boat,true); }

static void __fastcall update(unsigned* state,void*,void* fake,void* unit,void* pin) {
    Selection next{extent(unit),extent(pin),unit && pin};
    // The native cache keys on descriptor pointer, not location. Invalidate
    // only its comparison keys when a retained card must change parking spot.
    if((outdoor(selected) || outdoor(next)) &&
       (selected.primary!=next.primary || selected.comparison!=next.comparison ||
        selected.paired!=next.paired)) {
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

static void __fastcall frame(unsigned char* mover,void*,float* view,const float* pose,const float* box) {
    using Frame=void (__thiscall*)(void*,float*,const float*,const float*);
    const auto original=at<Frame>(0x9559d0);
    if(!hangar(mover))return original(mover,view,pose,box);
    const float size=std::max(box[3]-box[0],box[4]-box[1]);
    const bool outside=outdoor(selected) && apron(pose[3],pose[7]);
    const bool inside=!outdoor(selected) && std::abs(pose[3]-2500948)<10000 &&
                      std::abs(pose[7]-1840820)<10000;
    if(!outside && !(inside && size>3200.f))return original(mover,view,pose,box);
    // Keep the sight line. The stock nearest-box test varies with yaw.
    const float radius=outside ? apronRadius(selected.primary+selected.comparison,selected.paired)
                               : hangarRadius(size);
    const float x=(outside?flat.x:pose[3])-view[7], y=(outside?flat.y:pose[7])-view[8];
    const float current=x*view[11]+y*view[12];
    const float horizontal=view[11]*view[11]+view[12]*view[12];
    Point shift{};
    if(outside) {
        if(!(horizontal>.1f && current>0.f))return;
        const float distance=current>radius+1.f ? current : radius;
        Point targetPos=orbit.position(aim,{view[11],view[12],view[13]},distance);
        shift={targetPos.x-view[7],targetPos.y-view[8],targetPos.z-view[9]};
        if(shift.x==0 && shift.y==0 && shift.z==0)return;
    } else {
        const float delta=correction(radius,current,horizontal);
        if(delta==0.f)return;
        shift={view[11]*delta,view[12]*delta,view[13]*delta};
    }
    using Get=void* (__thiscall*)(void*);
    using Move=void (__thiscall*)(void*,void*,const Point*);
    at<Move>(0x6f0360)(view,at<Get>(0x6e9d70)(mover),&shift);
}
static void __fastcall height(unsigned char* mover,void*,float* view) {
    if(hangar(mover) && outdoor(selected) && apron(view[7],view[8]))return;
    at<void (__thiscall*)(void*,float*)>(0x9558d0)(mover,view);
}
}
