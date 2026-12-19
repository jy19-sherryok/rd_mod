#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
#include "showroom_fit.h"

int main() {
    using namespace showroom;
    assert(apronRadius(10218,true)>apronRadius(10218,false));
    assert(correction(4900,-1,1)==0 && correction(4900,5000,1)==0);
    assert(correction(4900,1000,0)==0);
    assert(correction(4900,4899.75f,.99f)==0);
    assert(correction(4900,4899.f,.99f)<0);
    assert(apronRadius(3761,false)==apronRadius(4435,false));
    assert(apronRadius(4910,false)==apronRadius(5218,false));
    const Point aim{2210000.f,1659500.f,51287.921875f};
    Orbit orbit;
    for(float r:{5220.f,6597.5f,7685.f,14790.f,39200.f}) {
        for(int i=0;i<360;++i) {
            float yaw=i*.017453293f;
            Point dir{std::cos(yaw)*.96f,std::sin(yaw)*.96f,-.28f};
            Point pos=orbit.position(aim,dir,r);
            assert(std::abs(std::hypot(aim.x-pos.x,aim.y-pos.y)-r)<.17f);
            assert(std::abs(pos.z-aim.z-r*.28f/.96f)<.02f);
            for(int j=0;j<100;++j) {
                float err=(j%2 ? .15f : -.15f);
                auto stable=orbit.position(aim,dir,r+err);
                assert(stable.x==pos.x && stable.y==pos.y && stable.z==pos.z);
            }
        }
        orbit.reset();
    }
    for(float r:{hangarRadius(4839.9f),apronRadius(7565,false),apronRadius(10218,false),
                 apronRadius(10979,false),apronRadius(16371,false),apronRadius(21197,true)}) {
        for(int i=0;i<360;++i) {
            float yaw=i*.017453293f;
            float dx=std::cos(yaw)*.990268f,dy=std::sin(yaw)*.990268f;
            float x=2500948.f-3200*dx,y=1840820.f-3200*dy;
            float projected=(2500948.f-x)*dx+(1840820.f-y)*dy;
            float distance=correction(r,projected,dx*dx+dy*dy);
            x+=distance*dx;
            y+=distance*dy;
            assert(std::abs((2500948.f-x)*dx+(1840820.f-y)*dy-r)<.25f);
        }
    }
    std::puts("PASS showroom: 360 azimuths x 6 extents, separation and far zoom");
}
