// 131545 campaign ABI. The camera's lifetime brackets the UB strategic screen.
// Supply per-edge movement types, never mutate a shared descriptor or a link.
namespace swim {
using Byte = unsigned char;
using Ptr = Byte*;
using Id = const unsigned*;
struct Span { const unsigned* data; unsigned size; };
using Edge = bool (__cdecl*)(Span,unsigned,unsigned,unsigned);
using Path = bool (__cdecl*)(Span,unsigned,unsigned,unsigned,const Span*);
using Transitions = void (__cdecl*)(Id,Ptr);
using Allowed = bool (__cdecl*)(Id);
using GetModes = Span* (__cdecl*)(Span*,Id);
bool family(Ptr desc, char form) {
    return desc && !std::memcmp(desc+12,"UBM1",4) && desc[17]==form;
}
constexpr unsigned ground=1, fly=3;
unsigned pending=~0u;
ub::Ride ride=ub::Ride::none;
Ptr sector(unsigned id) {
    auto manager=*reinterpret_cast<Ptr*>(0x201eca0);
    return manager ? reinterpret_cast<Ptr(__thiscall*)(Ptr,unsigned)>(0x9cb460)(manager,id) : nullptr;
}
unsigned terrain(unsigned id) {
    Ptr s=sector(id);
    return s ? field<unsigned>(s,0x10c) : 0;
}
Ptr descriptor(Id id) {
    auto obj=reinterpret_cast<Ptr(__thiscall*)(Id)>(0xb006d0)(id);
    return obj ? field<Ptr>(obj,0x28) : nullptr;
}
Ptr airplane(Ptr ship) {
    if (!family(ship,'N') || ship[16]!='D' || !*reinterpret_cast<Ptr*>(0x203a8d0)) return nullptr;
    alignas(4) Byte id[16];
    std::memcpy(id,ship+12,16);
    id[5]='A';
    auto p=reinterpret_cast<Ptr(__cdecl*)(const Byte*,int)>(0xb59d70)(id,0);
    return p && !std::memcmp(p+12,id,16) ? p : nullptr;
}
bool swimmer(Span modes) {
    // Reserved for the UB amphibious vehicles.
    return active && ub::assaultModes(modes.data,modes.size);
}
bool __cdecl preview(Span modes,unsigned team,unsigned from,unsigned to) {
    // A ground flag on a coastal link is also used by assault vehicles.
    // An ordinary land pawn must embark first, even on a marked coast.
    if (active && ub::landOnly(modes.data,modes.size) && terrain(to)==2) return false;
    auto test=reinterpret_cast<Edge>(0xd77260);
    if (test(modes,team,from,to)) return true;
    if (!swimmer(modes)) return false;
    return ub::landing(terrain(from),terrain(to)) && test({&fly,1},team,from,to);
}
bool __cdecl move(Span modes,unsigned team,unsigned from,unsigned to,const Span* via) {
    if (active && ub::landOnly(modes.data,modes.size) &&
        ub::crossesWater(to,via ? via->data : nullptr,via ? via->size : 0,terrain)) return false;
    auto test=reinterpret_cast<Path>(0xd772a0);
    if (test(modes,team,from,to,via)) return true;
    if (!swimmer(modes) || !via || via->size>128) return false;
    unsigned a=from;
    for(unsigned i=0;i<=via->size;++i) {
        unsigned b=i==via->size ? to : via->data[i];
        if (!preview(modes,team,a,b)) return false;
        a=b;
    }
    return true;
}
Ptr controller(Id id,unsigned offset) {
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    if (!registry) return nullptr;
    auto index=field<unsigned>(registry,offset);
    auto c=reinterpret_cast<Ptr*>(0x2028324)[index];
    if (!c) return nullptr;
    struct Table {Ptr* data; unsigned count;} table{};
    using Read=void(__thiscall*)(Ptr,Table*,void*);
    field<Read>(field<Ptr>(c,0),0x3c)(c,&table,nullptr);
    unsigned n=*id&0xffff;
    return n<table.count && table.data ? table.data[n] : nullptr;
}
// The retail retreat loop tests the route, then rejects different terrain.
// Combine those two tests only. Keep the surrounding candidate filters and
// scoring, including the native empty-list result. Battle resolution may
// happen before the strategic camera is active again; identify the UB pawn.
bool __cdecl retreatEdge(Id id,unsigned to) {
    auto native=[&] { return reinterpret_cast<bool(__cdecl*)(Id,unsigned)>(0xd77050)(id,to); };
    auto pos=controller(id,0x54);
    if (!pos) return false;
    unsigned from=field<unsigned>(pos,0x3c);
    unsigned a=terrain(from), b=terrain(to);
    if (a==b) return native();
    auto motion=controller(id,0x120);
    if (!motion) return false;
    Span modes=field<Span>(motion,0x60);
    bool assault=ub::assaultModes(modes.data,modes.size) && pieceFor(id)>=0;
    return ub::retreat(a,b,assault,native,[&] {
        auto team=reinterpret_cast<unsigned(__cdecl*)(Id)>(0xd7b110)(id);
        return reinterpret_cast<Edge>(0xd77260)({&fly,1},team,from,to);
    });
}
struct Site {
    unsigned here,team;
    Ptr area;
    bool port,airport;
};
Site site(Id id) {
    auto pos=controller(id,0x54);
    if (!pos) return {};
    unsigned here=field<unsigned>(pos,0x3c);
    auto area=sector(here);
    if (!area) return {};
    auto team=reinterpret_cast<unsigned(__cdecl*)(Id)>(0xd7b110)(id);
    using Has=bool (__thiscall*)(Ptr,unsigned,unsigned);
    auto has=reinterpret_cast<Has>(0xd6db80);
    return {here,team,area,has(area,1,team),has(area,2,team)};
}
bool hasTransport(Id id) {
    if (!active || !family(descriptor(id),'B')) return false;
    return controller(id,0x160)!=nullptr;
}
template<class Add> bool destinations(Id id, Add add) {
    auto s=site(id);
    if (!s.area || terrain(s.here)!=1 || reinterpret_cast<bool(__cdecl*)(unsigned)>(0xd4c600)(s.here)) return false;
    auto result=field<Ptr>(field<Ptr>(controller(id,0x160),4),0x18);
    bool any=false;
    if (s.airport && (family(result,'A') || airplane(result)) && reinterpret_cast<bool(__cdecl*)(Span,unsigned,unsigned)>(0xd76f50)({&fly,1},s.team,s.here)) {
        add(s.here);
        any=true;
    }
    if (s.port && family(result,'N')) {
        auto list=field<const unsigned*>(s.area,0x9c);
        unsigned count=field<unsigned>(s.area,0x98)&0x7ffffff;
        for(unsigned i=0;i<count;++i) {
            unsigned to=list[2*i];
            if (ub::embark(s.here,to,1,terrain(to),true,false)!=ub::Ride::ship ||
                !reinterpret_cast<Edge>(0xd77260)({&fly,1},s.team,s.here,to) ||
                !reinterpret_cast<bool(__cdecl*)(Ptr,Ptr,Id)>(0xc53120)(s.area,sector(to),id)) continue;

            add(to);
            any=true;
        }
    }
    return any;
}
// Transformation creates the ship at the port and then submits a separate
// MOVE. Coastal links carry air and sometimes ground, but never naval.
// Only that ship may take the outbound leg. The caller still checks the
// unit's budget, origin, edge cost, command state and movement blockers.
struct MoveArgs {Span modes;unsigned team,from,to;const Span* via;};
bool __fastcall orderPath(Id id,const MoveArgs* a) {
    // Stock retreat orders also use MOVE. Only gate voluntary moves in
    // the AI dispatcher, never reject a battle result in path validation.
    if (move(a->modes,a->team,a->from,a->to,a->via)) return true;
    if (!active || !a->via || a->via->size || !family(descriptor(id),'N')) return false;
    auto s=site(id);
    if (s.here!=a->from || s.team!=a->team ||
        ub::embark(s.here,a->to,terrain(s.here),terrain(a->to),s.port,false)!=ub::Ride::ship) return false;
    return reinterpret_cast<Edge>(0xd77260)({&fly,1},s.team,s.here,a->to);
}
__declspec(naked) void orderMove() {
    __asm {
        lea ecx,[ebx+8]
        lea edx,[esp+4]
        jmp orderPath
    }
}
ub::Ride loaded(Id id) {
    if (!active) return ub::Ride::none;
    auto unit=descriptor(id);
    if (family(unit,'A')) return ub::Ride::plane;
    if (family(unit,'N')) return ub::Ride::ship;
    return ub::Ride::none;
}
// The result is amphibious, but native DISEMBARK must only offer land.
// Restrict the query itself as well as the final order.
Span* __cdecl returnModes(Span* out,Id id) {
    auto kind=loaded(id);
    if (kind==ub::Ride::none) return reinterpret_cast<GetModes>(0xc3d2d0)(out,id);
    auto pos=controller(id,0x54);
    unsigned type=pos ? terrain(field<unsigned>(pos,0x3c)) : 0;
    *out=(kind==ub::Ride::plane ? type==1 : type==2) ? Span{&ground,1} : Span{};
    return out;
}
bool __cdecl enabled(Id id) {
    if (holdOrder(id)) return false;
    if (!hasTransport(id)) return reinterpret_cast<Allowed>(0xc70360)(id);
    return destinations(id,[](unsigned){});
}
void __cdecl targets(Id id,Ptr list) {
    if (!hasTransport(id)) return reinterpret_cast<Transitions>(0xc67830)(id,list);
    destinations(id,[list](unsigned to) {
        reinterpret_cast<void(__thiscall*)(Ptr,Id)>(0x74f5f0)(list,&to);
    });
}
// The native validation builds its by-value Span in the two following
// stack slots. Read its team and endpoints without changing the order.
Span* validate(Span* out,Id id,unsigned from,unsigned to) {
    auto original=reinterpret_cast<GetModes>(0xc3d2d0);
    if (holdOrder(id)) { *out={}; return out; }
    auto transport=loaded(id);
    if (transport!=ub::Ride::none) {
        *out=ub::unload(transport,from,to,terrain(from),terrain(to)) ? Span{&ground,1} : Span{};
        return out;
    }
    if (!hasTransport(id)) return original(out,id);
    bool ok=false;
    destinations(id,[&](unsigned value){if(value==to) ok=true;});
    auto s=site(id);
    auto kind=ok && from==s.here ? ub::embark(from,to,terrain(from),terrain(to),s.port,s.airport) : ub::Ride::none;
    if (kind!=ub::Ride::none) {
        pending=*id;
        ride=kind;
        *out={&fly,1};
    } else *out={};
    return out;
}
Span* __cdecl local(Span* out,Id id,Span,unsigned,unsigned from) {
    return validate(out,id,from,from);
}
Span* __cdecl adjacent(Span* out,Id id,Span,unsigned,unsigned from,unsigned to) {
    return validate(out,id,from,to);
}
Ptr __cdecl result(Ptr transform,Id id) {
    auto normal=field<Ptr>(transform,0x18);
    if (active && family(normal,'N') && normal[16]=='D' && *id==pending) {
        pending=~0u;
        if (ride!=ub::Ride::plane) return normal;
        if (auto plane=airplane(normal)) return plane;
    }
    return normal;
}
__declspec(naked) void choose() {
    __asm {
        push ecx
        push edx
        push dword ptr [ebp+8]
        push eax
        call result
        add esp,8
        pop edx
        pop ecx
        mov [ebp-10h],eax
        ret
    }
}
// PreservePA in 131545 calls a full refill. At this call the transform
// event still identifies the source, including a pawn in the retiring table.
// Apply the delta through the native publisher before the order budget is rebuilt.
void __fastcall carry(Ptr dest,Ptr event) {
    auto refill=reinterpret_cast<void(__thiscall*)(Ptr)>(0xa8ddf0);
    auto target=field<Ptr>(event,0x14);
    if (!active || !target || std::memcmp(target+12,"UBM1",4)) return refill(dest);
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    auto c=reinterpret_cast<Ptr*>(0x2028324)[field<unsigned>(registry,0x3c)];
    struct Table {Ptr* data; unsigned count;} live{},retiring{};
    using Read=void(__thiscall*)(Ptr,Table*,Table*);
    field<Read>(field<Ptr>(c,0),0x40)(c,&live,&retiring);
    unsigned id=field<unsigned>(event,8), index=id&0xffff;
    unsigned left=0;
    for (auto t : {live,retiring}) {
        auto p=t.data && index<t.count ? t.data[index] : nullptr;
        if (p && field<unsigned>(p,8)==id) {
            left=field<unsigned>(p,0x14);
            break;
        }
    }
    int delta=ub::carryDelta(left,field<unsigned>(dest,0x14),field<unsigned>(field<Ptr>(dest,4),0x24));
    reinterpret_cast<void(__thiscall*)(Ptr,int)>(0xa8a610)(dest,delta);
    api->log("UB transform AP %u -> %u",left,field<unsigned>(dest,0x14));
}
__declspec(naked) void inheritAP() {
    __asm {
        mov edx,[ebp+50h]
        jmp carry
    }
}
// The path preview uses LinkCost, but the direct MOVE event ordinarily
// charges one flat APCostMove. Only weight a direct land-to-land order.
unsigned __fastcall price(Ptr order,Ptr spec) {
    unsigned base=field<unsigned>(spec,0x24);
    if (!active || field<unsigned>(order,0x4c) || field<unsigned>(order,0x28)) return base;
    unsigned a=field<unsigned>(order,0x1c), b=field<unsigned>(order,0x20);
    if (terrain(a)!=1 || terrain(b)!=1) return base;
    unsigned cost=0;
    auto manager=*reinterpret_cast<Ptr*>(0x201eca0);
    using Cost=bool(__thiscall*)(Ptr,unsigned,unsigned,unsigned*);
    if (!reinterpret_cast<Cost>(0xb6ad90)(manager,a,b,&cost)) return base;
    return ub::groundCost(base,cost);
}
__declspec(naked) void directCost() {
    __asm {
        mov edx,[ebp-14h]
        mov ecx,ebx
        jmp price
    }
}
} // namespace swim
void resetSwim() {swim::pending=~0u;swim::ride=ub::Ride::none;}
void installSwim() {
    using namespace swim;
    struct Call {unsigned at, original; unsigned hook;};
    const Call sites[]={
        {0xc57e61,0xd77260,reinterpret_cast<unsigned>(preview)},
        {0x1038d3a,0xd77260,reinterpret_cast<unsigned>(preview)},
        {0xd7714d,0xd772a0,reinterpret_cast<unsigned>(move)},
        {0xd40f0c,0xd77050,reinterpret_cast<unsigned>(retreatEdge)},
        {0xd40f16,0,0xd41044}, // success resumes at the original team restriction
        {0xd7722a,0xd772a0,reinterpret_cast<unsigned>(move)},
        {0xc3e210,0xd772a0,reinterpret_cast<unsigned>(orderMove)},
        {0xc39bf6,0xc70360,reinterpret_cast<unsigned>(enabled)},
        {0xd4e934,0xc70360,reinterpret_cast<unsigned>(enabled)},
        {0x135d3c4,0xc67830,reinterpret_cast<unsigned>(targets)},
        {0xc67912,0xc3d2d0,reinterpret_cast<unsigned>(returnModes)},
        {0xc3e47a,0xc3d2d0,reinterpret_cast<unsigned>(adjacent)},
        {0xc3e49a,0xc3d2d0,reinterpret_cast<unsigned>(local)},
        {0xc74eae,0xa8ddf0,reinterpret_cast<unsigned>(inheritAP)},
        {0xd6000e,0,reinterpret_cast<unsigned>(directCost)},
        {0xd4f108,0,reinterpret_cast<unsigned>(choose)}
    };
    Byte old[sizeof sites/sizeof sites[0]][6]={};
    unsigned n=0;
    for(auto& s:sites) {
        auto p=old[n++];
        if (api->read_mem(s.at,p,6)!=WRG_OK) return;
        if (s.at==0xd40f16) {
            Byte gate[21];
            if (api->read_mem(0xd40fa4,gate,sizeof gate)!=WRG_OK ||
                std::memcmp(gate,"\x8b\x4d\xec\x8b\x86\x0c\x01\x00\x00\x3b\x81\x0c\x01\x00\x00\x0f\x84\x8b\x00\x00\x00",21) ||
                std::memcmp(p,"\x0f\x85\x88\x00\x00\x00",6)) return;
        } else if (s.original) {
            if (p[0]!=0xe8 || field<unsigned>(p,1)+s.at+5!=s.original) return;
        } else if (std::memcmp(p,s.at==0xd6000e ? "\x8b\x45\xec\x8b\x40\x24" : "\x8b\x40\x18\x89\x45\xf0",6)) return;
    }
    n=0;
    for(auto& s:sites) {
        Byte patch[6]={0xe8,0,0,0,0,0x90};
        field<unsigned>(patch,1)=s.hook-s.at-5;
        if (s.at==0xd40f16) {
            patch[0]=0x0f; patch[1]=0x85;
            field<unsigned>(patch,2)=s.hook-s.at-6;
        }
        if (api->write_mem(s.at,patch,s.original?5:6)!=WRG_OK) {
            while(n) {--n;api->write_mem(sites[n].at,old[n],sites[n].original?5:6);}
            return;
        }
        ++n;
    }
    api->log("UB amphibious orders loaded");
}
