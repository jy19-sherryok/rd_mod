#pragma once
// Included after fleet_policy.h's Graph, Situation and Decision.
namespace ub::ops {
static_assert(sizeof(escorts)/sizeof(EscortForm)==count);

struct Task {
    unsigned id=~0u;
    int position=-1,expected=-1;
    Decision choice;
    bool blue=false;
    int ap=0,request=-1,guard=-1;
    bool held=false,assigned=false;
};
inline Lane station(int i) {
    return missions[i].mode==Reagan ? Northern : missions[i].mode==America ? Southern : Unassigned;
}
inline bool escortRotor(int i) {
    return missions[i].mode==HeloWing && missions[i].leader>=0 && station(missions[i].leader)!=Unassigned;
}
inline bool launchArea(int z) {
    return z==landmarks[GuamSea] || z==landmarks[Pacific] || z==landmarks[JapanSea];
}
inline bool coast(int a,int b) {
    for(auto e:routes) if(e.coast && ((e.a==a && e.b==b) || (e.a==b && e.b==a))) return true;
    return false;
}
// Select a real landing edge, never an air connection from a ship to land.
inline int approach(const Graph& sea,int from,int port) {
    int best=-1,cost=inf;
    for(auto e:routes) if(e.coast && (e.a==port || e.b==port)) {
        int z=e.a==port ? e.b : e.a;
        if(mapAreas[z].water && sea.distance[from][z]<cost) {
            best=z;
            cost=sea.distance[from][z];
        }
    }
    return best;
}
struct Crossing {
    int from=-1,next=-1,priority=-1;
    Lane lane=Unassigned;
};
struct Passage {
    Lane lane=Unassigned;
    unsigned since=~0u;
    bool viaIsland=false;
    void embark(Lane source,int from,int next,unsigned day,const Graph& sea) {
        if(since==~0u) since=day;
        if(source!=Unassigned) lane=source;
        else if(from==landmarks[GuamSea]) lane=Southern;
        else if(from==landmarks[Pacific] || from==landmarks[JapanSea]) lane=Northern;
        else if(lane==Unassigned) {
            int z=mapAreas[from].water ? from : next;
            lane=sea.distance[z][landmarks[GuamSea]]<sea.distance[z][landmarks[Pacific]]
                ? Southern : Northern;
        }
    }
};
struct Shipping {
    // The base and _Ship forms share only their source, wait time and stop.
    // Positions, orders, claims and permissions are rebuilt from live pieces.
    Passage memory[count]{};
    Crossing crossing(const Task& t,int i,unsigned day,const Situation& board,const Graph& sea) {
        const auto& form=escorts[i];
        if(!t.blue || form.owner<0 || t.position<0) return {};
        int here=t.position;
        auto& trip=memory[form.owner];
        bool water=mapAreas[here].water;
        int island=landmarks[Iriomote];
        if(form.first==island && form.second==landmarks[Yilan] &&
           (here==island || here==landmarks[North2] || here==landmarks[North]))
            trip.viaIsland=true;
        if(t.held || (!form.ship && t.request<0)) return {};
        if(!water && here!=landmarks[Okinawa] && here!=island && t.request<0) return {};
        int port=trip.viaIsland ? form.second : form.first;
        if(!water && port==here && t.request<0) return {};
        int next=-1;
        if(water) {
            int stop=approach(sea,here,port);
            if(stop>=0) next=sea.next[here][stop];
            else if(t.request>=0 && !mapAreas[t.request].water && coast(here,t.request)) next=here;
            else if(t.request>=0 && sea.distance[here][t.request]<inf) next=sea.next[here][t.request];
        } else if(t.request>=0 && mapAreas[t.request].water && coast(here,t.request) &&
                  (port<0 || !form.ship)) {
            next=t.request;
        } else if(form.ship && port>=0) {
            // A transformed transport can already be in port while the AI
            // defers its first MOVE. Find its shortest legal exit.
            int best=inf;
            for(auto e:routes) if(e.coast && (e.a==here || e.b==here)) {
                int z=e.a==here ? e.b : e.a;
                if(mapAreas[z].blocked || !mapAreas[z].water) continue;
                int end=approach(sea,z,port);
                if(end>=0 && sea.distance[z][end]<best) {best=sea.distance[z][end];next=z;}
            }
        }
        if(next<0 || mapAreas[next].blocked) return {};
        trip.embark(form.lane,here,next,day,sea);
        int urgency=water && board.zone[here].enemy ? 3 :
                    water && !launchArea(here) ? 2 : trip.viaIsland ? 1 : 0;
        return {here,next,urgency*inf+int(day-trip.since),trip.lane};
    }

    void plan(Task* tasks,unsigned day,const Situation& board,const Graph& sea) {
        Crossing lanes[count]{};
        int primary[3]={-1,-1,-1};
        bool available=false;
        for(int i=0;i<count;++i) {
            auto& t=tasks[i];
            if(!t.blue) continue;
            Lane home=station(i);
            if(home!=Unassigned) primary[home]=i;
            if(home!=Unassigned || escorts[i].standby) available=true;
            if(escorts[i].owner>=0) lanes[i]=crossing(t,i,day,board,sea);
        }
        // A single ship accepts exactly one leg. Prioritize ships already
        // sailing, then time spent waiting, not the order of a purchase list.
        auto dispatch=[&](int ship,Lane lane) {
            if(ship<0 || tasks[ship].assigned) return;
            auto& guard=tasks[ship];
            int here=guard.position,lead=-1;
            if(station(ship)==Northern && here==landmarks[JapanSea]) {
                guard.choice={landmarks[JapanExit]};
                guard.assigned=true;
            }
            for(int i=0;i<count;++i) {
                auto& trip=lanes[i];
                if(trip.next<0 || trip.lane!=lane || tasks[i].guard>=0) continue;
                if(sea.distance[here][trip.next]>=inf) continue;
                if(guard.assigned && trip.from!=here && trip.next!=guard.choice.target) continue;
                if(lead<0 || trip.priority>lanes[lead].priority) lead=i;
            }
            if(lead<0) return;
            const auto& head=lanes[lead];
            bool depart=here==head.from;
            int rendezvous=mapAreas[head.from].water ? head.from : head.next;
            // When a ship has gone ahead to engage, it must wait for the
            // transports to catch up after the battle instead of moving back.
            int goal=depart || here==head.next ? head.next : rendezvous;
            bool ready=true;
            for(int i=0;i<count;++i) {
                const auto& trip=lanes[i];
                if(trip.lane!=lane || trip.next!=head.next || tasks[i].guard>=0) continue;
                tasks[i].guard=ship;
                if(tasks[i].ap<missions[i].cost || board.zone[trip.from].enemy) ready=false;
            }
            if(board.zone[here].enemy || (depart && !ready)) goal=here;
            if(!guard.assigned) guard.choice={goal==here ? -1 : goal};
            guard.assigned=true;
            if(board.zone[head.next].enemy) return;
            for(int i=0;i<count;++i) if(tasks[i].guard==ship) {
                const auto& trip=lanes[i];
                if(trip.from==trip.next || !escorts[i].ship || board.zone[trip.from].enemy) continue;
                if(here==trip.next || (goal==trip.next && ready && guard.ap>=missions[ship].cost))
                    tasks[i].choice={trip.next};
            }
        };
        for(auto lane:{Northern,Southern}) dispatch(primary[lane],lane);
        for(auto lane:{Northern,Southern}) if(primary[lane]<0) {
            dispatch(primary[lane==Northern ? Southern : Northern],lane);
            for(int i=0;i<count;++i) if(tasks[i].blue && escorts[i].standby) dispatch(i,lane);
        }
        for(int i=0;i<count;++i) {
            auto& t=tasks[i];
            if(!t.blue) continue;
            if(station(i)==Northern && !t.assigned && t.position!=landmarks[MiyakoN] &&
               t.position!=landmarks[JapanExit] && !board.zone[t.position].enemy)
                t.choice={landmarks[JapanExit]};
            if(escortRotor(i)) {
                auto& parent=tasks[missions[i].leader];
                if(parent.blue) {
                    t.assigned=true;
                    int goal=parent.position;
                    if(!board.zone[goal].enemy && parent.choice.target>=0 && parent.ap>=missions[missions[i].leader].cost)
                        goal=sea.next[goal][parent.choice.target];
                    if(goal!=t.position) t.choice={goal};
                }
            }
            if(available || lanes[i].next<0 || !mapAreas[t.position].water ||
               launchArea(t.position) || lanes[i].next==t.position || board.zone[t.position].enemy) continue;
            int home=landmarks[lanes[i].lane==Southern ? GuamSea : Pacific];
            int safe=sea.next[t.position][home];
            if(safe>=0 && !board.zone[safe].enemy) t.choice={safe};
        }
    }
};
}
