#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <deque>
#include <map>
#include <vector>

namespace rd::airdrop {
enum class Bay : unsigned { Vehicle, Tank, Helicopter, Landing };
inline constexpr std::array<unsigned,3> capacity{6,2,4};
inline constexpr std::array<unsigned,3> lift_capacity(unsigned type){
    // Y-20, C-130J, C-17A, C-130H, Y-20 (82nd), C-5M.
    if(type==1 || type==3)return {2,0,1};
    if(type==2)return {7,2,4};
    if(type==5)return {10,3,6};
    // Scale Y-9 and Il-76MD by maximum payload (25 / 48 vs 66 tonnes).
    // Round vehicle and helicopter slots, never round up a partial tank.
    if(type==6 || type==7){
        const unsigned tons=type==6?25u:48u;
        return {(capacity[0]*tons+33)/66,capacity[1]*tons/66,(capacity[2]*tons+33)/66};
    }
    return capacity;
}
inline Bay bay_for(bool tank,bool helicopter){
    return helicopter?Bay::Helicopter:tank?Bay::Tank:Bay::Vehicle;
}
struct Load {
    unsigned item, ride, training, priority, cost;
    Bay bay=Bay::Vehicle;
    unsigned vehicle() const {return ride==~0u?item:ride;}
};
// Keep the most recent native terrain sample, including changes as the
// terrain updates. Only the positive terrain bonus is ineligible in flight.
struct Cover {
    float native=1.f;
    float airborne(float terrain){
        native=terrain;
        return std::min(1.f,terrain);
    }
};
enum class Contact { Falling, Landed, Drowned, Destroyed };
inline Contact contact(bool alive,bool touched,unsigned surface,bool amphibious){
    if(!alive)return Contact::Destroyed;
    if(!touched)return Contact::Falling;
    // The retail top surface is one layer, not the mask of all layers below.
    return surface==2 && !amphibious?Contact::Drowned:Contact::Landed;
}
struct Basket {
    std::vector<Load> picks;
    std::map<std::pair<unsigned,unsigned>,unsigned> used;
    // paid belongs to the common standby list, independent of any aircraft.
    unsigned cost=0,paid=0;
    int due() const {return static_cast<int>(cost)-static_cast<int>(paid);}
    unsigned pending() const {return cost>paid?cost-paid:0;}
    unsigned spendable(unsigned wallet) const {return wallet-std::min(wallet,pending());}
    unsigned count(unsigned item) const {
        return static_cast<unsigned>(std::count_if(picks.begin(),picks.end(),
            [item](const Load& l){return l.item==item;}));
    }
    unsigned reserved(unsigned item,unsigned rank) const {
        return static_cast<unsigned>(std::count_if(picks.begin(),picks.end(),
            [=](const Load& l){return l.item==item && l.training==rank;}));
    }
    unsigned sold(unsigned item,unsigned rank) const {
        auto it=used.find({item,rank});
        return it==used.end()?0:it->second;
    }
    bool add(Load l,unsigned stock,unsigned points) {
        if(!l.cost || sold(l.item,l.training)+reserved(l.item,l.training)>=stock ||
           points<pending() || points-pending()<l.cost)return false;
        picks.push_back(l);cost+=l.cost;return true;
    }
    void undo(unsigned item) {
        const auto it=std::find_if(picks.rbegin(),picks.rend(),[item](const Load& l){return l.item==item;});
        if(it!=picks.rend()){cost-=it->cost;picks.erase(std::prev(it.base()));}
    }
    bool refund(unsigned item,unsigned phase){
        if(phase!=1 || !count(item))return false;
        undo(item);
        return true;
    }
    struct Totals {unsigned units=0,points=0;};
    Totals totals(bool sea) const {
        Totals t;
        for(const auto& l:picks)if((l.bay==Bay::Landing)==sea){++t.units;t.points+=l.cost;}
        return t;
    }
    std::deque<Load> take_ready(bool sea=false,std::array<unsigned,3> free=capacity) {
        if(due() || picks.empty())return {};
        // Price chooses who boards. Do not reorder the standby list: a
        // right-click refund still refers to its most recent matching pick.
        std::vector<std::size_t> order;
        for(std::size_t i=0;i<picks.size();++i)order.push_back(i);
        std::stable_sort(order.begin(),order.end(),[&](auto i,auto j){return picks[i].cost>picks[j].cost;});

        std::deque<Load> result;
        for(auto i:order){
            auto& l=picks[i];
            if((l.bay==Bay::Landing)!=sea)continue;
            if(!sea){
                auto& slots=free[static_cast<unsigned>(l.bay)];
                if(!slots)continue;
                --slots;
            }
            result.push_back(l);
            ++used[{l.item,l.training}];
            cost-=l.cost;
            paid-=l.cost;
            l.cost=0; // Only paid, nonzero picks can enter the basket.
        }
        picks.erase(std::remove_if(picks.begin(),picks.end(),[](const Load& l){return !l.cost;}),picks.end());
        // RELEASE still works in branch order, independent of boarding.
        std::stable_sort(result.begin(),result.end(),[](const Load& a,const Load& b){return a.priority<b.priority;});
        return result;
    }
};

// Five simulation steps per second. A load starts with zero velocity, then
// accelerates to the canopy's terminal descent rate. XY stays at the exit.
struct Fall {
    double height=0,speed=0;
    bool advance(unsigned steps=1) {
        const double dt=steps*.2;
        const double accelerating=std::min(dt,(32.-speed)/9.8);
        height=std::max(0.,height-speed*accelerating-4.9*accelerating*accelerating-32.*(dt-accelerating));
        speed=std::min(32.,speed+9.8*dt);
        return height==0;
    }
};
// Once the canopy is gone the wreck retains its downward momentum and
// accelerates under gravity. Water contact starts a separate sinking phase.
struct DebrisMotion {
    double height,speed;
    bool water;
    double elapsed=0;
    bool advance(unsigned steps){
        for(;steps;--steps){
            if(height>0){
                height=std::max(0.,height-.2*speed-.196);
                speed=height>0?speed+1.96:0.;
            }else{
                elapsed+=.2;
                if(water){
                    speed=std::min(3.,elapsed*.9);
                    height-=speed*.2;
                }
            }
        }
        return water?height<=-12.:elapsed>=45.;
    }
};
inline bool vertical_descent(float x,float y,float z){
    return z<-.001f && x*x+y*y<z*z*.0001f;
}
inline float harness_height(float bottom,float top,float cord_bottom){
    return bottom+(top-bottom)*(2.f/3.f)-cord_bottom;
}
// Allow a render frame of interpolation on a moving truck. Reject a
// descending vehicle above another truck and an empty source snapshot.
inline bool near_source(float dx,float dy,float dz,float units){
    return dx*dx+dy*dy<=units*units*25.f*25.f && std::abs(dz)<=units*12.f;
}
// Slopes in the vehicle's forward and left axes. Match the engine's
// yaw, negative pitch, roll convention without changing heading.
struct Tilt {double pitch,roll;};
inline Tilt surface_tilt(double forward,double left,double height){
    const double weight=std::clamp(1.-height/12.,0.,1.);
    const double limit=.52; // avoid extreme poses on a terrain discontinuity
    return {-weight*std::clamp(std::atan(forward),-limit,limit),
            weight*std::clamp(std::atan2(left,std::hypot(1.,forward)),-limit,limit)};
}
struct Run {
    double x=0,y=0;
    bool approach=false,open=false;
    unsigned last=~0u;
    void order(double a,double b){x=a;y=b;approach=true;open=false;}
    void abort(){approach=open=false;}
    bool due(unsigned tick,double px,double py,double vx,double vy) {
        if(last==tick || !approach)return false;
        if(!open){
            const double dx=x-px,dy=y-py;
            const double along=std::clamp((vx*dx+vy*dy)/std::max(1.,vx*vx+vy*vy),0.,.2);
            if(std::hypot(dx-vx*along,dy-vy*along)>85.)return false;
            open=true;
        }
        last=tick;return true;
    }
};
}
