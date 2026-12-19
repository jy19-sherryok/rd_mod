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
