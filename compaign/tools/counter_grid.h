#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include "counter_layout.h"

namespace ub::grid {
constexpr int half=32, width=2*half+1, step=8500;
enum Kind { Land,Helo,Plane,Ship,Deck };
struct Piece { unsigned char guid[16]; Kind kind; bool varied; };
struct Board { Pair center; char mask[width*width+1]; };
enum Mode { Passive, Washington, Ford, America, Wasp, Wing, DeckWing, HeloWing };
struct Area { const char* key; bool blocked,airport; };
struct Link { int a,b; bool sea; };
struct Mission {
    Mode mode;
    int leader,rest,rank,cost;
    bool fighter,bomber,extra,hull,convoy,plane;
};
#if __has_include("../build/unfinished-business/day0_grid.inc")
#include "../build/unfinished-business/day0_grid.inc"
#else
static constexpr unsigned openingSize=0;
static constexpr int nantou=-1;
static constexpr char unitySector[]="";
static constexpr unsigned char status[]={0};
static constexpr bool onIsland[]={false};
static constexpr Board boards[]={{}};
static constexpr Piece pieces[]={{}};
#endif
constexpr int count=int(sizeof(pieces)/sizeof(Piece))-1;
constexpr int zones=int(sizeof(boards)/sizeof(Board))-1;
constexpr Pair radius[]={{17500,17500},{24000,22500},{32500,31500},{48500,32000},{87500,43000}};
inline float square(float x) {return x*x;}
inline float dist(Pair a,Pair b) {return square(a.x-b.x)+square(a.y-b.y);}
inline int locate(Pair at) {
    // The original game averages occupied 25k cells, including half-cell centres.
    // Do not snap waypoints to a sector or relocate an unrecognised formation.
    int found=-1;
    float best=1.e12f;
    for(int i=0;i<zones;++i) {
        const auto c=boards[i].center;
        float d=dist(c,at);
        if(d>=best || d>square(410000.f)) continue;
        if(std::abs(std::remainder(at.x-c.x,12500.f))>12.f ||
           std::abs(std::remainder(at.y-c.y,12500.f))>12.f) continue;
        found=i;
        best=d;
    }
    if(found>=0) return found;
    // Multi-cell ships can average to a third of a cell. Only accept an
    // off-grid centre if it is inside a known sector's usable interior.
    for(int i=0;i<zones;++i) {
        auto c=boards[i].center;
        if(dist(at,c)>square(275000.f)) continue;
        int x=half+int(std::round((at.x-c.x)/step)),y=half+int(std::round((at.y-c.y)/step));
        if(x>=0 && x<width && y>=0 && y<width && boards[i].mask[y*width+x]>'0') return i;
    }
    return -1;
}
struct Seat {
    Pair native{}, target{};
    int area=-1;
    unsigned seen=0;
    bool seated=false;
};
struct Place {
    Pair point;
    Kind kind;
};
inline bool separated(Pair a,Kind k,const Place& b,float scale) {
    const auto r=radius[k],s=radius[b.kind];
    return square((a.x-b.point.x)/(r.x+s.x)) + square((a.y-b.point.y)/(r.y+s.y)) >= square(scale);
}
struct Layout {
    Seat seats[count+1]{};
    bool changed[zones+1]{};
    unsigned pass=0;
    void begin() {++pass;}
    void note(int i,int zone,Pair at) {
        auto& seat=seats[i];
        seat.seen=pass;
        if(zone==seat.area && dist(at,seat.native)<16) return;
        if(seat.area>=0) changed[seat.area]=true;
        if(zone>=0) changed[zone]=true;
        if(seat.area!=zone) seat.seated=false;
        seat.area=zone;
        seat.native=at;
    }
    // Search near the engine-assigned cell first. Existing pieces keep their
    // seats at full spacing unless a larger footprint needs part of that space.
    bool tryFit(int z,const int* order,int n,float scale,bool retain) {
        Place placed[count+1];
        const auto& board=boards[z];
        for(int j=0;j<n;++j) {
            const int id=order[j];
            auto& seat=seats[id];
            Kind kind=pieces[id].kind;
            auto clear=[&](Pair p) {
                for(int k=0;k<j;++k) if(!separated(p,kind,placed[k],scale)) return false;
                return true;
            };
            if(retain && seat.seated && clear(seat.target)) {
                placed[j]={seat.target,kind};
                continue;
            }
            Pair goal=seat.native;
            float dilation=std::min(.34f,35000.f/std::max(1.f,std::sqrt(dist(goal,board.center))));
            goal.x+=(goal.x-board.center.x)*dilation;
            goal.y+=(goal.y-board.center.y)*dilation;
            float best=1.e16f;
            Pair chosen{};
            const int margin=kind>=Ship?4:3;
            for(int s=0;s<width*width;++s) {
                int q=board.mask[s]-'0';
                if(q<=0) continue;
                Pair p={board.center.x+(s%width-half)*float(step),board.center.y+(s/width-half)*float(step)};
                float penalty=square(std::max(0,margin-q)*18000.f);
                float score=dist(p,goal)+penalty;
                if(seat.seated) score+=.35f*dist(p,seat.target);
                if(score>=best || !clear(p)) continue;
                best=score;
                chosen=p;
            }
            if(best>=1.e16f) return false;
            placed[j]={chosen,kind};
        }
        for(int j=0;j<n;++j) {
            seats[order[j]].target=placed[j].point;
            seats[order[j]].seated=true;
        }
        return true;
    }
    int arrange(int z,int& moved,float& scale,bool spawning=false) {
        int order[count+1],n=0;
        Pair previous[count+1];
        bool seated[count+1];
        for(int i=0;i<count;++i) if(seats[i].area==z) {
            previous[i]=seats[i].target;
            seated[i]=seats[i].seated;
            order[n++]=i;
        }
        if(!n) return 0;
        std::sort(order,order+n,[&](int i,int j) {
            // At creation the game draws each piece immediately. Reserve
            // those already drawn until the first movement update.
            if(spawning && seats[i].seated!=seats[j].seated) return seats[i].seated;
            if(pieces[i].kind!=pieces[j].kind) return pieces[i].kind>pieces[j].kind;
            if(seats[i].seated!=seats[j].seated) return seats[i].seated;
            float a=dist(seats[i].native,boards[z].center),b=dist(seats[j].native,boards[z].center);
            return a==b ? i<j : a<b;
        });
        scale=1.f;
        bool ok=tryFit(z,order,n,scale,true);
        if(!ok) for(float factor : {1.f,.90f,.80f,.70f,.60f,.50f,.40f}) {
            if(!tryFit(z,order,n,factor,false)) continue;
            scale=factor;
            ok=true;
            break;
        }
        if(!ok) scale=0;
        for(int j=0;j<n;++j) {
            int i=order[j];
            if(!ok) seats[i].seated=false;
            if(ok && seated[i] && dist(previous[i],seats[i].target)>1) ++moved;
        }
        return n;
    }
    template<class Report> void finish(Report report) {
        for(int i=0;i<count;++i) if(seats[i].area>=0 && seats[i].seen!=pass) {
            changed[seats[i].area]=true;
            seats[i]=Seat{};
        }
        for(int z=0;z<zones;++z) if(changed[z]) {
            int moved=0;
            float scale=0;
            int n=arrange(z,moved,scale);
            if(n) report(z,n,moved,scale);
            changed[z]=false;
        }
    }
};
}
