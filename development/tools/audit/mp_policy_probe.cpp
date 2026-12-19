// The numeric ID examples below deliberately emulate 0.44 inputs. The
// decision probes use the current headers. For all old behavior use d9df2ad.
// Print counterexamples rather than asserting that future fixes must diverge.
#include <cmath>
#include <cstdio>
#include "../runtime/weapon_targets/cruise_policy.h"
#include "../runtime/weapon_targets/landing_policy.h"
#include "../runtime/weapon_targets/policy.h"
#include "../runtime/datalink/policy.h"
#include "../runtime/missile/retarget.h"
#include "../runtime/engineer/policy.h"

static void scenario(unsigned a, unsigned b) {
    using namespace rd;
    // Physical A always has y=+10, physical B has y=-10. Only their IDs change.
    auto name=[=](unsigned id){return id==a?'A':id==b?'B':'-';};
    auto link=datalink::choose({},1000,{1,1,1},
        {{a,0,1,{500,10,0},0},{b,0,2,{500,-10,0},0}});
    auto ai=engineer::nearest({},1000,{{a,{500,10}},{b,{500,-10}}});
    auto drone=loitering::choose({},{},{{a,1,{500,10,0}},{b,2,{500,-10,0}}},2.);
    missile::RetargetState s{};
    s.enabled=true;s.target=99;s.last_seen={500,0,0};
    auto choice=missile::choose_replacement(s,{
        {a,1,1,1,{500,10,0},true,true,true,true},
        {b,2,2,2,{500,-10,0},true,true,true,true}},{{},{1,0,0}});
    weapon_targets::Claim claimant{a,1,42};
    std::printf("A=%u B=%u LINK=%c engineer=%c loiter=%c retarget=%c A_yields=%d\n",
        a,b,name(link),name(ai),name(drone),name(choice.id),claimant.yields_to({b,1,41},true,true));
}

int main(){
    std::puts("0.44 legacy ID inputs");
    for(unsigned id:{0x41u,0x42u}){
        std::printf("AKD-20 source=%x",id);
        for(unsigned n=0;n<6;++n)
            std::printf(" %.4f",rd::cruise::azimuth_error(id,2618+n*5,6-n)*180./rd::loitering::pi);
        std::printf("\n");
    }
    // Match the reported headings. Attempt 1 for the first launch is inferred
    // from the angle; the trace itself does not carry a route attempt counter.
    struct Exit { unsigned id, cleared, attempt; };
    for(auto x:{Exit{26,338,1},Exit{30,343,0},Exit{34,348,0},
                Exit{38,353,0},Exit{21,373,0},Exit{48,378,0}})
        std::printf("landing id=%x freed=%u attempt=%u angle=%.1f id+1=%.1f\n",
            x.id,x.cleared,x.attempt,rd::landing::spread_angle(x.id,x.cleared,x.attempt),
            rd::landing::spread_angle(x.id+1,x.cleared,x.attempt));
    for(unsigned id:{0x41u,0x42u}){
        const unsigned seed=12u*0x9e3779b9u+1000u*0x85ebca6bu+id;
        std::printf("loiter source=%x sequence=12 tick=1000 ECM sample=%.6f\n",id,rd::loitering::sample(seed));
    }
    std::puts("Current decisions with swapped IDs");
    scenario(21,29);
    scenario(29,21);
    return 0;
}
