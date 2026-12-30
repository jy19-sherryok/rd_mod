#pragma once
#include "counter_grid.h"

namespace ub::grid {
enum Marker : unsigned { Intervention=1,Regroup=2,Reserve=4,Reinforcement=8,RedLand=16,BlueLand=32,
                         Garrison=128 };
struct Stage {
    bool landed=false,foothold=false;
    float focus=0;
    Pair destination{};
    void observe(const Layout& map) {
        // Track settled pieces only. Aircraft overflying an island are not a landing.
        unsigned occupancy[zones+1]{};
        for(int i=0;i<count;++i) {
            int z=map.seats[i].area;
            if(z<0 || z>=zones || !onIsland[z]) continue;
            occupancy[z]|=status[i];
        }
        for(int z=0;z<zones;++z) if(occupancy[z]&RedLand) {
            landed=true;
            if(!(occupancy[z]&BlueLand)) foothold=true;
        }
    }
    bool hold(unsigned flags,int area) const {
        if(flags&Garrison) return true;
        if(flags&Intervention) return !landed;
        if(flags&Regroup) return area==nantou || !foothold;
        return false;
    }
    void arrive(int index,int area) {
        if(area<0 || area>=zones) return;
        if(status[index]&Reinforcement) {
            destination=boards[area].center;
            focus=.8f;
        }
    }
    void aim(float* view,float dt) {
        if(focus<=0) return;
        focus-=std::max(0.001f,dt);
        float dx=destination.x-view[1],dy=destination.y-view[2];
        for(int j:{1,4,7}) {view[j]+=dx;view[j+1]+=dy;}
    }
};
}
