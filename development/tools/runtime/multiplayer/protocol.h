#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cmath>
#include <tuple>
#include <set>
#include <vector>

namespace rd::mp {
// Native tactical record 07 copies bytes 0..8 and 12..35 of the command.
// Use no pointers, process IDs or compiler padding in the extension payload.
using Wire=std::array<unsigned,9>;
static_assert(sizeof(Wire)==36);
constexpr unsigned magic=0x31444d52, version=0x31504d52;
enum class Op : unsigned { Smoke=1, Drone, Engineer, Release, Deck, EngineerOff, Add, Undo, Board };
struct Action {
    Op op{};
    unsigned serial=0, item=0, ride=0, rank=0, cost=0, stock=0;
};
inline bool edit(Op op){return op==Op::Add||op==Op::Undo;}
// A burst may contain multiple edits on the same anchor. A boarding
// command is a barrier on both sides and must be acknowledged alone.
inline bool can_send(Op head,Op op,bool first,unsigned sent,unsigned tick){
    return (first||(edit(head)&&edit(op))) && (sent==~0u||tick-sent>=25);
}
inline Wire encode(Action a){
    return {0,0,0,magic,version,a.serial,static_cast<unsigned>(a.op),
            a.item|(a.ride<<8)|(a.rank<<16),a.cost|(a.stock<<16)};
}
inline bool tagged(const Wire& w){return w[3]==magic && w[4]==version;}
inline bool decode(const Wire& w,Action& a){
    if(!tagged(w)||w[0]||w[1]||(w[2]&255)||!w[5]||!w[6]||w[6]>static_cast<unsigned>(Op::Board))return false;
    a={static_cast<Op>(w[6]),w[5],w[7]&255,(w[7]>>8)&255,w[7]>>16,w[8]&65535,w[8]>>16};
    if(a.op==Op::Add)return a.rank<=4 && a.cost && a.cost<=2000 && a.stock && a.stock<=512;
    if(a.op==Op::Undo)return w[7]<256 && !w[8];
    return !w[7]&&!w[8];
}
// One serial per selected unit, scoped to its owner and this battle only.
// Out-of-order delivery must not discard an unrelated command.
struct Seen {
    std::set<std::pair<unsigned,unsigned>> seen;
    bool first(unsigned owner,unsigned serial){return serial && seen.emplace(owner,serial).second;}
};
inline unsigned mix(unsigned n,unsigned value){
    unsigned h=(n^value)*16777619u;
    h^=h>>16;
    h*=0x7feb352du;
    return h^(h>>15);
}
inline unsigned quant(double x){
    if(!std::isfinite(x)||std::abs(x)>100000000.)return 0x80000000u;
    return static_cast<unsigned>(std::lround(x*8.));
}
template<class V> unsigned location(const V& v){
    return mix(mix(mix(2166136261u,quant(v.x)),quant(v.y)),quant(v.z));
}
template<class V> unsigned path(const V& start,const V& goal){
    return mix(mix(2166136261u,location(start)),location(goal));
}
template<class V> auto xyz(const V& v){return std::make_tuple(v.x,v.y,v.z);}

// Native entity slots differ between peers. Keep them for lookups, but
// advance simultaneous contacts in flight order, never in slot order.
template<class Table,class State>
auto flight_order(Table& table,State state){
    std::vector<typename Table::iterator> rows;
    rows.reserve(table.size());
    for(auto it=table.begin();it!=table.end();++it)rows.push_back(it);
    std::sort(rows.begin(),rows.end(),[&](auto a,auto b){
        return state(a->second)<state(b->second);
    });
    return rows;
}
template<class Flight>
auto flight_key(unsigned born,const Flight& f,unsigned sequence){
    return std::make_tuple(born,xyz(f.goal),xyz(f.p),xyz(f.v),sequence);
}
} // namespace rd::mp
