#include "policy.h"
#include <cassert>
#include <limits>
int main() {
    using rd::ew::inside;
    assert(inside(2000,0,0,0));
    assert(!inside(2000.01,0,0,0));
    assert(inside(-2000,0,0,0));
    assert(inside(1200,1600,0,0));
    assert(!inside(1500,1500,0,0));
    assert(inside(520000+104000,520000,520000,520000,104000));
    assert(!inside(std::numeric_limits<double>::quiet_NaN(),0,0,0));
}
