#pragma once
#include "naval_pairs.h"

// Tactical campaign tracking (131545). These are the live 48-byte records in
// TeamDeck, not the equally-sized records returned to the strategic inventory.
namespace ub::loss {
constexpr unsigned none=~0u;
struct Key {
    unsigned unit,vehicle,outer,level;
};
struct Slot {unsigned state,id;};
struct Record {
    unsigned serial,level,unit,name;
    Slot rider;
    unsigned vehicle;
    Slot ride;
    unsigned outer;
    Slot second;

    bool contains(unsigned descriptor) const {
        return descriptor && (descriptor==unit || descriptor==vehicle || descriptor==outer);
    }
    bool matches(const Key& key) const {
        return key.unit==unit && key.vehicle==vehicle && key.outer==outer && key.level==level;
    }
    const Slot& slot(int role) const {
        return role==0 ? rider : role==1 ? ride : second;
    }
    unsigned type(int role) const {
        return role==0 ? unit : role==1 ? vehicle : outer;
    }
};
static_assert(sizeof(Record)==0x30 && sizeof(Key)==0x10);
struct Hit {
    const Record* row=nullptr;
    int role=-1;
    bool bound(unsigned id) const {
        return row && row->slot(role).state==1 && row->slot(role).id==id;
    }
};
// Naval deployment exchanges the menu pair (ship, optional aircraft)
// for (aircraft, ship). Match only those exact catalog conversions.
template<class Match>
inline int deckRole(const Record& row,const Key& key,unsigned type,Match is) {
    if(!row.serial || row.level!=key.level || row.outer || key.outer) return -1;
    namespace wt=rd::weapon_targets::data;
    if(!key.vehicle && !row.vehicle && key.unit==type &&
       is(type,wt::zubr_ship) && is(row.unit,wt::zubr_main)) return 0;
    for(const auto& pair:rd::naval::deck_pairs) {
        if(!is(row.unit,pair.main)) continue;
        if(!key.vehicle && !row.vehicle && key.unit==type && is(type,pair.solo)) return 0;
        if(key.vehicle && row.vehicle && is(row.vehicle,pair.option) &&
           is(key.vehicle,pair.ship) && is(key.unit,pair.heli)) {
            if(type==key.vehicle) return 0;
            if(type==key.unit) return 1;
        }
    }
    return -1;
}
struct Deck {
    const Record* rows=nullptr;
    unsigned size=0;
    bool valid() const {return rows && size && size<=65536;}
    bool contains(unsigned type) const {
        if(valid()) for(unsigned i=0;i<size;++i)
            if(rows[i].serial && rows[i].contains(type)) return true;
        return false;
    }
    Hit bound(unsigned id) const {
        if(id!=none && valid()) for(unsigned i=0;i<size;++i)
            for(int role=0;role<3;++role) {
                Hit hit{rows+i,role};
                if(hit.bound(id)) return hit;
            }
        return {};
    }
    // A preflight check only. BF3E40 itself selects and updates the slot.
    // It consumes the first unoccupied slot of each role independently, so
    // equal squads and their vehicles may register in either order.
    Hit available(unsigned id,unsigned type,const Key& key) const {
        if(!valid() || id==none || !type || !key.unit || bound(id).row) return {};
        for(unsigned i=0;i<size;++i) {
            const auto& row=rows[i];
            if(!row.matches(key)) continue;
            for(int role=0;role<3;++role) {
                if(row.type(role)!=type || row.slot(role).state!=0) continue;
                if(!row.serial || row.slot(role).id!=none) return {};
                return {rows+i,role};
            }
        }
        return {};
    }
    template<class Match>
    Hit naval(unsigned id,unsigned type,const Key& key,Match is) const {
        if(!valid() || id==none || !type || !key.unit || bound(id).row) return {};
        for(unsigned i=0;i<size;++i) {
            const auto& row=rows[i];
            int role=deckRole(row,key,type,is);
            if(role>=0 && !row.slot(role).state && row.slot(role).id==none)
                return {rows+i,role};
        }
        return {};
    }
};
}
