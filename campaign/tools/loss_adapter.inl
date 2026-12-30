// Retail 131545. TTypeUnitModule checks GenerateName at B95D4F before
// calling BF3E40. An unnamed unit therefore never gets an identity in
// TeamDeck's campaign roster, even when it is a normal paid deployment.
namespace casualties {
using namespace ub::loss;
using swim::Ptr;
using swim::Id;

Deck roster(Ptr controller) {
    Ptr list=controller ? field<Ptr>(controller,0x14) : nullptr;
    if(!list) return {};
    return {field<Record*>(list,12),field<unsigned>(list,16)};
}
// Same active and pending team tables as B95D59 and A796C4.
Ptr teamDeck(unsigned owner) {
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    if(!registry || owner==none) return nullptr;
    auto kind=field<unsigned>(registry,0x210);
    if(kind>=2048) return nullptr;
    auto pool=reinterpret_cast<Ptr*>(0x2027718)[kind];
    if(!pool) return nullptr;
    struct List {Ptr* data;unsigned size;} primary{},pending{};
    using Read=void(__thiscall*)(Ptr,List*,List*);
    field<Read>(field<Ptr>(pool,0),0x40)(pool,&primary,&pending);
    unsigned i=owner&0xffff;
    if(!primary.data || i>=primary.size) return nullptr;
    auto team=primary.data[i];
    if(!team && pending.data && i<pending.size) team=pending.data[i];
    return team && field<unsigned>(team,8)==owner ? team : nullptr;
}
bool unnamed(Ptr unit) {
    auto pairs=field<Ptr>(unit,0x34);
    unsigned n=field<unsigned>(unit,0x30)&0x7ffffff;
    if(!pairs || n>256) return false;
    for(unsigned i=0;i<n;++i) {
        Ptr part=field<Ptr>(pairs,i*8+4);
        if(!part || field<unsigned>(part,0)!=0x19a84f0) continue;
        auto descriptor=field<Ptr>(part,4);
        return descriptor && !descriptor[0x30];
    }
    return false;
}
// Primary records copy their saved name to this temporary reference. A
// transport would instead ask CC0B90 for a random name. Suppress that request
// only for this private destination, preserving both crew labels and RNG.
thread_local unsigned scratch=0;
void __fastcall fallback(Ptr names,void*,unsigned country,unsigned* out) {
    if(out!=&scratch)
        reinterpret_cast<void(__thiscall*)(Ptr,unsigned,unsigned*)>(0xcc0b90)(names,country,out);
}
bool matches(unsigned descriptor,const rd::weapon_targets::data::Guid& expected) {
    Ptr p=reinterpret_cast<Ptr>(descriptor);
    return p && field<unsigned>(p,0)==0x19a8858 && !std::memcmp(p+12,expected.data(),16);
}
void __fastcall observe(Ptr order,Id id) {
    if(!id || *id==none || !order) return;
    auto owner=field<Ptr>(order,8);
    if(!owner) return;
    const unsigned teamId=field<unsigned>(owner,0x20);
    auto team=teamDeck(teamId);
    auto deck=roster(team);
    if(!deck.valid()) return; // No strategic roster in a skirmish.
    auto unit=reinterpret_cast<unity::Object>(0xb006d0)(id);
    if(!unit || field<unsigned>(unit,0)!=0x199440c || field<unsigned>(unit,0x20)!=*id ||
       field<unsigned>(unit,0x24)!=teamId || !unnamed(unit)) return;
    auto type=field<unsigned>(unit,0x28);
    auto key=field<Key>(order,12);
    if(!type || (type!=key.unit && type!=key.vehicle && type!=key.outer)) return;
    auto hit=deck.available(*id,type,key);
    bool swap=!hit.row;
    if(!swap) {
        using Bind=void(__thiscall*)(Ptr,Id,const Key*,unsigned*);
        reinterpret_cast<Bind>(0xbf3e40)(team,id,&key,&scratch);
        if(scratch) {
            reinterpret_cast<void(__thiscall*)(unsigned*)>(0x4f92a0)(&scratch);
            scratch=0;
        }
    } else {
        hit=deck.naval(*id,type,key,matches);
        if(!hit.row) {
            static unsigned misses=0;
            if(++misses<=40) api->log("UB roster unmatched team %x entity %x type %x pack %x/%x/%x level %u",
                                      teamId,*id,type,key.unit,key.vehicle,key.outer,key.level);
            return;
        }
        // BF3E40 cannot match an inverted (helicopter, hull) purchase to
        // the menu's (hull, option). Only record the two identity fields,
        // exactly like BF3ECB / BF3EEF. The inventory stays in menu order.
        auto& slot=const_cast<Slot&>(hit.row->slot(hit.role));
        slot={1,*id};
    }
    api->log("UB roster bind team %x serial %u role %d entity %x level %u naval %d ok %d",
             teamId,hit.row->serial,hit.role,*id,key.level,int(swap),int(hit.bound(*id)));
}
// Each call is in the retail recruitment method C0A330, immediately after
// it creates the specific member of this order. EDI is still the order
// and [esp+4] is the member's simulation ID. Never hook the general factory:
// FPVs, effects and scripted ship cargo also use it outside recruitment.
__declspec(naked) void receipt() {
    __asm {
        mov ecx,edi
        mov edx,[esp+4]
        call observe
        mov eax,0xb9ca90
        jmp eax
    }
}
void __fastcall leave(Ptr team,void*,Id id,Id cause) {
    auto hit=roster(team).bound(*id);
    unsigned old=*id,reason=*cause;
    reinterpret_cast<void(__thiscall*)(Ptr,Id,Id)>(0xbf3da0)(team,id,cause);
    if(hit.row) api->log("UB roster leave serial %u role %d entity %x cause %u state %u",
                         hit.row->serial,hit.role,old,reason,hit.row->slot(hit.role).state);
}
void __fastcall settle(Ptr team,void*,Ptr group,Ptr transports,Ptr captured) {
    reinterpret_cast<void(__thiscall*)(Ptr,Ptr,Ptr,Ptr)>(0xbf5490)(team,group,transports,captured);
    auto deck=roster(team);
    if(!deck.valid() || !group) return;
    auto list=field<Ptr>(group,8);
    unsigned n=field<unsigned>(group,12);
    if(!list || !n || n>65536) return;
    unsigned dead=0;
    for(unsigned i=0;i<n;++i) {
        auto row=list+i*0x30;
        if(field<unsigned>(row,0x28)==3) {
            api->log("UB roster result serial %u state 3",field<unsigned>(row,4));
            ++dead;
        }
    }
    api->log("UB roster result team %x first %u rows %u destroyed %u",
             field<unsigned>(team,8),field<unsigned>(list,4),n,dead);
}
void install() {
    struct Hook {unsigned site,original,handler;};
    const Hook hooks[]={
        {0xbf3f24,0xcc0b90,reinterpret_cast<unsigned>(fallback)},
        {0xa7972e,0xbf3da0,reinterpret_cast<unsigned>(leave)},
        {0xc164bf,0xbf5490,reinterpret_cast<unsigned>(settle)},
        {0xc0a76d,0xb9ca90,reinterpret_cast<unsigned>(receipt)},
        {0xc0a9c7,0xb9ca90,reinterpret_cast<unsigned>(receipt)},
        {0xc0ac97,0xb9ca90,reinterpret_cast<unsigned>(receipt)}
    };
    constexpr unsigned char gate[]={0x8b,0x47,0x04,0x80,0x78,0x30,0,0x0f,0x84,0xb1,2,0,0};
    unsigned char bytes[sizeof gate]{};
    if(api->read_mem(0xb95d4c,bytes,sizeof bytes)!=WRG_OK || std::memcmp(bytes,gate,sizeof bytes)) return;
    unsigned char old[sizeof hooks/sizeof hooks[0]][5]{};
    unsigned n=0;
    for(auto& h:hooks) {
        auto p=old[n++];
        if(api->read_mem(h.site,p,5)!=WRG_OK || p[0]!=0xe8 ||
           field<unsigned>(p,1)+h.site+5!=h.original) return;
    }
    n=0;
    for(auto& h:hooks) {
        unsigned char call[5]={0xe8};
        field<unsigned>(call,1)=h.handler-h.site-5;
        if(api->write_mem(h.site,call,5)!=WRG_OK) {
            while(n) {--n;api->write_mem(hooks[n].site,old[n],5);}
            return;
        }
        ++n;
    }
    api->log("UB campaign casualty registration enabled");
}
}
