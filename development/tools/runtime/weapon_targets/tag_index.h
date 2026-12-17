#pragma once
#include "policy.h"
#include "weapon_targets_data.h"

namespace rd::weapon_targets::tags {
using data::Tag;
using Mask=std::uint64_t;
constexpr Mask bit(Tag t){return static_cast<Mask>(t);}
constexpr bool has(Mask m,Tag t){return (m&bit(t))!=0;}
constexpr bool matches(Mask m,Mask required,Mask excluded=0){
    return (m&required)==required && (m&excluded)==0;
}
template<class Table>
inline const typename Table::value_type* find(const Table& rows,const data::Guid& guid) {
    const auto it=std::lower_bound(rows.begin(),rows.end(),guid,
        [](const auto& row,const auto& key){return row.guid<key;});
    return it!=rows.end() && it->guid==guid ? &*it : nullptr;
}
inline Kind target_kind(const data::Target* row) {
    if(!row)return Kind::Other;
    if(has(row->tags,Tag::T_PROTECTED))return Kind::ProtectedAPS;
    if(has(row->tags,Tag::T_FPV))return Kind::FPV;
    const Kind kind=static_cast<Kind>(row->kind);
    if(kind==Kind::InfraredAA && has(row->tags,Tag::T_FIXED_WING_AAM))return Kind::FixedWingIR;
    return kind;
}
// Loitering payloads acquire their actual victim after launch. Only that
// acquisition rolls ECM, never the mortar order that created the flight.
inline bool native_ecm(const data::Ammo* ammo) {
    return ammo && has(ammo->tags,Tag::T_ECM_SENSITIVE) && !has(ammo->tags,Tag::T_LOITERING);
}
}
