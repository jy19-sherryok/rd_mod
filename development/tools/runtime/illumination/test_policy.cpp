#include "policy.h"
#include <cassert>
#include <limits>
int main(){
    using namespace rd::illumination;
    const std::vector<Area> areas{{0,0,100},{10,0,110}};
    assert(factor(areas,0,0,99,75,10,.5f)==1);
    assert(factor(areas,0,0,100,75,10,.5f)==.5f);
    assert(factor(areas,5,0,120,75,10,.5f)==.5f);
    assert(factor(areas,20,0,120,75,10,.5f)==.5f);
    assert(factor(areas,20.01f,0,120,75,10,.5f)==1);
    assert(factor(areas,-10,0,175,75,10,.5f)==1);
    assert(factor(areas,10,0,184,75,10,.5f)==.5f);
    assert(factor(areas,10,0,185,75,10,.5f)==1);
    assert(!inside(std::numeric_limits<float>::quiet_NaN(),0,0,0,10));
    assert(!inside(0,0,0,0,-1));
}
