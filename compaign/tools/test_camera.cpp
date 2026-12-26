#include "camera_bounds.h"
#include <cassert>
#include "swim_policy.h"
#include "counter_layout.h"

int main() {
    using namespace ub;
    const unsigned unitModes[]={1,2,3};
    assert(landOnly(unitModes,1) && !landOnly(unitModes,2));
    assert(!landOnly(unitModes+1,1) && !landOnly(unitModes+2,1));
    auto zoneType=[](unsigned z){return z==2 ? 2u : 1u;};
    assert(crossesWater(2,nullptr,0,zoneType));
    assert(crossesWater(3,unitModes,2,zoneType));
    assert(!crossesWater(3,unitModes,1,zoneType));
    assert(!crossesWater(3,nullptr,0,zoneType));
    for (int i=0;i<256;++i) {
        unsigned char id[16]={};
        id[10]=id[11]=id[12]=static_cast<unsigned char>(i);
        Pair p{},d{1,0},q{},e{1,0};
        varyCounter(id,p,d);
        varyCounter(id,q,e);
        assert(p.x==q.x && p.y==q.y && d.x==e.x && d.y==e.y);
        assert(std::hypot(p.x,p.y)<2001 && d.x>.969f && std::abs(std::hypot(d.x,d.y)-1)<.0001f);
    }
    assert(carryDelta(14,20,20)==-6 && carryDelta(0,20,20)==-20);
    assert(carryDelta(14,0,10)==10 && carryDelta(3,3,3)==0);
    assert(groundCost(2,100)==2 && groundCost(2,200)==4 && groundCost(0,200)==0);
    for (bool port : {false,true}) for (bool airport : {false,true}) {
        assert(embark(4,4,1,1,port,airport)==(airport ? Ride::plane : Ride::none));
        assert(embark(4,5,1,2,port,airport)==(port ? Ride::ship : Ride::none));
        assert(embark(4,5,1,1,port,airport)==Ride::none);
        assert(embark(4,4,2,2,port,airport)==Ride::none);
        assert(embark(4,5,2,1,port,airport)==Ride::none);
    }
    assert(landing(2,1) && !landing(1,1) && !landing(1,2) && !landing(2,2));
    assert(unload(Ride::plane,4,4,1,1));
    assert(!unload(Ride::plane,4,4,2,2));
    assert(!unload(Ride::plane,4,5,2,1));
    assert(!unload(Ride::plane,4,5,1,1));
    assert(unload(Ride::ship,4,5,2,1));
    assert(!unload(Ride::ship,4,5,2,2));
    assert(!unload(Ride::ship,4,5,1,1));
    assert(!unload(Ride::ship,4,4,2,2));
    assert(!unload(Ride::none,4,4,1,1));
    for (float aspect : {4.f/3,16.f/9,21.f/9}) {
        for (int m=800; m<=14000; m+=100) {
            const float h=m*215.f;
            const float pitch=(m<=12000 ? 39+17.f*(m-800)/11200 : 56+3.f*(m-12000)/2000)
                              * .017453293f;
            for (float sx : {-1.f,1.f}) for (float sy : {-1.f,1.f}) {
                float v[14]={};
                v[9]=h+6450;
                v[12]=-std::cos(pitch);
                v[13]=-std::sin(pitch);
                for (int i : {1,4,7}) {
                    v[i]=sx*ub::terrain;
                    v[i+1]=sy*ub::terrain-(i==7 ? 0 : h/std::tan(pitch));
                }
                ub::constrain(v,aspect);
                const float x=v[7], y=v[8];
                assert(std::abs(v[1]-ub::offset-(sx>0 ? ub::width : 0))<4);
                assert(std::abs(v[2]-ub::offset-(sy>0 ? ub::height : 0))<4);
                assert(v[1]==x && v[4]==x && std::abs(y-v[2]-h/std::tan(pitch))<4);
                // Independent ray intersections at both vertical extremes.
                for (float angle : {-.39269908f,.39269908f}) {
                    const float farY=y-h/std::tan(pitch+angle);
                    const float extent=aspect*h*std::sin(std::abs(angle))/std::sin(pitch+angle);
                    assert(x-extent>0 && x+extent<ub::terrain);
                    assert(farY>0 && farY<ub::terrain);
                }
                ub::constrain(v,aspect);
                assert(std::abs(x-v[7])<4 && std::abs(y-v[8])<4);
                for (int i : {1,4,7}) {
                    v[i]-=sx*1024;
                    v[i+1]-=sy*1024;
                }
                ub::constrain(v,aspect);
                assert((x-v[7])*sx>1020 && (y-v[8])*sy>1020);
            }
        }
    }
}
