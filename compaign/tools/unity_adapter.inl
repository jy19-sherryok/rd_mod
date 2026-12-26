// Offline UB strategy only. Submit the same SetTeamPawn messages as a capture.
// The simulation owns the queue and performs team, selection and visibility updates.
namespace unity {
using namespace swim;
using Object=Ptr(__thiscall*)(Id);
using Side=unsigned(__cdecl*)(Id);
constexpr unsigned taiwan=64;
unsigned before[grid::count]{};
bool player(Id id) { return reinterpret_cast<Side>(0xd7b110)(id)==1; }

// At capture the engine walks Assignment controllers and destroys every
// aircraft with this home ID, even if it has already joined the new owner.
// Protect only matching live aircraft for the duration of the handover.
unsigned homes[grid::count]{};
unsigned aircraft[grid::count]{};
unsigned protectedCount=0;
Id keepLink=nullptr;
void __cdecl lostBase(Id pawn,unsigned arg,Id attacker) {
    keepLink=nullptr;
    if(active && pawn) {
        int i=pieceFor(pawn);
        if(i>=0 && aircraft[i] && aircraft[i]==*pawn && homes[i]==pawn[3] && player(pawn)) {
            keepLink=pawn+3;
            ++protectedCount;
            api->log("UB unity: retained aircraft %x at %x",*pawn,pawn[3]);
            return;
        }
    }
    reinterpret_cast<void(__cdecl*)(Id,unsigned,Id)>(0xafe8c0)(pawn,arg,attacker);
}
void __fastcall clearLink(Id slot,void*) {
    bool keep=keepLink && keepLink==slot;
    keepLink=nullptr;
    if(!keep) reinterpret_cast<void(__thiscall*)(Id)>(0xafed90)(slot);
}
void resetProtection() {
    protectedCount=0;
    keepLink=nullptr;
    std::memset(aircraft,0,sizeof aircraft);
    std::memset(homes,0,sizeof homes);
}
void transfer() {
    struct Table { Ptr* data; unsigned count; } table{};
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    auto local=*reinterpret_cast<Ptr*>(0x201d318);
    auto bus=*reinterpret_cast<Ptr*>(0x2026a20);
    if(!registry || !local || !bus) return;
    auto team=field<unsigned>(local,0x24);
    auto object=reinterpret_cast<Object>(0xb006d0);
    if(!object(&team) || reinterpret_cast<Side>(0xd7bbf0)(&team)!=1) {
        api->log("UB unity: no red player");return;
    }
    auto c=reinterpret_cast<Ptr*>(0x2028324)[field<unsigned>(registry,0x48)];
    if(!c) return;
    using Read=void(__thiscall*)(Ptr,Table*,void*);
    field<Read>(field<Ptr>(c,0),0x3c)(c,&table,nullptr);
    if(!table.data || table.count>65536) return;
    auto key=reinterpret_cast<Id(__cdecl*)()>(0xad56a0)();
    unsigned h=(*key^0xdeadbeefu)+(*key<<4);
    h^=h>>10;
    h=(h+(h>>24))*129;
    h^=h>>13;
    Ptr pair=nullptr;
    using Find=void(__thiscall*)(Ptr,Id,unsigned,Ptr*);
    reinterpret_cast<Find>(0x4dc2d0)(field<Ptr>(bus,0x10),key,h,&pair);
    auto queue=pair ? field<Ptr>(pair,4) : nullptr;
    if(!queue) {api->log("UB unity: no message queue");return;}
    if(protectedCount) api->log("UB unity: retained total %u",protectedCount);
    resetProtection();
    auto post=[&](unsigned id) {
        struct Message {unsigned type,key,pawn,target;} msg{0x1998948,*key,id,team};
        using Post=void(__thiscall*)(Ptr,const Message*);
        reinterpret_cast<Post>(0xa8a330)(queue,&msg);
    };
    unsigned sent=0,red=0,unchanged=0,other=0,skipped=0;
    unsigned air=0,airRed=0,facilities=0,facilityRed=0;
    unsigned roster[grid::count]{};
    unsigned islandArea[grid::zones]{};
    bool used[grid::zones]{};
    auto location=[](Id id) {
        Ptr pos=swim::controller(id,0x54);
        return pos ? field<unsigned>(pos,0x3c) : ~0u;
    };
    for(unsigned j=0;j<table.count;++j) {
        Ptr controller=table.data[j];
        if(!controller) continue;
        unsigned id=field<unsigned>(controller,8);
        if((id&65535)!=j || !object(&id)) { ++skipped;continue; }
        int i=pieceFor(&id);
        if(i<0) continue;
        if(!(grid::status[i]&taiwan)) { ++other;continue; }
        int z=layout.seats[i].area;
        if(z>=0 && z<grid::zones && grid::onIsland[z]) {
            islandArea[z]=location(&id);
            used[z]=islandArea[z]!=~0u;
        }
        if(field<unsigned>(controller,0x10)==team) {
            ++red;
            if(grid::pieces[i].kind==grid::Plane) ++airRed;
            if(before[i]==id && player(&id)) ++unchanged;
            continue;
        }
        if(reinterpret_cast<Side>(0xd7b110)(&id)!=0) {++skipped;continue;}
        before[i]=id;
        roster[i]=id;
        ++sent;
    }
    // Keep the base and its assigned aircraft on one team in the same simulation step.
    for(int i=0;i<grid::count;++i) if(roster[i] && grid::pieces[i].kind==grid::Plane) {
        auto assignment=swim::controller(&roster[i],0x20);
        if(assignment) {
            aircraft[i]=roster[i];
            homes[i]=field<unsigned>(assignment,0x14);
        }
        post(roster[i]); ++air;
    }
    for(unsigned j=0;j<table.count;++j) {
        Ptr ctrl=table.data[j];
        if(!ctrl) continue;
        unsigned id=field<unsigned>(ctrl,8);
        if((id&65535)!=j || !object(&id)) continue;
        auto desc=swim::descriptor(&id);
        if(!desc || field<unsigned>(desc,12) || field<unsigned>(desc,16) ||
           field<unsigned>(desc,20)!=9) continue;
        unsigned type=field<unsigned>(desc,24);
        if(type!=10002 && type!=10064) continue;
        unsigned area=location(&id);
        for(int z=0;z<grid::zones;++z) if(used[z] && area==islandArea[z]) {
            if(field<unsigned>(ctrl,0x10)==team) ++facilityRed;
            else if(reinterpret_cast<Side>(0xd7b110)(&id)==0) { post(id); ++facilities; }
            break;
        }
    }
    for(int i=0;i<grid::count;++i) if(roster[i] && grid::pieces[i].kind!=grid::Plane) post(roster[i]);
    api->log("UB unity: air sent %u red %u facilities sent %u red %u",air,airRed,facilities,facilityRed);
    api->log("UB unity: table=%u team=%x sent=%u red=%u same=%u other=%u skipped=%u",
        table.count,team,sent,red,unchanged,other,skipped);
}
void __cdecl take(const char* name,unsigned ownership,unsigned side) {
    using Take=void(__cdecl*)(const char*,unsigned,unsigned);
    reinterpret_cast<Take>(0xd5f8d0)(name,ownership,side);
    if(!grid::unityTrial || !active || !name) return;
    api->log("UB control %s ownership %u side %u",name,ownership,side);
    if(ownership==2 && side==1 && (!std::strcmp(name,"Naval Sector Golf") ||
       !std::strcmp(name,"NavalSectorGolf"))) transfer();
}
}
