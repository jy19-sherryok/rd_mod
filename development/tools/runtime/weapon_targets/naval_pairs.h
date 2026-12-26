#pragma once
#include "weapon_targets_data.h"

namespace rd::naval {
namespace data=rd::weapon_targets::data;

// Purchase restrictions apply to the spawn command only. Bare Sovremenny
// orders also need the working hull to recover a visitor later.
struct DeckPair {
    const data::Guid &main,&option,&solo,&ship,&heli,&parked;
};
inline const DeckPair deck_pairs[]{
    {data::naval_main,data::naval_option,data::naval_ship,data::naval_ship,data::naval_heli,data::naval_parked},
    {data::landing_main,data::landing_option,data::landing_ship,data::landing_ship,data::landing_heli,data::landing_parked},
    {data::orca_main,data::orca_option,data::orca_ship,data::orca_ship,data::orca_heli,data::orca_parked},
    {data::lst_main,data::lst_option,data::lst_ship,data::lst_ship,data::lst_heli,data::lst_parked},
    {data::san_main,data::san_option,data::san_ship,data::san_ship,data::san_heli,data::san_parked}
};
template<class Match>
inline const DeckPair* deck_purchase(const void* main,const void* option,Match matches){
    for(const auto& entry:deck_pairs){
        if(matches(main,entry.main)&&(!option||matches(option,entry.option)))return &entry;
    }
    return nullptr;
}
// Pad coordinates belong to the receiving ship. The parked mesh always
// follows the real aircraft, including at the forward station of a Type 071.
template<class Unit,class Match>
inline const data::Guid* parked_view(Unit heli,Match matches){
    for(const auto& pair:deck_pairs)if(matches(heli,pair.heli))return &pair.parked;
    for(const auto& visitor:data::naval_visitors)if(matches(heli,visitor.heli))return &visitor.parked;
    return nullptr;
}
template<class Unit,class Match>
inline const DeckPair* physical_deck(Unit ship,Match matches){
    for(const auto& pair:deck_pairs)if(matches(ship,pair.ship))return &pair;
    return nullptr;
}
template<class Unit,class Match>
inline bool accepts(Unit ship,Unit heli,Match matches){
    return physical_deck(ship,matches)&&parked_view(heli,matches);
}
inline constexpr float ship_metre=337.2578125f*1.3f/210.f*100.f;
inline constexpr float orca_pad[]{-21.f*ship_metre,0.f,4.81f*ship_metre};
inline constexpr float lst_pad[]{-45.f*ship_metre,0.f,11.73f*ship_metre};
}
