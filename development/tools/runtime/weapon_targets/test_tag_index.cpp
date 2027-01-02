#include "tag_index.h"
#include "strike_vision.h"
#include "panel.h"
#include "naval_policy.h"
#include "naval_pairs.h"
#include "hull_contact.h"
#include "guided_damage.h"
#include "../special_category/showroom_fit.h"
namespace rd::hull {
using showroom::DisplayUnit;
#include "showroom_ships.h"
}
#include "unman.h"
#include "infantry_armor.h"
#include "datalink_data.h"
#include "missile_data.h"
#include "air_atgm_data.h"
#include "../missile/trajectory.h"
#include "fpv_variants_data.h"
#include "../smoke_self/native_layout.h"
#include "../fpv/control_circle.h"
#include "../airborne_ew/policy.h"
#include "../electronic_warfare/policy.h"
#include <cassert>
#include <cstring>
#include <iostream>
using namespace rd::weapon_targets;
using data::Tag;
static void test_panel_tags(){
    struct Ammo {unsigned type,unused[2];data::Guid guid;unsigned padding[24];float range;};
    static_assert(offsetof(Ammo,range)==0x7c);
    struct Mount {unsigned unused[3];const Ammo* ammo;};
    Ammo ammo{0x19b00ac,{},data::salvo_command,{},572000.f};
    Mount mount{{},&ammo};
    const void* mounts[]{&mount,&mount};
    assert(panel::point_order(&mount));
    assert(panel::range_bar(&mount,0xc8,50,100)==50);
    ammo.guid=data::salvo_source;
    assert(panel::range_bar(&mount,0xc8,50,100)==100);
    assert(panel::range_bar(&mount,0xc4,50,100)==50);
    assert(panel::range_bar(&mount,0xc8,0,100)==0);
    ammo.range=520000.f;
    assert(panel::range_bar(&mount,0xc8,50,100)==50);
    ammo.range=572000.f;
    unsigned dual=0,link_only=0,tgs_only=0,neither=0,loitering=0;
    for(const auto& row:data::ammo){
        ammo.guid=row.guid;
        assert(panel::range_bar(&mount,0xc8,50,100)==(row.guid==data::salvo_source?100:50));
        assert(panel::point_order(&mount)==(row.guid==data::salvo_command));
        std::uint64_t keys[3][3]={{1},{2},{3}};
        panel::Tokens out[3]{};
        for(unsigned i=0;i<3;++i)
            out[i]={0,3,0,reinterpret_cast<unsigned char*>(keys[i]),1};
        // Derive expectations from the observer and seeker registrations,
        // independently of the tag bits consumed by the panel.
        const auto& profiles=rd::datalink::data::profiles;
        const bool guided=std::any_of(profiles.begin(),profiles.end(),
            [&](const auto& p){return p.ammunition==row.guid;});
        const auto& salvo=data::salvo_links;
        const bool air=std::find(salvo.begin(),salvo.end(),row.guid)!=salvo.end();
        const bool patrol=row.kind==unsigned(Kind::Loitering);
        if(patrol)++loitering;
        bool impact=false;
#ifdef RD_PCL_IMPACT
        impact=row.guid==data::pcl_link[0] || row.guid==data::pcl_link[1];
#endif
        namespace hj=rd::missile::data;
        const bool replacement=row.guid==hj::ammo_guid || row.guid==hj::top_ammo_guid ||
            row.guid==hj::hj8_ammo_guid || row.guid==hj::hj8_top_ammo_guid;
        const bool link=guided || air || patrol || impact;
        const bool tgs=guided || air || patrol || replacement ||
            tags::has(row.tags,data::Tag::T_TGS);
        if(link&&tgs)++dual;
        else if(link)++link_only;
        else if(tgs)++tgs_only;
        else ++neither;
        const unsigned size=panel::append_traits(mounts,2,out,out+1,out+2);
        assert(size==1u+link+tgs);
        for(unsigned i=0;i<3;++i){
            assert(out[i].count==size && keys[i][0]==i+1);
            if(link)assert(keys[i][1]==data::panel_link[i]);
            if(tgs)assert(keys[i][size-1]==data::panel_tgs[i]);
        }
    }
    assert(dual+link_only+tgs_only==data::panel_traits.size());
    assert(dual==rd::datalink::data::profiles.size()+data::salvo_links.size()+loitering);
#ifdef RD_TIDES
    assert(tgs_only>4 && std::size(data::assigned_hulls)==9 && std::size(data::shared_tgs)>0);
#else
    assert(tgs_only==4);
#endif
    assert(neither>0 && loitering>0);
#ifdef RD_PCL_IMPACT
    assert(link_only==2);
#endif
    std::cout<<"Weapon panel: LINK only "<<link_only<<", TGS only "<<tgs_only
             <<", both "<<dual<<", neither "<<neither<<"\n";
}
static void test_squad_and_aura(){
    using rd::smoke::native::Float3;
    assert(data::limited_operators.size()==(data::chi_heli_units.empty()?4u:9u));
    for(const auto& id:data::limited_operators){
        unsigned n=0;
        for(const auto& op:rd::fpv::variants::operators)if(op.guid==id)++n;
        assert(n==1);
    }
    rd::fpv::ControlCircle<Float3> circle;
    const Float3 origin{1000,2000,10},far{270000,2000,9000};
    assert(!circle.outside(far));
    const auto speed=rd::fpv::helicopter_speed(150);
    const double inset=4.*rd::smoke::native::kUnitsPerMetre;
    assert(circle.recover(far,inset,speed,.2).x==far.x);
    circle.centre=origin;
    circle.radius=data::control_radius_m*rd::smoke::native::kUnitsPerMetre;
    assert(std::abs(circle.radius-260000)<1e-6);
    assert(!circle.outside({157000,210000,90000}));
    assert(circle.outside({157001,210000,0}));
    const auto rim=circle.constrain(origin,far);
    assert(circle.stop_requested && rim.x==261000 && rim.y==2000 && rim.z==far.z);
    circle.stop_requested=false;
    assert(circle.constrain(rim,origin).x==origin.x && !circle.stop_requested);
    circle.centre.x-=1;
    assert(circle.outside(rim) && circle.constrain(rim,origin).x==rim.x);
    const auto recovered=circle.recover(rim,inset,speed,.2);
    assert(!circle.outside(recovered) && recovered.z==rim.z && recovered.x<rim.x);
    assert(!circle.stop_requested && circle.recover(recovered,inset,speed,.2).x==recovered.x);
    circle.centre.x+=2;
    assert(!circle.outside(rim));
    assert(circle.recover(rim,inset,speed,.2).x==rim.x);
    circle.centre.x-=8000;
    assert(circle.recover(rim,inset,speed,0).x==rim.x);
    auto moving=rim;
    for(int i=0;i<100;++i) {
        circle.centre.x-=100;
        const auto last=moving;
        moving=circle.recover(moving,inset,speed,.2);
        assert(last.x>=moving.x && last.x-moving.x<=speed*.2 && moving.z==rim.z);
        if (i>=5) assert(!circle.outside(moving));
    }
    assert(circle.constrain(moving,origin).x==origin.x && !circle.stop_requested);
    circle.centre=origin;
    for(int i=0;i<360;++i){
        const Float3 next{float(1000+300000*std::cos(i)),float(2000+300000*std::sin(i)),0};
        const auto edge=circle.constrain(origin,next);
        assert(!circle.outside(edge) && std::hypot(edge.x-1000,edge.y-2000)>259999);
    }
    using rd::ew::aura_ecm;
    using rd::air_ew::scale;
    const float bonus=data::sx250_ecm;
    assert(bonus==.2f && aura_ecm(0,bonus,1)==-.2f);
    assert(data::agi815_radius_m==4000.f && data::agi815_ew_multiplier==2.5f);
    assert(aura_ecm(0,bonus,data::agi815_ew_multiplier)==-.5f);
    assert(aura_ecm(0,bonus,data::agi815_ew_multiplier*scale(1))==-.25f);
    assert(rd::ew::inside(208000,0,0,0,52*data::agi815_radius_m));
    assert(!rd::ew::inside(208001,0,0,0,52*data::agi815_radius_m));
    assert(data::orca_ship!=data::landing_ship && data::orca_heli!=data::naval_heli);
    assert(aura_ecm(-.4f,bonus,0)==-.4f && aura_ecm(-.9f,bonus,1)==-1);
    assert(std::fabs(aura_ecm(-.4f,bonus,scale(0))+.6f)<1e-6f);
    assert(std::fabs(aura_ecm(-.4f,bonus,scale(1))+.5f)<1e-6f);
    assert(std::fabs(aura_ecm(0,bonus,scale(2))+.2f/3)<1e-6f);
    assert(rd::ew::inside(52000,0,0,0,104000*scale(1)));
    assert(!rd::ew::inside(52001,0,0,0,104000*scale(1)));
    std::cout<<"PASS: squad FPV circles, boundary stop, moving centre and scaled SX250 ECM\n";
}
static void test_deck_turn(){
    using namespace rd::naval;
    auto same=[](const void* p,const data::Guid& g){return p&&*static_cast<const data::Guid*>(p)==g;};
    for(const auto& i:deck_pairs){
        assert(deck_purchase(&i.main,nullptr,same)==&i);
        assert(i.solo==i.ship && physical_deck(&i.solo,same)==&i);
        assert(!accepts(&i.ship,&i.option,same) && !accepts(&i.main,&i.heli,same));
        for(const auto& v:data::naval_visitors){
            assert(accepts(&i.ship,&v.heli,same) && parked_view(&v.heli,same)==&v.parked);
            assert(!deck_purchase(&i.main,&v.heli,same));
        }
        for(const auto& j:deck_pairs){
            assert(accepts(&i.ship,&j.heli,same) && parked_view(&j.heli,same)==&j.parked);
            const auto* plan=deck_purchase(&i.main,&j.option,same);
            if(&i==&j)assert(plan==&i);
            else assert(!plan && i.heli!=j.heli && i.ship!=j.ship && i.parked!=j.parked);
        }
    }
    assert(std::fabs(orca_pad[0]+4384.35f)<.1f && std::fabs(orca_pad[2]-1004.23f)<.1f);
    assert(deck_pairs[4].ship==data::san_ship && deck_pairs[4].heli==data::san_heli);
    assert(deck_pairs[2].solo==data::orca_ship && deck_pairs[2].heli==data::orca_heli);
    const Rotation deck{1,0,0,0};
    for(float angle:{0.f,.8f,-1.57f,3.14159f,3.14160f,5.5f,6.283185f}){
        const Rotation entry{std::cos(angle/2),0,0,std::sin(angle/2)};
        DeckTurn turn;
        auto previous=turn.sample(42,200,entry,deck,false);
        assert(dot_rotation(previous,entry)>.99999f);
        for(unsigned i=1;i<=48;++i){
            const auto q=turn.sample(42,200+i,Rotation{0,0,1,0},deck,i>=46);
            assert(std::abs(dot_rotation(q,q)-1.f)<.00001f);
            assert(dot_rotation(q,previous)>.97f);
            assert(std::abs(q[0])+.00001f>=std::abs(previous[0]));
            if(i>=15)assert(std::abs(q[0])==1.f);
            previous=q;
        }
        assert(dot_rotation(turn.sample(43,260,entry,deck,false),entry)>.99999f);
        assert(std::abs(turn.sample(43,261,entry,deck,true)[0])==1.f);
    }
}
static void test_ecm(){
    assert(!tags::native_ecm(nullptr));
    unsigned optical=0;
    unsigned native=0,guided=0,loiter=0,ciws=0,sarh=0,salh=0,ir_guns=0,ir_missiles=0;
    for(const auto& a:data::ammo){
        const auto* p=tags::find(data::permissions,a.guid);
        const bool naval=p && !std::strcmp(p->group,"SHIP_DEF") && tags::has(a.tags,Tag::T_GUN_AUTOCANNON);
        // Both Mk 46 variants intercept optically and have no anti-air range.
        const bool surface_only=naval && !p->radar && !tags::has(a.tags,Tag::T_ECM_EXEMPT_IR);
        if(surface_only)++optical;
        const bool gun=p && (p->gun || !std::strcmp(p->group,"IR_GUN") || (naval && !surface_only));
        const bool bomb=a.kind==unsigned(Kind::GuidedBomb);
        const bool missile=tags::has(a.tags,Tag::T_MISSILE) && a.guid!=data::salvo_command && (a.kind!=unsigned(Kind::Cruise) || a.guid==data::tomahawk);
        const bool flight=a.kind==unsigned(Kind::Loitering);
        const bool semi=tags::has(a.tags,Tag::T_SARH);
        const bool ir=tags::has(a.tags,Tag::T_ECM_EXEMPT_IR);
        const bool laser=tags::has(a.tags,Tag::T_SALH);
        if(laser){assert((bomb || missile) && !ir && !semi);++salh;}
        if(semi){assert(missile && !ir);++sarh;}
        if(ir && missile){assert(a.kind==unsigned(Kind::InfraredAA));++ir_missiles;}
        if(ir && !missile){assert(gun && !p->radar);++ir_guns;}
        if(gun)assert(ir!=p->radar);
        const bool affected=(gun || bomb || missile) && !semi && !ir && !laser;
        assert(tags::native_ecm(&a)==affected);
        assert(tags::has(a.tags,Tag::T_ECM_SENSITIVE)==(flight || affected));
        native+=tags::native_ecm(&a);guided+=bomb;loiter+=flight;ciws+=naval;
    }
    assert(optical==2);
    assert(native && guided && loiter==2 && ciws && sarh && salh && ir_guns && ir_missiles);
    std::cout<<"PASS: ECM native="<<native<<" guided bombs="<<guided<<" CIWS="<<ciws<<" custom="<<loiter<<"\n";
}
static void test_infantry_armor(){
    struct Descriptor {unsigned pad[3];data::Guid guid;};
    struct Record {unsigned pad[3];float damage;unsigned side,kind,column;};
    static_assert(offsetof(Record,damage)==0xc && offsetof(Record,kind)==0x14 &&
                  offsetof(Record,column)==0x18 && offsetof(Descriptor,guid)==0xc);
    static_assert(armor::squads.size()==30);
    assert(std::is_sorted(armor::squads.begin(),armor::squads.end()));
    for(const auto& id:armor::squads){
        Descriptor target{{},id};
        for(unsigned side=1;side<=4;++side)for(float hit:{0.f,.3f,1.f}){
            for(unsigned kind=0;kind<=64;++kind){
                Record record{{},hit,side,kind,2};
                const auto original=record;
                armor::filter_damage(&record,1,&target);
                assert(!std::memcmp(&record,&original,sizeof(record)));
                armor::filter_damage(&record,2,&target);
                auto expected=original;
                expected.damage*=kind==0?.55f:kind==1?.75f:1.f;
                assert(!std::memcmp(&record,&expected,sizeof(record)));
            }
        }
        for(unsigned tier:{0u,1u,3u,4u,5u}){
            Record other{{},1.f,1,0,tier};
            armor::filter_damage(&other,2,&target);
            assert(other.damage==1.f);
        }
    }
    Descriptor ordinary{};
    Record record{{},1.f,1,0,2};
    armor::filter_damage(&record,2,&ordinary);
    armor::filter_damage(&record,2,nullptr);
    armor::filter_damage(nullptr,2,&ordinary);
    assert(record.damage==1.f);
    std::cout<<"PASS infantry armor physical hits, suppression and exclusions\n";
}
static void test_atgm_damage(){
    struct Round {unsigned vtable,pad[2];data::Guid guid;unsigned unused[22];float tba;};
    struct Shot {unsigned ammo,aim,pad[23],kind;};
    struct Damage {float xyz[3],amount;unsigned side,weapon,armor;};
    static_assert(offsetof(Round,guid)==0xc && offsetof(Round,tba)==0x74);
    static_assert(offsetof(Shot,aim)==4 && offsetof(Shot,kind)==0x64 && offsetof(Damage,amount)==0xc);
    Round round{0x19b00ac,{},{},{},0.f};
    Shot shot{0,42,{},7};
    const Damage original{{15,30,45},16.f,4,64,5};
    auto check=[&](unsigned channel,bool blocked,unsigned victim=42,unsigned type=2){
        auto record=original;
        unsigned queries=0;
        auto current=[&](unsigned id){++queries;assert(id==42);return channel;};
        auto result=native::filter_atgm_damage(&record,&round,&shot,type,victim,current);
        auto expected=original;
        if(blocked)expected.amount=0.f;
        assert(result==(blocked ? channel : 0u));
        assert(std::memcmp(&record,&expected,sizeof(record))==0);
        assert(queries<=1);
        if(victim!=shot.aim || type!=2 || shot.kind!=7 || round.tba>0)assert(!queries);
    };
#ifdef RD_CHI46
    // GJ-2 AT and AT LINK both use CM-502KG. A hit was queued before
    // takeoff. Only the channel at settlement determines this guard.
    constexpr data::Guid plain{91,175,105,137,87,97,37,128,16,215,14,211,95,24,212,52};
    constexpr data::Guid link{241,62,219,153,128,17,52,15,78,187,154,87,42,62,168,93};
    for(auto guid:{plain,link}){
        round.guid=guid;
        auto* a=native::ammunition(&round);
        assert(a && a->kind==unsigned(Kind::ATGM));
        assert(tags::has(a->tags,Tag::T_DATALINK)==(guid==link));
        for(unsigned channel:{2u,3u,4u,2u,1u,5u,6u}){
            check(channel,channel==3 || channel==4);
            check(channel,false,43);   // collateral
            check(channel,false,42,1); // suppression
        }
        shot.aim=~0u;check(4,false);shot.aim=42; // terrain
        shot.kind=6;check(3,false);shot.kind=7;
    }
    round.guid=data::scv_hj10_primary;round.tba=208000.f;
    check(3,false);check(4,false);
    round.guid=data::scv_hj10_top;
    check(3,false);check(4,false);
    round.tba=0.f;
#endif
    for(const auto& pair:data::air_atgm){
        for(auto key:{pair.direct,pair.roof}){
            round.guid=key;
            check(3,true);check(4,true);check(2,false);
        }
    }
    for(const auto& row:data::ammo){
        if(row.kind==unsigned(Kind::ATGM) || tags::has(row.tags,Tag::T_TOP_VARIANT))continue;
        round.guid=row.guid;
        check(3,false);check(4,false);
    }
    std::cout<<"PASS: ATGM takeoff, landed targets, legitimate TBA, roof records, splash and suppression\n";
}
int main(){
    test_atgm_damage();
#ifdef RD_STRIKE_VISION
    const auto& sensors=data::strike_aircraft;
    assert(sensors.size()==105 && std::is_sorted(sensors.begin(),sensors.end()));
    for(const auto& id:sensors)assert(strike::configured(id));
    assert(!strike::configured(data::Guid{}));
    for(unsigned i=0;i<9;++i){
        assert(strike::applies(4,i)==(i==1));
        assert(strike::applies(i,1)==(i==4));
    }
    for(int deg=-180;deg<=180;++deg){
        const double angle=deg*3.141592653589793/180.;
        const auto x=std::cos(angle),y=std::sin(angle);
        assert(strike::inside(1,0,x,y)==(std::abs(deg)<=60));
        assert(strike::inside(0,.7,-y,x)==(std::abs(deg)<=60));
    }
    assert(strike::inside(1,0,0,0) && !strike::inside(0,0,1,0));
    std::cout<<"PASS: 105 strike aircraft, forward 120 degrees, ground only\n";
#endif
    unsigned headings=0;
    for(const auto& ship:rd::hull::shipUnits){
        assert(ship.extent>=16000);
        for(int i=0;i<360;++i){
            double t=0;
            const double angle=i*.017453292519943295;
            const double x=50000*std::cos(angle),y=50000*std::sin(angle);
            assert(rd::hull::interior(ship.body,{x,y,69},{0,0,69},t));
            assert(t>0 && t<1);
            assert(!rd::hull::interior(ship.body,{x,y,2000},{0,0,2000},t));
            ++headings;
        }
    }
    std::cout<<"PASS: "<<headings<<" ship waterline contacts and overhead misses\n";
    test_infantry_armor();
    test_ecm();
    test_panel_tags();
    test_deck_turn();
    using rd::smoke::native::Float3;
    const float right[]={0,1,0,0,-1,0,0,0,0,0,1,0};
    const unsigned other=6;
    for(unsigned kind:{12u,13u}){
        assert(rd::naval::tactic_order(kind,0,nullptr)==0x27);
        assert(rd::naval::tactic_order(kind,0,&other)==0x27);
        assert(rd::naval::tactic_order(kind,1,nullptr)==0x27);
        assert(rd::naval::tactic_order(kind,1,&other)==kind);
    }
    for(unsigned kind=0;kind<=0x27;++kind)
        if(kind!=12&&kind!=13)assert(rd::naval::tactic_order(kind,0,nullptr)==kind);
    const auto fore=rd::naval::deck_point(Float3{500,300,25},right,rd::naval::forward_pad);
    assert(rd::naval::marker_view(fore,false).z<0 && rd::naval::marker_view(fore,true).z==fore.z);
    assert(rd::naval::launching(7,7,251,250));
    assert(!rd::naval::launching(7,7,252,250) && !rd::naval::launching(7,~0u,252,250));
    const auto aft=rd::naval::deck_point(Float3{500,300,25},right,rd::naval::aft_pad);
    assert(std::hypot(fore.x-aft.x,fore.y-aft.y)>6500.f && fore.z==aft.z);
    assert(rd::naval::free_forward(true,~0u)&&!rd::naval::free_forward(true,7)&&!rd::naval::free_forward(false,~0u));
    const auto stern=rd::naval::deck_point(Float3{500,300,25},right,data::deck_xyz);
    assert(stern.x==500&&stern.y==6700&&stern.z==2065);
    const float local[]={-10,5,2};
    for(float a:{0.f, .71f, 1.570796f, 3.141593f}){
        float c=std::cos(a),s=std::sin(a);
        const float turn[]={c,-s,0,0,s,c,0,0,0,0,1,0};
        auto p=rd::naval::deck_point(Float3{},turn,local);
        assert(std::abs(c*p.x+s*p.y+10)<.001f&&std::abs(c*p.y-s*p.x-5)<.001f&&p.z==2);
    }
    auto v=rd::naval::deck_velocity(Float3{1,2,0},Float3{-10,0,0},Float3{-9,-2,0},.2f);
    assert(v.x==6&&v.y==-8&&v.z==0);
    assert(rd::naval::stationary(Float3{})&&!rd::naval::stationary(Float3{0,10,0}));
    using rd::naval::ReturnStage;
    using rd::naval::deck_available;
    const Float3 sailing{3200,1200,0};
    assert(deck_available(~0u,sailing,ReturnStage::Approach));
    assert(!deck_available(~0u,sailing,ReturnStage::Landing));
    for(auto stage:{ReturnStage::Approach,ReturnStage::Landing}){
        assert(deck_available(~0u,Float3{},stage));
        assert(!deck_available(123,sailing,stage)&&!deck_available(123,Float3{},stage));
    }
    assert(rd::naval::above_socket(Float3{500,6700,0},stern,1));
    assert(!rd::naval::above_socket(Float3{510,6700,2065},stern,1));
    float z=2200,vz=-100;
    rd::naval::deck_floor(stern.z,z,vz);
    assert(z==2200&&vz==-100);
    z=2070;
    rd::naval::deck_floor(stern.z,z,vz);
    assert(z==2070&&z+.2f*vz==stern.z);
    z=25;
    rd::naval::deck_floor(stern.z,z,vz);
    assert(z==stern.z&&vz==0);
    assert(rd::naval::replenish(70,80,25)==10&&rd::naval::replenish(0,80,25)==25);
    assert(!rd::naval::replenish(0,-1,25)&&!rd::naval::replenish(80,80,25));
    test_squad_and_aura();
    using namespace tags;
    for(const auto& guid:data::evac_reserves){
        const auto* ammo=find(data::ammo,guid);
        assert(ammo && has(ammo->tags,Tag::T_INVENTORY));
        assert(has(ammo->tags,Tag::T_NO_DIRECT_DAMAGE) && ammo->kind==0);
        assert(!find(data::permissions,guid));
    }
    for(const auto& guid:data::unman_units){
        std::array<unsigned char,28> descriptor{};
        std::memcpy(descriptor.data()+12,guid.data(),16);
        auto against=[](const void*){return 2.f;};
        assert(unman::incoming(descriptor.data(),nullptr,against)==0);
        std::array<float,5> damage={1,2,3,400,5};
        unman::filter_damage(damage.data(),2,descriptor.data());
        assert(damage[3]==400);
        unman::filter_damage(damage.data(),1,descriptor.data());
        assert(damage[3]==0 && damage[2]==3 && damage[4]==5);
        std::memcpy(descriptor.data()+12,data::c625_unit.data(),16);
        damage[3]=400;
        unman::filter_damage(damage.data(),1,descriptor.data());
        assert(damage[3]==400 && unman::incoming(descriptor.data(),nullptr,against)==2);
        assert(!unman::tagged(nullptr));
    }
    unsigned cruiseLinks=0;
    unsigned aps=0,fpv=0,links=0,mixed=0,protected_count=0,indirect=0,limited=0;
    for(const auto& row:data::ammo){
        assert(find(data::ammo,row.guid)==&row);
        assert(row.tags!=0);
        const auto gun=row.tags & (bit(Tag::T_GUN_LMG)|bit(Tag::T_GUN_MMG)|
                                   bit(Tag::T_GUN_HMG)|bit(Tag::T_GUN_AUTOCANNON));
        if(gun){
            assert((gun & (gun-1))==0);
            if(has(row.tags,Tag::T_FPV_ONLY))assert(gun==bit(Tag::T_GUN_LMG)||gun==bit(Tag::T_GUN_MMG));
        }
        if(has(row.tags,Tag::T_FPV_ONLY)){
            ++limited;
            assert(has(row.tags,Tag::T_DIRECT));
            const auto check=[&](Kind kind){
                return decide(false,kind,1u<<13);
            };
            assert(check(Kind::Other)==Decision::Legacy);
            for(const auto& t:data::targets){
                const Kind kind=target_kind(&t);
                assert(kind!=Kind::Other);
                assert(check(kind)==(kind==Kind::FPV?Decision::NativePair:Decision::Deny));
            }
        }
        if(has(row.tags,Tag::T_APS)){
            ++aps;
            assert(row.guid==data::aps_ammo);
            assert(matches(row.tags,bit(Tag::T_PROTECTED),bit(Tag::T_TARGETABLE)));
        }
        if(has(row.tags,Tag::T_DATALINK)){
            ++links;
            const auto* p=find(data::permissions,row.guid);
            if(p && p->link)assert(!has(row.tags,Tag::T_OWN_VISION));
            else if(has(row.tags,Tag::T_PROXY)){
                ++indirect;
#ifdef RD_PCL_IMPACT
                assert(has(row.tags,Tag::T_OWN_VISION));
                assert(row.guid==data::pcl_link[0] || row.guid==data::pcl_link[1]);
                assert(!has(row.tags,Tag::T_AUTO_ACQUIRE));
#else
                assert(!has(row.tags,Tag::T_OWN_VISION));
#endif
            }
            else if(std::find(data::salvo_links.begin(),data::salvo_links.end(),row.guid)!=data::salvo_links.end())
                assert(matches(row.tags,bit(Tag::T_OWN_VISION)|bit(Tag::T_MISSILE)|
                    bit(Tag::T_AUTO_ACQUIRE)|bit(Tag::T_FIXED_WING_AAM),bit(Tag::T_TGS)));
#ifdef RD_CHI46
            else if(row.kind==unsigned(Kind::Cruise)){
                ++cruiseLinks;
                assert(row.guid==data::ground_cruise[2].ammo || row.guid==data::ground_cruise[4].ammo);
                assert(matches(row.tags,bit(Tag::T_CRUISE)|bit(Tag::T_MISSILE)|bit(Tag::T_HE),
                               bit(Tag::T_OWN_VISION)|bit(Tag::T_AUTO_ACQUIRE)));
            }
#endif
            else if(row.kind==unsigned(Kind::ATGM))
                assert(matches(row.tags,bit(Tag::T_OWN_VISION)|bit(Tag::T_MISSILE)|
                    bit(row.guid==data::scv_hj10_he ? Tag::T_HE : Tag::T_HEAT)));
            else if(has(row.tags,Tag::T_CLUSTER))
                assert(matches(row.tags,bit(Tag::T_OWN_VISION)|bit(Tag::T_BOMB)|bit(Tag::T_HEAT),bit(Tag::T_HE)));
            else assert(matches(row.tags,bit(Tag::T_OWN_VISION)|bit(Tag::T_BOMB)|bit(Tag::T_HE)));
        }
        if(row.kind==0)continue;
        const auto* entity=find(data::targets,row.projectile);
        assert(entity&&entity->kind==row.kind);
        assert(has(row.tags,Tag::T_PROXY)==has(entity->tags,Tag::T_PROXY));
        assert(has(row.tags,Tag::T_FIXED_WING_AAM)==has(entity->tags,Tag::T_FIXED_WING_AAM));
    }
    for(const auto& t:data::targets){
        assert(find(data::targets,t.guid)==&t);
        const Kind k=target_kind(&t);
        if(k==Kind::FPV)++fpv;
        if(k==Kind::ProtectedAPS)++protected_count;
        if(k==Kind::Cruise){
            assert(has(t.tags,Tag::T_CRUISE) && has(t.tags,Tag::T_HE));
            assert(!has(t.tags,Tag::T_OWN_VISION));
#ifdef RD_CHI46
            const auto& cj=data::ground_cruise[2];
            const auto& phl=data::ground_cruise[4];
            assert(!(cj.entity==phl.entity));
            assert(has(t.tags,Tag::T_DATALINK)==(t.guid==cj.entity || t.guid==phl.entity));
#else
            assert(!has(t.tags,Tag::T_DATALINK));
#endif
        }
        if(k==Kind::Loitering){
            ++mixed;
            assert(matches(t.tags,bit(Tag::T_VARIABLE_PAYLOAD),bit(Tag::T_HE)|bit(Tag::T_HEAT)));
        }
        if(k==Kind::FixedWingIR)assert(t.kind==static_cast<unsigned>(Kind::InfraredAA));
    }
    assert(aps==1&&protected_count==1&&fpv==2+data::chi_fpv_units.size()&&mixed>=1);
    for(const auto& profile:rd::datalink::data::profiles){
        const auto* row=find(data::ammo,profile.ammunition);
        assert(row && has(row->tags,Tag::T_DATALINK));
        if(profile.ammunition==rd::datalink::data::ammunition)
            assert(!has(row->tags,Tag::T_TGS));
        if(has(row->tags,Tag::T_TGS))
            assert(matches(row->tags,bit(Tag::T_AUTO_ACQUIRE),bit(Tag::T_TOP_ATTACK)));
    }
    assert(target_kind(nullptr)==Kind::Other);
    assert(limited>0);
    std::cout<<"FPV-only: "<<limited<<" x "<<data::targets.size()<<" target profiles\n";
    static_assert(data::air_atgm.size()==9);
    for(const auto& pair:data::air_atgm){
        const auto* direct=find(data::ammo,pair.direct);
        const auto* roof=find(data::ammo,pair.roof);
        assert(direct && roof && direct!=roof);
        assert(has(direct->tags,Tag::T_TOP_ATTACK) && !has(direct->tags,Tag::T_TOP_VARIANT));
        assert(has(roof->tags,Tag::T_TOP_VARIANT) && has(roof->tags,Tag::T_HEAT));
        assert(target_kind(find(data::targets,direct->projectile))==Kind::ATGM);
    }
    {
        using namespace rd::missile;
        Vec3 start{0,0,80}, target{3325,0,0};
        auto close=launch(start,{350,0,0},100,250,60);
        assert(close.phase==Phase::Direct && !completed_at_contact(close,nullptr,0));
        auto flight=launch(start,target,100,250,60);
        Step step{};
        for(unsigned n=0;n<100 && flight.phase!=Phase::Dive;++n){
            assert(advance(flight,start,target,target,.2,[](double,double,double& h){h=0;return true;},step));
            start=step.position;
        }
        assert(flight.phase==Phase::Dive && completed_at_contact(flight,nullptr,0));
    }
    static_assert(data::fleet_capacity==8);
    const auto* yj=find(data::ammo,data::yj18a);
    assert(yj && yj->kind==unsigned(Kind::Antiship) && native_ecm(yj));
    assert(target_kind(find(data::targets,yj->projectile))==Kind::Antiship);
#ifdef RD_CHI46
    const auto* old_asm=find(data::ammo,data::chi_asm);
    assert(old_asm && yj->projectile!=old_asm->projectile);
#endif
    unsigned checked=0,land=0,radar=0,ship=0,air=0,direct=0,curved=0;
    for(const auto& t:data::targets)if(target_kind(&t)==Kind::Indirect) {
        if(has(t.tags,Tag::T_DIRECT))++direct;else ++curved;
    }
    assert(direct && curved);
    for(const auto& p:data::permissions){
        const bool gun=std::strcmp(p.group,"C625_GUN")==0;
        const bool aa=std::strcmp(p.group,"C625_AA")==0;
        assert(p.link==(gun || aa));
        const auto is=[&](const char* name){return std::strcmp(p.group,name)==0;};
        assert(p.gun==(gun || is("RADAR_GUN")));
        assert(p.maximum==(p.radar?1.5f:1.f)*p.base);
        unsigned expected=0;
        if(gun || is("RADAR_GUN")){++radar;expected=32768+16+1024+8192+32+64+128+8+256;}
        else if(aa || is("RADAR_AA")){++land;expected=32768+16+1024;}
        else if(is("SHIP_DEF")){++ship;expected=32768+16+8+256;}
        else if(is("NAVAL_AA"))expected=32768+16+8+256+1024;
        else if(is("RADAR_AAM")){++air;expected=32768;}
        else if(is("APS"))expected=16+8;
        else if(is("LIGHT_MG"))expected=8192;
        else if(is("HEAVY_GUN"))expected=8192+1024+8;
        else {assert(is("IR_GUN"));expected=8192+1024+8+256;}
        assert(p.mask==expected);
        for(const auto& t:data::targets){
            const auto k=target_kind(&t);
            const bool pod=k==Kind::Indirect && has(t.tags,Tag::T_DIRECT);
            const bool allowed=!pod && (expected&(1u<<unsigned(k)));
            assert(decide(is("APS"),k,p.mask,pod)==(allowed?Decision::NativePair:Decision::Deny));
        }
        if(p.link){
            ++checked;
            const auto* a=find(data::ammo,p.guid);
            assert(a && has(a->tags,Tag::T_DATALINK));
        }
    }
    assert(land && radar && ship && air);
    std::cout<<"land "<<land<<" radar guns "<<radar<<" ship "<<ship<<" fixed "<<air<<"\n";
    assert(data::c625_smoke==4);
    assert(find(data::ammo,data::salvo_ammo) && links==checked+indirect+cruiseLinks+rd::datalink::data::profiles.size()+data::salvo_links.size());
    if(data::chi_land_units.empty()){
        assert(checked==2 && indirect==0 && data::c625_units.size()==1);
        assert(data::chi_naval_units.empty() && data::chi_fpv_units.empty());
        assert(data::chi_ew_units.empty() && data::chi_illum_units.empty() && data::chi_engineer_units.empty());
    } else {
        if(!data::zbl_command_units.empty()) {
#ifdef RD_CHI46
            static_assert(std::size(data::ground_cruise)==5);
#ifdef RD_GROUND_CRUISE_ACCURACY
            for(const auto& launcher:data::ground_cruise){
                assert(launcher.error_m>0 && launcher.error_m<launcher.minimum);
                assert(launcher.maximum==105000 && launcher.speed>launcher.maximum*(520./7.)/180.);
            }
#endif
            static_assert(data::naval_visitors.size()==10+11 && data::landing_loads.size()==10 && data::us_first==2);
            static_assert(data::air_count==38 && data::cargo_catalog.size()==48 && data::shared_start==43);
            assert(data::chi_land_units.size()==107+5+164+23 && data::chi_naval_units.size()==8+19);
            for(unsigned i=2;i<7;++i){
                const auto& cargo=data::cargo_catalog[i];
                assert(cargo.ride==(i==2?0u:data::cargo_catalog[2].original));
                assert(std::count(data::chi_land_units.begin(),data::chi_land_units.end(),cargo.guid)==1);
            }
            assert(data::chi_heli_units.size()==18+34 && data::c625_units.size()==3);
            assert(checked==4 && cruiseLinks==2);
            assert(data::chi_fpv_units.size()==6+2);
            assert(data::chi_ew_units.size()==2+1 && data::chi_illum_units.size()==5+6+1);
#else
            assert(data::chi_fpv_units.size()==2);
            assert(data::chi_ew_units.size()==1 && data::chi_illum_units.size()==3);
            assert(data::chi_land_units.size()==35);
            assert(data::chi_heli_units.size()==6 && data::c625_units.size()==1);
            assert(checked==2);
#endif
#ifdef RD_CHI46
            assert(data::chi_engineer_units.size()==2);
            assert(data::chi_engineer_units.back()==data::cargo_catalog[36].guid);
            assert(data::cargo_catalog[22].tank && std::size(data::lift_planes)==8);
#else
            assert(data::chi_engineer_units.size()==1);
#endif
            assert(data::zbl_command_units.size()==1 && data::zbl_transport_units.size()==1);
            assert(indirect==2);
            assert(data::land_two_units.size()==2 && data::land_four_units.size()==1);
            assert(data::fpv_vehicle_units.size()==2);
            assert(std::count(data::fpv_vehicle_units.begin(),data::fpv_vehicle_units.end(),data::scv_unit)==1);
            assert(data::chi_ew_units.front()==data::scv_unit);
            assert(data::chi_illum_units.front()==data::scv_unit);
            const auto* reveal=find(data::ammo,data::scv_reveal);
            assert(reveal && reveal->kind==unsigned(Kind::Indirect));
            assert(matches(reveal->tags,bit(Tag::T_ILLUMINATION)|bit(Tag::T_EFFECT_ONLY)|bit(Tag::T_SHELL),
                           bit(Tag::T_SMOKE)|bit(Tag::T_CLUSTER)|bit(Tag::T_HEAT)));
        } else assert(checked==4 && indirect==2 && data::c625_units.size()==3 && data::chi_land_units.size()>=18);
    }
    std::cout<<"PASS: compiled tag index "<<data::ammo.size()<<" ammo / "<<data::targets.size()<<" targets\n";
}
