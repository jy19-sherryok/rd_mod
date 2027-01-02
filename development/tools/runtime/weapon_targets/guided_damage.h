#pragma once
#include "tag_index.h"
#include "air_atgm_data.h"
#include "../smoke_self/native_spawn.h"

namespace rd::weapon_targets::native {
using namespace rd::smoke::native;

inline const data::Ammo* ammunition(const void* ammo) {
    if(!ammo || field<unsigned>(ammo)!=0x19b00ac)return nullptr;
    return tags::find(data::ammo,field<data::Guid>(ammo,0xc));
}

inline bool atgm_warhead(const data::Ammo& row){
    if(row.kind==unsigned(Kind::ATGM))return true;
    // A completed top attack can enqueue its damage-only descriptor, which
    // has no projectile entity and therefore no ATGM interception kind.
    if(!tags::has(row.tags,data::Tag::T_TOP_VARIANT))return false;
    return row.guid==data::scv_hj10_top ||
           std::any_of(data::air_atgm.begin(),data::air_atgm.end(),
                       [&](const auto& pair){return row.guid==pair.roof;});
}

// CF400E can register a contact before CF4019 checks the current target
// channel. Both guided shot constructors (CF7FE0 and CF81F0) copy the
// contact UID to +4 and write kind 7 at +64. A terrain hit has no such UID.
// Filter only the physical result for that exact unit. Keep missile cleanup,
// suppression, collateral damage and other weapon types on their native path.
template<class Channel>
inline unsigned filter_atgm_damage(void* result,const void* ammo,const void* shot,
                                   unsigned type,unsigned victim,Channel current_channel){
    if(type!=2 || !result || !shot || victim==~0u || field<unsigned>(shot,4)!=victim ||
       field<unsigned>(shot,0x64)!=7 || !(field<float>(result,0xc)>0.f))return 0;
    const auto* row=ammunition(ammo);
    // C2BA70 reads the same live TBA maximum at +74 for channels 3 and 4.
    // Some HJ-10 variants legitimately support both channels.
    if(!row || !atgm_warhead(*row) || field<float>(ammo,0x74)>0.f)return 0;
    const unsigned channel=current_channel(victim);
    if(channel!=3 && channel!=4)return 0;
    const float zero=0;
    std::memcpy(static_cast<unsigned char*>(result)+0xc,&zero,sizeof(zero));
    return channel;
}
}
