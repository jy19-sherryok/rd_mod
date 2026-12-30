// Single-player UB, 131545. Issue orders only on the blue computer queue.
namespace orders {
using namespace ub::ops;
using swim::Ptr;
using swim::Id;
// The three Assignment readers (C31250/C31450/C31560) restore the previous
// home even with AutoAssignmentOnSpawn disabled. Clear only the obsolete
// link on the simulation thread. A new campaign starts with no such link.
void releaseOldDeck(int i,Id id) {
    if(!active || !unitySector[0] || missions[i].mode!=HeloWing || *id==~0u) return;
    auto a=swim::controller(id,0x20);
    if(!a || field<unsigned>(a,0)!=0x19b06c4 || field<unsigned>(a,8)!=*id) return;
    unsigned home=field<unsigned>(a,0x14);
    if(home==~0u) return;
    auto module=field<Ptr>(a,4);
    if(!module || module[0x18] || module[0x19] || field<unsigned>(module,0x24)) return;
    int parent=pieceFor(&home);
    if(!oldHelicopterHome(i,parent)) return;
    // C27630 initializes these flags, C2EA81 processes the pending spawn.
    a[0x10]=a[0x11]=a[0x12]=0;
    reinterpret_cast<void(__thiscall*)(Ptr)>(0xafed90)(a+0x14);
    api->log("UB released legacy helicopter %x form %d deck %x form %d",*id,i,home,parent);
}
// Old saves have nulls where anonymous TBattleGroupTargetDescriptors used
// to be. Identify the owning controller by the address of the missing slot.
// Never insert synthetic objects into the game's persistent reference lists.
const SavedOrder* identifyOrder(Ptr slot,unsigned& pawn) {
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    if(!registry) return nullptr;
    auto c=reinterpret_cast<Ptr*>(0x2028324)[field<unsigned>(registry,0x194)];
    if(!c) return nullptr;
    struct Table {Ptr* data; unsigned count;} tables[2]{};
    using Read=void(__thiscall*)(Ptr,Table*,Table*);
    field<Read>(field<Ptr>(c,0),0x3c)(c,tables,tables+1);
    for(auto table:tables) {
        if(!table.data || table.count>65536) continue;
        for(unsigned j=0;j<table.count;++j) {
            Ptr row=table.data[j];
            if(!row || field<unsigned>(row,0x20)!=1) continue;
            Ptr list=field<Ptr>(row,0x1c);
            if(!list) continue;
            unsigned size=field<unsigned>(list,12);
            unsigned offset=reinterpret_cast<unsigned>(slot)-field<unsigned>(list,8);
            if(offset%4 || offset/4>=size || size>256) continue;
            unsigned id=field<unsigned>(row,8);
            if((id&65535)!=j) return nullptr;
            pawn=id;
            return recoverOrder(pieceFor(&id),int(offset/4),int(size));
        }
    }
    return nullptr;
}
Ptr __fastcall readOrder(Ptr out,Ptr slot,Ptr target,Ptr areas,unsigned flag) {
    auto read=reinterpret_cast<Ptr(__thiscall*)(Ptr,Ptr,Ptr,unsigned)>(0xfac120);
    if(target || !active || !grid::unitySector[0]) return read(out,target,areas,flag);
    unsigned pawn=~0u;
    const auto* o=identifyOrder(slot,pawn);
    // The stock reader copies only the sector name or the leader descriptor.
    // An unmatched legacy slot resolves to an empty native order.
    alignas(4) unsigned char temp[20]{};
    auto key=reinterpret_cast<unsigned*>(temp+12);
    reinterpret_cast<void(__thiscall*)(unsigned*,const char*)>(0x4e6b00)(
        key,o && o->zone>=0 ? mapAreas[o->zone].key : "");
    if(o && o->leader>=0 && *reinterpret_cast<Ptr*>(0x203a8d0))
        field<Ptr>(temp,16)=reinterpret_cast<Ptr(__cdecl*)(const unsigned char*,int)>(0xb59d70)(
            pieces[o->leader].guid,0);
    Ptr result=read(out,temp,areas,flag);
    reinterpret_cast<void(__thiscall*)(unsigned*)>(0x4f9270)(key);
    static unsigned restored=0;
    if(++restored<=4 || restored%50==0 || !field<unsigned>(out,0))
        api->log("UB legacy objective %u form %d type %u",restored,o?o->form:-1,field<unsigned>(out,0));
    return result;
}
// Retail 131545 passes *esi at this one call site. Preserve the address
// in the unused fastcall argument so duplicate null entries stay distinct.
__declspec(naked) void orderSlot() {
    __asm {
        mov edx,esi
        jmp readOrder
    }
}
// Sector lookup is also needed before the first AI turn, for distant arrivals.
// It must not activate AI planning, orders or rest timers.
struct SectorIndex {
    unsigned number[zones]{};
    bool indexed=false;
    int index(unsigned key) const {
        for(int z=0;z<zones;++z) if(number[z]==key) return z;
        return -1;
    }
    int location(Id id) const {
        if(*id==~0u || !reinterpret_cast<unity::Object>(0xb006d0)(id)) return -1;
        auto pos=swim::controller(id,0x54);
        return pos ? index(field<unsigned>(pos,0x3c)) : -1;
    }
    bool mapSectors() {
        if(indexed) return true;
        auto manager=*reinterpret_cast<Ptr*>(0x201eca0);
        if(!manager) return false;
        for(int z=0;z<zones;++z) {
            unsigned name=0;
            reinterpret_cast<void(__thiscall*)(unsigned*,const char*)>(0x4e6b00)(&name,mapAreas[z].key);
            auto area=reinterpret_cast<Ptr(__thiscall*)(Ptr,unsigned*)>(0xb6da10)(manager,&name);
            reinterpret_cast<void(__thiscall*)(unsigned*)>(0x4f9270)(&name);
            if(!area || swim::sector(field<unsigned>(area,8))!=area) return false;
            number[z]=field<unsigned>(area,8);
        }
        indexed=true;
        return true;
    }
};
struct State : SectorIndex {
    Graph air{},sea{};
    unsigned day=~0u;
    Task tasks[count]{};
    Shipping shipping;
    Rest rest[count]{};
    bool ready=false,captured=false,waspSeen=false,guam=false;
    int polls=0;
    bool init() {
        auto local=*reinterpret_cast<Ptr*>(0x201d318);
        if(!local) return false;
        unsigned team=field<unsigned>(local,0x24);
        if(!reinterpret_cast<unity::Object>(0xb006d0)(&team) ||
            reinterpret_cast<unity::Side>(0xd7bbf0)(&team)!=1 || !mapSectors()) return false;
        air.build(false);
        sea.build(true);
        ready=true;
        return true;
    }
    bool base(int z) const {
        if(!mapAreas[z].airport) return false;
        Ptr area=swim::sector(number[z]);
        return area && reinterpret_cast<unsigned(__thiscall*)(Ptr)>(0xd63f80)(area)==0 &&
            reinterpret_cast<bool(__thiscall*)(Ptr,unsigned,unsigned)>(0xd6db80)(area,2,0);
    }
    bool survey(Situation& board) {
        struct Table { Ptr* data; unsigned count; } table{};
        auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
        if(!registry) return false;
        auto c=reinterpret_cast<Ptr*>(0x2028324)[field<unsigned>(registry,0x48)];
        if(!c) return false;
        using Read=void(__thiscall*)(Ptr,Table*,void*);
        field<Read>(field<Ptr>(c,0),0x3c)(c,&table,nullptr);
        if(!table.data || table.count>65536) return false;
        for(auto& t:tasks) t=Task{};
        for(unsigned j=0;j<table.count;++j) {
            if(!table.data[j]) continue;
            unsigned id=field<unsigned>(table.data[j],8);
            if((id&65535)!=j) continue;
            int z=location(&id);
            if(z<0) continue;
            int i=pieceFor(&id);
            if(i<0) continue;
            auto& m=missions[i];
            auto& t=tasks[i];
            auto side=reinterpret_cast<unity::Side>(0xd7b110)(&id);
            t.id=id;
            t.position=z;
            t.blue=side==0;
            if(t.blue && (escorts[i].owner>=0 || escorts[i].standby || station(i)!=Unassigned)) {
                auto ap=swim::controller(&id,0x3c);
                if(ap) t.ap=field<int>(ap,0x14);
            }
            if(m.plane) continue; // Overflight is neither a garrison nor a land/sea contest.
            auto& a=board.zone[z];
            if(t.blue) {
                a.friendly=true;
                a.rank=std::max(a.rank,m.rank);
                a.convoy|=m.convoy;
            } else if(side==1) {
                a.enemy=true;
                a.hull|=m.hull;
            }
        }
        for(int z=0;z<zones;++z) {
            Ptr area=swim::sector(number[z]);
            if(!area) return false;
            if(onIsland[z] && reinterpret_cast<unsigned(__thiscall*)(Ptr)>(0xd63f80)(area)==1)
                captured=true;
            auto& a=board.zone[z];
            a.airport=a.friendly && base(z);
            for(int k=0;k<zones;++k) if(board.zone[k].enemy)
                a.front=std::min(a.front,air.distance[k][z]);
        }
        return true;
    }
    // FB3200 walks 1c-byte orders. FB33BB resolves slot zero through the
    // world's pawn table; FD8DDB passes +14 as the destination sector.
    // Read only the first MOVE. Unscripted purchases retain their AI target.
    void destinations(Ptr queue) {
        Ptr root=*reinterpret_cast<Ptr*>(0x2026bc0);
        Ptr manager=root ? field<Ptr>(root,0x2c) : nullptr;
        Ptr world=manager ? field<Ptr>(manager,4) : nullptr;
        Ptr types=*reinterpret_cast<Ptr*>(0x203af20);
        auto ids=world ? field<Id>(world,0x7c) : nullptr;
        auto actions=field<Ptr>(queue,8);
        unsigned size=field<unsigned>(queue,0xc);
        if(!types || !ids || !actions || size>65536) return;
        for(unsigned j=0;j<size;++j) {
            Ptr order=actions+j*0x1c;
            unsigned slot=field<unsigned>(order,0);
            if(field<unsigned>(order,12)!=0 || field<unsigned>(order,8)!=field<unsigned>(types,0x90) ||
               slot>=field<unsigned>(world,0x80) || ids[slot]==~0u) continue;
            int i=pieceFor(ids+slot);
            if(i>=0 && escorts[i].owner>=0 && tasks[i].id==ids[slot] && tasks[i].request<0)
                tasks[i].request=index(field<unsigned>(order,0x14));
        }
    }
    bool protectedAt(int ship,int z) const {
        if(ship<0 || z<0 || !tasks[ship].blue || !tasks[ship].assigned) return false;
        const auto& guard=tasks[ship];
        if(location(&guard.id)!=z || pieceFor(&guard.id)!=ship || unity::player(&guard.id)) return false;
        for(int j=0;j<count;++j) {
            const auto& other=tasks[j];
            if(!other.blue && other.id!=~0u && !missions[j].plane && location(&other.id)==z) return false;
        }
        return true;
    }
    // Embarkation or a purchase can create a new _Ship between two orders.
    // Join a compatible leg, or call an idle ship. Never retask an escort
    // already committed to a different sector on this turn.
    void embark(int i,Id pawn,int to) {
        int from=location(pawn);
        auto points=swim::controller(pawn,0x3c);
        if(from<0 || !points || mapAreas[to].blocked) return;
        auto& t=tasks[i];
        if(t.id!=*pawn) t=Task{};
        t.id=*pawn;
        t.position=from;
        t.blue=true;
        t.request=to;
        t.ap=field<int>(points,0x14);
        if(t.ap<missions[i].cost || (mapAreas[from].water ? sea.distance[from][to]!=1 : !coast(from,to))) return;
        auto& memory=shipping.memory[escorts[i].owner];
        memory.embark(escorts[i].lane,from,to,day,sea);
        int idle=-1;
        for(int j=0;j<count;++j) {
            auto& g=tasks[j];
            if(!g.blue || (station(j)==Unassigned && !escorts[j].standby)) continue;
            int z=location(&g.id);
            if(z<0) continue;
            if(g.assigned) {
                int dest=g.expected>=0 ? g.expected : g.choice.target>=0 ? g.choice.target : z;
                if(dest!=to) continue;
                t.guard=j;
                break;
            }
            if(g.expected<0 && (station(j)==memory.lane || (idle<0 && escorts[j].standby))) idle=j;
        }
        if(t.guard<0 && idle>=0) {
            auto& g=tasks[idle];
            int here=location(&g.id);
            int goal=here==from || here==to || !mapAreas[from].water ? to : from;
            g.choice={here==goal ? -1 : goal};
            g.assigned=true;
            t.guard=idle;
        }
        if(t.guard>=0 && escorts[i].ship) t.choice={to};
        api->log("UB embark day %u form %d at %d target %d escort %d",day,i,from,to,t.guard);
    }
    void plan(unsigned turn,Ptr queue) {
        if(!ready && !init()) return;
        Situation board;
        if(!survey(board)) return;
        day=turn;
        polls=0;
        destinations(queue);
        // After a load, the early carrier or a convoy already under way
        // proves intervention happened. The Day 7 fallback alone does not.
        for(int i=0;i<count;++i) if(tasks[i].blue && (captured ||
            (station(i)==Northern && turn<7) ||
            (escorts[i].ship && (status[i]&Intervention) && mapAreas[tasks[i].position].water &&
             tasks[i].position!=landmarks[JapanSea]))) stage.landed=true;
        int planned=0,relocate=0;
        for(int i=0;i<count;++i) {
            auto& t=tasks[i];
            auto& m=missions[i];
            if(!t.blue) continue;
            rest[i].wait(m.rest,t.position,day);
            if(escorts[i].owner>=0)
                t.held=stage.hold(status[i],t.position) || rest[i].wait(m.rest,t.position,day);
            if(!takesOrdersFromPlugin(m.mode)) continue;
            if(m.mode==Wasp && !waspSeen) {
                guam=t.position==landmarks[GuamSea] || t.position==landmarks[Guam];
                waspSeen=true;
            }
            if(m.mode==Wing || m.mode==DeckWing) {
                Ptr ap=swim::controller(&t.id,0x3c),order=swim::controller(&t.id,0x12c);
                if(!ap || !order || !field<Ptr>(order,4)) continue;
                int leader=m.leader>=0 && tasks[m.leader].blue ? tasks[m.leader].position : -1;
                Ptr assignment=swim::controller(&t.id,0x20);
                int home=assignment ? location(&field<unsigned>(assignment,0x14)) : -1;
                if(m.mode==DeckWing) home=leader;
                if(home<0) home=t.position;
                int fee=field<int>(field<Ptr>(order,4),0x68);
                t.choice=board.flight(m,t.position,home,leader,field<int>(ap,0x14),fee,air);
            } else {
                t.choice={board.naval(m.mode,t.position,captured,guam,sea)};
            }
            if(t.choice.target==t.position && !t.choice.rebase) t.choice={};
            if(t.choice.target>=0) ++planned;
            if(t.choice.rebase) ++relocate;
        }
        shipping.plan(tasks,day,board,sea);
        for(int i=0;i<count;++i) {
            auto& t=tasks[i];
            if(t.blue && (escorts[i].ship || t.guard>=0))
                api->log("UB convoy day %u form %d at %d AP %d native %d escort %d next %d hold %d",
                         day,i,t.position,t.ap,t.request,t.guard,t.choice.target,int(t.held));
        }
        api->log("UB blue turn %u objectives %d relocations %d foothold %d",day,planned,relocate,int(captured));
    }
};
State state;
unsigned turn() {
    auto sim=*reinterpret_cast<Ptr*>(0x201ec94);
    return sim ? field<unsigned>(sim,0x28) : ~0u;
}
bool resting(int i,Id id) {
    int dest=missions[i].rest;
    return dest>=0 && state.ready && state.rest[i].wait(dest,state.location(id),turn());
}
// The planner caches goals across turns. A synthetic "hold here" goal
// therefore orders a retreating defender back to its former sector.
// Suppress the goal for this planning pass only. Keep the real objective
// for mobilization and never discard a MOVE the planner is waiting for.
Ptr __fastcall objective(Ptr plan,void*) {
    Ptr goal=reinterpret_cast<Ptr(__thiscall*)(Ptr)>(0xfc1c40)(plan);
    if(!goal || !active || !grid::unitySector[0]) return goal;
    Ptr root=*reinterpret_cast<Ptr*>(0x2026bc0);
    Ptr manager=root ? field<Ptr>(root,0x2c) : nullptr;
    Ptr world=manager ? field<Ptr>(manager,4) : nullptr;
    unsigned slot=field<unsigned>(plan,0);
    if(!world || slot>=field<unsigned>(world,0x80)) return goal;
    auto ids=field<Id>(world,0x7c);
    if(!ids || ids[slot]==~0u) return goal;
    auto pawn=ids+slot;
    int i=pieceFor(pawn);
    if(i<0 || !(grid::status[i] & (grid::Intervention|grid::Regroup|grid::Garrison)) ||
       unity::player(pawn) || !stage.hold(grid::status[i],layout.seats[i].area)) return goal;
    static unsigned held=0;
    if(++held<=3 || held%100==0)
        api->log("UB planning hold %u form %d area %d",held,i,layout.seats[i].area);
    return nullptr;
}
// Same MOVE / ASSIGNMENT constructor, legality check, message and cleanup as native AI.
// A rejected move never submits an order. AP and home links belong to the engine.
bool submit(Id id,Ptr control,unsigned from,unsigned to,bool assign) {
    auto modes=swim::controller(id,0xf8);
    auto types=*reinterpret_cast<Ptr*>(0x203af20);
    if(!types || !modes || !field<Ptr>(modes,4)) return false;
    alignas(8) unsigned char command[0x50]{};
    using Make=void(__thiscall*)(Ptr,Id,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned);
    reinterpret_cast<Make>(0xa88880)(command,id,field<unsigned>(types,assign ? 0xac : 0x90),
        from,to,0,1,0,0,0,~0u);
    using Check=bool(__thiscall*)(Ptr,Ptr,Ptr,unsigned);
    bool valid=reinterpret_cast<Check>(0xc3e0e0)(control,command,field<Ptr>(modes,4)+0x58,0);
    if(valid) reinterpret_cast<void(__cdecl*)(Ptr)>(0xcfc0a0)(command);
    if(field<unsigned>(command,0x40))
        reinterpret_cast<void(__cdecl*)(unsigned,Ptr)>(0x528b40)(0,field<Ptr>(command,0x48));
    reinterpret_cast<void(__thiscall*)(Ptr)>(0x9748a0)(command+4);
    reinterpret_cast<void(__thiscall*)(Ptr)>(0x4dc2c0)(command);
    return valid;
}
bool advance(int i) {
    auto& t=state.tasks[i];
    int goal=t.choice.target;
    if(goal<0) return false;
    int here=state.location(&t.id);
    if(here<0 || unity::player(&t.id) || pieceFor(&t.id)!=i) return false;
    auto control=swim::controller(&t.id,0x12c);
    auto points=swim::controller(&t.id,0x3c);
    if(!control || !points || !field<Ptr>(control,4)) return false;
    auto current=reinterpret_cast<unsigned(__thiscall*)(Ptr)>(0xc3d2b0)(control);
    if(t.expected>=0 && here!=t.expected) return true;
    if(current!=state.number[here]) return true;
    bool assign=goal==here;
    auto& m=missions[i];
    if(assign) {
        if(!t.choice.rebase || m.mode!=Wing || m.bomber || !state.base(goal)) return false;
        bool manned=false;
        for(int j=0;j<count && !manned;++j) {
            auto& g=state.tasks[j];
            if(g.blue && !missions[j].plane && g.position==goal &&
               state.location(&g.id)==goal && !unity::player(&g.id)) manned=true;
        }
        if(!manned) return false;
    } else if(field<int>(points,0x14)<m.cost) return false;
    int next=(m.plane || escortRotor(i) ? state.air : state.sea).next[here][goal];
    if(escorts[i].ship && !mapAreas[here].water && coast(here,goal)) next=goal;
    if(next<0 || (!assign && holdOrder(&t.id))) return false;
    // A scheduled MOVE is not proof that a carrier reached the sector.
    // Recheck its live location and enemy presence before every release.
    if(t.guard>=0 && !state.protectedAt(t.guard,next)) return true;
    bool valid=submit(&t.id,control,current,state.number[next],assign);
    if(assign || !valid || !m.plane)
        api->log("UB AI day %u form %d %s %d -> %d aim %d valid %d",state.day,i,
            assign ? "assign" : "move",here,next,goal,int(valid));
    if(!valid || assign) return false;
    t.expected=next;
    return next!=goal || t.choice.rebase;
}
void __fastcall update(Ptr queue,void*) {
    auto original=reinterpret_cast<void(__thiscall*)(Ptr)>(0xfb3200);
    if(active && grid::unitySector[0] && field<unsigned>(queue,0xc)) {
        static unsigned logs=0;
        if(++logs<=60 || logs%500==0)
            api->log("UB queue time %u turn %u player %u actions %u first %u",
                GetTickCount(),turn(),field<unsigned>(queue,0x10),field<unsigned>(queue,0xc),
                field<unsigned>(field<Ptr>(queue,8),8));
    }
    if(active && field<unsigned>(queue,0x10)==0 && grid::unitySector[0]) {
        auto day=turn();
        unsigned n=field<unsigned>(queue,0xc);
        if(n && day!=~0u && day!=state.day) state.plan(day,queue);
        if(day==state.day && day!=~0u && state.polls<120) {
            ++state.polls;
            for(int i=0;i<count;++i) if(state.tasks[i].assigned && !advance(i)) state.tasks[i].choice={};
            for(int i=0;i<count;++i) if(!state.tasks[i].assigned && !advance(i)) state.tasks[i].choice={};
        }
    }
    // Never stall the queue or replace the engine's end-turn action.
    original(queue);
}
void __fastcall execute(Ptr queue,void*,Id pawn,Id target,Ptr action) {
    if(active && grid::unitySector[0] && field<unsigned>(queue,0x10)==0 && state.ready &&
       state.day==turn() && action && pawn && *pawn!=~0u && reinterpret_cast<unity::Object>(0xb006d0)(pawn)) {
        auto types=*reinterpret_cast<Ptr*>(0x203af20);
        int i=pieceFor(pawn);
        if(types && i>=0 && !unity::player(pawn)) {
            auto type=field<unsigned>(action,8);
            bool move=type==field<unsigned>(types,0x90);
            bool assign=type==field<unsigned>(types,0xac);
            auto& t=state.tasks[i];
            if((move || assign) && (takesOrdersFromPlugin(missions[i].mode) || t.assigned)) return;
            if((move || type==field<unsigned>(types,0xb0)) && resting(i,pawn)) return;
            if(move && escorts[i].owner>=0) {
                int to=state.index(field<unsigned>(action,0x14));
                if(to>=0 && mapAreas[to].water) {
                    // Only voluntary computer MOVE orders to sea. Unloading,
                    // withdrawals and the native end-turn are independent.
                    if(t.expected>=0 || holdOrder(pawn)) return;
                    if(t.id!=*pawn || (t.guard<0 && t.request<0)) state.embark(i,pawn,to);
                    if(!state.protectedAt(t.guard,to)) return;
                    t.choice={};
                }
            }
        }
    }
    reinterpret_cast<void(__thiscall*)(Ptr,Id,Id,Ptr)>(0xfd8ce0)(queue,pawn,target,action);
}
}
