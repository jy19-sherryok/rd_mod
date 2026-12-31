// 131545, initial tactical orders only. Retain the native first/second pass,
// placement, player removal, and FOB order. Never append a TeamDeck row.
namespace initial_cv {
using swim::Ptr;
using ub::loss::Key;
using namespace ub::command;

unsigned alliance(Ptr owner) {
    return reinterpret_cast<unsigned(__thiscall*)(Ptr)>(0xb79a10)(owner);
}

Vehicle country(Ptr data,unsigned team) {
    // D7B0C0 matches the alliance against +0x0c of each (key, side) pair.
    // C3C172 copies BattleGroupName tokens in the order of the participating
    // pawns. The UB tokens survive transformations and changes of allegiance.
    auto rows=field<Ptr>(data,0x20);
    unsigned n=field<unsigned>(data,0x1c)&0x7ffffff;
    if(!rows || n>32 || team==~0u) return Native;
    for(unsigned i=0;i<n;++i) {
        Ptr side=rows+i*0x6c+4;
        if(field<unsigned>(side,8)!=team) continue;
        if(field<unsigned>(side,0)!=0x19bdf10) return Native;
        return ub::command::select(grid::commandGroups,
            field<const std::uint64_t*>(side,0x54),field<unsigned>(side,0x58));
    }
    return Native;
}

Roads roads(unsigned team) {
    // BCD568/E42850 enumerate the live scenario. BC4CDC and BCCF85 use
    // the item position (arrow tip), not the projected spawn on the road.
    auto local=*reinterpret_cast<Ptr*>(0x201d318);
    if(!local) return Roads::Unknown;
    using Get=Ptr(__thiscall*)(Ptr);
    auto scene=reinterpret_cast<Get>(0xab0250)(local);
    auto zones=reinterpret_cast<Get>(0xab0120)(local);
    Ptr list=scene ? field<Ptr>(scene,12) : nullptr;
    if(!zones || !list) return Roads::Unknown;
    auto items=field<Ptr*>(list,0x14);
    unsigned n=field<unsigned>(list,0x18);
    if(!items || !n || n>65536) return Roads::Unknown;
    for(unsigned i=0;i<n;++i) {
        Ptr item=items[i];
        Ptr addon=item ? field<Ptr>(item,0x28) : nullptr;
        if(!addon || field<unsigned>(addon,0)!=0x19cd270) continue; // ReinforcementLocation
        auto zone=reinterpret_cast<Ptr(__thiscall*)(Ptr,Ptr)>(0xc17390)(zones,item+12);
        if(!zone) return Roads::Unknown;
        Ptr owner=field<Ptr>(zone,0xd0);
        if(!owner) continue;
        auto who=alliance(owner);
        if(who==~0u) return Roads::Unknown;
        if(team==who) return Roads::Owned;
    }
    return Roads::None;
}

bool hasWaterCV(const Key* stock,unsigned size) {
    // BC3030 already filtered out exhausted levels. Count the command unit
    // itself, never an ordinary amphibious carrier or a non-command escort.
    const auto modules=*reinterpret_cast<Ptr*>(0x2026170);
    if(!modules || (!stock && size) || size>65536) return true;
    const unsigned command=field<unsigned>(modules,0x134);
    using Has=bool(__thiscall*)(Ptr,const unsigned*);
    for(unsigned i=0;i<size;++i) {
        auto unit=reinterpret_cast<Ptr>(stock[i].unit);
        if(!unit) continue;
        auto move=field<unsigned>(unit,0xf8),factory=field<unsigned>(unit,0xa8);
        if(waterCommand(true,move,factory) &&
           reinterpret_cast<Has>(0xafd2a0)(unit,&command)) return true;
    }
    return false;
}

void __fastcall choose(Ptr player,Key* order,const Key* stock,unsigned size,unsigned reserve) {
    auto holder=*reinterpret_cast<Ptr*>(0x20237d8);
    if(!player || !holder || field<unsigned>(holder,0)!=0x19bcee4) return;
    auto data=field<Ptr>(holder,0x10);
    if(!data || field<unsigned>(data,0)!=0x19bdf30) return;
    unsigned team=alliance(player);
    Vehicle nation=country(data,team);
    if(nation==Native) return;
    Roads road=roads(team);
    bool water=hasWaterCV(stock,size);
    Vehicle cv=replacement(nation,road,water);
    api->log("UB starting CV team %u country %u roads %u waterCV %u reserve %u stock %u",
             team,unsigned(nation),unsigned(road),unsigned(water),reserve,size);
    if(cv==Native || !*reinterpret_cast<Ptr*>(0x203a8d0)) return;
    alignas(4) unsigned char guid[16];
    std::memcpy(guid,grid::commandUnits[cv],sizeof guid);
    auto unit=reinterpret_cast<Ptr(__cdecl*)(const void*,int)>(0xb59d70)(guid,0);
    if(!unit || field<unsigned>(unit,0)!=0x19a8858 || std::memcmp(unit+12,guid,sizeof guid)) {
        api->log("UB starting CV descriptor unavailable");
        return;
    }
    // Exactly the local, unpaired, level-zero key built at BCFB74. No
    // descriptor references, names, stocks or serials are shared with a pawn.
    *order={reinterpret_cast<unsigned>(unit),0,0,0};
    api->log("UB temporary CV team %u %s",team,cv==Zsl10?"ZSL-10 CMD":cv==Cm32?"CM-32 CV":"M1286 AMPV");
}

// Both a dry start without roads and an over-water fallback converge here.
// ESI is the player. EBP-40 is the order copy; EBP-9C points at the stock.
__declspec(naked) void entry() {
    __asm {
        mov ecx,esi
        lea edx,[ebp-40h]
        movzx eax,byte ptr [ebp+18h]
        push eax
        push dword ptr [ebp-98h]
        push dword ptr [ebp-9ch]
        call choose
        mov edi,[ebp-4ch]
        lea eax,[ebp-48h]
        ret
    }
}

void install() {
    using ai_deploy::matches;
    constexpr unsigned site=0xbcfaad;
    if(!matches(0xbcf849,"\x8b\xb5\x68\xff\xff\xff\x8b\x85\x64\xff\xff\xff") ||
       !matches(0xbcf994,"\xa1\x70\x61\x02\x02\x8b\x80\x34\x01\x00\x00") ||
       !matches(0xbcfaaa,"\x8b\x75\xbc\x8b\x7d\xb4\x8d\x45\xb8\x50\x6a\x01\xff\x75\xc0\x57") ||
       !matches(0xbcfb5d,"\xa1\x88\xc9\x03\x02\x85\xff\x75\x05\xa1\x98\xc9\x03\x02\x8b\x04\x88") ||
       !matches(0xd7b0d3,"\x8b\x56\x1c\x8b\x4e\x20\x81\xe2\xff\xff\xff\x07\x6b\xd2\x6c") ||
       !matches(0xc3c172,"\x8b\x42\x18\x89\x01\x8b\x42\x1c\x89\x41\x04") ||
       !matches(0xe42862,"\x8b\x4a\x14\x8b\xc6\x8b\x52\x18") ||
       !matches(0x19cd2ac,"\xe0\x28\x53\x00") ||
       !matches(0x744090,"\x8b\x81\xd0\x00\x00\x00\xc3")) {
        api->log("UB starting CV incompatible retail layout");
        return;
    }
    unsigned char patch[6]={0xe8,0,0,0,0,0x90};
    field<unsigned>(patch,1)=reinterpret_cast<unsigned>(entry)-site-5;
    if(api->write_mem(site,patch,sizeof patch)==WRG_OK) api->log("UB starting CV installed");
}
}
