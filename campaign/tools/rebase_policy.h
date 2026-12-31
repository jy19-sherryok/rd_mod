#pragma once

namespace ub::rebase {
// One bit per deck. Higher bits are preferred, independently of pawn order.
enum class Role : unsigned char {
    None=0, Liaoning=1, Shandong=2, Fujian=4, Type004=8, Type075=16, Type076=32,
    Fifteen=64, Catapult, Drone, Fifty
};
constexpr unsigned decks(Role wing) {
    using R=Role;
    constexpr unsigned modern=unsigned(R::Fujian)|unsigned(R::Type004);
    switch(wing) {
    case R::Fifteen: return modern|unsigned(R::Liaoning)|unsigned(R::Shandong);
    case R::Catapult: return modern;
    case R::Drone: return modern|unsigned(R::Type075)|unsigned(R::Type076);
    case R::Fifty: return unsigned(R::Type004);
    default: return 0;
    }
}
constexpr unsigned invalid=~0u;
struct Choice {
    Role wing;
    unsigned home;
    bool sea;
    unsigned best=0, target=invalid;

    void offer(unsigned id,Role hull,bool airport,bool friendly) {
        if(!friendly || id==invalid || !decks(wing)) return;
        const unsigned rank=sea ? unsigned(hull) : unsigned(airport);
        if(!rank || (sea && (rank>=64 || !(decks(wing)&rank)))) return;
        if(rank>best || (rank==best && id==home)) {
            best=rank;
            target=id;
        }
    }
    // Include the current ship only when present in this sector. If a
    // destination disappears before execution, retain the old assignment.
    unsigned result() const {return target==invalid ? home : target;}
};
}
