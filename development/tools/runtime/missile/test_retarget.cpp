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
int main() {
    test_autonomous_lock();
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
