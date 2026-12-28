#pragma once
#include <cstdint>

namespace ub {
// Retail's spatial links occupy 16 bytes. Keep the FIFO and live bit
// outside the link: writes to a retired link cannot alter the next address.
// The caller serializes take/release. No engine object owns this storage.
template<unsigned N> struct SpatialNodes {
    struct alignas(16) Link { unsigned words[4]; };
    static_assert(sizeof(Link)==16);
    Link links[N]{};
    unsigned retired[N]{};
    bool live[N]{};
    unsigned created=0,head=0,available=0;
    bool owns(void* p) const {
        auto delta=reinterpret_cast<uintptr_t>(p)-reinterpret_cast<uintptr_t>(links);
        return delta<sizeof links && delta%sizeof(Link)==0;
    }
    void* take() {
        unsigned i;
        if(created<N) i=created++;
        else {
            if(!available) return nullptr;
            i=retired[head];
            head=(head+1)%N;
            --available;
        }
        live[i]=true;
        return &links[i];
    }
    bool release(void* p) {
        if(!owns(p)) return false;
        auto i=static_cast<Link*>(p)-links;
        if(!live[i]) return false;
        live[i]=false;
        retired[(head+available)%N]=static_cast<unsigned>(i);
        ++available;
        return true;
    }
};
}
