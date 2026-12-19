#pragma once
#include "protocol.h"
#include "../smoke_self/native_unit.h"
#include "../weapon_targets/full_salvo.h"
#include <deque>
#include <algorithm>
#include <atomic>

namespace rd::mp {
using namespace rd::smoke::native;
using Selection=rd::salvo::Selection;
using Log=void (__cdecl*)(const char*,...);
inline Log log=nullptr;
inline Seen receipts;
inline std::atomic<unsigned> sequence{0};
inline unsigned next(){
    unsigned s=++sequence;
    return s?s:++sequence;
}
inline void reset(){sequence=0;receipts.seen.clear();}
inline bool valid_team(const void* team){
    return team && field<unsigned>(team)==kTeamVtable;
}
inline bool submit(const UnitPose& p,Action a){
    if(!p.unit || !is_local_team(p.team) || !global(0x201d318))return false;
    // B360F0 takes entity references (+1c), not simulation indices (+20).
    const unsigned ref=field<unsigned>(p.unit,0x1c);
    unsigned resolved=~0u;
    if(!ref||ref==~0u)return false;
    at<unsigned* (__cdecl*)(unsigned*,unsigned)>(0xb07460)(&resolved,ref);
    if(resolved!=p.entity)return false;
    auto cmd=encode(a);
    const Selection one{&ref,1},empty{};
    const Float3 zero{};
    using Send=void (__cdecl*)(const Selection*,const Selection*,const Float3*,const Float3*,const unsigned*,unsigned,const char*);
    at<Send>(0xb360f0)(&one,&empty,&zero,&zero,cmd.data(),1,nullptr);
    if(log)log("mp-send: serial=%u op=%u actor=%08x",a.serial,static_cast<unsigned>(a.op),ref);
    return true;
}
struct Edit {
    Action a;
    unsigned id=~0u;
    void* unit=nullptr;
    unsigned sent=~0u;
};
inline std::deque<Edit> outbox;
inline void board(const UnitPose& p){
    if(is_local_team(p.team))outbox.push_back({{Op::Board,next()},p.entity,p.unit});
}
// Called only on the simulation thread, under the manifest lock. Native
// selection resolution can fail if the reference died during command delay.
// Retry with the same serial. Never bind a boarding request to another hull.
inline void flush(unsigned tick,const UnitPose& anchor){
    if(outbox.empty())return;
    const Op head=outbox.front().a.op;
    for(auto& e:outbox){
        if(!can_send(head,e.a.op,&e==&outbox.front(),e.sent,tick))break;
        UnitPose p=anchor;
        if(e.unit && (!resolve_entity(e.id,p)||p.unit!=e.unit)){
            if(log)log("mp: cancel boarding serial=%u actor gone",e.a.serial);
            e.a.serial=0;
            break;
        }
        if(!submit(p,e.a))break;
        e.sent=tick;
    }
    outbox.erase(std::remove_if(outbox.begin(),outbox.end(),[](auto& e){return !e.a.serial;}),outbox.end());
}
} // namespace rd::mp
