// Buffer-only checks of the actual coordinate handoff. No engine call.
#include "native.h"
#include <cassert>
#include <iostream>

int main(){
    using namespace rd::missile;
    using namespace rd::missile::native;
    static_assert(sizeof(void*)==4);
    std::array<unsigned char,0xc0> missile{},position{};
    std::array<unsigned char,0x200> movement{};
    std::array<unsigned char,0x30> config{};
    void* g=missile.data();
    void* m=movement.data();
    write(g,4,config.data());
    write(config.data(),0x18,400.f);
    write(g,0xa8,m);
    write(g,0xb0,position.data());
    write(g,0x44,900000.f);
    write(g,0x1c,13u);
    write(g,0x24,14u);
    write(g,0x28,Float3{1,2,3});
    write(g,0x34,Float3{4,5,6});
    write(m,0x188,Float3{10,20,30});
    write(m,0x194,Float3{40,50,60});
    write(m,0x1a0,Float3{1,0,0});
    write(m,0x1ac,399.f);
    write(m,0x1d8,160000.f);
    Record r;
    r.guided=g;r.entity=7;r.autonomous=true;
    r.seeker.target=13;r.seeker.enabled=true;r.seeker.last_seen={8928,0,0};
    guide_to_last(g,r.seeker.last_seen);
    assert(field<unsigned>(g,0x1c)==no_target && field<unsigned>(g,0x24)==no_target);
    assert(field<Float3>(g,0x28).x==units(r.seeker.last_seen).x);
    assert(field<Float3>(m,0x188).x==units(r.seeker.last_seen).x);
    assert(field<Float3>(g,0x34).x==0 && field<Float3>(m,0x194).z==0);
    assert(maintain_point(g) && field<unsigned>(m,0x160)==0);
    write(m,0x1ac,400.f);
    assert(maintain_point(g) && field<unsigned>(m,0x160)==1);
    Manager manager;
    r.approaching=true;
    // The original UID is no longer resolved. No viewer means the
    // candidate query cannot yield a replacement, even in the overlap.
    for(double distance:{8928.,7139.6,1894.,1296.3}){
        write(position.data(),0x30,units({8928-distance,0,0}));
        manager.retarget(r,m);
        assert(r.approaching && !r.seeker.spent && !r.guidance_lost);
        assert(r.seeker.last_seen.x==8928 && maintain_point(g));
    }
    write(position.data(),0x30,units({8028,0,0}));
    manager.retarget(r,m);
    assert(!r.approaching && r.seeker.spent && r.guidance_lost && !r.seeker.enabled);
    assert(field<float>(m,0x1d8)==160000 && field<float>(m,0x1ac)==400);
    assert(field<float>(g,0x44)==900000);
    write(g,0x4c,static_cast<unsigned char>(1));
    assert(!maintain_point(g));
    write(g,0x4c,static_cast<unsigned char>(0));
    write(m,0x1ac,900000.f);
    assert(!maintain_point(g));
    write(m,0x1ac,400.f);
    write(m,0x160,3u);
    assert(!maintain_point(g) && field<unsigned>(m,0x160)==3);
    std::cout<<"PASS: TGS last known point, delayed single attempt, activation, miss and range handoff\n";
}
