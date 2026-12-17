#pragma once

#include "tag_index.h"
#include "../smoke_self/native_spawn.h"

namespace rd::weapon_targets::panel {
using namespace rd::smoke::native;
using Token=std::uint64_t;

inline const void* ammunition(const void* mount){
    const auto* ammo=mount?field<const void*>(mount,0xc):nullptr;
    return ammo && field<unsigned>(ammo)==0x19b00ac?ammo:nullptr;
}
inline bool point_order(const void* mount){
    const auto* ammo=ammunition(mount);
    return ammo && field<data::Guid>(ammo,0xc)==data::salvo_command;
}

// The native HA bar uses a class-wide scale separate from its metre text.
// Rate only the real R-77 at 7700 m or above in the top (blue) band.
inline float range_bar(const void* mount,unsigned slot,float value,float maximum){
    if(slot!=0xc8 || value<=0)return value;
    const auto* ammo=ammunition(mount);
    if(ammo && field<data::Guid>(ammo,0xc)==data::salvo_source &&
       field<float>(ammo,0x7c)>=static_cast<float>(7700*kUnitsPerMetre))return maximum;
    return value;
}

// CBE370 writes one 8-byte value token into each of three parallel vectors.
// Only the game's allocator may grow these vectors. Their owner frees them.
struct Tokens {
    unsigned vtable,capacity,flags;
    unsigned char* values;
    unsigned count;
    void append(Token value){
        if(count==capacity)at<void (__thiscall*)(Tokens*)>(0xcc7020)(this);
        std::memcpy(values+count*8,&value,8);
        ++count;
    }
};
static_assert(sizeof(Tokens)==20);

inline unsigned append_traits(const void* const* mounts,unsigned count,Tokens* labels,Tokens* titles,Tokens* hints){
    tags::Mask mask=0;
    for(unsigned i=0;i<count;++i){
        const auto* ammo=ammunition(mounts[i]);
        if(!ammo)continue;
        const auto* row=tags::find(data::ammo,field<data::Guid>(ammo,0xc));
        if(row)mask|=row->tags;
    }
    const auto add=[&](const Token (&keys)[3]){
        labels->append(keys[0]);titles->append(keys[1]);hints->append(keys[2]);
    };
    if(tags::has(mask,data::Tag::T_DATALINK))add(data::panel_link);
    if(tags::has(mask,data::Tag::T_TGS))add(data::panel_tgs);
    return labels->count;
}

inline unsigned __cdecl traits(const void* const* mounts,unsigned count,Tokens* labels,Tokens* titles,Tokens* hints){
    using Native=unsigned (__cdecl*)(const void* const*,unsigned,Tokens*,Tokens*,Tokens*);
    const unsigned n=at<Native>(0xcbe370)(mounts,count,labels,titles,hints);
    if(!mounts||count>128||labels->count!=n||titles->count!=n||hints->count!=n)return n;
    return append_traits(mounts,count,labels,titles,hints);
}

// Private keys live in unites.dic alongside the weapon names. Keep the
// original interface dictionary for all other tokens, including TRT_FORMAT.
inline void* __fastcall text(void* self,void*,Token dictionary,Token key){
    for(unsigned i=0;i<3;++i){
        if(key==data::panel_link[i]||key==data::panel_tgs[i]){
            dictionary=field<Token>(reinterpret_cast<const void*>(0x2013538));
            break;
        }
    }
    return at<void* (__thiscall*)(void*,Token,Token)>(0x731110)(self,dictionary,key);
}
}
