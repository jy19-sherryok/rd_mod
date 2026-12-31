// Manual Assignment for the UB carrier wings only. The spawn pass at
// C2EA99 still uses the aircraft's original, private home tag.
namespace rebase {
using swim::Ptr;
using swim::Id;
using namespace ub::rebase;
static_assert(sizeof(grid::rebaseRoles)/sizeof(Role)==grid::count);

Role role(Id id) {
    int form=pieceFor(id);
    return form<0 ? Role::None : grid::rebaseRoles[form];
}

bool airport(Id id) {
    // Same facility kind as D6DC38, including the unmodified retail fields.
    auto facility=swim::controller(id,0x164);
    auto descriptor=facility ? field<Ptr>(facility,4) : nullptr;
    return descriptor && field<unsigned>(descriptor,0x18)==2;
}

unsigned destination(Id id,Role wing,unsigned home) {
    auto position=swim::controller(id,0x54);
    auto area=position ? swim::sector(field<unsigned>(position,0x3c)) : nullptr;
    if(!area) return home;
    unsigned terrain=field<unsigned>(area,0x10c);
    if(terrain!=1 && terrain!=2) return home;
    Choice pick{wing,home,terrain==2};
    // C2B66C uses the sector's live entity list. Do not look up the old
    // carrier from the build plan. It might have moved away or been sunk.
    Id members=field<Id>(area,0x2c);
    unsigned n=field<unsigned>(area,0x30);
    if(!members || n>65536) return home;
    using SameSide=bool(__cdecl*)(Id,Id);
    for(unsigned i=0;i<n;++i) {
        Id other=members+i;
        if(*other==invalid || *other==*id) continue;
        if(!reinterpret_cast<SameSide>(0xb6aba0)(other,id)) continue;
        pick.offer(*other,pick.sea ? role(other) : Role::None,!pick.sea && airport(other),true);
    }
    return pick.result();
}

template<bool executing>
unsigned* __cdecl selectHome(unsigned* out,unsigned pawn) {
    // C38B7F rejects a result equal to the current assignment. C2E9A8
    // writes that same result to the native home field, including on reload.
    auto native=reinterpret_cast<unsigned*(__cdecl*)(unsigned*,unsigned)>(0xc2b560);
    if(!active || pawn==invalid) return native(out,pawn);
    Role wing=role(&pawn);
    if(!decks(wing)) return native(out,pawn);
    auto assignment=swim::controller(&pawn,0x20);
    if(!assignment || field<unsigned>(assignment,0)!=0x19b06c4 ||
       field<unsigned>(assignment,8)!=pawn) return native(out,pawn);
    unsigned home=field<unsigned>(assignment,0x14);
    *out=destination(&pawn,wing,home);
    if constexpr(executing)
        api->log("UB reassign wing %x type %u home %x -> %x",pawn,unsigned(wing),home,*out);
    return out;
}

void install() {
    using ai_deploy::matches;
    constexpr unsigned test=0xc38b6b, apply=0xc2e99a;
    if(!matches(test,"\xe8\xf0\x29\xff\xff\x8b\x45\xf0\x83\xc4\x08\x83\xf8\xff") ||
       !matches(0xc38b7f,"\x8b\x4b\x14\x3b\xc1") ||
       !matches(apply,"\xe8\xc1\xcb\xff\xff\x8b\x45\xf0\x8d\x4d\xec\x83\xc4\x08\x89\x46\x14") ||
       !matches(0xc2ea99,"\xe8\xc2\xca\xff\xff") ||
       !matches(0xc2b66c,"\x8b\x48\x30\x8b\x78\x2c") ||
       !matches(0xc2b754,"\x8d\x45\x0c\x50\x57\xe8\x42\xf4\xf3\xff") ||
       !matches(0xd6dc38,"\x8b\x40\x04\x8b\x4d\x08\x39\x48\x18")) {
        api->log("UB reassign incompatible retail layout");
        return;
    }
    const unsigned check=reinterpret_cast<unsigned>(selectHome<false>)-test-5;
    const unsigned submit=reinterpret_cast<unsigned>(selectHome<true>)-apply-5;
    if(api->write_mem(test+1,&check,4)!=WRG_OK) return;
    if(api->write_mem(apply+1,&submit,4)!=WRG_OK) {
        constexpr unsigned original=0xc2b560-test-5;
        api->write_mem(test+1,&original,4);
        return;
    }
    api->log("UB carrier reassign installed");
}
}
