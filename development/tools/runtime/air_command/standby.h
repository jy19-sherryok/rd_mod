#pragma once

// Read-only UI handoff between the offline cargo and airport plugins.
// Pack uses the same four words as the game's card constructor.
namespace rd::standby {
struct Pack {
    void* unit;
    void* transport;
    void* secondary;
    unsigned rank;
};
struct Card {Pack pack;unsigned item,quantity;wchar_t name[32];};
struct Snapshot {
    unsigned revision,total,points,size;
    bool (__cdecl* refund)(void* context,unsigned item,unsigned expected);
    unsigned landing_total,landing_points;
    bool landing;
    Card cards[15];
};
using Read=bool (__cdecl*)(Snapshot*,unsigned);
}
