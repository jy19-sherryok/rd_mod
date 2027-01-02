#include "retarget.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <limits>
using namespace rd::missile;
static TargetCandidate candidate(unsigned id,Vec3 position,unsigned company=20,std::uintptr_t card=200) {
    return {id,company,1000+id,card,position,true,true,true,true};
}
static RetargetState state() { return {1,20,1001,200,{650,0,0},true,false}; }
static const SearchWindow window{{0,0,0},{1,0,0}};
static RetargetChoice select(std::vector<TargetCandidate> options) {
    auto s=state(); return choose_replacement(s,options,window);
}
static void test_direct_order() {
    AttackOrders orders;
    const OrderEntity aircraft{88,1001},card{89,1002},tank{45,1003},platoon{46,1004},other_card{44,1005};
    // Simulated right-click on a company, followed by an AI order and a
    // two-round release. A selected member is fixed at each launch.
    orders.remember(1,0x27,1,card,platoon);
    orders.remember(2,6,1,card,{});
    for(unsigned i=0;i<2;++i)assert(orders.matches(card,tank,platoon));
    assert(!orders.matches(card,tank,other_card));
    assert(!orders.matches(card,{},platoon));
    assert(!orders.matches({89,1015},tank,platoon));
    assert(!orders.matches(card,tank,{46,1009}));
    assert(!orders.matches(aircraft,tank,platoon));
    orders.remember(1,0x27,1,card,{});
    assert(!orders.matches(card,tank,platoon)); // move to point
    orders.remember(1,0x27,1,aircraft,tank);
    assert(orders.matches(aircraft,tank,platoon));
    assert(!orders.matches(aircraft,{45,1009},platoon));
    orders.remember(1,0x13,9,aircraft,tank);
    assert(!orders.matches(aircraft,tank,platoon)); // Fire Pos
    orders.remember(1,0x27,30,aircraft,tank);
    assert(!orders.matches(aircraft,tank,platoon));
    orders.remember(2,0x27,1,card,platoon);
    assert(orders.pending.empty());
    // A player can command an individual target or the native company.
    assert(directed_shot(3,20,20,false,no_target));
    assert(directed_shot(3,20,3,false,no_target));
    assert(directed_shot(3,20,no_target,true,20));
    assert(directed_shot(3,20,no_target,true,3));
    assert(!directed_shot(3,20,no_target,true,4)); // different turret
    assert(!directed_shot(3,20,no_target,false,3)); // automatic fire
    assert(!directed_shot(3,no_target,no_target,false,no_target));
    assert(!directed_shot(3,no_target,no_target,true,no_target));
    assert(!directed_shot(no_target,20,20,true,no_target)); // Fire Pos
    auto s=state();
    s.designated=true;
    const BoundTarget valid{s.identity,true,true,false,true,true};
    const auto other=candidate(2,{650,0,0});
    for(int i=0;i<30;++i) {
        assert(!release_invalid(s,valid));
        assert(choose_replacement(s,{other},window).id==no_target && !s.spent);
    }
    for(unsigned loss=0;loss<6;++loss){
        auto test=s;auto u=valid;
        if(loss==0)u.active=false;
        if(loss==1)u.enemy=false;
        if(loss==2)u.embarked=true;
        if(loss==3)u.targetable=false;
        if(loss==4)u.channel=false;
        if(loss==5)++u.identity;
        assert(release_invalid(test,u) && !test.designated);
        assert(!release_invalid(test,u));
        assert(choose_replacement(test,{other},window).id==2 && test.spent);
        assert(choose_replacement(test,{other},window).id==no_target);
    }
}
static void test_autonomous_lock() {
    assert(autonomous_lock(true,false,true));
    assert(!autonomous_lock(true,true,true));   // LINK
    assert(!autonomous_lock(true,false,false)); // continuous guidance
    assert(!autonomous_lock(false,false,true)); // no TGS
    auto s=state();
    auto target=candidate(s.target,{650,0,0});
    BoundTarget unit{s.identity,true,true,false,true,true};
    assert(track_visible(s,target));
    target.visible=false;
    target.position={990,30,0};
    for(int i=0;i<100;++i) {
        assert(!binding_loss(s,unit));
        assert(!track_visible(s,target));
        assert(!s.spent && s.last_seen.x==650 && s.last_seen.y==0);
    }
    target.visible=true;
    assert(!binding_loss(s,unit) && track_visible(s,target) && s.last_seen.x==990);
    auto invalid=unit;
    invalid.channel=false; // e.g. landed helicopter takes off, no air channel
    assert(!std::strcmp(binding_loss(s,invalid),"unsupported-channel"));
    invalid=unit; invalid.embarked=true;
    assert(!std::strcmp(binding_loss(s,invalid),"embarked"));
    invalid=unit; invalid.targetable=false;
    assert(!std::strcmp(binding_loss(s,invalid),"untargetable"));
    invalid=unit; invalid.enemy=false;
    assert(!std::strcmp(binding_loss(s,invalid),"not-hostile"));
    invalid=unit; invalid.active=false;
    assert(!std::strcmp(binding_loss(s,invalid),"inactive"));
    invalid=unit; ++invalid.identity;
    assert(!std::strcmp(binding_loss(s,invalid),"missing-or-replaced"));
    assert(binding_loss(s,{}));
    auto hidden=candidate(2,{950,0,0});
    hidden.visible=false;
    auto next=candidate(3,{800,0,0});
    assert(choose_replacement(s,{hidden,next},window).id==3 && s.spent);
    s.target=next.id; s.identity=unit.identity=next.identity;
    next.visible=false;
    assert(!track_visible(s,next) && !binding_loss(s,unit));
    unit.embarked=true;
    assert(binding_loss(s,unit));
    hidden.visible=true;
    assert(choose_replacement(s,{hidden},window).id==no_target);
}
static void test_terminal_window() {
    // A destroyed ship left salvos from the same launch 1.3-8.9 km away.
    // Outside both search radii there is no possible candidate at all.
    auto s=state();
    for(double distance:{8928.,7139.6,1894.,1750.001}){
        s.last_seen={distance,0,0};
        assert(!search_overlap(s.last_seen,window));
        assert(wait_for_search(s.last_seen,window,false) && !s.spent);
    }
    // The leading edge is allowed: do not ignore real candidates here.
    s.last_seen={1750,0,0};
    assert(search_overlap(s.last_seen,window));
    assert(wait_for_search(s.last_seen,window,false));
    assert(!wait_for_search(s.last_seen,window,true));
    const auto edge=candidate(2,{1050,0,0});
    auto found=s;
    assert(choose_replacement(found,{edge},window).id==edge.id && found.spent);
    assert(search_overlap({1296.3,0,574.1},window));
    assert(wait_for_search({1296.3,0,574.1},window,false));
    assert(wait_for_search({1050,0,1},window,false)); // 3D
    s.last_seen={1050,0,0};
    assert(!wait_for_search(s.last_seen,window,false));
    assert(choose_replacement(s,{},window).id==no_target && s.spent);
    assert(choose_replacement(s,{edge},window).id==no_target);
    assert(!wait_for_search({NAN,0,0},window,false));
    assert(active_guidance(0,false,0,1));
    assert(active_guidance(1,false,999,1000));
    assert(!active_guidance(1,false,1000,1000));
    assert(!active_guidance(1,false,0,NAN));
    assert(!active_guidance(1,false,-1,1000));
    assert(!active_guidance(1,true,0,1000));
    for(unsigned mode:{2,3,4,5})assert(!active_guidance(mode,false,0,1000));
}
int main() {
    test_direct_order();
    test_autonomous_lock();
    test_terminal_window();
    // Every restriction applies to both priority tiers, with inclusive limits.
    assert(inside_search_window({350,0,0},{1050,0,0},window));
    assert(!inside_search_window({350,0,0},{1050.001,0,0},window));
    assert(!inside_search_window({349.999,0,0},{1050,0,0},window));
    assert(inside_search_window({500,0,0},{300,0,0},window));
    assert(!inside_search_window({500,0,0},{299.999,0,0},window));
    assert(!inside_search_window({0,0,0},{-500,0,0},window));
    const double pi=3.14159265358979323846;
    auto angle=[](double degrees) { return Vec3{600,600*std::tan(degrees*3.14159265358979323846/180),0}; };
    assert(inside_search_window({650,0,0},angle(30),window));
    assert(!inside_search_window({650,0,0},angle(30.001),window));
    // This is forward projection, so a slanted target 310m away can still
    // be excluded for having less than 300m along the current direction.
    assert(!inside_search_window({500,0,0},{310*std::cos(pi/6),155,0},window));
    // Radius and heading are 3D, translated with the missile, never the launcher.
    const SearchWindow climbing{{100,200,300},{1,0,1}};
    assert(inside_search_window({600,200,800},{600,200,800},climbing));
    assert(!inside_search_window({600,200,300},{600,200,300},climbing));
    assert(!inside_search_window({300,0,0},{300,0,1007},window)); // >1050 in 3D
    assert(!inside_search_window({650,0,0},{650,0,0},{{},{}}));
    auto bad=window; bad.forward.x=std::numeric_limits<double>::quiet_NaN();
    assert(!inside_search_window({650,0,0},{650,0,0},bad));
    assert(!inside_search_window({650,0,0},{0,0,0},window));

    const auto near=candidate(2,{649,0,0},30,300), group=candidate(3,{950,0,0});
    auto picked=select({near,group}); assert(picked.id==3 && picked.same_company);
    for(Vec3 outside: {Vec3{1351,0,0},Vec3{1050.001,0,0},Vec3{299.999,0,0},
                      Vec3{-300,0,0},angle(30.001)}) {
        picked=select({near,candidate(3,outside)});
        assert(picked.id==2 && !picked.same_company);
    }
    // Fallback is closest to last seen, not closest to missile; world coordinates break ties.
    assert(select({candidate(3,{310,0,0},30,300),near}).id==2);
    assert(select({candidate(3,{649,0,0},30,300),near}).id==no_target);
    auto reused=group; reused.company_identity=201;
    assert(select({near,reused}).id==2);
    auto original=candidate(1,{650,0,0});
    assert(select({original,near}).id==2);
    // Native eligibility excludes unsupported targets/infantry independently
    // of geometry and company. Hidden, dead, friendly, stale units never win.
    for(unsigned flag=0;flag<5;++flag) {
        auto invalid=group;
        switch(flag) {
        case 0: invalid.legal=false; break;
        case 1: invalid.visible=false; break;
        case 2: invalid.alive=false; break;
        case 3: invalid.enemy=false; break;
        default: invalid.identity=0; break;
        }
        assert(select({invalid,near}).id==2);
    }
    auto invalid=group; invalid.id=no_target;
    assert(select({invalid}).id==no_target);

    // Successful and unsuccessful searches both consume this missile's only
    // attempt. Other missiles keep independent attempts; second loss cannot retry.
    auto a=state(), b=state();
    assert(choose_replacement(a,{near},window).id==2 && a.spent && !b.spent);
    a.target=2; a.identity=near.identity;
    assert(choose_replacement(a,{group},window).id==no_target);
    assert(choose_replacement(b,{},window).id==no_target && b.spent);
    assert(choose_replacement(b,{group},window).id==no_target);
    auto disabled=state(); disabled.enabled=false;
    assert(choose_replacement(disabled,{group},window).id==no_target && !disabled.spent);

    // Last-visible cache tracks movement only while the original identity
    // remains alive, visible and hostile. Disappearance does not leak position.
    auto s=state(); auto sample=candidate(1,{700,0,0});
    assert(track_visible(s,sample) && s.last_seen.x==700);
    sample.position.x=900; sample.visible=false;
    assert(!track_visible(s,sample) && s.last_seen.x==700);
    sample.visible=true; sample.identity++;
    assert(!track_visible(s,sample) && s.last_seen.x==700);
    sample.identity--; sample.alive=false;
    assert(!track_visible(s,sample) && s.last_seen.x==700);
    sample.alive=true; sample.enemy=false;
    assert(!track_visible(s,sample) && s.last_seen.x==700);
    std::cout << "Retarget passed: one attempt, visibility/identity/legality, company priority, last-seen ranking, 700/1050/300m and 30deg 3D boundaries\n";
}
