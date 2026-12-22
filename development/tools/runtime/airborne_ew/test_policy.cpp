#include "policy.h"
#include "circles.h"
#include <cassert>
#include <limits>
#include <thread>
#include <atomic>
using namespace rd::air_ew;
static bool near(float a,float b){return std::fabs(a-b)<0.00001f;}
int main(){
    assert(stacked(2,0)==0 && stacked(2,1)==2 && stacked(2,4)==4 && stacked(2,99)==4);
    assert(near(stacked(2,2),8.0f/3) && near(stacked(2,3),10.0f/3));
    assert(near(stacked(1.8f,4),3.6f));
    assert(stacked(-1,1)==0 && stacked(std::numeric_limits<float>::quiet_NaN(),1)==0);
    assert(near(strongest({{0,2},{0,2},{1,1.8f},{1,1.8f},{1,1.8f}}),3.0f));
    assert(near(net(3,2),1) && net(2,3)==0 && net(4,4)==0);
    assert(near(scale(2),1.0f/3) && near(scale(net(4,3.6f)),1.0f/1.4f));
    assert(near(attenuate(1,1.5f,2),1.0f+0.5f/3));
    // Scale the already capped extra accuracy; a base of 80% must leave 90%.
    assert(near(attenuate(.8f,.9f,2),.8f+.1f/3));
    assert(near(2000*scale(2),2000.0f/3));
    CircleSnapshot circles;
    assert(circles.at(0,0)==0.f);
    circles.publish({{100,200,1.f},{110,200,0.f}},1300.f,0.f);
    assert(circles.at(101,200)==1.f && circles.at(109,200)==0.f);
    circles.publish({{100,200,1.f},{110,200,1.f}},1300.f,0.f);
    assert(circles.at(109,200)==1.f);
    circles.publish({},1300.f,0.f);
    assert(circles.at(100,200)==0.f);
    circles.publish({{100,200,.25f},{200,200,.75f}},1300.f,0.f);
    assert(circles.at(180,200)==.75f&&circles.at(120,200)==.25f);
    assert(circles.at(1500,200)==.75f&&circles.at(1501,200)==0.f);
    circles.publish({{100,200,.25f}});
    assert(near(circles.at(100,200),.25f) && near(circles.at(114,200),1));
    // Publication and concurrent render reads share only a short snapshot
    // lock. Neither side calls game code or acquires the simulation lock.
    std::atomic<bool> done{false};
    std::thread renderer([&]{while(!done.load()) {
        const float value=circles.at(100,200);
        assert(value==.25f || value==.5f);
    }});
    for(unsigned i=0;i<10000;++i)circles.publish({{100,200,i%2?.25f:.5f}});
    done=true;renderer.join();
    circles.publish({});assert(circles.at(100,200)==1);
}
