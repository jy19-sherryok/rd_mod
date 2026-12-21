#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
#include "showroom_fit.h"
#include "purchase.h"

int main() {
    using namespace showroom;
    const DisplayUnit bomber{{},7565,{-3783,-3587,-529,3783,3587,1430}};
    const DisplayUnit transport{{},10218,{-5185,-4901,-599,5033,4884,2272}};
    const float apron[]{-93047,-119135,-2269,223486,119135,15217};
    const float stores[]{-3800,-3600,-900,3900,3600,1430};
    const Selection solo{&bomber,nullptr,false}, pair{&bomber,&transport,true};
    const Selection mixed{nullptr,&transport,true};
    assert(solo.offset()==0 && pair.offset()==(7565+10218)*.25f+2200);
    assert(solo.bounds(-.5f,apron)==bomber.body);
    assert(pair.bounds(pair.offset(),apron)==bomber.body);
    assert(pair.bounds(-pair.offset(),apron)==transport.body);
    assert(pair.bounds(pair.offset(),stores)==stores);
    assert(mixed.bounds(-mixed.offset(),apron)==transport.body);
    assert(mixed.bounds(mixed.offset(),stores)==stores);
    const Point aim{2210000.f,1659500.f,51287.921875f};
    Orbit orbit;
    for(float r:{2220.f,3600.f,4900.f,7685.f,14790.f,22600.f}) {
        for(int i=0;i<360;++i) {
            float yaw=i*.017453293f;
            Point dir{std::cos(yaw)*.96f,std::sin(yaw)*.96f,-.28f};
            // Simulate a native camera backing away and returning as the
            // long axis rotates. The stabilizer must never quantize by class.
            const float range=r+1100.f*std::abs(std::cos(yaw));
            const auto eye=[&](float distance) {
                return Point{aim.x-dir.x*distance/.96f,aim.y-dir.y*distance/.96f,
                             aim.z+.28f*distance/.96f};
            };
            Point pos=orbit.stabilize(aim,eye(range),dir);
            assert(std::abs(std::hypot(aim.x-pos.x,aim.y-pos.y)-range)<.4f);
            assert(std::abs(pos.z-aim.z-range*.28f/.96f)<.1f);
            for(int j=0;j<100;++j) {
                const float err=j%2 ? .08f : -.08f;
                auto stable=orbit.stabilize(aim,eye(range+err),dir);
                assert(stable.x==pos.x && stable.y==pos.y && stable.z==pos.z);
            }
        }
        orbit.reset();
    }
    for(const auto& selection:{solo,pair,mixed}) {
        float nearest=1e7f,farthest=0;
        for(int i=0;i<360;++i) {
            float yaw=i*.017453293f;
            Point dir{std::cos(yaw)*.96f,std::sin(yaw)*.96f,-.28f};
            const auto minRange=selection.clearance(dir);
            nearest=std::min(nearest,minRange);
            farthest=std::max(farthest,minRange);
            const Point eye{aim.x-1200*dir.x,aim.y-1200*dir.y,aim.z};
            Point first=orbit.stabilize(aim,eye,dir,minRange);
            assert(std::abs(std::hypot(aim.x-first.x,aim.y-first.y)-minRange)<.35f);
            Point hold=first;
            for(int n=0;n<10000;++n)hold=orbit.stabilize(aim,hold,dir,minRange);
            assert(hold.x==first.x && hold.y==first.y && hold.z==first.z);
        }
        assert(nearest>10000 && farthest>nearest+500);
        std::printf("PASS runway min %.1f max %.1f, 10000 steady frames per degree\n",nearest,farthest);
    }
    std::array<unsigned char,0xac> unit{};
    assert(purchase::useCountryFlag(unit.data()));
    unit[0xa8]=12;
    assert(!purchase::useCountryFlag(unit.data()));
    for(const auto& id:purchase::nationalNavy) {
        std::memcpy(unit.data()+12,id.data(),id.size());
        assert(purchase::useCountryFlag(unit.data()));
    }
    std::printf("PASS country flags for %u naval cards, retail alliance preserved\n",
                static_cast<unsigned>(purchase::nationalNavy.size()));
    unsigned calls=0;
    const purchase::UpgradeList siblings{{},nullptr,2};
    auto original=[&](const unsigned char*){++calls;return &siblings;};
    std::array<unsigned char,28> descriptor{};
    for(const auto& id:purchase::exactVehicles){
        assert(purchase::exact(id.data()));
        std::memcpy(descriptor.data()+12,id.data(),id.size());
        auto list=purchase::additional(descriptor.data(),original);
        assert(list && !list->items && !list->count);
    }
    assert(calls==0);
    descriptor.fill(0);
    assert(purchase::additional(descriptor.data(),original)==&siblings && calls==1);
    std::printf("PASS exact vehicle purchases for %u transports, retail upgrades preserved\n",
                static_cast<unsigned>(purchase::exactVehicles.size()));
    const purchase::Guid absent{};
    assert(!purchase::exact(absent.data()) && !purchase::exact(nullptr));
    const Point eye{100.f,200.f,300.f};
    assert(orbit.stabilize(aim,eye,{0,0,-1}).z==eye.z);
    assert(orbit.stabilize(aim,eye,{-1,0,0}).z==eye.z);
    std::puts("PASS showroom: stock distances at 6 scales x 360 angles, runway isolation and comparisons");
}
