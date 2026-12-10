#include "policy.h"
#include <cassert>
#include <limits>
using namespace rd::engineer;
int main(){
    std::vector<Candidate> wrecks{{8,{100,0}},{4,{200,0}},{2,{500,0}},{1,{501,0}}};
    assert(nearest({},500,wrecks)==8);
    // Re-evaluate from the arrival position, not the activation position.
    wrecks.erase(wrecks.begin());assert(nearest({400,0},500,wrecks)==2);
    assert(nearest({1001,0},500,wrecks)==1);
    assert(nearest({1002,0},500,wrecks)==~0u);
    std::vector<Candidate> ties{{9,{-10,0}},{3,{10,0}}};assert(nearest({},10,ties)==3);
    ties[1].position.x=std::numeric_limits<double>::quiet_NaN();assert(nearest({},10,ties)==9);
    Channel a,b;a.start();b.start();a.acquire(8);b.acquire(8);
    a.observe(100,{}, {25,0},25,5);
    assert(!a.ready(104,{}, {25,0},25));assert(a.ready(105,{}, {25,0},25));
    a.completed(105,50);
    // Another engineer's removal does not consume B's ammunition/cooldown.
    b.acquire(4);b.observe(106,{200,0},{200,0},25,5);
    assert(!b.ready(110,{200,0},{200,0},25));assert(b.ready(111,{200,0},{200,0},25));
    b.completed(111,50);assert(a.due==155&&b.due==161);
    // Cancel/regroup/restart cannot bypass A's individual reload.
    a.stop();a.start();a.acquire(2);a.observe(120,{500,0},{500,0},25,5);
    assert(!a.ready(154,{500,0},{500,0},25));assert(a.ready(155,{500,0},{500,0},25));
    // Leaving contact or changing the target restarts the one-second aim.
    a.observe(156,{0,0},{26,0},25,5);assert(!a.aiming);
    a.observe(157,{0,0},{25,0},25,5);assert(!a.ready(161,{0,0},{25,0},25));
    assert(a.ready(162,{0,0},{25,0},25));a.acquire(9);assert(!a.aiming);
    a.stop();assert(!a.ready(500,{}, {},25));assert(a.target==~0u);
}
