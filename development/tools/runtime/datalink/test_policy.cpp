#include "policy.h"
#include <cassert>
#include <limits>
using namespace rd::datalink;
int main(){
    const std::array<unsigned,3> limits{8,4,2};
    std::vector<Target> v{{9,1,1,{1,0,0},0},{2,0,2,{1000,0,0},7},{1,2,3,{0,0,0},0}};
    assert(choose({},1000,limits,v)==2);v[1].reserved=8;assert(choose({},1000,limits,v)==9);
    v[0].reserved=4;assert(choose({},1000,limits,v)==1);v[2].reserved=2;assert(choose({},1000,limits,v)==none);
    v[1].reserved=0;v[1].position.x=1000.01;assert(choose({},1000,limits,v)==none);
    v[1].position.x=std::numeric_limits<double>::quiet_NaN();assert(choose({},1000,limits,v)==none);
    // Fourteen sequential releases read the reservations of earlier live
    // rounds: eight tank, four vehicle, two infantry, then full. Expiry frees
    // capacity for a later release, with the same deterministic priority.
    std::vector<Target> stream{{30,2,3,{10,0,0},0},{20,1,2,{20,0,0},0},{10,0,1,{30,0,0},0}};
    for(unsigned i=0;i<14;++i){
        const unsigned id=choose({},1000,limits,stream);
        assert(id==(i<8?10u:i<12?20u:30u));
        for(auto& item:stream)if(item.id==id)++item.reserved;
    }
    assert(choose({},1000,limits,stream)==none);
    --stream[2].reserved;assert(choose({},1000,limits,stream)==10);
    std::vector<Target> ties{{2,0,1,{10,0,0},0},{1,0,2,{-10,0,0},0}};
    assert(choose({},1000,limits,ties)==1);
    const auto s=advance({0,0,10000},{39000,0,0},{10000,0,0},0,117000,156000,.785398,421.83005);
    assert(std::abs(s.velocity.z+421.83005)<1e-6);assert(s.position.z<10000);assert(s.velocity.x<39000);
    const auto t=advance({0,0,10000},{39000,0,0},{0,10000,0},0,117000,156000,.785398,421.83005);
    assert(std::atan2(t.velocity.y,t.velocity.x)<=.785398*.2+1e-8);
}
