#pragma once
#include "weapon_targets_data.h"

namespace rd::naval {
namespace data=rd::weapon_targets::data;

// Each row describes one legal menu pair and both spawn paths. Use the
// same record when resolving a returning helicopter or its deck visual.
struct DeckPair {
    const data::Guid &main,&option,&solo,&ship,&heli,&parked;
};
inline const DeckPair deck_pairs[]{
    {data::naval_main,data::naval_option,data::naval_solo,data::naval_ship,data::naval_heli,data::naval_parked},
    {data::landing_main,data::landing_option,data::landing_ship,data::landing_ship,data::landing_heli,data::landing_parked},
    {data::orca_main,data::orca_option,data::orca_ship,data::orca_ship,data::orca_heli,data::orca_parked}
};
template<class Match>
inline const DeckPair* deck_purchase(const void* main,const void* option,Match matches){
    for(const auto& entry:deck_pairs){
        if(matches(main,entry.main)&&(!option||matches(option,entry.option)))return &entry;
    }
    return nullptr;
}
inline constexpr float ship_metre=337.2578125f*1.3f/210.f*100.f;
inline constexpr float orca_pad[]{-21.f*ship_metre,0.f,4.81f*ship_metre};
}
