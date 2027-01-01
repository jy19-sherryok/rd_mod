#include "camera_bounds.h"
#include "ai_deploy.h"
#include <cassert>
#include "swim_policy.h"
#include "stage_policy.h"
#include "fleet_policy.h"
#include "spatial_nodes.h"
#include "loss_policy.h"
static void testCarrierAssignment() {
    using namespace ub::rebase;
    using R=Role;
    constexpr R ships[]={R::Liaoning,R::Shandong,R::Fujian,R::Type004,R::Type075,R::Type076};
    struct Scenario {Role wing;unsigned allowed;};
    constexpr Scenario cases[]={{R::Fifteen,15},{R::Catapult,12},{R::Drone,60},{R::Fifty,8}};
    for(auto row:cases) {
        assert(decks(row.wing)==row.allowed);
        for(unsigned present=0;present<64;++present) {
            for(unsigned ref=0;ref<=7;++ref) {
                unsigned home=ref==7 ? invalid : ref;
                if(ref<6 && !(row.allowed & (1u<<ref))) continue;
                unsigned want=home;
                for(unsigned j=0;j<6;++j)
                    if(present & row.allowed & (1u<<j)) want=j;
                for(unsigned order=0;order<2;++order) {
                    Choice choice{row.wing,home,true};
                    choice.offer(7,R::None,true,true); // Sea airfield
                    choice.offer(8,R::Type076,false,false);
                    choice.offer(9,R::Type004,false,false);
                    for(unsigned k=0;k<6;++k) {
                        const unsigned j=order?5-k:k;
                        if(present & (1u<<j)) choice.offer(j,ships[j],false,true);
                    }
                    assert(choice.result()==want);
                }
            }
        }
        Choice coast{row.wing,3,false};
        coast.offer(5,R::Type076,false,true);
        coast.offer(6,R::None,true,false);
        assert(coast.result()==3);
        coast.offer(0,R::None,true,true);
        assert(coast.result()==0); // a valid zero entity ID
        Choice shore{row.wing,0,false};
        shore.offer(6,R::None,true,true);
        shore.offer(0,R::None,true,true);
        assert(shore.result()==0);
    }
    assert(!decks(R::None) && !decks(R::Fujian));
#ifdef UB_FLEET
    using namespace ub::grid;
    unsigned hulls=0, wings=0;
    for(int i=0;i<count;++i) {
        Role role=rebaseRoles[i];
        if(role==R::None) continue;
        if(!decks(role)) {
            assert(pieces[i].kind==Deck && !(hulls&unsigned(role)));
            hulls|=unsigned(role);
            continue;
        }
        ++wings;
        int home=missions[i].leader;
        assert(pieces[i].kind==Plane && home>=0 && home<count);
        assert(decks(role)&unsigned(rebaseRoles[home]));
    }
    assert(hulls==63 && wings>0);
#endif
}
static void testInitialCommand() {
    using namespace ub::command;
    constexpr Group sample[]={{10,Zsl10,0},{20,Cm32,0},{30,M1286,1},{40,M1286,2}};
    const std::uint64_t mixed[]={40,30,20,10,11};
    assert(ub::command::select(sample,mixed,1)==M1286);
    assert(ub::command::select(sample,mixed,3)==Cm32);
    assert(ub::command::select(sample,mixed,4)==Cm32);
    assert(ub::command::select(sample,mixed+3,1)==Zsl10);
    assert(ub::command::select(sample,mixed+3,2)==Native);
    assert(ub::command::select(sample,nullptr,0)==Native);
    assert(!waterCommand(true,3,3) && !waterCommand(false,9,12));
    assert(waterCommand(true,7,3) && waterCommand(true,8,3) && waterCommand(true,9,12));
    Entrances coast;
    coast.add(false,1,1,0);
    assert(coast.roads()==Roads::Unknown);
    coast.add(true,0,1,1);
    assert(coast.roads()==Roads::None);
    coast.add(true,1,1,0);
    assert(coast.roads()==Roads::Owned && coast.land==1 && coast.air==2 && coast.sea==1);
    for(auto cv:{Zsl10,Cm32,M1286}) {
        for(auto roads:{Roads::None,Roads::Owned,Roads::Unknown}) {
            for(bool water:{false,true}) {
                assert(replacement(cv,roads,water,0,true)==Native);
                assert(replacement(cv,roads,water,0,false)==Native);
                assert(replacement(cv,roads,water,1,false)==Native);
                assert(replacement(cv,roads,water,2,true)==Native);
                assert(replacement(cv,roads,water,1,true)==
                       (roads==Roads::None && !water ? cv : Native));
            }
        }
    }
#ifdef UB_FLEET
    for(const auto& g:ub::grid::commandGroups) {
        assert(ub::command::select(ub::grid::commandGroups,&g.token,1)==g.vehicle);
        assert(g.vehicle>=Zsl10 && g.vehicle<=M1286);
    }
#endif
}
static void testCasualtySlots() {
    using namespace ub::loss;
    Record r[]={{2994,3,100,0,{0,none},200,{0,none},0,{0,none}},
                {2995,3,100,0,{0,none},200,{0,none},0,{0,none}},
                {3531,2,100,0,{0,none},201,{0,none},0,{0,none}},
                {3004,1,101,0,{0,none},0,{0,none},0,{0,none}}};
    Deck d{r,4};
    Key first{100,200,0,3};
    assert(d.available(0,101,{101,0,0,1}).row==r+3); // ID zero is valid.
    assert(!d.available(1,100,{100,201,0,3}).row); // wrong experience
    assert(!d.available(1,100,{100,200,4,3}).row); // wrong outer
    assert(!d.available(1,100,{100,0,0,3}).row); // missing carrier
    assert(!d.available(1,300,first).row && !d.available(none,100,first).row);
    assert(!Deck{}.available(1,100,first).row);
    assert(d.available(5,200,first).role==1);
    r[0].ride={1,5};
    assert(d.available(6,200,first).row==r+1);
    assert(!d.available(5,200,first).row);
    assert(d.available(7,100,first).row==r);
    r[0].rider={2,none};
    assert(d.available(7,100,first).row==r+1);
    r[1].rider={1,7};
    assert(!d.available(8,100,first).row);
    assert(d.available(8,100,{100,201,0,2}).row==r+2);
    for(const auto& pair:rd::naval::deck_pairs) {
        auto is=[&](unsigned descriptor,const rd::naval::data::Guid& guid){
            return (descriptor==100 && guid==pair.main) || (descriptor==200 && guid==pair.option)
                || (descriptor==300 && guid==pair.heli) || (descriptor==400 && guid==pair.ship);
        };
        Key actual{300,400,0,3};
        r[0].rider={0,none};
        auto hull=d.naval(9,400,actual,is),air=d.naval(10,300,actual,is);
        assert(hull.row==r && hull.role==0 && air.row==r+1 && air.role==1);
        assert(!d.naval(11,400,{300,400,0,1},is).row);
        assert(!d.naval(11,400,{400,300,0,3},is).row);
        assert(!d.naval(11,400,{400,0,0,3},is).row);
    }
    auto zubr=[](unsigned dsc,const rd::naval::data::Guid& guid) {
        return (dsc==101 && guid==rd::naval::data::zubr_main) ||
               (dsc==405 && guid==rd::naval::data::zubr_ship);
    };
    assert(d.naval(0,405,{405,0,0,1},zubr).row==r+3);
    assert(!d.naval(1,405,{405,0,0,2},zubr).row);
}
static void testIslandDeployment() {
    using namespace ub::deployment;
    const Routes sea={{},0,1}, both={{},1,1}, land={{},1,0};
    Zone zones[4]{};
    for (int i=0;i<4;++i) {
        zones[i].id=i;
        zones[i].seaEntry=i<2;
        zones[i].terrain=i<2 ? 2u : 1u;
    }
    const int attack[]={0,1}, defend[]={2};
    Sectors assigned[]={{2,0,attack,2},{1,0,defend,1}};
    auto start=[&](unsigned player,const Routes& r,bool campaign=true,unsigned phase=1) {
        return eligible(&r,campaign,phase,player,assigned,2,zones,4);
    };
    assert(start(1,sea)==2 && start(0,sea)==-1 && start(2,sea)==-1);
    assert(start(1,sea,false)==-1 && start(1,sea,true,2)==-1);
    assert(start(1,land)==-1 && start(1,both)==-1);
    zones[2].seaEntry=1;
    assert(start(1,sea)==-1);
    zones[2].seaEntry=0;
    for (unsigned kind : {0u,2u,3u}) {
        zones[2].terrain=kind;
        assert(start(1,sea)==-1);
    }
    zones[2].terrain=1;
    assigned[1].count=0;
    assert(start(1,sea)==-1);
    assigned[1].count=2;
    assert(start(1,sea)==-1);
    assert(sea.land==0 && sea.sea==1);
}
static void testSpatialNodes() {
    ub::SpatialNodes<3> pool;
    auto a=pool.take(),b=pool.take();
    assert(pool.release(a) && !pool.release(a));
    assert(!pool.owns(&pool.retired) && !pool.owns(static_cast<char*>(a)+1));
    auto c=pool.take();
    assert(c!=a && c!=b && a!=b);
    // A stale first word must not be interpreted as a link address.
    pool.links[0].words[0]=0x52;
    assert(pool.take()==a && !pool.take());
    for(int i=0;i<100;++i) {
        assert(pool.release(b) && pool.release(c) && pool.release(a));
        assert(pool.take()==b && pool.take()==c && pool.take()==a);
    }
}
#ifdef UB_FLEET
static void testEscorts() {
    using namespace ub::ops;
    Graph sea{};
    sea.build(true);
    int n=-1,s=-1,spare=-1,rotor=-1,lift=-1,stryk=-1,alternate=-1,md1=-1,armor=-1,id4=-1,foreign=-1;
    int marines[6]{},size=0;
    const int japan=landmarks[JapanSea],exit=landmarks[JapanExit],guam=landmarks[GuamSea];
    const int mn=landmarks[MiyakoN],ms=landmarks[MiyakoS],pac=landmarks[Pacific];
    const int west=landmarks[Iriomote],n2=landmarks[North2],north=landmarks[North],okinawa=landmarks[Okinawa];
    for(int i=0;i<count;++i) {
        const auto& f=escorts[i];
        if(station(i)==Northern) n=i;
        if(station(i)==Southern) s=i;
        if(f.standby) spare=i;
        if(escortRotor(i) && station(missions[i].leader)==Northern) rotor=i;
        if(missions[i].convoy && f.owner<0) foreign=i;
        if(!f.ship) continue;
        if(f.first==landmarks[Keelung] && f.lane==Northern) {
            if(f.owner==i) lift=i;
            else {assert(size<6);marines[size++]=i;}
        }
        if(f.first==landmarks[Hualien] && f.lane==Southern && f.second<0) stryk=i;
        if(f.first==west && f.lane==Southern) alternate=i;
        if(f.first==west && f.lane==Northern && f.owner!=i) md1=i;
        if(f.first==landmarks[Keelung] && f.lane==Unassigned) armor=i;
        if(f.first<0 && f.lane==Unassigned) id4=i;
    }
    assert(n>=0 && s>=0 && size==6 && lift>=0 && stryk>=0 && alternate>=0 && md1>=0);
    assert(rotor>=0 && armor>=0 && id4>=0 && spare>=0 && foreign>=0);
    assert(approach(sea,guam,landmarks[Hualien])==landmarks[East]);
    assert(approach(sea,pac,landmarks[Keelung])==north);
    assert(sea.next[japan][north]==exit && sea.next[guam][landmarks[East]]==ms);
    Situation b;
    Task t[count]{};
    Shipping route;
    auto clear=[&]() {for(auto& v:t) v=Task{};};
    auto put=[&](int i,int where,int ap=3,int request=-1) {
        t[i].blue=true;t[i].position=where;t[i].ap=ap;t[i].request=request;
    };
    put(n,japan);put(rotor,japan);put(s,guam);put(lift,japan);put(stryk,guam);put(foreign,guam);
    route.plan(t,1,b,sea);
    assert(t[n].choice.target==exit && t[lift].guard==n && t[lift].choice.target==exit);
    assert(t[rotor].choice.target==exit && t[s].choice.target==ms && t[stryk].choice.target==ms);
    assert(t[foreign].guard<0 && t[foreign].choice.target<0);
    clear();put(n,exit);put(lift,exit);
    for(auto i:marines) put(i,okinawa,3,mn);
    route.plan(t,2,b,sea);
    assert(t[n].choice.target==mn && t[lift].choice.target==mn);
    for(auto i:marines) assert(t[i].guard==n && t[i].choice.target==mn);
    clear();put(n,mn);put(lift,mn);
    for(auto i:marines) put(i,mn);
    t[marines[2]].ap=0;
    route.plan(t,3,b,sea);
    assert(t[n].choice.target<0 && t[lift].choice.target<0);
    clear();put(n,mn);put(lift,mn);b.zone[n2].enemy=true;
    route.plan(t,4,b,sea);
    assert(t[n].choice.target==n2 && t[lift].choice.target<0);
    clear();put(n,n2);put(lift,mn);b.zone[n2].enemy=false;
    route.plan(t,5,b,sea);
    assert(t[n].choice.target<0 && t[lift].choice.target==n2);
    clear();put(n,north);put(lift,north);put(md1,pac);
    route.plan(t,6,b,sea);
    assert(t[n].choice.target<0 && t[lift].guard==n && t[md1].guard<0);
    clear();put(n,mn);put(md1,west,3,n2);t[md1].held=true;
    route.plan(t,7,b,sea);
    assert(t[md1].guard<0);
    clear();put(n,mn);put(md1,west,3,n2);
    route.plan(t,8,b,sea);
    assert(t[n].choice.target==n2 && t[md1].choice.target==n2);
    // A new session sees the second leg in progress, without the old timer.
    clear();put(n,n2);put(md1,n2);
    Shipping{}.plan(t,9,b,sea);
    assert(t[n].choice.target==north && t[md1].choice.target==north);
    clear();put(n,pac);put(s,guam);put(id4,pac,3,mn);put(armor,guam);
    route.plan(t,10,b,sea);
    assert(t[id4].guard==n && t[id4].choice.target==mn && t[armor].guard==s);
    clear();put(n,pac);put(s,guam);put(armor,pac);put(id4,guam,3,ms);
    route.plan(t,11,b,sea);
    assert(t[id4].guard==s && t[armor].guard==n);
    clear();put(s,guam);put(alternate,guam);put(stryk,landmarks[East2]);
    route.plan(t,12,b,sea);
    assert(t[stryk].guard==s && t[alternate].guard<0);
    clear();put(n,guam);put(stryk,guam);
    route.plan(t,13,b,sea);
    assert(t[stryk].guard==n && t[stryk].choice.target==ms);
    clear();put(spare,guam);put(stryk,guam);
    route.plan(t,14,b,sea);
    assert(t[stryk].guard==spare && t[spare].choice.target==ms);
    clear();put(stryk,guam);put(lift,mn);
    route.plan(t,15,b,sea);
    assert(t[stryk].choice.target<0 && t[lift].choice.target==pac);
    clear();put(n,japan);put(s,guam);put(foreign,pac);
    route.plan(t,16,b,sea);
    assert(t[n].choice.target==exit && t[s].choice.target<0);
}

static void testOrders() {
    testEscorts();
    using namespace ub::ops;
    assert(!takesOrdersFromPlugin(Passive) && !takesOrdersFromPlugin(HeloWing));
    assert(takesOrdersFromPlugin(DeckWing) && takesOrdersFromPlugin(Ford));
    assert(!oldHelicopterHome(-1,0) && !oldHelicopterHome(count,0));
    for(int i=0;i<count;++i) {
        int h=missions[i].leader;
        assert(oldHelicopterHome(i,h)==(missions[i].mode==HeloWing));
        assert(!oldHelicopterHome(i,-1) && !oldHelicopterHome(i,count));
        if(missions[i].mode==HeloWing)
            for(int j=0;j<count;++j) if(j!=h) assert(!oldHelicopterHome(i,j));
    }
    for(const auto& o:savedOrders) {
        if(o.form<0) continue;
        assert(o.form<count && ((o.zone>=0)!=(o.leader>=0)));
        assert(o.zone<zones && o.leader<count);
        assert(recoverOrder(o.form,o.slot,o.size)==&o);
        assert(!recoverOrder(o.form,o.slot,o.size+1));
        assert(!recoverOrder(o.form,o.size,o.size));
    }
    assert(!recoverOrder(-1,0,1));
    Graph air{},sea{};
    air.build(false);
    sea.build(true);
    int a=landmarks[Okinawa],b=landmarks[Iriomote],c=landmarks[NorthIsland];
    int x=landmarks[East],y=landmarks[North];
    Situation s;
    Mission m{};
    m.mode=Wing;m.fighter=true;m.cost=2;
    auto go=[&](int ap=100,int follow=-1){return s.flight(m,a,a,follow,ap,1,air);};
    s.zone[x].friendly=true;
    s.zone[b].airport=true;
    assert(!go().rebase && go().target==x);
    s.zone[b].friendly=true;
    assert(go().rebase && go().target==b);
    assert(!go(2*air.distance[a][b]).rebase);
    s.zone[x].enemy=true;
    assert(!go().rebase && go().target==x);
    s.zone[y].friendly=s.zone[y].enemy=true;
    s.zone[y].rank=1;
    assert(go().target==y);
    s.zone[x].rank=2;
    assert(go().target==x && go(100,c).target==c);
    s.zone[a].friendly=s.zone[a].enemy=true;
    assert(go().target==a);
    s.zone[a].enemy=s.zone[x].enemy=s.zone[y].enemy=false;
    m.bomber=true;
    assert(!go().rebase && go().target==x);
    s.zone[b].airport=false;
    m.bomber=false;
    int island=0;
    while(island<zones && !(onIsland[island] && mapAreas[island].airport)) ++island;
    assert(island<zones);
    s.zone[island].friendly=s.zone[island].airport=true;
    assert(!go().rebase);
    m.extra=true;
    assert(go().rebase && go().target==island);
    m.mode=DeckWing;
    assert(!go(100,b).rebase);
    s.zone[a].enemy=true;
    assert(go(100,b).target==a);
    assert(s.naval(Washington,x,false,false,sea)==x);
    assert(s.naval(Washington,x,true,false,sea)==landmarks[EastSea]);
    assert(s.naval(Wasp,x,true,true,sea)==x && s.naval(Wasp,x,true,false,sea)==y);
    assert(s.naval(Ford,x,true,false,sea)==landmarks[Strait]);
    s.zone[y].convoy=s.zone[y].hull=true;
    assert(s.naval(America,x,true,false,sea)==x && s.naval(Ford,x,true,false,sea)==y);
    Rest r;
    assert(!r.wait(b,c,1) && r.wait(b,b,2) && r.wait(b,b,2) && !r.wait(b,b,3));
}
#endif

static void testGrid() {
    using namespace ub::grid;
#ifdef UB_FLEET
    int guards=0;
    for(int i=0;i<count;++i) if(status[i]&Garrison) {
        ++guards;
        assert(status[i]==(Garrison|BlueLand) && pieces[i].kind==Land);
        assert(missions[i].mode==Passive && missions[i].leader<0 && !missions[i].convoy);
        assert(escorts[i].owner<0 && escorts[i].lane==Unassigned);
        for(int area=0;area<zones;++area) {
            Stage policy;
            assert(policy.hold(status[i],area));
            policy.landed=true;
            assert(policy.hold(status[i],area));
            policy.foothold=true;
            assert(policy.hold(status[i],area));
        }
    }
    assert(guards==3);
#endif
    int a=-1,b=-1,deck=-1,z=-1;
    for(int i=0;i<count;++i) {
        if(pieces[i].kind==Deck) deck=i;
        if(pieces[i].kind==Land) {b=a;a=i;}
    }
    for(int i=0;i<zones;++i) if(std::count(boards[i].mask,boards[i].mask+width*width,'4')==width*width) {
        z=i;
        break;
    }
    if(z<0 || b<0 || deck<0) return; // Non-Day 0 builds.
    auto c=boards[z].center,d=c;
    d.x+=25000;
    assert(locate(c)==z && locate(d)==z);
    Stage stage;
    assert(stage.hold(Intervention,z) && stage.hold(Regroup,z));
    stage.landed=true;
    assert(!stage.hold(Intervention,z) && stage.hold(Regroup,z));
    stage.foothold=true;
    assert(!stage.hold(Regroup,(nantou+1)%zones));
    assert(stage.hold(Regroup,nantou) && !stage.hold(RedLand,z));
    float camera[14]{};
    stage.destination={500,100};
    stage.focus=.8f;
    stage.aim(camera,.9f);
    assert(camera[1]==500 && camera[8]==100 && stage.focus<0);
    Layout l;
    auto sample=[&](bool arriving,int expected) {
        int calls=0;
        l.begin();
        l.note(a,z,c);
        l.note(b,z,d);
        if(arriving) l.note(deck,z,c);
        l.finish([&](int zone,int n,int moved,float scale){
            ++calls;
            assert(zone==z && n==(arriving?3:2) && scale==1.f);
            assert(moved>=expected);
        });
        assert(calls==(expected>=0 ? 1 : 0));
        assert(l.seats[deck].seated==arriving);
        assert(dist(l.seats[a].target,l.seats[b].target)>=square(2*radius[Land].x));
    };
    sample(false,0);
    auto original=l.seats[a].target;
    sample(true,0);
    assert(dist(original,l.seats[a].target)==0);
    for(int i:{a,b}) assert(separated(l.seats[i].target,Land,{l.seats[deck].target,Deck},1));
    sample(true,-1);
    sample(false,0);
    sample(false,-1);
    // A new game has no movement pass before the player sees the map.
    Layout opening;
    int moved=0;
    float scale=0;
    opening.note(a,z,c);
    assert(opening.arrange(z,moved,scale,true)==1);
    auto first=opening.seats[a].target;
    opening.note(deck,z,c);
    assert(opening.arrange(z,moved,scale,true)==2);
    assert(moved==0 && dist(first,opening.seats[a].target)==0);
    assert(separated(first,Land,{opening.seats[deck].target,Deck},1));
    // Purchase several aircraft on the exact same native cell before an
    // update. Allow reflow on small islands but never reuse an occupied cell.
    int planes[5],np=0;
    for(int i=count-1;i>=0 && np<5;--i) if(pieces[i].kind==Plane) planes[np++]=i;
    assert(np==5);
    for(int area=0;area<zones;++area) {
        bool roomy=std::count(boards[area].mask,boards[area].mask+width*width,'4')>=1000;
        Layout sale;
        ub::Pair drawn[5];
        for(int j=0;j<5;++j) {
            int id=planes[j];
            sale.note(id,area,boards[area].center);
            int shifted=0;
            assert(sale.arrange(area,shifted,scale,true)==j+1);
            assert(scale>0 && sale.seats[id].seated);
            if(roomy) assert(shifted==0 && scale==1);
            for(int k=0;k<=j;++k) {
                drawn[k]=sale.seats[planes[k]].target;
                for(int h=0;h<k;++h) assert(separated(drawn[k],Plane,{drawn[h],Plane},scale));
            }
            if(j==2 || j==4) {
                sale.begin();
                for(int k=j;k>=0;--k) sale.note(planes[k],area,boards[area].center);
                sale.finish([&](int,int,int moves,float gap){assert(!moves && gap==scale);});
                for(int k=0;k<=j;++k) assert(dist(drawn[k],sale.seats[planes[k]].target)==0);
            }
        }
    }
    assert(locate({0,0})==-1);
    // An isolated arrival must pick the same safe cell from every direction.
    // The original engine grid centre remains usable for sector recognition.
    for(int k=0;k<zones;++k) {
        const auto& board=boards[k];
        assert(locate(board.center)==k);
        assert(arrival(board.low,k)==k && arrival(board.high,k)==k);
        assert(arrival({0,0},k)==-1 && arrival(board.low,-1)==-1);
        for(int id:{a,deck}) {
            Layout edge;
            edge.note(id,k,board.low);
            assert(edge.arrange(k,moved,scale)==1 && scale==1.f);
            auto p=edge.seats[id].target;
            assert(board.covers(p));
            if(board.mask[width*width/2]=='4') assert(dist(p,board.rally)==0);
            edge.note(id,k,board.high);
            edge.arrange(k,moved,scale);
            assert(dist(p,edge.seats[id].target)==0);
        }
    }
    // A remaining counter must reclaim the middle when its neighbour leaves.
    l.begin();
    l.note(a,z,d);
    l.finish([](int,int n,int,float s){ assert(n==1 && s==1.f); });
    assert(dist(l.seats[a].target,boards[z].rally)==0);
    Board narrow{};
    std::fill_n(narrow.mask,width*width,'0');
    int middle=width*width/2;
    narrow.mask[middle-3]=narrow.mask[middle+3]='2';
    Place pair[2]={{{},Plane},{}};
    assert(Layout::splitPair(narrow,pair,Land,1.f));
    assert(pair[0].point.x==-3*step && pair[1].point.x==3*step);
    assert(separated(pair[0].point,Plane,pair[1],1.f));
    narrow.mask[middle+3]='0';
    assert(!Layout::splitPair(narrow,pair,Land,1.f));
    // Stress the smallest island with six overlapping native land slots.
    int island=-1,smallest=width*width;
    for(int i=0;i<zones;++i) {
        int usable=width*width-int(std::count(boards[i].mask,boards[i].mask+width*width,'0'));
        if(usable>=40 && usable<smallest) {smallest=usable;island=i;}
    }
    if(island<0) return;
    Layout cramped;
    int ids[6],n=0;
    for(int i=0;i<count && n<6;++i) if(pieces[i].kind==Land) {
        ids[n++]=i;
        cramped.note(i,island,boards[island].center);
    }
    assert(cramped.arrange(island,moved,scale)==n);
    assert(scale>=.4f && scale<=1.f);
    for(int i=0;i<n;++i) for(int j=0;j<i;++j)
        assert(separated(cramped.seats[ids[i]].target,Land,{cramped.seats[ids[j]].target,Land},scale));
}

int main() {
    testCarrierAssignment();
    testInitialCommand();
    testIslandDeployment();
    testSpatialNodes();
    testCasualtySlots();
    testGrid();
#ifdef UB_FLEET
    testOrders();
#endif
    using namespace ub;
    const unsigned unitModes[]={1,2,3};
    const unsigned roadModes[]={1,3}, seaModes[]={3,2};
    assert(hideStrategicArrow(32000,12000,unitModes+2,1));
    assert(!hideStrategicArrow(16000,6000,unitModes+2,1));
    assert(!hideStrategicArrow(32000,12000,nullptr,0));
    assert(!hideStrategicArrow(32000,12000,nullptr,1));
    assert(!hideStrategicArrow(32000,12000,unitModes,1));
    assert(!hideStrategicArrow(32000,12000,unitModes+1,1));
    assert(!hideStrategicArrow(32000,12000,roadModes,2));
    assert(!hideStrategicArrow(32000,12000,seaModes,2));
    assert(!hideStrategicArrow(32000,12000,unitModes,3));
    assert(landOnly(unitModes,1) && !landOnly(unitModes,2));
    assert(!landOnly(unitModes+1,1) && !landOnly(unitModes+2,1));
    auto zoneType=[](unsigned z){return z==2 ? 2u : 1u;};
    assert(crossesWater(2,nullptr,0,zoneType));
    assert(crossesWater(3,unitModes,2,zoneType));
    assert(!crossesWater(3,unitModes,1,zoneType));
    assert(!crossesWater(3,nullptr,0,zoneType));
    for (int i=0;i<256;++i) {
        unsigned char id[16]={};
        id[10]=id[11]=id[12]=static_cast<unsigned char>(i);
        Pair p{},d{1,0},q{},e{1,0};
        varyCounter(id,p,d);
        varyCounter(id,q,e);
        assert(p.x==q.x && p.y==q.y && d.x==e.x && d.y==e.y);
        assert(std::hypot(p.x,p.y)<2001 && d.x>.969f && std::abs(std::hypot(d.x,d.y)-1)<.0001f);
    }
    assert(carryDelta(14,20,20)==-6 && carryDelta(0,20,20)==-20);
    assert(carryDelta(14,0,10)==10 && carryDelta(3,3,3)==0);
    assert(groundCost(2,100)==2 && groundCost(2,200)==4 && groundCost(0,200)==0);
    for (bool port : {false,true}) for (bool airport : {false,true}) {
        assert(embark(4,4,1,1,port,airport)==(airport ? Ride::plane : Ride::none));
        assert(embark(4,5,1,2,port,airport)==(port ? Ride::ship : Ride::none));
        assert(embark(4,5,1,1,port,airport)==Ride::none);
        assert(embark(4,4,2,2,port,airport)==Ride::none);
        assert(embark(4,5,2,1,port,airport)==Ride::none);
    }
    assert(landing(2,1) && !landing(1,1) && landing(1,2) && !landing(2,2));
    const unsigned assault[]={1,2}, helicopter[]={3}, reverse[]={2,1};
    assert(assaultModes(assault,2) && !assaultModes(assault,1) && !assaultModes(assault+1,1));
    assert(!assaultModes(helicopter,1) && !assaultModes(reverse,2) && !assaultModes(nullptr,2));
    for (unsigned a : {1u,2u}) for (unsigned b : {1u,2u})
        for (bool swim : {false,true}) for (bool normal : {false,true}) for (bool fly : {false,true}) {
            bool triedAir=false;
            bool ok=retreat(a,b,swim,[&]{return normal;},[&]{triedAir=true;return fly;});
            assert(ok==(a==b ? normal : swim && (normal || fly)));
            assert(triedAir==(a!=b && swim && !normal));
        }
    assert(unload(Ride::plane,4,4,1,1));
    assert(!unload(Ride::plane,4,4,2,2));
    assert(!unload(Ride::plane,4,5,2,1));
    assert(!unload(Ride::plane,4,5,1,1));
    assert(unload(Ride::ship,4,5,2,1));
    assert(!unload(Ride::ship,4,5,2,2));
    assert(!unload(Ride::ship,4,5,1,1));
    assert(!unload(Ride::ship,4,4,2,2));
    assert(!unload(Ride::none,4,4,1,1));
    for (float aspect : {4.f/3,16.f/9,21.f/9}) {
        for (int m=800; m<=14000; m+=100) {
            const float h=m*215.f;
            const float pitch=(m<=12000 ? 39+17.f*(m-800)/11200 : 56+3.f*(m-12000)/2000)
                              * .017453293f;
            for (float sx : {-1.f,1.f}) for (float sy : {-1.f,1.f}) {
                float v[14]={};
                v[9]=h+6450;
                v[12]=-std::cos(pitch);
                v[13]=-std::sin(pitch);
                for (int i : {1,4,7}) {
                    v[i]=sx*ub::terrain;
                    v[i+1]=sy*ub::terrain-(i==7 ? 0 : h/std::tan(pitch));
                }
                ub::constrain(v,aspect);
                const float x=v[7], y=v[8];
                assert(std::abs(v[1]-ub::offset-(sx>0 ? ub::width : 0))<4);
                assert(std::abs(v[2]-ub::offset-(sy>0 ? ub::height : 0))<4);
                assert(v[1]==x && v[4]==x && std::abs(y-v[2]-h/std::tan(pitch))<4);
                // Independent ray intersections at both vertical extremes.
                for (float angle : {-.39269908f,.39269908f}) {
                    const float farY=y-h/std::tan(pitch+angle);
                    const float extent=aspect*h*std::sin(std::abs(angle))/std::sin(pitch+angle);
                    assert(x-extent>0 && x+extent<ub::terrain);
                    assert(farY>0 && farY<ub::terrain);
                }
                ub::constrain(v,aspect);
                assert(std::abs(x-v[7])<4 && std::abs(y-v[8])<4);
                for (int i : {1,4,7}) {
                    v[i]-=sx*1024;
                    v[i+1]-=sy*1024;
                }
                ub::constrain(v,aspect);
                assert((x-v[7])*sx>1020 && (y-v[8])*sy>1020);
            }
        }
    }
}
