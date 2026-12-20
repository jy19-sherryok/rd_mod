#pragma once
#include <algorithm>

namespace rd::spatial {
// GeoDb stores an ordered set of rows per cell. Positions may have moved
// since its last rebuild. Only the registered pointer identifies this row.
struct Row { void* position; float radius,x,y; };
inline unsigned find(const Row* rows,unsigned n,const void* position) {
    for(unsigned i=0;i<n;++i)if(rows[i].position==position)return i;
    return n;
}
template<class Erase>
bool erase_registered(unsigned* offsets,unsigned cells,unsigned count,unsigned index,Erase erase) {
    if(!offsets || !cells || index>=count || offsets[0] || offsets[cells]!=count)return false;
    auto* end=offsets+cells+1;
    auto* next=std::upper_bound(offsets,end,index);
    if(next==offsets || next==end || next[-1]>index || *next<=index)return false;
    if(!erase(index))return false;
    for(;next!=end;++next)--*next;
    return true;
}
template<class Valid>
unsigned compact(void** rows,unsigned n,Valid valid) {
    unsigned out=0;
    for(unsigned i=0;i<n;++i)if(valid(rows[i]))rows[out++]=rows[i];
    return out;
}
}
