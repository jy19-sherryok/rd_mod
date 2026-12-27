// UB 131545. PawnInSector recomputes on the global movement message.
// Replace only two private results before native change notification.
namespace contact {
using namespace ub::grid;
using swim::Ptr;
static_assert(sizeof airGroup==count && sizeof opposition[0]==zones+1);

bool matches(Ptr key,const char* text) {
    unsigned tmp=0;
    reinterpret_cast<void(__thiscall*)(unsigned*,const char*)>(0x4e6b00)(&tmp,text);
    bool ok=reinterpret_cast<bool(__thiscall*)(Ptr,unsigned*)>(0x4fcce0)(key,&tmp);
    reinterpret_cast<void(__thiscall*)(unsigned*)>(0x4f9270)(&tmp);
    return ok;
}
int query(Ptr condition) {
    if(field<unsigned>(condition,0x38)!=2) return 0;
    auto tags=field<Ptr>(condition,0x34);
    if(!tags) return 0;
    for(int k=0;k<2;++k) {
        if(!matches(condition+0x3c,airKeys[k])) continue;
        // Both off-board airfields are inaccessible to red.
        int a=contactTags[0], b=contactTags[1];
        if((matches(tags,mapAreas[a].key) && matches(tags+4,mapAreas[b].key)) ||
           (matches(tags,mapAreas[b].key) && matches(tags+4,mapAreas[a].key))) return k+1;
    }
    return 0;
}
bool overlaps(int group) {
    // Match the native position controller and the roster used by fleet orders.
    // Never keep object pointers, allegiance or positions between callbacks.
    struct Table {Ptr* data; unsigned count;};
    auto registry=*reinterpret_cast<Ptr*>(0x201e6a0);
    if(!registry) return false;
    auto table=[&](unsigned offset){
        Table out{};
        auto c=reinterpret_cast<Ptr*>(0x2028324)[field<unsigned>(registry,offset)];
        using Read=void(__thiscall*)(Ptr,Table*,void*);
        if(c) field<Read>(field<Ptr>(c,0),0x3c)(c,&out,nullptr);
        return out;
    };
    auto& state=orders::state;
    if(!state.ready && !state.init()) return false;
    auto pawns=table(0x48), pos=table(0x54);
    if(!pawns.data || !pos.data || pawns.count>65536 || pos.count>65536) return false;
    bool aircraft[zones]{},enemy[zones]{};
    auto limit=std::min(pawns.count,pos.count);
    for(unsigned j=0;j<limit;++j) {
        if(!pawns.data[j] || !pos.data[j]) continue;
        unsigned id=field<unsigned>(pawns.data[j],8);
        if((id&65535)!=j) continue;
        int z=state.index(field<unsigned>(pos.data[j],0x3c));
        if(z<0) continue;
        int i=pieceFor(&id);
        if(i<0) continue;
        if(airGroup[i]==group) aircraft[z]=true;
        if(opposition[i][z]=='1' && reinterpret_cast<unity::Side>(0xd7b110)(&id)==0)
            enemy[z]=true;
        if(aircraft[z] && enemy[z]) return true;
    }
    return false;
}
void __fastcall notify(Ptr condition,void*,bool value) {
    int group=query(condition);
    if(group) {
        value=overlaps(group);
        static unsigned seen=0;
        unsigned mask=1u<<(group+(value?4:0));
        if(!(seen&mask)) {
            api->log("UB contact %d active, match %d at %lu",group,int(value),GetTickCount());
            seen|=mask;
        }
    }
    reinterpret_cast<void(__thiscall*)(Ptr,bool)>(0x9d3590)(condition,value);
}
}
