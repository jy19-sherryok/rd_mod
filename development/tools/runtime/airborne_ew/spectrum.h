#pragma once
#include "spectrum_data.h"
#include <algorithm>
#include <cstring>
#include <iterator>

namespace rd::spectrum {
using data::Guid;
template<class Table>
inline const typename Table::value_type* lookup(const Table& rows,const Guid& guid) {
    const auto it=std::lower_bound(rows.begin(),rows.end(),guid,
        [](const auto& row,const Guid& key){return row.guid<key;});
    return it!=rows.end() && it->guid==guid?&*it:nullptr;
}
inline constexpr char prefix[]="RDEW0530";
inline Guid variant(unsigned index,unsigned level){
    Guid key{};
    std::memcpy(key.data(),prefix,8);
    std::memcpy(key.data()+8,&index,4);
    std::memcpy(key.data()+12,&level,4);
    return key;
}
inline const data::Round* base(const Guid& key){
    if(std::memcmp(key.data(),prefix,8))return nullptr;
    unsigned index,level;
    std::memcpy(&index,key.data()+8,4);
    std::memcpy(&level,key.data()+12,4);
    return index<data::rounds.size() && level<std::size(data::tiers)?&data::rounds[index]:nullptr;
}
inline Guid canonical(const Guid& key){
    auto* row=base(key);
    return row?row->guid:key;
}
inline unsigned tier(float factor){
    const auto first=std::begin(data::tiers),last=std::end(data::tiers);
    auto it=std::lower_bound(first,last,factor);
    if(it!=first && (it==last || factor-it[-1]<*it-factor))--it;
    return static_cast<unsigned>(it-first);
}
struct Network {
    unsigned awacs=0;
    std::array<unsigned,4> jammers{};
    void add(unsigned allied_awacs,unsigned hostile_ew){
        awacs=std::max(awacs,allied_awacs);
        for(auto& x:jammers)if(hostile_ew>x)std::swap(x,hostile_ew);
    }
    float ratio() const {
        const double ew=jammers[0]+jammers[1]/3.+jammers[2]/6.+jammers[3]/10.;
        return static_cast<float>((100.+awacs)/(100.+ew));
    }
};
inline float local(float m,unsigned kind,bool protected_here){
    return (kind==0 || kind==2) && protected_here && m<1.f?(1.f+m)*.5f:m;
}
}
