#include "policy.h"
#include <cassert>
#include <limits>
int main() {
    using rd::firefighter::inside;
    assert(inside(3,4,0,0,5));
    assert(!inside(3,4.001f,0,0,5));
    assert(inside(-100003,-100004,-100000,-100000,5));
    assert(inside(1,2,1,2,0));
    assert(!inside(1,2,1,2,-1));
    assert(!inside(std::numeric_limits<float>::infinity(),0,0,0,5));
    assert(!inside(0,0,0,0,std::numeric_limits<float>::quiet_NaN()));
}
