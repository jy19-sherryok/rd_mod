#include "heat_contact.h"
#include "hull_contact.h"
#include "spatial.h"
#include <cassert>
#include <cstdio>
#include <vector>
#include <limits>
#include <numeric>

int main(){
    using namespace rd;
    unsigned owner[32]{};
    void* nearby[25]{};
    for(unsigned i=0;i<25;++i)nearby[i]=owner+i;
    nearby[23]=nullptr; // second incident, invalid owner on row 24 of 25
    assert(spatial::compact(nearby,25,[](void* p){return p!=nullptr;})==24);
    assert(nearby[22]==owner+22 && nearby[23]==owner+24);
    assert(!spatial::compact(nearby,24,[](void*){return false;}));
    for(unsigned trial=0;trial<1000;++trial){
        constexpr unsigned cells=17;
        std::array<unsigned,cells+1> offsets{};
        std::vector<spatial::Row> rows;
        std::vector<unsigned> expected;
        for(unsigned i=0;i<32;++i){
            const unsigned cell=((i*13+trial)%8)*2+1;
            rows.insert(rows.begin()+offsets[cell+1],{owner+i,130.f,float(cell),0.f});
            expected.insert(expected.begin()+offsets[cell+1],cell);
            for(unsigned k=cell+1;k<=cells;++k)++offsets[k];
        }
        for(unsigned n=32;n>0;--n){
            const auto i=spatial::find(rows.data(),n,owner+((n*11+trial)%32));
            assert(i<n);
            assert(spatial::erase_registered(offsets.data(),cells,n,i,[&](unsigned at){
                rows.erase(rows.begin()+at);expected.erase(expected.begin()+at);return true;
            }));
            assert(offsets[cells]==n-1);
            for(unsigned k=0;k<cells;++k){
                assert(offsets[k]<=offsets[k+1]);
                for(unsigned j=offsets[k];j<offsets[k+1];++j)assert(expected[j]==k);
            }
        }
        assert(!spatial::erase_registered(offsets.data(),cells,0,0,[](unsigned){return true;}));
    }
    unsigned bounds[]={0,0,3,3};
    assert(!spatial::erase_registered(bounds,3,3,1,[](unsigned){return false;}));
    assert(!spatial::erase_registered(bounds,3,2,1,[](unsigned){return true;}));
    assert(bounds[2]==3 && bounds[3]==3);
    using namespace heat;
    assert(candidate(5,5,7,.2f,300,260));
    assert(!candidate(5,6,7,.2f,300,260));
    assert(!candidate(~0u,~0u,7,.2f,300,260));
    assert(!candidate(5,5,6,.2f,300,260));
    assert(!candidate(5,5,7,.3f,300,260));
    assert(!candidate(5,5,7,.2f,100,260));
    assert(!candidate(5,5,7,.2f,0,260));
    assert(z100_core({2000,0,200},{-2000,0,200}));
    assert(z100_core({0,0,1000},{0,0,450}));
    assert(!z100_core({0,0,1000},{0,0,500}));
    assert(!z100_core({1000,300,140},{-1000,300,140}));
    assert(!z100_core({1000,0,440},{700,0,440}));
    assert(!z100_core({0,0,0},{0,0,-10}));
    assert(!z100_core({0,0,0},{0,0,std::numeric_limits<double>::quiet_NaN()}));
    const float turn[12]={0,-1,0,1000,1,0,0,2000,0,0,1,30};
    struct Vec{float x,y,z;};
    assert((local(turn,Vec{1100,1800,200})==Point{-200,-100,170}));
    assert(hull::eligible(35,7,.2f,true,true));
    assert(!hull::eligible(~0u,7,.2f,true,true));
    assert(!hull::eligible(35,7,.2f,true,false));
    assert(!hull::eligible(35,7,.2f,false,true));
    assert(!hull::eligible(35,7,.21f,true,true));
    assert(!hull::eligible(35,0,.2f,true,true));
    const float box[]={-16390,-1725,-1515,16390,1725,7401};
    double t=0;
    assert(hull::interior(box,{23128,-19245,3656},{425,-248,261},t) && t>0 && t<1);
    assert(hull::interior(box,{-24000,0,69},{24000,0,69},t));
    assert(!hull::interior(box,{-24000,900,69},{24000,900,69},t));
    assert(!hull::interior(box,{-24000,0,900},{24000,0,900},t));
    assert(!hull::interior(box,{0,0,-301},{0,0,-1000},t));
    assert(!hull::interior(box,{0,3000,0},{0,901,0},t));
    assert(!hull::interior(box,{NAN,0,0},{0,0,0},t));
    Vec contact{};
    float frac=1.f;
    const Vec a{1100,-20000,120},b{1100,20000,120};
    assert(hull::supplement(box,turn,Vec{},1.f,a,b,contact,frac));
    assert(frac>0 && frac<1 && std::abs(contact.y-2000)<8195);
    // A ship moving laterally passes through the shot at mid-step only.
    assert(hull::supplement(box,turn,Vec{6000,0,0},1.f,
        Vec{-2000,2000,90},Vec{-2000,2000,90},contact,frac));
    assert(!hull::supplement(box,turn,Vec{6000,0,0},.1f,
        Vec{-2000,2000,90},Vec{-2000,2000,90},contact,frac));
    std::puts("PASS: ship interior, moving contact, near misses and shot filters");
    std::puts("PASS: 32000 spatial retirements, stale neighbors, HEAT contact and near misses");
}
