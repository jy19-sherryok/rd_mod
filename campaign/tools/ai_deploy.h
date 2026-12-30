#pragma once
#include <cstddef>

namespace ub::deployment {
// The tactical AI stores one list of initial sector IDs per player. Landing
// sites and sector terrain are separate. A dry Alamo needs no road corridor.
struct Sectors {
    unsigned capacity, reserved;
    const int* ids;
    unsigned count;
};
struct Zone {
    int id;
    unsigned char pad[0x41-sizeof(int)];
    unsigned char seaEntry;
    unsigned char unused[10];
    unsigned terrain;
    unsigned char tail[0xf0-0x50];
};
struct Routes {
    unsigned char reserved[0x30];
    unsigned char land, sea;
};
static_assert(sizeof(Zone)==0xf0 && offsetof(Zone,terrain)==0x4c);
static_assert(offsetof(Zone,seaEntry)==0x41 && offsetof(Routes,land)==0x30);

// 1057443/1057455 set bit 0/1 respectively when over 20% of the AI terrain
// samples are land/sea. Keep ambiguous shoreline and maritime sectors native.
inline int eligible(const Routes* routes,bool campaign,unsigned phase,unsigned player,
                    const Sectors* starts,unsigned players,const Zone* zones,unsigned count) {
    if (!campaign || phase!=1 || !routes || routes->land || !routes->sea ||
        !zones || !count || count>4096 || !starts || player>=players || players>256) return -1;
    const auto& owned=starts[player];
    if (!owned.ids || owned.count>owned.capacity || owned.count>count) return -1;
    for (unsigned i=0;i<owned.count;++i) {
        const auto id=owned.ids[i];
        if (id<0) continue;
        for (unsigned j=0;j<count;++j) {
            const auto& z=zones[j];
            if (z.id==id && !z.seaEntry && (z.terrain&3)==1) return id;
        }
    }
    return -1;
}
}
