#pragma once
#include "spatial.h"
#include "../smoke_self/native_unit.h"
namespace rd::spatial {
using namespace rd::smoke::native;
static_assert(sizeof(Row)==16);
inline void (__cdecl* report)(const char*,...)=nullptr;
inline void note(const char* action,unsigned count){
    if(report)report("mp-geo: %s count=%u",action,count);
}
// B559B3 is the Position module's unregister call. AB2990 normally uses
// the current XY. If it differs from the registered XY, use the real row
// and its cell boundary, with the same vector erase as AB2A92.
inline void __fastcall unregister_position(void* db,void*,void* position){
    auto* rows=field<Row*>(db,0x5c);
    const unsigned n=field<unsigned>(db,0x60),cells=field<unsigned>(db,0x2c);
    auto* offsets=field<unsigned*>(db,0x70);
    const unsigned id=field<unsigned>(position,8);
    const bool owned=id<0x200000u && at<void* (__thiscall*)(const unsigned*)>(0xb006d0)(&id);
    if(rows && n && n<=0x100000 && cells && cells<=0x1000000 && offsets &&
       cells==static_cast<unsigned long long>(field<unsigned>(db,0x24))*field<unsigned>(db,0x28)){
        const unsigned i=find(rows,n,position);
        if(i<n && (!owned || rows[i].x!=field<float>(position,0x30) || rows[i].y!=field<float>(position,0x34))){
            if(erase_registered(offsets,cells,n,i,[&](unsigned index){
                void* next=nullptr;
                using Erase=void* (__thiscall*)(void*,void**,unsigned);
                at<Erase>(0xab4f70)(static_cast<unsigned char*>(db)+0x5c,&next,index);
                return field<unsigned>(db,0x60)==n-1;
            })){
                note("removed-at-registered-cell",1);
                return;
            }
        }
    }
    if(owned)at<void (__thiscall*)(void*,void*)>(0xab2990)(db,position);
    else note("unregistered-owner",1);
}
// A released pointer can still occur in a snapshot copied earlier in
// this step. Validate the world-0 module slot as well as the entity slot.
inline bool current(void* position){
    if(!position)return false;
    unsigned id;
    __try {
        id=field<unsigned>(position,8);
    } __except(GetExceptionCode()==EXCEPTION_ACCESS_VIOLATION?
               EXCEPTION_EXECUTE_HANDLER:EXCEPTION_CONTINUE_SEARCH){return false;}
    if(id>0xffffu)return false;
    using Get=void* (__cdecl*)(const unsigned*);
    return at<Get>(0xb996e0)(&id) && at<Get>(0xb9c4b0)(&id)==position;
}
inline bool __cdecl visible(const unsigned* id){
    if(!id || !current(reinterpret_cast<void*>(reinterpret_cast<std::uintptr_t>(id)-8))){
        note("skip-visibility",1);return false;
    }
    return at<bool (__cdecl*)(const unsigned*)>(0xb99710)(id);
}
inline void __fastcall nearby(void* db,void*,const void* center,float radius,void* result){
    using Query=void (__thiscall*)(void*,const void*,float,void*);
    at<Query>(0xab0020)(db,center,radius,result);
    auto** rows=field<void**>(result,0x108);
    const auto n=field<unsigned>(result,0x10c);
    if(!rows || !n)return;
    const auto kept=compact(rows,n,current);
    if(kept!=n){
        std::memcpy(static_cast<unsigned char*>(result)+0x10c,&kept,4);
        note("skip-nearby",n-kept);
    }
}
}
