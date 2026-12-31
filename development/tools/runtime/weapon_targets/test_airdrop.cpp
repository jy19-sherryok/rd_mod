#include "airdrop_policy.h"
#include "landing_policy.h"
#include <cassert>
#include <cstdio>
using namespace rd::airdrop;

static void test_dry_unload(){
    using namespace rd::landing;
    static_assert(on_land(1)&&on_land(4)&&!on_land(2)&&!on_land(0)&&!on_land(~0u));
    static_assert(dry_terrain(1,1)&&dry_terrain(1,0x10000));
    for(auto layer:{0u,2u,4u,~0u})assert(!dry_terrain(layer,1));
    for(auto terrain:{0u,2u,4u,32u,64u,128u,0x100u,0x800u,0x1000u,0x400000u,0x1000000u,~0u})
        assert(!dry_terrain(1,terrain));
    struct Point{float x,y,z;};
    Point origin{},point{9000.f,0,0};
    std::vector<Point> occupied;
    auto dry=[](Point& p){p.z=150.f;return true;};
    auto land=[](Point){return 1u;};
    assert(dry_site(origin,point,occupied,dry,land)&&point.z==150.f);
    assert(!dry_site(origin,point,occupied,dry,[](Point p){return p.x==4500.f?2u:1u;}));
    assert(!dry_site(origin,point,occupied,[](Point& p){return p.x>=8000.f;},land));
    assert(!dry_site(origin,point,occupied,[](Point& p){p.z=p.y;return true;},land));
    auto free_point=[&](Point& p){return dry_site(origin,p,occupied,dry,land);};
    for(unsigned i=0;i<zubr_capacity;++i){
        Point dest{};
        assert(dry_exit(origin,i,dest,free_point));
        const auto radius=std::hypot(dest.x,dest.y);
        assert(radius>=8999.f&&radius<=11440.f&&dest.z==150.f);
        for(const auto& prev:occupied)
            assert(std::hypot(dest.x-prev.x,dest.y-prev.y)>=dry_gap);
        occupied.push_back(dest);
    }
    // Repeating the order cannot reuse a still-occupied location.
    auto first=occupied.front();
    assert(!free_point(first));
    Point retry{};
    assert(dry_exit(origin,0,retry,free_point));
    assert(std::hypot(retry.x-first.x,retry.y-first.y)>=dry_gap);
    // The outer search ring is usable if the inner one is blocked.
    assert(dry_exit(origin,0,retry,[](Point p){return p.x>10500.f;}));
    assert(retry.x==11000.f);
    // No fallback to the hull centre or to an unprojected point.
    assert(!dry_exit(origin,0,retry,[](Point){return false;}));
    assert(retry.x==11000.f);
    puts("PASS: Zubr land unload, floor/terrain, footprint, banks, occupancy, four exits and retry");
}

int main(){
    using namespace rd::landing;
    test_dry_unload();
    for(unsigned i=0;i<8;++i){
        Basket b;
        for(unsigned n=0;n<12;++n)assert(b.add({7,~0u,2,0,10,Bay::Vehicle},12,500));
        b.paid=b.cost;
        const unsigned counts[]={6,2,7,2,6,10,2,4};
        assert(b.take_ready(false,lift_capacity(i)).size()==counts[i]);
        assert(b.count(7)+b.sold(7,2)==12);
    }
    for(unsigned type:{6u,7u}){
        Basket cargo;
        for(unsigned i=0;i<6;++i)for(auto bay:{Bay::Tank,Bay::Vehicle,Bay::Helicopter})
            assert(cargo.add({unsigned(bay),~0u,2,0,10,bay},6,500));
        cargo.paid=cargo.cost;
        auto boarded=cargo.take_ready(false,lift_capacity(type));
        std::array<unsigned,3> used{};
        for(const auto& l:boarded)++used[unsigned(l.bay)];
        assert((used==(type==6?std::array<unsigned,3>{2,0,2}:std::array<unsigned,3>{4,1,3})));
        assert(boarded.size()+cargo.picks.size()==18 && !cargo.due());
    }
    Basket shared;
    assert(shared.add({20,~0u,2,0,55,Bay::Landing},1,200));
    assert(!shared.add({20,~0u,2,0,55,Bay::Landing},1,200));
    assert(shared.refund(20,1)&&shared.reserved(20,2)==0);
    assert(shared.add({20,~0u,2,0,55,Bay::Landing},1,200));
    shared.paid=shared.cost;
    assert(shared.take_ready(true).size()==1 && shared.sold(20,2)==1);
    assert(!shared.add({20,~0u,2,0,55,Bay::Landing},1,200));
    static_assert(can_park(2,false)&&!can_park(3,false)&&can_park(3,true)&&!can_park(4,true));
    static_assert(!unload_enabled(0,false,false) && unload_enabled(0,true,false));
    static_assert(unload_enabled(3,true,false) && unload_enabled(1,false,false));
    static_assert(!unload_enabled(1,false,true) && !unload_enabled(0,true,true));
    for(unsigned mask=0;mask<16;++mask){
        unsigned left=0,wet=0;
        for(unsigned n=0;n<4;++n){
            bool swims=(mask&(1u<<n))!=0;
            if(unload_here(swims,true,false))++wet;
            else{
                assert(!unload_here(swims,false,false));
                assert(unload_here(swims,false,true));
                ++left;
            }
        }
        assert(left+wet==zubr_capacity);
    }
    Ramp ramp;
    for(unsigned j=1;j<=Ramp::duration;++j){
        Ramp r{};r.step=j-1;
        const float a=r.angle();
        ++r.step;
        assert(r.angle()<a&&a-r.angle()<.16f);
    }
    ramp.start();
    assert(!ramp.advance(false,false,true,10)&&!ramp.step);
    assert(!ramp.advance(true,false,true,Ramp::duration-1)&&ramp.step==Ramp::duration-1);
    assert(ramp.advance(true,false,true,1)&&ramp.angle()< -1.57f);
    ramp.cancel();
    assert(!ramp.advance(true,true,true,1)&&ramp.step==Ramp::duration);
    assert(!ramp.advance(true,false,true,Ramp::duration)&&ramp.step==0);
    ramp.start();
    assert(ramp.advance(true,false,true,Ramp::duration));
    assert(!ramp.advance(false,true,true,1)&&!ramp.requested);
    assert(!ramp.advance(true,false,false,Ramp::duration)&&ramp.step==0);
    assert(!clear_birth(barge.speed*.8f,barge,barge));
    assert(!clear_birth(barge.speed*1.f,barge,barge));
    assert(clear_birth(barge.speed*1.2f,barge,barge));
    assert(!clear_birth(barge.tail+barge.bow+gap-1.f,barge,barge));
    assert(clear_birth(barge.tail+barge.bow+gap,barge,barge));
    assert(clear_birth(barge.speed*.8f,barge,amphibian));
    assert(!clear_birth(amphibian.speed*.8f,amphibian,amphibian));
    assert(clear_birth(amphibian.speed*1.f,amphibian,amphibian));
    for(auto box:{barge,amphibian}){
        assert(clear_hull(handoff(box,true),box,true));
        assert(!clear_hull(handoff(box,true)-box.speed*.2f,box,true));
        assert(registration(box,true)<registration(box));
        assert(!clear_hull(stern+box.tail,box));
        assert(clear_hull(stern+box.tail+gap,box));
        assert(clear_hull(handoff(box),box));
        assert(registration(box)>=handoff(box)+.5f*box.speed);
        assert(registration(box)<handoff(box)+.7f*box.speed);
        assert(!spread_due(100+extra_ticks,100));
        assert(!clear_hull(handoff(box)-box.speed*.2f,box));
    }
    assert(!spread_due(804,800)&&spread_due(805,800)&&spread_due(807,800));
    assert(spread_due(2,~0u-2));
    bool port=false,starboard=false;
    for(unsigned i=1;i<=512;++i){
        const float angle=spread_angle(i,800,0);
        assert(angle>=-60.f&&angle<=60.f&&angle==spread_angle(i,800,0));
        port|=angle< -50.f;
        starboard|=angle>50.f;
    }
    assert(port&&starboard);
    Basket mixed;
    assert(mixed.add({1,~0u,1,1,15},1,400));
    for(int i=0;i<12;++i)assert(mixed.add({8,~0u,1,0,20,Bay::Landing},12,400));
    assert(!mixed.add({9,~0u,1,0,230,Bay::Landing},2,400));
    assert(mixed.totals(false).points==15&&mixed.totals(true).points==240);
    mixed.paid=mixed.cost;
    assert(mixed.take_ready().size()==1&&mixed.paid==240);
    assert(mixed.take_ready(true).size()==12&&mixed.sold(8,1)==12);
    assert(mixed.take_ready(true).empty()&&!mixed.cost);
    Cover cover;
    assert(cover.airborne(2.f)==1.f&&cover.native==2.f);
    assert(cover.airborne(1.5f)==1.f&&cover.native==1.5f);
    assert(cover.airborne(.8f)==.8f&&cover.native==.8f);
    assert(cover.airborne(1.f)==1.f&&cover.native==1.f);
    Basket b;
    const Load squad{4,3,1,5,20},tank{2,~0u,1,4,85,Bay::Tank};
    assert(squad.vehicle()==3 && tank.vehicle()==2);
    assert(contact(true,false,2,false)==Contact::Falling);
    assert(contact(true,true,2,false)==Contact::Drowned);
    assert(contact(true,true,2,true)==Contact::Landed);
    assert(contact(false,true,2,false)==Contact::Destroyed);
    for(unsigned surface:{1u,4u,~0u})assert(contact(true,true,surface,false)==Contact::Landed);
    assert(b.add(squad,6,300));
    assert(b.add(tank,2,300)&&b.add(tank,2,300));
    assert(!b.add(tank,2,300));
    assert(!b.add(squad,6,209));
    assert(!b.refund(2,0)&&!b.refund(2,2)&&!b.refund(2,3));
    assert(b.cost==190&&b.count(2)==2);
    assert(b.spendable(200)==10&&b.spendable(30)==0);
    assert(b.refund(2,1));
    assert(b.cost==105&&b.count(2)==1);
    for(unsigned i:{1u,3u,0u,2u})assert(b.add({i+10,~0u,0,i,15},1,200));
    assert(b.take_ready().empty() && b.due()==165);
    b.paid=b.cost;
    assert(b.spendable(200)==200);
    auto manifest=b.take_ready();
    assert(b.take_ready().empty() && !b.due());
    assert(manifest.size()==6&&manifest.back().ride==3);
    for(unsigned i=0;i<6;++i)assert(manifest[i].priority==i);
    assert(!b.cost && b.picks.empty()&&b.sold(2,1)==1);
    assert(b.add(tank,2,85)&&!b.add(tank,2,500));
    b.paid=b.cost;
    assert(b.refund(2,1)&&!b.refund(2,1));
    assert(b.due()==-85 && !b.pending());
    b.paid=0;
    assert(b.sold(2,1)==1&&b.cost==0);
    assert(b.add({2,~0u,2,4,85},1,85));
    assert(b.reserved(2,2)==1 && b.reserved(2,1)==0 && b.sold(2,2)==0);
    b.undo(2);
    assert(!b.reserved(2,2) && b.sold(2,1)==1);
    assert(b.add(squad,6,20));
    b.paid=b.cost;
    assert(b.add(squad,6,20)&&!b.add(squad,6,19));
    assert(b.due()==20 && b.take_ready().empty());
    b.paid=b.cost;
    assert(b.take_ready().size()==2 && b.sold(4,1)==3);
    // Three independent limits. The ride, not the infantry branch,
    // determines which bay a paired card uses. A full category cannot
    // prevent an eligible cheaper card in another category from boarding.
    assert(bay_for(false,true)==Bay::Helicopter&&bay_for(true,false)==Bay::Tank);
    assert(bay_for(false,false)==Bay::Vehicle);
    Basket queue;
    for(unsigned i=0;i<4;++i)assert(queue.add({0,~0u,1,0,10},4,2000));
    for(unsigned i=0;i<3;++i)assert(queue.add(tank,3,2000));
    for(unsigned i=0;i<5;++i)assert(queue.add({7,6,1,5,40,Bay::Helicopter},5,2000));
    for(unsigned i=0;i<4;++i)assert(queue.add({1,~0u,1,2,80},4,2000));
    for(unsigned i=0;i<2;++i)assert(queue.add(squad,2,2000));
    assert(queue.cost==855);
    queue.paid=queue.cost;
    auto first=queue.take_ready();
    assert(first.size()==12&&first.front().item==1&&first.back().item==4);
    assert(std::is_sorted(first.begin(),first.end(),[](auto a,auto b){return a.priority<b.priority;}));
    assert(queue.sold(1,1)==4&&queue.sold(4,1)==2&&queue.sold(2,1)==2&&queue.sold(7,1)==4);
    assert(queue.count(0)==4&&queue.count(2)==1&&queue.count(7)==1&&queue.count(4)==0);
    assert(queue.cost==165&&queue.paid==165&&!queue.due()&&queue.spendable(13)==13);
    assert(!queue.add(tank,3,2000)&&!queue.refund(7,2));
    auto second=queue.take_ready();
    assert(second.size()==6&&second.front().item==0&&second.back().item==7);
    assert(queue.picks.empty()&&!queue.cost&&!queue.paid&&queue.sold(7,1)==5);
    assert(queue.take_ready().empty());
    Basket ties;
    for(unsigned i=0;i<9;++i)assert(ties.add({i,~0u,1,3,20},1,1000));
    ties.paid=ties.cost;
    auto same=ties.take_ready();
    assert(same.size()==6&&same.front().item==0&&same.back().item==5);
    assert(ties.picks.size()==3&&ties.picks[0].item==6&&ties.picks[2].item==8);
    assert(ties.refund(7,1)&&ties.due()==-20);
    Run run;
    run.order(500,0);
    assert(!run.due(17,0,0,525,0));
    assert(run.due(18,395,0,525,0));
    assert(!run.due(18,395,0,525,0));
    assert(run.due(19,500,0,525,0));
    run.abort();
    assert(!run.due(20,500,0,525,0));
    Fall f{800,0};
    assert(!f.advance()&&f.height>799.8&&f.speed>0);
    assert(!f.advance(100)&&f.speed==32.);
    assert(f.advance(100)&&f.height==0);
    DebrisMotion land{800.,32.,false},water{0.,0.,true};
    assert(!land.advance(10)&&land.speed>32 && land.height<736.);
    assert(!land.advance(55)&&land.height==0 && land.speed==0);
    assert(land.advance(230));
    assert(!water.advance(5)&&water.height<0 && water.height>-1);
    assert(water.advance(30)&&water.height<=-12.);
    assert(vertical_descent(0,0,-1)&&!vertical_descent(1,0,-1)&&!vertical_descent(0,0,0));
    assert(harness_height(0,300,40)==160);
    assert(harness_height(-150,150,0)==50);
    assert(near_source(15,10,2,1) && !near_source(0,0,800,1) && !near_source(30,0,0,1));
    assert(surface_tilt(.2,.1,13).pitch==0);
    const auto tilt=surface_tilt(.2,.1,0);
    assert(tilt.pitch<0 && tilt.roll>0 && surface_tilt(.2,.1,6).pitch==tilt.pitch*.5);
    assert(surface_tilt(0,0,0).roll==0 && std::abs(surface_tilt(-3,0,0).pitch)<=.52);
    puts("PASS: cargo costs, inventory, order, paired rider, 200ms interval and descent");
}
