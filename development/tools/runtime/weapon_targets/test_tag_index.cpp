#include "tag_index.h"
#include <cassert>
#include <iostream>
using namespace rd::weapon_targets;
using data::Tag;
int main(){
    using namespace tags;
    unsigned aps=0,fpv=0,links=0,mixed=0,protected_count=0;
    for(const auto& row:data::ammo){
        assert(find(data::ammo,row.guid)==&row);
        assert(row.tags!=0);
        if(has(row.tags,Tag::T_APS)){
            ++aps;
            assert(row.guid==data::aps_ammo);
            assert(matches(row.tags,bit(Tag::T_PROTECTED),bit(Tag::T_TARGETABLE)));
        }
        if(has(row.tags,Tag::T_DATALINK)){
            ++links;
            assert(matches(row.tags,bit(Tag::T_OWN_VISION)|bit(Tag::T_BOMB)|bit(Tag::T_HE)));
        }
        if(row.kind==0)continue;
        const auto* entity=find(data::targets,row.projectile);
        assert(entity&&entity->kind==row.kind);
        assert(has(row.tags,Tag::T_PROXY)==has(entity->tags,Tag::T_PROXY));
        assert(has(row.tags,Tag::T_FIXED_WING_AAM)==has(entity->tags,Tag::T_FIXED_WING_AAM));
    }
    for(const auto& t:data::targets){
        assert(find(data::targets,t.guid)==&t);
        const Kind k=target_kind(&t);
        if(k==Kind::FPV)++fpv;
        if(k==Kind::ProtectedAPS)++protected_count;
        if(k==Kind::Loitering){
            ++mixed;
            assert(matches(t.tags,bit(Tag::T_VARIABLE_PAYLOAD),bit(Tag::T_HE)|bit(Tag::T_HEAT)));
        }
        if(k==Kind::FixedWingIR)assert(t.kind==static_cast<unsigned>(Kind::InfraredAA));
    }
    assert(aps==1&&protected_count==1&&fpv==2&&links>=1&&mixed>=1);
    assert(target_kind(nullptr)==Kind::Other);
    std::cout<<"PASS: compiled tag index "<<data::ammo.size()<<" ammo / "<<data::targets.size()<<" targets\n";
}
