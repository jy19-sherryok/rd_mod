#pragma once
#include <cmath>
#include <tuple>
#include <vector>
namespace rd::engineer {
struct Point {double x=0,y=0;};
struct Candidate {unsigned id=~0u;Point position{};};
inline double distance2(Point a,Point b){const double x=a.x-b.x,y=a.y-b.y;return x*x+y*y;}
inline unsigned nearest(Point from,double radius,const std::vector<Candidate>& candidates){
    unsigned best=~0u;double closest=radius*radius;Point winner{};bool tied=false;
    for(const auto& c:candidates){const double d=distance2(from,c.position);
        if(!std::isfinite(d)||c.id==~0u||d>closest)continue;
        if(best==~0u||d<closest||std::tie(c.position.x,c.position.y)>std::tie(winner.x,winner.y)){
            closest=d;best=c.id;winner=c.position;tied=false;
        }else if(c.position.x==winner.x&&c.position.y==winner.y&&c.id!=best)tied=true;
    }
    return tied?~0u:best;
}
struct Channel {
    bool active=false,aiming=false;unsigned due=0,aim_due=0,target=~0u;
    void stop(){active=false;target=~0u;aiming=false;}
    // Reload belongs to the individual unit and survives cancellation/regrouping.
    void start(){active=true;target=~0u;aiming=false;}
    void acquire(unsigned id){target=id;aiming=false;}
    void observe(unsigned tick,Point here,Point destination,double contact,unsigned aim){
        if(distance2(here,destination)>contact*contact){aiming=false;return;}
        if(!aiming){aiming=true;aim_due=tick+aim;}
    }
    bool ready(unsigned tick,Point here,Point destination,double contact)const{
        return active&&aiming&&tick>=due&&tick>=aim_due&&distance2(here,destination)<=contact*contact;
    }
    void completed(unsigned tick,unsigned interval){due=tick+interval;}
};
}
