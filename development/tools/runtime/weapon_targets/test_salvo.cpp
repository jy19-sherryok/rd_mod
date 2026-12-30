// Exercise the real adapter against local buffers without a game process.
// No engine routine may run in this test.
#include "full_salvo.h"
#include "cruise_mount.h"
#include "tag_index.h"
#include "../awacs/native.h"
#include <cassert>
#include <iostream>

static void spectrum_test(){
    using namespace rd::salvo;
    namespace ew=rd::spectrum;
    namespace tags=rd::weapon_targets::tags;
    ew::Network net;
    net.add(20,0);net.add(20,0);
    assert(net.ratio()==1.2f);
    net.add(0,20);
    assert(net.ratio()==1.f);
    for(unsigned i=0;i<4;++i)net.add(0,20);
    assert(std::abs(net.ratio()-120.f/132.f)<1e-6f);
    net.add(0,30);
    assert(std::abs(net.ratio()-120.f/142.f)<1e-6f);
    assert(ew::local(.8f,2,true)==.9f && ew::local(.8f,1,true)==.8f);
    assert(ew::local(1.2f,0,true)==1.2f);
    unsigned ship=0;
    for(const auto& p:ew::data::sources){
        const auto* unit=ew::lookup(ew::data::units,p.guid);
        assert(unit && unit->provider && unit->scanner);
        if(p.ship){++ship;assert(p.ew==30 && p.awacs==20 && unit->kind==2);}
    }
    assert(ship==1);
    // A real and a picker cursor on a common turret. Change the real
    // round between shots and verify its hit rule, detection and budget.
    std::array<unsigned char,0x40> turret{},primary{},picker{},order{};
    std::array<unsigned char,0xe0> cursors{},real{};
    std::array<unsigned char,0x100> scanner{},desc{},guided{};
    std::array<unsigned char,0x210> motion{};
    unsigned hit=0x19b4808;
    store(turret.data(),0x20,cursors.data());store(turret.data(),0x24,2u);
    store(cursors.data(),0x14,primary.data());store(cursors.data(),0x84,picker.data());
    store(primary.data(),12,real.data());store(picker.data(),12,order.data());
    store(order.data(),12,wt::salvo_command);
    store(real.data(),0,0x19b00acu);store(real.data(),0xcc,&hit);
    store(scanner.data(),4,desc.data());store(desc.data(),0,0x19a1c10u);
    store(desc.data(),0x74,5000.f);store(desc.data(),0x2c,170.f);
    store(guided.data(),0xa8,motion.data());store(guided.data(),0x18,123u);
    unsigned families=0;
    for(unsigned i=0;i<ew::data::rounds.size();++i){
        const auto& guid=ew::data::rounds[i].guid;
        const auto* row=tags::find(wt::ammo,guid);
        assert(row);
        const bool salvo=std::find(wt::salvo_links.begin(),wt::salvo_links.end(),guid)!=wt::salvo_links.end();
        if(salvo)++families;
        for(float m:ew::data::tiers){
            const unsigned level=ew::tier(m);
            assert(ew::data::tiers[level]==m);
            const auto key=m==1.f?guid:ew::variant(i,level);
            assert(tags::find(wt::ammo,key)==row);
            assert(tags::find(wt::permissions,key)==tags::find(wt::permissions,guid));
            assert(tags::find(wt::panel_traits,key)==tags::find(wt::panel_traits,guid));
            store(real.data(),12,key);
            store(real.data(),0x7c,8400.f*m);
            void* round=live_round(turret.data());
            assert(bool(round)==salvo);
            if(!salvo)continue;
            const void* ammo=order.data();void* rule=nullptr;
            roll_inputs(ammo,rule,round);
            assert(ammo==real.data() && rule==&hit);
            // A locked launch has no point context or active salvo order.
            // It retains its target and the native distance, with LINK active.
            assert(!pending && linked(round));
            Flight normal;
            store(guided.data(),0x1c,42u);
            store(guided.data(),0x44,field<float>(round,0x7c));
            normal.begin(guided.data());
            assert(normal.state.phase==Phase::Native && !normal.maintain(guided.data()));
            assert(field<unsigned>(guided.data(),0x1c)==42u);
            assert(field<float>(guided.data(),0x44)==8400.f*m);
            rd::awacs::native::scale_scanner(scanner.data(),m*m,0.f);
            assert(std::abs(field<float>(scanner.data(),0x34)-170*m*m)<.001f);
            assert(std::abs(field<float>(scanner.data(),0x80)-5000*m*m)<.002f);
            Launch launch{{0,0,10},{4000,0,10},123};
            pending=&launch;Flight flight;
            store(guided.data(),0x44,field<float>(round,0x7c));
            flight.begin(guided.data());
            assert(flight.state.phase==Phase::Search && launch.created==1);
            pending=nullptr;
            const float budget=field<float>(guided.data(),0x44);
            assert(std::abs(budget-12600.f*m)<.002f);
            assert(in_envelope(launch.plane,Float3{budget-1,0,10},100,field<float>(round,0x7c)));
            assert(!in_envelope(launch.plane,Float3{budget+1,0,10},100,field<float>(round,0x7c)));
        }
    }
    assert(families==3);
    for(const auto& guid:wt::salvo_links){
        store(real.data(),12,guid);
        assert(linked(real.data()));
    }
    std::cout<<"PASS: EW roles, aliases and Full Salvo live round, hit rule, vision and budget\n";
}

#if defined(RD_CRUISE) && defined(RD_CHI46)
static void launch_test(){
    using namespace rd::salvo;
    using rd::cruise::launcher;
    std::array<unsigned char,0xd0> wm{};
    std::array<unsigned char,0x28> missiles{},smoke{};
    std::array<unsigned char,0xe0> pair{};
    std::array<unsigned char,0x70> spare{};
    std::array<unsigned char,29*0x50> racks{};
    std::array<unsigned char,0x10> mount0{},mount1{};
    std::array<unsigned char,0x20> ammo0{},ammo1{};
    void* list[]={missiles.data(),smoke.data()};
    store(wm.data(),0x20,&list[0]);store(wm.data(),0xc4,racks.data());
    store(missiles.data(),0x20,pair.data());store(missiles.data(),0x24,1u);
    store(smoke.data(),0x20,spare.data());store(smoke.data(),0x24,1u);
    store(pair.data(),0x14,mount0.data());store(mount0.data(),0xc,ammo0.data());
    store(spare.data(),0x14,mount1.data());store(mount1.data(),0xc,ammo1.data());
    store(spare.data(),0x6c,racks.data()+28*0x50);
    store(wm.data(),0x24,1u);
    store(ammo0.data(),12,wt::cruise_ammo);
    store(pair.data(),0x6c,racks.data()+wt::cruise_slot*0x50);
    assert(launcher(wm.data(),wt::cruise_ammo,wt::cruise_slot)==pair.data());
    store(wm.data(),0x24,2u);
    store(pair.data(),0x6c,racks.data());
    for(const auto& row:wt::ground_cruise){
        store(ammo0.data(),12,row.ammo);
        assert(launcher(wm.data(),row.ammo,0)==pair.data());
        std::swap(list[0],list[1]);
        assert(launcher(wm.data(),row.ammo,0)==pair.data());
        assert(!launcher(wm.data(),row.ammo,28));
        assert(!launcher(wm.data(),wt::cruise_ammo,0));
        std::swap(list[0],list[1]);
        store(missiles.data(),0x24,2u);
        std::memcpy(pair.data()+0x70,pair.data(),0x70);
        assert(!launcher(wm.data(),row.ammo,0));
        std::memcpy(pair.data(),spare.data(),0x70);
        assert(launcher(wm.data(),row.ammo,0)==pair.data()+0x70);
        std::memcpy(pair.data(),pair.data()+0x70,0x70);
        store(missiles.data(),0x24,1u);
    }
    unsigned stock=2,cycles=0;
    const auto charge_mock=[&](void* w,unsigned rounds,unsigned next,unsigned pendingCount){
        assert(w==pair.data() && !next && !pendingCount);
        stock-=rounds;
        ++cycles;
    };
    rejected={pair.data(),true};
    settle(pair.data(),1,1,1,charge_mock);
    assert(stock==2 && cycles==1 && !rejected.cursor);
    settle(pair.data(),1,0,0,charge_mock);
    assert(stock==1 && cycles==2);
    std::cout<<"PASS: cruise and smoke turrets, slot and ammo identity, rejected cooldown, next debit\n";
}
#endif

int main(){
#if defined(RD_CRUISE) && defined(RD_CHI46)
    launch_test();
#endif
    spectrum_test();
    using namespace rd::salvo;
    static_assert(sizeof(void*)==4);
    const unsigned ids[]={31,45,~0u};
    Selection selected{ids,3};
    assert(selected.contains(31,32) && selected.contains(44,45));
    assert(!selected.contains(32,33) && !selected.contains(32,~0u));
    assert(!selected.contains(~0u,45));
    std::array<unsigned char,0xc0> module{};
    std::array<unsigned char,0x210> motion{};
    std::array<unsigned char,0x40> config{};
    void* g=module.data();
    void* m=motion.data();
    bursts[1]={g,m,11};
    bursts[2]={m,g,11};
    assert(continuing(1,{g,m,11}));
    assert(!continuing(1,{g,m,12}) && !continuing(1,{g,m,11}));
    assert(continuing(2,{m,g,11}) && !continuing(2,{m,m,11}));
    bursts[1]={g,m,11};
    assert(!continuing(1,{m,m,11}) && bursts.empty());
    store(g,4,config.data());
    store(g,0x18,123u);
    store(g,0x1c,12u);
    store(g,0x24,34u);
    store(g,0x44,572000.f);
    store(g,0xa8,m);
    store(config.data(),0x18,100.f);
    store(m,0x130,1040000.f);
    store(m,0x1c8,78000.f);
    store(m,0x1d4,30.f);
    store(m,0x1d8,94400.f);
    Launch launch{{100,200,65000},{300000,400000,65000},123};
    Flight flight;
    assert(!flight.start(g));
    assert(field<float>(g,0x44)==572000.f);
    Float3 a{0,0,1},b{150,0,1};
    assert(in_envelope(a,b,20,100));
    assert(!in_envelope(a,b,20,99));
    assert(!in_envelope(a,b,150,120));
    assert(in_envelope(a,b,20,125));
    assert(!in_envelope(a,b,20,NAN));
    pending=&launch;
    store(g,0x18,124u);
    assert(!flight.start(g) && launch.created==0);
    store(g,0x18,123u);
    assert(flight.start(g) && launch.created==1);
    pending=nullptr;
    assert(field<unsigned>(g,0x1c)==~0u && field<unsigned>(g,0x24)==~0u);
    assert(field<Float3>(g,0x28).z==65000 && field<Float3>(m,0x188).z==65000);
    assert(flight.maintain(g) && field<unsigned>(m,0x160)==0);
    store(m,0x1ac,100.f);
    assert(flight.maintain(g) && field<unsigned>(m,0x160)==1);
    store(m,0x1ac,857999.f);
    assert(flight.maintain(g));
    store(m,0x1ac,858000.f);
    assert(!flight.maintain(g));
    store(m,0x1ac,200.f);
    assert(flight.state.acquire(42) && !flight.maintain(g));
    // Engine has already cleared its target before this refresh.
    assert(!flight.refresh(g,nullptr,nullptr));
    assert(flight.state.phase==Phase::Native && !flight.maintain(g));
    assert(!flight.refresh(g,nullptr,nullptr) && !flight.state.acquire(43));
    assert(field<float>(m,0x130)==1040000 && field<float>(m,0x1c8)==78000);
    assert(field<float>(m,0x1d4)==30 && field<float>(m,0x1d8)==94400);
    assert(field<float>(m,0x1ac)==200 && field<float>(g,0x44)==858000);
    rejected={g,false};
    charge(g,nullptr,1,0,0);
    assert(!rejected.cursor);
    std::cout<<"PASS: Full Salvo launch identity, native state, motion fields and rejected debit\n";
}
