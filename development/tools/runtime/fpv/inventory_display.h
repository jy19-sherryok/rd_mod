#pragma once
#include <algorithm>
#include <string>

namespace rd::fpv {
// UI consumes simulation snapshots only. Selection keeps the original minimum
// remaining rule, with no fixed two-round ceiling or denominator.
struct InventoryDisplay {
    unsigned remaining=~0u,capacity=~0u;
    void include(unsigned rounds,unsigned maximum) {
        remaining=std::min(remaining,rounds);
        capacity=std::min(capacity,maximum);
    }
    std::string label() const {
        return "drone("+std::to_string(remaining==~0u?0:remaining)+"/"+
            std::to_string(capacity==~0u?0:capacity)+")";
    }
};
}
