#include "policy.h"
#include "../missile/retarget.h"
#include <cassert>
#include <limits>
using namespace rd::datalink;
int main(){
    // A temporary loss of sight never frees a valid reservation, even if
    // the native shot was automatically assigned. A stale sighting cannot
    // keep a recycled UID, an embarked unit or a changed channel alive.
    assert(contact(false,true,false)==Contact::Release);
    assert(contact(false,true,true)==Contact::Sample);
    assert(contact(true,true,true)==Contact::Sample);
    assert(contact(true,true,false)==Contact::Hold);
    assert(contact(true,false,true)==Contact::Release);
    assert(contact(true,false,false)==Contact::Release);
    // A visible helicopter taking off before registration loses its
    // provisional ATGM lock. Neither visibility nor a stale sighting can
    // make the wrong channel eligible. An unseen legal lock is retained.
    {
        Acquisition pending;
        rd::missile::RetargetState lock;
        lock.enabled=true;lock.target=42;lock.identity=123;
        rd::missile::BoundTarget unit;
        unit.identity=lock.identity;unit.active=unit.enemy=unit.targetable=true;
        const bool provisional=provisional_lock(false,false,false,lock.target);
        assert(provisional);
        assert(!provisional_lock(false,false,false,none)); // ground point
        assert(!provisional_lock(false,false,true,42));    // ballistic bomb
        assert(!provisional_lock(false,true,false,42));    // explicit order
        assert(!provisional_lock(true,false,false,42));    // first scan
        for(bool visible:{true,false}){
            unit.channel=true;
            assert(contact(provisional,!rd::missile::binding_loss(lock,unit),visible)==
                   (visible?Contact::Sample:Contact::Hold));
            unit.channel=false;
            assert(contact(provisional,!rd::missile::binding_loss(lock,unit),visible)==Contact::Release);
            assert(refresh_action(false,lock.target,none,lock.target)==Refresh::Release);
            assert(refresh_action(false,none,none,none)==Refresh::Native);
        }
        assert(!pending.can_reselect(lock.enabled,lock.spent) && pending.due(true,3));
        pending.sampled(3,true);
        assert(pending.can_reselect(lock.enabled,lock.spent));
    }
    assert(reachable({10,20,40},{10,23,44},75,80));
    assert(!reachable({10,20,40},{10,23,44},75.1,80));
    assert(!reachable({},{},80,80));
    assert(!reachable({},{},0,std::numeric_limits<double>::infinity()));
    assert(!reachable({},{0,0,std::numeric_limits<double>::quiet_NaN()},0,80));
    // An explicit order owns its exact victim even when all reservations
    // are full. Registration must not trigger an automatic assignment.
    Acquisition manual;
    manual.sampled(3,true);
    assert(!manual.due(false,3) && !manual.due(true,4) && !manual.due(true,500));
    for(bool registered:{false,true})for(bool tgs:{false,true}){
        auto lost=manual;
        lost.release_order(6,registered,tgs);
        assert(!lost.due(true,6));
        assert(lost.due(true,7)==!(registered && tgs));
        assert(lost.can_reselect(tgs,false)==(registered && tgs));
        assert(!lost.can_reselect(tgs,true));
    }
    assert(refresh_action(true,42,42,42)==Refresh::BombPoint);
    assert(refresh_action(false,42,42,42)==Refresh::Native);
    assert(refresh_action(false,42,43,42)==Refresh::Bind);
    assert(refresh_action(false,42,none,42)==Refresh::Release);
    assert(refresh_action(false,none,none,none)==Refresh::Native);
    assert(refresh_action(false,none,43,none)==Refresh::Bind);
    assert(refresh_action(false,none,43,43)==Refresh::Native);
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
    // Fixed release-heading sector, inclusive at 6000m and +/-60 degrees.
    const double r=6000,edge=std::sqrt(3.)*3000;
    assert(in_sector({}, {2,0,0},{3000,edge,900},r,.5));
    assert(in_sector({}, {2,0,0},{3000,-edge,-50},r,.5));
    assert(!in_sector({}, {1,0,0},{2999,edge,0},r,.5));
    assert(!in_sector({}, {1,0,0},{-1,0,0},r,.5));
    assert(!in_sector({}, {1,0,0},{6000.01,0,0},r,.5));
    assert(in_sector({10,20,0}, {0,1,0},{10,6020,0},r,.5));
    assert(!in_sector({}, {},{1,0,0},r,.5));
    std::vector<Target> cone{{1,0,1,{-10,0,0},0},{2,1,2,{5000,0,0},0}};
    assert(choose({},r,limits,cone,{1,0,0},.5)==2);
    Acquisition waiting;assert(!waiting.due(false,1)&&waiting.due(true,1));
    waiting.sampled(1,false);assert(!waiting.due(true,1)&&waiting.due(true,2));
    assert(!waiting.can_reselect(true,false));
    std::vector<Target> late;
    assert(choose({},r,limits,late,{1,0,0},.5)==none);
    late.push_back({50,1,50,{5000,0,1000},0}); // helicopter appears during fall
    assert(choose({},r,limits,late,{1,0,0},.5)==50);
    waiting.sampled(2,true);assert(!waiting.due(true,2)&&!waiting.due(true,200));
    // Losing the first acquired target releases capacity, not the search lock.
    late.clear();assert(!waiting.due(true,201));
    assert(!waiting.can_reselect(false,false));
    // Registration after a right click cannot reopen the broad LINK
    // search. A distant loss must leave the one close-range attempt intact.
    auto ordered=manual;
    ordered.release_order(202,true,true);
    rd::missile::RetargetState seeker;
    seeker.target=50;seeker.enabled=true;seeker.last_seen={4000,0,0};
    for(double x:{0.,1900.,2475.}){
        const rd::missile::SearchWindow w{{x,0,0},{1,0,0}};
        assert(!ordered.due(true,203) && ordered.can_reselect(true,seeker.spent));
        assert(rd::missile::search_overlap(seeker.last_seen,w)==(x>=2250.));
        assert(rd::missile::wait_for_search(seeker.last_seen,w,false));
    }
    rd::missile::TargetCandidate replacement;
    replacement.id=51;replacement.identity=51;replacement.position={3500,0,0};
    replacement.alive=replacement.visible=replacement.enemy=replacement.legal=true;
    const rd::missile::SearchWindow overlap{{2475,0,0},{1,0,0}};
    assert(!rd::missile::wait_for_search(seeker.last_seen,overlap,true));
    assert(rd::missile::choose_replacement(seeker,{replacement},overlap).id==51);
    assert(!ordered.can_reselect(true,seeker.spent) && !ordered.due(true,204));
    for(bool eligible:{false,true}){
        rd::missile::RetargetState state;
        state.enabled=true;state.target=50;state.last_seen={500,0,0};
        assert(waiting.can_reselect(state.enabled,state.spent));
        rd::missile::TargetCandidate candidate;
        candidate.id=52;candidate.identity=52;candidate.position=state.last_seen;
        candidate.alive=candidate.visible=candidate.enemy=true;candidate.legal=eligible;
        const rd::missile::SearchWindow window{{},{1,0,0}};
        auto choice=rd::missile::choose_replacement(state,{candidate},window);
        assert(choice.id==(eligible?52u:none));
        assert(!waiting.can_reselect(state.enabled,state.spent) && !waiting.due(true,202));
    }
    const auto s=advance({0,0,10000},{39000,0,0},{10000,0,0},0,117000,156000,.785398,421.83005);
    assert(std::abs(s.velocity.z+421.83005)<1e-6);assert(s.position.z<10000);assert(s.velocity.x<39000);
    const auto t=advance({0,0,10000},{39000,0,0},{0,10000,0},0,117000,156000,.785398,421.83005);
    assert(std::atan2(t.velocity.y,t.velocity.x)<=.785398*.2+1e-8);
}
