#pragma once
#include "full_salvo.h"

namespace rd::salvo {
// Simulation-side Smoke Pos and Fire Pos share type 13h / token 9. Only
// Smoke Pos sets byte 6. Bytes 9..11 are padding, including in replays.
struct PointOrder {
    mp::Wire wire{};
    Float3 point{};
    std::array<float,2> facing{};
    unsigned owner=0,flags=0,extra=0;

    bool capture(const Selection* targets,const void* pos,const void* direction,
                 const void* command,unsigned mode){
        if(mode!=1 || (targets && targets->size) || !pos || !direction || !command)return false;
        std::memcpy(wire.data(),command,sizeof(wire));
        if(wire[4]!=0x13 || wire[5]!=9 || field<unsigned char>(command,3)!=1 ||
           field<unsigned char>(command,6)!=1)return false;
        point=field<Float3>(pos);
        std::memcpy(facing.data(),direction,sizeof(facing));
        return std::isfinite(point.x) && std::isfinite(point.y);
    }
    // A normal ground right-click, including the non-smoke flag and the
    // native move opcode. Preserve the full original order for the handoff.
    PointOrder move() const {
        auto copy=*this;
        copy.wire[0]=0x00010100;
        copy.wire[1]=0x01000000;
        copy.wire[4]=0x27;
        copy.wire[5]=1;
        copy.facing={point.x,point.y};
        return copy;
    }
};

struct Carrier {
    unsigned id=~0u,company=~0u;
    Order order{};
    unsigned token=0;
    Float3 position{};
    double minimum=0,range=0;
    bool usable(Float3 point) const {
        return order.state && std::isfinite(range) && range>0 && valid_point(position,point,minimum);
    }
    bool ready(Float3 point) const {return in_envelope(position,point,minimum,range);}
};

// The hidden picker covers the longest supported weapon. Aircraft with a
// shorter live range can orbit outside their own firing envelope forever.
// Drive only the approach to the first shot. Native aiming and the normal
// burst code still own the rack, target, shot timing and ammunition debit.
class Approaches {
    struct Route {
        unsigned source,id,company;
        Order order;
        PointOrder fire;
        bool moving;
        unsigned issued;
        bool confirmed=false;
        // Replacement can pass through Stop (2) for a simulation step.
        // Bind only to the actual Move / Shoot generation, never Stop.
        bool accepts(const Carrier& c,unsigned tick){
            if(c.id!=id || c.company!=company || c.order.unit!=order.unit ||
               !order.state || c.order.state!=order.state)return false;
            const unsigned expected=moving?0x18u:0x1fu;
            if(confirmed)return c.token==expected && order.same(c.order);
            if(c.token==expected && order.generation!=c.order.generation){
                order=c.order;
                confirmed=true;
                return true;
            }
            return tick-issued<=3 && (c.token==2 || order.same(c.order));
        }
    };
    // Preserve simulation command order, not process-local entity numbers.
    std::vector<Route> routes;
    static void report(Log log,const Route& r,const Carrier& c){
        if(log)log("full salvo: %s source=%08x generation=%u distance_m=%.1f limit_m=%.1f point=%.1f,%.1f",
            r.moving?"approach":"in range",r.id,r.order.generation,
            std::hypot(double(c.position.x)-r.fire.point.x,double(c.position.y)-r.fire.point.y)/kUnitsPerMetre,
            1.5*c.range/kUnitsPerMetre,r.fire.point.x,r.fire.point.y);
    }
public:
    void clear(){routes.clear();}
    void cancel(const Selection& sources){
        routes.erase(std::remove_if(routes.begin(),routes.end(),[&](const Route& r){
            return sources.contains(r.id,r.company);
        }),routes.end());
    }
    template<class Read,class Send>
    bool start(const Selection& sources,const PointOrder& fire,unsigned tick,Read read,Send send,Log log){
        if(!sources.ids || !sources.size || sources.size>1024)return false;
        std::vector<unsigned> move,shoot;
        for(unsigned i=0;i<sources.size;++i){
            const unsigned source=sources.ids[i];
            const Carrier c=read(source);
            const bool usable=c.usable(fire.point);
            const bool outside=usable && !c.ready(fire.point);
            (outside?move:shoot).push_back(source);
            if(usable){
                routes.push_back({source,c.id,c.company,c.order,fire,outside,tick});
                if(outside)report(log,routes.back(),c);
            }
        }
        if(move.empty())return false; // no split, use the original native dispatch
        // Keep each subset together. Never make a ready aircraft wait for
        // the shortest-range member of a mixed selection.
        send(Selection{move.data(),unsigned(move.size())},fire.move());
        if(!shoot.empty())send(Selection{shoot.data(),unsigned(shoot.size())},fire);
        return true;
    }
    template<class Read,class Send,class Stop>
    void pump(unsigned tick,Read read,Send send,Stop stop,Log log){
        for(auto it=routes.begin();it!=routes.end();){
            auto& r=*it;
            const Carrier c=read(r.source);
            if(!r.accepts(c,tick)){
                it=routes.erase(it);
                continue;
            }
            if(!r.confirmed){++it;continue;}
            if(!c.usable(r.fire.point)){
                // A disabled or empty rack must not leave our move running.
                if(r.moving)stop(c.order.state);
                it=routes.erase(it);
                continue;
            }
            const bool outside=!c.ready(r.fire.point);
            if(outside!=r.moving){
                r.moving=outside;
                r.issued=tick;
                r.confirmed=false;
                report(log,r,c);
                send(Selection{&r.source,1},outside?r.fire.move():r.fire);
            }
            ++it;
        }
    }
};
}
