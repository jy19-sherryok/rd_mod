#pragma once
#include "counter_grid.h"

#ifdef UB_FLEET
namespace ub::ops {
using namespace grid;
static_assert(sizeof(missions)/sizeof(Mission)==count && sizeof(mapAreas)/sizeof(Area)==zones);
enum Place { EastSea, Strait, East, North, GuamSea, Guam, Okinawa, Iriomote, NorthIsland, SouthIsland, Orchid,
             JapanSea, JapanExit, Pacific, MiyakoN, MiyakoS, North2, East2, Yilan, Hualien, Keelung };
inline bool takesOrdersFromPlugin(Mode mode) {
    return mode!=Passive && mode!=HeloWing;
}
inline bool oldHelicopterHome(int form,int home) {
    return form>=0 && form<count && home>=0 && home<count &&
        pieces[form].kind==Helo && missions[form].mode==HeloWing &&
        missions[form].leader==home && pieces[home].kind==Deck;
}
inline const SavedOrder* recoverOrder(int form,int slot,int size) {
    if(form<0 || slot<0 || slot>=size) return nullptr;
    for(const auto& order:savedOrders)
        if(order.form==form && order.slot==slot && order.size==size) return &order;
    return nullptr;
}
constexpr int inf=10000;
struct Graph {
    int distance[zones][zones],next[zones][zones];
    void build(bool sea) {
        for(int i=0;i<zones;++i) for(int j=0;j<zones;++j) {
            distance[i][j]=i==j ? 0 : inf;
            next[i][j]=i==j ? i : -1;
        }
        auto edge=[&](int a,int b) {
            if(!mapAreas[b].blocked) {distance[a][b]=1; next[a][b]=b;}
        };
        for(auto e:routes) if(!sea || e.sea) {edge(e.a,e.b);edge(e.b,e.a);}
        for(int k=0;k<zones;++k) for(int i=0;i<zones;++i) for(int j=0;j<zones;++j) {
            int d=distance[i][k]+distance[k][j];
            if(d<distance[i][j]) {distance[i][j]=d;next[i][j]=next[i][k];}
        }
    }
};
struct AreaState {
    bool friendly=false,enemy=false,convoy=false,hull=false,airport=false;
    int rank=0,front=inf;
    bool battle() const {return friendly && enemy;}
};
struct Decision { int target=-1; bool rebase=false; };
struct Situation {
    AreaState zone[zones]{};
    int naval(Mode type,int here,bool captured,bool guam,const Graph& sea) const {
        if(type==Washington) return captured ? landmarks[EastSea] : here;
        if(type==Wasp) return landmarks[guam ? East : North];
        if(type!=Ford) return here; // dedicated escorts are planned together
        int best=inf,goal=landmarks[Strait];
        for(int z=0;z<zones;++z) {
            if(!zone[z].hull) continue;
            int d=sea.distance[here][z];
            if(d<best) {best=d;goal=z;}
            // Two Chinese bases are in red-only waters. Approach the nearest
            // legal sea neighbour instead of treating their fleets as absent.
            if(type==Ford && mapAreas[z].blocked) for(auto e:routes) {
                if(!e.sea || (e.a!=z && e.b!=z)) continue;
                int edge=e.a==z ? e.b : e.a;
                int cost=sea.distance[here][edge]+1;
                if(cost<best) {best=cost;goal=edge;}
            }
        }
        return goal;
    }
    Decision flight(const Mission& m,int from,int home,int leader,int ap,int fee,const Graph& air) const {
        bool deck=m.mode==DeckWing;
        auto reach=[&](int z,int reserve=0) {
            return z>=0 && air.distance[from][z]<inf && air.distance[from][z]*m.cost+reserve<=ap;
        };
        if(deck && leader<0) return {};
        if(!deck && reach(leader)) return {leader};
        if(reach(home) && zone[home].enemy) return {home};
        int ok=landmarks[Okinawa];
        if(deck && zone[ok].battle() && reach(ok)) return {ok};
        auto escort=[&](bool engaged) {
            int best=-1,score=-inf*2;
            for(int z=0;z<zones;++z) {
                if(!zone[z].friendly || zone[z].battle()!=engaged || !reach(z)) continue;
                int s=(m.fighter ? zone[z].rank*inf*2 : 0)
                     + (deck ? -zone[z].front : air.distance[from][z]);
                if(s>score) {score=s;best=z;}
            }
            return best;
        };
        int urgent=escort(true);
        if(urgent>=0) return {urgent};
        if(!deck && !m.bomber) {
            auto base=[&](int z) {
                return z>=0 && zone[z].airport && zone[z].friendly && !zone[z].enemy &&
                    (z==landmarks[Iriomote] || z==landmarks[NorthIsland] ||
                     z==landmarks[SouthIsland] || (m.extra && onIsland[z]));
            };
            // Do not shuttle between forward fields when already on station.
            if(!base(home)) {
                int choice=-1;
                for(int z=0;z<zones;++z) if(base(z) && reach(z,fee) &&
                    (choice<0 || air.distance[from][z]<air.distance[from][choice])) choice=z;
                if(choice>=0) return {choice,true};
            }
        }
        return {escort(false)};
    }
};
struct Rest {
    unsigned arrival=~0u;
    bool wait(int dest,int here,unsigned day) {
        if(dest<0 || dest!=here) return false;
        if(arrival==~0u) arrival=day;
        return arrival==day;
    }
};
}
#include "escort_policy.h"
#endif
