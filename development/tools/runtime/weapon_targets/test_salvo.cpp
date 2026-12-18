// Exercise the real adapter against local buffers without a game process.
// No engine routine may run in this test.
#include "full_salvo.h"
#include <cassert>
#include <iostream>

int main(){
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
    rejected_cursor=g;
    charge(g,nullptr,1,0,0);
    assert(!rejected_cursor);
    std::cout<<"PASS: Full Salvo launch identity, native state, motion fields and rejected debit\n";
}
