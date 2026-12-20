#include "protocol.h"
#include "../weapon_targets/airdrop_policy.h"
#include "../weapon_targets/cruise_policy.h"
#include "../weapon_targets/landing_policy.h"
#include "../weapon_targets/policy.h"
#include "../missile/retarget.h"
#include "../datalink/policy.h"
#include "../engineer/policy.h"
#include <cassert>
#include <cstdio>
#include <map>

using namespace rd;
using namespace rd::mp;

static void permutation(unsigned a,unsigned b,bool reverse){
    // Opposite local IDs and insertion order, simultaneous contacts. Erase
    // each completed flight as the live cruise and loitering managers do.
    std::map<unsigned,loitering::Flight> flights;
    flights[reverse?b:a].goal={500,10,0};
    flights[reverse?a:b].goal={500,-10,0};
    double expected=-10;
    for(auto it:flight_order(flights,[](const auto& f){return flight_key(25,f,1);})){
        assert(it->second.goal.y==expected);
        expected+=20;
        flights.erase(it);
    }
    assert(flights.empty()&&expected==30);
    std::vector<datalink::Target> link{{a,0,1,{500,10,0},0},{b,0,2,{500,-10,0},0}};
    std::vector<engineer::Candidate> wrecks{{a,{500,10}},{b,{500,-10}}};
    std::vector<loitering::Target> drone{{a,1,{500,10,0}},{b,2,{500,-10,0}}};
    std::vector<missile::TargetCandidate> hj{
        {a,1,1,1,{500,10,0},true,true,true,true},
        {b,2,2,2,{500,-10,0},true,true,true,true}};
    if(reverse){
        std::swap(link[0],link[1]);std::swap(wrecks[0],wrecks[1]);
        std::swap(drone[0],drone[1]);std::swap(hj[0],hj[1]);
    }
    assert(datalink::choose({},1000,{1,1,1},link)==b);
    assert(engineer::nearest({},1000,wrecks)==a);
    assert(loitering::choose({},{},drone,2.)==b);
    missile::RetargetState seeker{};
    seeker.enabled=true;seeker.target=2000;seeker.last_seen={500,0,0};
    assert(missile::choose_replacement(seeker,hj,{{},{1,0,0}}).id==a);
    const weapon_targets::Claim first{a,1,8},second{b,1,9};
    assert(second.yields_to(first,true,true)&&!first.yields_to(second,true,true));
}
// Actual payload words read back from a locally recorded deployment.
// Feed independent receipt tables the same owner serial on different teams.
static void replay_orders(){
    const Wire add{0,0,0,0x31444d52,0x31504d52,1,7,0x10304,0x1a000f};
    const Wire smoke{0,0,0,0x31444d52,0x31504d52,2,1,0,0};
    const Wire board{0,0,0,0x31444d52,0x31504d52,3,9,0,0};
    for(unsigned local:{0u,1u}){
        Seen table;
        airdrop::Basket book[2];
        for(unsigned owner:{local,1u-local}){
            auto& b=book[owner];
            for(const auto& record:{add,add,smoke,board,board}){
                Action a{};
                assert(decode(record,a));
                if(!table.first(owner,a.serial))continue;
                if(a.op==Op::Add){
                    assert(a.item==4&&a.ride==3&&a.cost==15&&a.rank==1&&a.stock==26);
                    assert(b.add({a.item,a.ride-1,a.rank,5,a.cost},a.stock,565));
                    assert(b.due()==15);
                    b.paid=b.cost;
                }else if(a.op==Op::Board){
                    auto loads=b.take_ready(false);
                    assert(loads.size()==1&&loads.front().vehicle()==2);
                }else assert(a.op==Op::Smoke);
            }
        }
        assert(table.seen.size()==6);
        for(const auto& b:book)assert(b.cost==0&&b.paid==0&&b.sold(4,1)==1&&b.picks.empty());
    }
    assert(engineer::nearest({},1000,{{1,{20,10}},{2,{20,10}}})==~0u);
    assert(datalink::choose({},1000,{1,1,1},{{1,0,1,{500,10,0},0},{2,0,2,{500,10,0},0}})==datalink::none);
    assert(loitering::choose({},{},{{1,1,{500,10,0}},{2,2,{500,10,0}}},2.)==loitering::none);
}
int main(){
    replay_orders();
    assert(can_send(Op::Add,Op::Undo,false,~0u,20));
    assert(!can_send(Op::Add,Op::Board,false,~0u,20));
    assert(!can_send(Op::Board,Op::Board,false,~0u,20));
    assert(!can_send(Op::Board,Op::Add,false,~0u,20));
    assert(!can_send(Op::Board,Op::Board,true,10,34));
    assert(can_send(Op::Board,Op::Board,true,10,35));
    Seen seen;
    for(unsigned op=1;op<=static_cast<unsigned>(Op::Board);++op){
        Action a{static_cast<Op>(op),op};
        if(a.op==Op::Add)a={Op::Add,op,4,3,1,15,26};
        if(a.op==Op::Undo)a.item=4;
        Action decoded{};
        auto wire=encode(a);
        wire[2]=0xffffff00; // native ABA270 does not preserve padding
        assert(decode(wire,decoded)&&encode(decoded)==encode(a));
        assert(seen.first(4,a.serial)&&seen.first(5,a.serial));
        assert(!seen.first(4,a.serial));
        wire[3]=0;
        assert(!decode(wire,decoded));
    }
    Action result{};
    assert(!decode(encode({Op::Add,1,4,3,5,10,10}),result));
    assert(!decode(encode({Op::Add,1,4,3,2,0,10}),result));
    assert(!decode(encode({Op::Smoke,1,5}),result));
    assert(!decode(encode({Op::Board,0}),result));
    assert(!decode(encode({static_cast<Op>(123),1}),result));
    for(unsigned i=1;i<=256;++i){
        permutation(i,1000-i,i%2==0);
        permutation(1000-i,i,i%2!=0);
    }
    const loitering::Vec start{100,100,400},end{8100,100,0};
    const unsigned key=path(start,end);
    assert(key!=path(end,start));
    assert(cruise::azimuth_error(key,2618,6)!=cruise::azimuth_error(key,2623,5));
    assert(landing::spread_angle(key,353,0)!=landing::spread_angle(key,353,1));
    std::puts("PASS: 9 commands, owner-scoped receipts, malformed inputs, 512 ID/order permutations");
}
