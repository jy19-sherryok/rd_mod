#pragma once
#include "airdrop_policy.h"
#include "../multiplayer/orders.h"
#include "../air_command/standby.h"
#include "naval.h"
#include "full_salvo.h"
#include <mutex>
#include <string>
#include <set>
#include <atomic>

namespace rd::airdrop {
using namespace rd::smoke::native;
namespace wt=rd::weapon_targets::data;
namespace factory=rd::fpv::native;
using Log=void (__cdecl*)(const char*,...);
inline Log log_event=nullptr;
inline std::recursive_mutex gate;
// basket is the local menu projection only. Receipts drive every wallet
// and loadout, including the issuing player's, in native command order.
inline Basket basket;
inline std::map<const void*,Basket> manifests;
inline bool apply_edit(Basket& b,const mp::Action& a){
    if(a.item>=wt::cargo_catalog.size())return false;
    if(a.op==mp::Op::Undo)return b.refund(a.item,1);
    if(a.op!=mp::Op::Add)return false;
    const auto& spec=wt::cargo_catalog[a.item];
    const unsigned ride=a.ride?a.ride-1:~0u;
    if(spec.ride ? (ride>=wt::air_count||wt::cargo_catalog[ride].original!=spec.ride) : ride!=~0u)return false;
    const auto& vehicle=wt::cargo_catalog[spec.ride?ride:a.item];
    const auto bay=a.item>=wt::air_count?Bay::Landing:bay_for(vehicle.tank,vehicle.helicopter);
    return b.add({a.item,ride,a.rank,spec.priority,a.cost,bay},a.stock,~0u);
}
inline std::array<standby::Pack,wt::cargo_catalog.size()> packs{};
static_assert(wt::air_count<=standby::limit && wt::cargo_catalog.size()-wt::air_count<=standby::limit && sizeof(standby::Pack)==16);
inline unsigned revision=1;
inline unsigned selected_plane=~0u;
inline unsigned lift_index(const void* desc){
    if(desc)for(unsigned i=0;i<std::size(wt::lift_planes);++i)
        if(rd::salvo::matches(desc,wt::lift_planes[i]))return i;
    return ~0u;
}
inline bool carrier(const void* desc){return lift_index(desc)!=~0u;}
inline const char* lift_title(const void* desc){
    constexpr const char* names[]={"Y-20","C-130J-30","C-17A","C-130H","Y-20 (82nd)","C-5M","Y-9","IL-76MD"};
    static_assert(std::size(names)==std::size(wt::lift_planes));
    const auto i=lift_index(desc);
    return i<std::size(names)?names[i]:"";
}
inline bool ship_card(const void* desc){return rd::salvo::matches(desc,wt::landing_main)||rd::salvo::matches(desc,wt::lst_main)||rd::salvo::matches(desc,wt::san_main);}
inline unsigned cargo(const void* desc){
    if(desc)for(unsigned i=0;i<wt::shared_start;++i)
        if(rd::salvo::matches(desc,wt::cargo_catalog[i].guid))return i;
    return ~0u;
}
// The naval tab displays the same native pack as the land tab. Never
// duplicate a strategic limitation or treat the infantry ride as a barge.
inline unsigned shared_item(const void* pack){
    const auto& p=*static_cast<const standby::Pack*>(pack);
    if(!p.unit || p.secondary)return ~0u;
    for(unsigned i=wt::shared_start;i<wt::cargo_catalog.size();++i){
        if(!rd::salvo::matches(p.unit,wt::cargo_catalog[i].guid))continue;
        if(p.transport ? rd::salvo::matches(p.transport,wt::paired_rides[i]) :
                         wt::paired_rides[i]==wt::Guid{})return i;
    }
    return ~0u;
}
struct MenuPass {bool naval=false,china=false,us=false;};
inline thread_local MenuPass pass;
inline bool mirrored(const void* pack){
    if(!pass.naval)return false;
    const auto i=shared_item(pack);
    return i!=~0u && (i<wt::shared_start+3?pass.china:pass.us);
}
// 11DB74A supplies the local pack vector at EBP-A0, its menu at EBP-20.
inline void* __cdecl list_packs(void* out,void* pool){
    auto* result=at<void* (__cdecl*)(void*,void*)>(0xbc3030)(out,pool);
    auto* menu=field<void*>(out,0x80);
    pass={menu && field<unsigned>(menu,0x12c)==12,false,false};
    if(!pass.naval)return result;
    auto* entries=field<const standby::Pack*>(out,8);
    unsigned count=field<unsigned>(out,12);
    if(entries && count<=65536)for(unsigned i=0;i<count;++i){
        auto* desc=entries[i].unit;
        if(!desc)continue;
        if(rd::salvo::matches(desc,wt::san_main))pass.us=true;
        if(rd::salvo::matches(desc,wt::landing_main)||rd::salvo::matches(desc,wt::lst_main))pass.china=true;
    }
    return result;
}
inline unsigned __fastcall pack_tab(void* pack,void*){
    return mirrored(pack)?12u:at<unsigned (__thiscall*)(void*)>(0xbccd60)(pack);
}
inline unsigned choice(void* menu,void* pack){
    return field<unsigned>(menu,0x12c)==12 && shared_item(pack)!=~0u ?
        shared_item(pack):cargo(field<void*>(pack));
}
inline unsigned price(void* pack){
    return at<unsigned (__thiscall*)(void*,unsigned)>(0xbcce70)(pack,field<unsigned>(reinterpret_cast<void*>(0x202635c)));
}
inline unsigned balance(void* menu) {
    // Same spendable balance as the native production menu, including its reservations.
    auto* ctx=at<void* (__thiscall*)(void*)>(0x93db30)(field<void*>(menu,0x138));
    if(!ctx)return 0;
    auto* ui=at<void* (__cdecl*)(void*)>(0x118aca0)(ctx);
    if(!ui)return 0;
    unsigned token=0;
    at<unsigned* (__cdecl*)(unsigned*)>(0xb1bf40)(&token);
    auto* handle=at<void* (__thiscall*)(void*,unsigned)>(0x131b2e0)(ui,token);
    if(!handle)return 0;
    return at<unsigned (__thiscall*)(void*,unsigned)>(0x1318d00)(handle,field<unsigned>(global(0x203bfe8),0x1c));
}
inline unsigned __fastcall spendable(void* wallet,void*,unsigned currency){
    const auto total=at<unsigned (__thiscall*)(void*,unsigned)>(0x1318d00)(wallet,currency);
    std::lock_guard<std::recursive_mutex> lock(gate);
    return basket.spendable(total);
}
inline void __fastcall refresh_wallet(void* menu,void*){
    // During deployment an edit reserves points before the simulation pays.
    // Invalidate only the menu's cached display generation, never the wallet.
    static unsigned reserved=0;
    {
        std::lock_guard<std::recursive_mutex> lock(gate);
        if(reserved!=basket.pending()){
            reserved=basket.pending();
            const unsigned dirty=~0u;
            std::memcpy(static_cast<unsigned char*>(menu)+0x1a4,&dirty,4);
        }
    }
    at<void (__thiscall*)(void*)>(0x11dfc50)(menu);
}
// A manifest edit does not enqueue a retail ground purchase, so the usual
// production-change notification never fires. Refresh the live rank row on
// the UI thread, including when the pointer stays on the same card.
inline void refresh_rank(void* menu,unsigned item,unsigned rank,unsigned total){
    auto* panel=field<void*>(menu,0x11c);
    if(!panel||rank>4||total>512)return;
    auto** rows=field<void**>(panel,0x100);
    const unsigned count=field<unsigned>(panel,0x104);
    if(!rows||count>5)return;
    const unsigned picked=basket.reserved(item,rank);
    const unsigned left=total-std::min(total,picked+basket.sold(item,rank));
    for(unsigned i=0;i<count;++i){
        void* row=rows[i];
        if(!row||field<unsigned>(row)!=0x19fad00||field<unsigned>(row,0xc4)!=rank)continue;
        using Set=void (__thiscall*)(void*,unsigned);
        at<Set>(0x1173be0)(row,left);
        at<Set>(0x1173d10)(row,picked);
        if(log_event)log_event("airdrop: rank=%u selected=%u remaining=%u",rank,
            field<unsigned>(row,0x48c),field<unsigned>(row,0x488));
    }
}
inline bool __fastcall choose(void* menu,void*,int rank,unsigned* vet,unsigned* stock){
    const auto original=at<bool (__thiscall*)(void*,int,unsigned*,unsigned*)>(0x11dbff0);
    auto* pack=static_cast<unsigned char*>(menu)+0x150;
    const auto item=choice(menu,pack);
    const bool ok=original(menu,rank,vet,stock);
    if(item==~0u){
        const auto shared=shared_item(pack);
        if(ok && shared!=~0u && vet && stock){
            std::lock_guard<std::recursive_mutex> lock(gate);
            const auto debit=basket.reserved(shared,*vet)+basket.sold(shared,*vet);
            *stock-=std::min(*stock,debit);
            if(!*stock)return false;
        }
        if(ok && (carrier(field<void*>(pack))||ship_card(field<void*>(pack)))){
            std::lock_guard<std::recursive_mutex> lock(gate);
            if(basket.pending()+price(pack)>balance(menu))return false;
            ++revision;
            if(log_event)log_event("airdrop: transport selected cargo=%u",basket.cost);
        }
        return ok;
    }
    // The native pack still owns its selected transport, rank and availability.
    // Never start a conventional ground placement cursor for a cargo card.
    std::lock_guard<std::recursive_mutex> lock(gate);
    if(!ok||!vet||!stock||*vet>4||!*stock||*stock>512)return false;
    const auto& c=wt::cargo_catalog[item];
    const auto ride=cargo(field<void*>(pack,4));
    if((c.ride && (ride==~0u||wt::cargo_catalog[ride].original!=c.ride)) ||
       (!c.ride&&ride!=~0u) || field<void*>(pack,8))return false;
    // Landing craft are ordinary retail attachments, never a second
    // standby pick. Reject unrelated attachments. A pre-0.37.1 deck may
    // still serialize a lone vehicle, so include the missing fare once.
    auto* attachment=field<void*>(pack,4);
    const bool sea=item>=wt::air_count;
    const bool us=sea&&item-wt::air_count>=wt::us_first;
    if(wt::paired_rides[item]!=wt::Guid{}){
        if(!attachment || !rd::salvo::matches(attachment,wt::paired_rides[item]))return false;
    }else if(sea&&attachment&&(c.amphibious||!rd::salvo::matches(attachment,us?wt::us_lcm:wt::landing_boat)))return false;
    unsigned cost=price(pack);
    if(sea&&!attachment&&!c.amphibious)cost+=us?wt::us_fare:wt::landing_fare;
    const auto points=balance(menu);
    const auto& vehicle=wt::cargo_catalog[ride==~0u?item:ride];
    const bool add=basket.add({item,ride,*vet,c.priority,cost,item>=wt::air_count?Bay::Landing:bay_for(vehicle.tank,vehicle.helicopter)},*stock,points);
    if(add)mp::outbox.push_back({{mp::Op::Add,mp::next(),item,ride+1,*vet,cost,*stock}});
    if(add)packs[item]={field<void*>(pack),field<void*>(pack,4),nullptr,*vet};
    refresh_rank(menu,item,*vet,*stock);
    ++revision;
    if(log_event)log_event("airdrop: pick %s add=%u cost=%u count=%u stock=%u available=%u sum=%u rank=%u",
        c.label,add?1u:0u,cost,basket.count(item),*stock,points,basket.cost,*vet);
    return false;
}
// Same phase check as the airport's right-button callback at 11CA599.
// A paused battle still has a combat phase. Never infer this from tick or time.
inline bool __cdecl refund(void* context,unsigned item,unsigned expected){
    std::lock_guard<std::recursive_mutex> lock(gate);
    if(!context||expected!=revision)return false;
    if(item>=wt::cargo_catalog.size())return false;
    auto* session=at<void* (__thiscall*)(void*)>(0x93db30)(context);
    if(!session)return false;
    auto* state=at<void* (__thiscall*)(void*)>(0x56ba30)(session);
    if(!state)return false;
    const auto phase=field<unsigned>(state,4);
    const bool ok=basket.refund(item,phase);
    if(ok){mp::outbox.push_back({{mp::Op::Undo,mp::next(),item}});++revision;}
    if(log_event)log_event("airdrop: refund %s phase=%u allowed=%u left=%u cost=%u",
        wt::cargo_catalog[item].label,phase,ok?1u:0u,basket.count(item),basket.cost);
    return ok;
}
inline void __fastcall undo(void* menu,void*,int rank,unsigned count){
    auto* pack=static_cast<unsigned char*>(menu)+0x150;
    auto item=choice(menu,pack);
    {
        std::lock_guard<std::recursive_mutex> lock(gate);
        if(item!=~0u){
            if(!refund(field<void*>(menu,0x138),item,revision))return;
            unsigned vet=0,stock=0;
            if(at<bool (__thiscall*)(void*,int,unsigned*,unsigned*)>(0x11dbff0)(menu,rank,&vet,&stock))
                refresh_rank(menu,item,vet,stock);
            return;
        }
    }
    at<void (__thiscall*)(void*,int,unsigned)>(0x11dda40)(menu,rank,count);
}

// The two native counts below a pack are refreshed separately from its title.
// Adjust display queries only. choose() must still read the unmodified total.
inline unsigned __fastcall display_count(void* pool,void*,void* pack,unsigned available){
    auto n=at<unsigned (__thiscall*)(void*,void*,unsigned)>(0x1330910)(pool,pack,available);
    const auto normal=cargo(field<void*>(pack)), rank=field<unsigned>(pack,12);
    const auto i=normal==~0u?shared_item(pack):normal;
    if(i==~0u||rank>4)return n;
    std::lock_guard<std::recursive_mutex> lock(gate);
    return n+basket.reserved(i,rank)+(available?basket.sold(i,rank):0);
}
struct Card {unsigned version=0;void* descriptor=nullptr;unsigned item=~0u;};
inline std::map<void*,Card> cards;
inline void* __fastcall make_card(void* self,void*,void* style,void* context,void* pack,float scale){
    auto* card=at<void* (__thiscall*)(void*,void*,void*,void*,float)>(0x1200940)(self,style,context,pack,scale);
    if(card){
        std::lock_guard<std::recursive_mutex> lock(gate);
        void* desc=field<void*>(pack);
        void* view=static_cast<unsigned char*>(card)+8;
        const auto item=mirrored(pack)?shared_item(pack):cargo(desc);
        if(item!=~0u||carrier(desc)||ship_card(desc))cards[view]={0,desc,item};
        else cards.erase(view);
    }
    return card;
}
inline void caption(void* slot,const std::wstring& value){
    struct Wide {union {wchar_t small[8];const wchar_t* data;};unsigned size,capacity;} source{};
    source.size=static_cast<unsigned>(value.size());source.capacity=std::max(7u,source.size);
    if(source.size>7)source.data=value.c_str();
    else std::memcpy(source.small,value.c_str(),(value.size()+1)*2);
    unsigned shared=0;
    struct Text {unsigned type=3,token=0,string=0,object=0;} text;
    at<void (__thiscall*)(unsigned*,const Wide*)>(0x4d7c80)(&shared,&source);
    at<void (__thiscall*)(Text*,const unsigned*,unsigned)>(0x731050)(&text,&shared,0);
    at<void (__thiscall*)(void*,const Text*)>(0x10e7370)(slot,&text);
    at<void (__thiscall*)(Text*)>(0x732230)(&text);
    at<void (__thiscall*)(unsigned*)>(0x4f92a0)(&shared);
}
inline void __fastcall draw_card(void* view,void*,void* frame){
    at<void (__thiscall*)(void*,void*)>(0x120fd60)(view,frame);
    std::lock_guard<std::recursive_mutex> lock(gate);
    auto found=cards.find(view);
    if(found==cards.end()||found->second.version==revision)return;
    auto& info=found->second;
    if(field<void*>(view,0x2cc-8)!=info.descriptor){cards.erase(found);return;}
    info.version=revision;
    const unsigned i=info.item;
    std::wstring name;
    if(i==~0u){
        const bool sea=ship_card(info.descriptor);
        const auto t=basket.totals(sea);
        name=sea?(rd::salvo::matches(info.descriptor,wt::lst_main)?L"TYPE 072":
            rd::salvo::matches(info.descriptor,wt::san_main)?L"SAN ANTONIO":L"TYPE 071"):L"";
        if(!sea)for(auto s=lift_title(info.descriptor);*s;++s)name+=wchar_t(*s);
        if(t.units)name+=L"  +"+std::to_wstring(t.units)+L" / "+std::to_wstring(t.points)+L" PTS";
    }
    else {
        const auto* label=wt::cargo_catalog[i].label;
        name=L"x"+std::to_wstring(basket.count(i))+L" ";
        while(*label)name.push_back(static_cast<wchar_t>(*label++));
        if(i>=wt::air_count)name+=L" [Landing]";
    }
    caption(static_cast<unsigned char*>(view)+0x2e4-8,name);
}

// Resolve the team's resource module as the normal recruitment transaction does.
// Standby units are purchased without requiring an aircraft on the map.
// Apply changes only in the simulation, never from a UI callback.
inline void settle(const void* team,Basket& ledger){
    std::lock_guard<std::recursive_mutex> lock(gate);
    if(!ledger.due()||!mp::valid_team(team))return;
    auto* types=global(0x201e6a0);
    auto* rules=global(0x203bfe8);
    if(!types||!rules)return;
    const unsigned kind=field<unsigned>(types,0xd8);
    if(kind>=2048)return;
    auto* registry=global(0x2027718+kind*4);
    if(!registry)return;
    struct List {void** data=nullptr;unsigned size=0;} list;
    using ListFn=void (__thiscall*)(void*,List*,unsigned);
    at<ListFn>(field<unsigned>(field<void*>(registry),0x40))(registry,&list,0);
    const auto owner=field<unsigned short>(team,0x20);
    if(owner>=list.size||!list.data||!list.data[owner])return;
    const auto currency=field<unsigned>(rules,0x1c);
    void* wallet=list.data[owner];
    auto* pool=at<void* (__thiscall*)(void*,unsigned)>(0xb7c7a0)(wallet,currency);
    if(!pool)return;
    auto read=at<int (__thiscall*)(void*)>(0xb47030);
    const int before=read(pool);
    // Retail purchases in the same step have priority. Roll back only the
    // latest unaffordable additions, preserving already funded standby units.
    while(ledger.due()>std::max(before,0)&&!ledger.picks.empty()){
        ledger.undo(ledger.picks.back().item);
        ++revision;
    }
    const int delta=ledger.due();
    if(!delta)return;
    at<void (__thiscall*)(void*,unsigned,int,unsigned,unsigned)>(0xb77dd0)(wallet,currency,-delta,0,0);
    const int after=read(pool);
    ledger.paid=ledger.cost;
    if(log_event)log_event("mp-event: tick=%u team=%u wallet=%d delta=%d after=%d standby=%u",
        field<unsigned>(global(0x201d31c),0x2bc),owner,before,delta,after,ledger.paid);
    if(log_event)log_event("airdrop: team=%u standby=%u paid=%u delta=%d balance %d -> %d",
        owner,static_cast<unsigned>(ledger.picks.size()),ledger.paid,delta,before,after);
}

inline void refresh_projection(const void* team,unsigned serial){
    if(!is_local_team(team))return;
    auto& q=mp::outbox;
    q.erase(std::remove_if(q.begin(),q.end(),[=](const auto& e){return e.a.serial==serial;}),q.end());
    basket=manifests[team];
    for(const auto& e:q)if(mp::edit(e.a.op))apply_edit(basket,e.a);
    ++revision;
}
inline bool edit_manifest(const void* team,const mp::Action& a){
    std::lock_guard<std::recursive_mutex> lock(gate);
    auto& ledger=manifests[team];
    const auto before=ledger;
    bool accepted=apply_edit(ledger,a);
    if(accepted){
        const auto expected=ledger.cost;
        settle(team,ledger);
        accepted=!ledger.due()&&ledger.cost==expected;
        if(!accepted)ledger=before;
    }
    refresh_projection(team,a.serial);
    if(log_event)log_event("mp-cargo: serial=%u item=%u accepted=%u cost=%u",a.serial,a.item,accepted?1u:0u,ledger.cost);
    return accepted;
}
// Use the normal recruitment factory, which creates the company, owner, score
// and control modules. A paired rider is attached by the native boarding event.
inline void* create(const UnitPose& p,Float3 pos,void* desc,void* passenger,void* ride,unsigned vet) {
    detail::NativeProperties props(pos);
    const auto add=[&](unsigned fn,const void* value){
        at<void (__thiscall*)(PropertyList32*,const void*,int)>(fn)(&props.list,value,-1);
    };
    const unsigned zero=0,one=1;
    add(0xaf42f0,&p.hull_forward);
    add(0xaf4380,&vet);
    add(0xaf4400,&zero);
    add(0xc06430,&one);
    add(0xaf4580,&zero);
    add(0xaf4270,static_cast<const unsigned char*>(p.team)+0x20);
    if(passenger)add(0xc06530,passenger);
    add(0xc064b0,ride);
    if(!passenger)factory::add_property(props.list,0x6a,-1,&zero,4);
    detail::NativeParams params;
    factory::fill_params(params,p,pos,9);
    using CreatePack=void* (__cdecl*)(CreateParams32*,PropertyList32*,void*,unsigned,unsigned,unsigned);
    // The fifth argument is "park pending deployment". AFA5C1 calls
    // AFE6B0 on both the company and its members when it is set. The
    // airborne pack is already on the map. D8CC50 hides the rider itself.
    return at<CreatePack>(0xaf8bd0)(&params.params,&props.list,desc,1,0,1);
}
// During synchronous creation the unit may not have entered descending
// yet. Only this specific helicopter spawn should use parked initialization.
inline thread_local bool creating_helicopter=false;
inline void* deploy(const UnitPose& p,Float3 pos,const Load& l,bool splash){
    const auto& card=wt::cargo_catalog[l.item];
    void* main=factory::find_descriptor(splash?card.water:card.guid);
    void* ride=l.ride==~0u?nullptr:factory::find_descriptor(wt::cargo_catalog[l.ride].guid);
    const bool paired=wt::paired_rides[l.item]!=wt::Guid{};
    if(paired)ride=factory::find_descriptor(wt::paired_rides[l.item]);
    if(!main || ((paired||l.ride!=~0u)&&!ride))return nullptr;
    creating_helicopter=card.helicopter;
    void* unit=create(p,pos,main,nullptr,ride,l.training);
    creating_helicopter=false;
    if(!unit||!ride)return unit;
    const unsigned infantry=field<unsigned>(unit,0x20);
    const unsigned company=*at<unsigned* (__cdecl*)(const unsigned*)>(0xb9ca90)(&infantry);
    creating_helicopter=!paired&&wt::cargo_catalog[l.ride].helicopter;
    void* vehicle=create(p,pos,ride,main,nullptr,l.training);
    creating_helicopter=false;
    if(!vehicle)return nullptr;
    unsigned car=field<unsigned>(vehicle,0x20),transport=~0u;
    at<unsigned* (__cdecl*)(unsigned*,unsigned)>(0xdafe20)(&transport,car);
    at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xd8cc50)(&company,&transport);
    if(log_event)log_event("airdrop: APC=%08x passenger=%08x company=%08x attached=%08x",car,infantry,company,transport);
    return vehicle;
}
inline void* marker(const UnitPose& p,Float3 point,const wt::Guid& guid){
    void* desc=factory::find_descriptor(guid,kSmokeDescriptorVtable);
    void* link=factory::module_by_vtable(p.unit,0x199cb64);
    if(!desc||!link)return nullptr;
    detail::NativeProperties props(point);
    const unsigned team=field<unsigned>(link,0x10),mode=1;
    factory::add_property(props.list,3,-1,&team,4);
    at<void (__thiscall*)(PropertyList32*,const unsigned*,int)>(0xaf4580)(&props.list,&mode,-1);
    detail::NativeParams params;
    factory::fill_params(params,p,point,1);
    return at<Create>(kCreateUnit)(&params.params,&props.list,desc,1,0);
}
struct Drop {
    void* identity;
    void* location;
    unsigned canopy_id;
    void* visual;
    Float3 ground;
    Fall fall;
    unsigned tick;
    bool amphibious;
    unsigned vehicle;
    const void* team;
    Float3 heading;
    bool drowning=false;
    float lift=0;
    bool attached=false;
    unsigned suppressed=0;
    Cover cover{};
};
struct Debris {
    unsigned id;
    void* visual;
    Float3 ground;
    DebrisMotion motion;
    unsigned tick;
    unsigned born;
    bool fx=false;
};
inline std::vector<Debris> debris;
inline std::map<unsigned,void*> settle_slope;
struct Flight {
    void* identity=nullptr;
    std::deque<Load> loads;
    Run run;
    unsigned source=~0u,owner=0,flags=0,next=0;
    std::array<unsigned,9> movement{};
    Float3 destination{},waypoint{};
    bool boarded=false;
};
inline std::map<unsigned,Drop> descending;
// Render workers can run concurrently with simulation. Only share a copy
// of the fixed landing columns, never live unit pointers or the UI lock.
inline std::mutex fx_gate;
inline std::vector<Float3> fx_columns;
inline std::vector<Float3> active_rings;
inline std::atomic<unsigned> ring_status{0};
inline bool landed_source(const Float3& pos){
    std::lock_guard<std::mutex> lock(fx_gate);
    const bool active=std::any_of(active_rings.begin(),active_rings.end(),[&](Float3 p){
        return near_source(pos.x-p.x,pos.y-p.y,pos.z-p.z,static_cast<float>(kUnitsPerMetre));
    });
    ring_status.fetch_or(active?2u:1u);
    return active;
}
inline void sync_auras(const std::vector<unsigned>& trucks,unsigned tick){
    std::vector<Float3> current;
    for(unsigned id:trucks){
        UnitPose p{};
        if(!suspended(id)&&resolve_entity(id,p,false))current.push_back(p.position);
    }
    const size_t n=current.size();
    {
        std::lock_guard<std::mutex> lock(fx_gate);
        active_rings.swap(current);
    }
    static unsigned reported=0;
    const unsigned status=ring_status.load();
    if(log_event&&(reported!=status||n!=current.size()))
        log_event("airdrop: EW landed=%u halo blocked=%u drawn=%u tick=%u",static_cast<unsigned>(n),
                  status&1u,status>>1,tick);
    reported=status;
}
inline std::atomic_bool dropping{false};
inline void publish_columns(){
    if(descending.empty()&&!dropping.load())return;
    std::lock_guard<std::mutex> lock(fx_gate);
    fx_columns.clear();
    for(const auto& entry:descending)fx_columns.push_back(entry.second.ground);
    dropping.store(!fx_columns.empty());
}
inline bool falling_fx(void* props){
    if(!dropping.load())return false;
    const auto v=field<Float3>(props,0x30);
    // 1495640 extracts translation from these three matrix elements.
    const Float3 p{field<float>(props,0xc),field<float>(props,0x1c),field<float>(props,0x2c)};
    const bool falling=vertical_descent(v.x,v.y,v.z);
    std::lock_guard<std::mutex> lock(fx_gate);
    for(const auto& at:fx_columns){
        const auto dx=p.x-at.x,dy=p.y-at.y;
        if(dx*dx+dy*dy<kUnitsPerMetre*kUnitsPerMetre*16 && (falling||p.z>at.z+kUnitsPerMetre))return true;
    }
    return false;
}
inline void __fastcall movement_fx(void* self,void*,void* actor,void* a,void* props,void* context){
    if(falling_fx(props)){
        // Mirror E0E78E's stop path. Amphibious wake skips the native
        // speed threshold entirely, so zeroing the speed would not work.
        if(field<unsigned char>(self,8)){
            at<void (__thiscall*)(void*,void*,void*)>(0x149c730)(actor,static_cast<unsigned char*>(self)+0x10,context);
            static_cast<unsigned char*>(self)[8]=0;
        }
        return;
    }
    at<void (__thiscall*)(void*,void*,void*,void*,void*)>(0xe0e530)(self,actor,a,props,context);
}
inline std::map<unsigned,Flight> planes;
inline std::map<unsigned,unsigned> published;
inline unsigned last=~0u;
inline void reset(){
    std::lock_guard<std::recursive_mutex> lock(gate);
    descending.clear();debris.clear();settle_slope.clear();planes.clear();published.clear();cards.clear();basket={};packs={};
    {std::lock_guard<std::mutex> fx(fx_gate);active_rings.clear();ring_status.store(0);}
    publish_columns();
    manifests.clear();mp::outbox.clear();mp::reset();selected_plane=last=~0u;++revision;
}
// BA94F0 updates both the stealth cache and the friendly concealment
// indicator. Keep the native recalculation, including illumination.
inline void set_cover(void* visibility,float value){
    at<void (__thiscall*)(void*,float)>(0xba94f0)(visibility,value);
}
inline void terrain_cover(void* visibility,float value){
    auto* unit=field<void*>(visibility,0x10);
    const auto it=unit?descending.find(field<unsigned>(unit,0x20)):descending.end();
    if(it!=descending.end()&&it->second.identity==unit){
        auto& cover=it->second.cover;
        if(log_event && value>1.f && cover.native!=value)
            log_event("airdrop: cover deferred entity=%08x terrain=%.3f",it->first,value);
        value=cover.airborne(value);
    }
    set_cover(visibility,value);
}
inline bool suspended(unsigned id){return descending.find(id)!=descending.end();}
inline bool owns_position(void* loc){
    if(descending.empty())return false;
    const auto it=descending.find(field<unsigned>(loc,8));
    return it!=descending.end()&&loc==it->second.location;
}
inline bool owns_writer(void* writer,bool handler=false){
    for(auto& pair:descending){
        auto& drop=pair.second;
        if(drop.location&&rd::naval::lookup(pair.first)==drop.identity&&
           field<void*>(drop.location,0x80)==writer){
            if(handler)++drop.suppressed;
            return true;
        }
    }
    return false;
}
inline bool blocked(void* u){
    return u&&field<unsigned>(u)==0x199440c&&suspended(field<unsigned>(u,0x20));
}
inline void pose(void* u,Float3 pos,float speed,const UnitPose* vehicle=nullptr,double height=0){
    if(void* loc=factory::module_by_vtable(u,0x19a1184)){
        const Float3 velocity{0,0,-speed};
        std::memcpy(static_cast<unsigned char*>(loc)+0x3c,&velocity,sizeof(velocity));
        auto rotation=field<std::array<float,4>>(loc,0x60);
        if(vehicle){
            const float agl=static_cast<float>(height*kUnitsPerMetre);
            std::memcpy(static_cast<unsigned char*>(loc)+0x7c,&agl,sizeof(agl));
        }
        if(vehicle && height<12.){
            const float yaw=std::atan2(vehicle->hull_forward.y,vehicle->hull_forward.x);
            const float x=std::cos(yaw),y=std::sin(yaw);
            const auto grade=[&](float dx,float dy,float metres){
                const float r=metres*static_cast<float>(kUnitsPerMetre);
                Float3 a{pos.x+dx*r,pos.y+dy*r,pos.z},b{pos.x-dx*r,pos.y-dy*r,pos.z};
                return project_ground(a)&&project_ground(b)?(a.z-b.z)/(2*r):0.f;
            };
            const Tilt slope=surface_tilt(grade(x,y,3.f),grade(-y,x,1.5f),height);
            const Float3 angles{yaw,static_cast<float>(slope.pitch),static_cast<float>(slope.roll)};
            at<void* (__cdecl*)(void*,const Float3*)>(0x540620)(rotation.data(),&angles);
            if(!height && log_event)log_event("airdrop: terrain entity=%08x pitch=%.4f roll=%.4f",
                                              vehicle->entity,slope.pitch,slope.roll);
        }
        using Set=void (__thiscall*)(void*,const Float3*,const void*);
        at<Set>(0xb53e90)(loc,&pos,rotation.data());
        rd::weapon_targets::native::publish_motion(loc,pos,rotation,velocity);
    }
}
inline void remove_marker(unsigned id,void* visual){
    if(!visual||rd::naval::lookup(id)!=visual)return;
    const unsigned reason=0;
    at<void (__cdecl*)(const unsigned*,const unsigned*)>(0xafeb30)(&id,&reason);
}
inline unsigned surface_at(const Float3& point){
    return at<unsigned (__cdecl*)(const Float3*)>(0xb55cb0)(&point);
}
inline void pose_canopy(Drop& d,Float3 point,float speed){
    if(!d.attached&&d.location){
        auto* chute=factory::module_by_vtable(d.visual,0x19a1184);
        // Position::bounds (B50460) reports the two corners. Allow for a
        // world-space box as well as one relative to the chassis pivot.
        const auto bottom=[](void* loc){
            const float z=field<float>(loc,0x90),origin=field<float>(loc,0x38);
            return std::abs(z-origin)<std::abs(z)?z-origin:z;
        };
        const auto height=[](void* loc){return field<float>(loc,0x9c)-field<float>(loc,0x90);};
        const float h=height(d.location);
        if(chute&&h>1 && h<20*kUnitsPerMetre){
            const float low=bottom(d.location);
            const float cord=height(chute)>h?bottom(chute):0.f;
            const float lift=harness_height(low,low+h,cord);
            if(std::isfinite(lift)&&std::abs(lift)<20*kUnitsPerMetre){
                d.lift=lift;
                d.attached=height(chute)>h;
                if(d.attached&&log_event)log_event("airdrop: rig canopy=%08x low=%.1f high=%.1f cord=%.1f lift=%.1f",
                    d.canopy_id,low,low+h,cord,d.lift);
            }
        }
    }
    point.z+=d.lift;
    pose(d.visual,point,speed);
}
inline void crash(const Drop& drop,unsigned tick){
    if(!drop.visual||rd::naval::lookup(drop.canopy_id)!=drop.visual)return;
    auto point=drop.ground;
    point.z+=static_cast<float>(drop.fall.height*kUnitsPerMetre);
    UnitPose source{drop.canopy_id,drop.visual,nullptr,drop.team,point,drop.heading};
    void* view=marker(source,point,wt::cargo_catalog[drop.vehicle].wreck);
    if(!view)return;
    const unsigned id=field<unsigned>(view,0x20);
    debris.push_back({id,view,drop.ground,{drop.fall.height,drop.fall.height>0?drop.fall.speed:0.,surface_at(point)==2},tick,tick});
    if(log_event)log_event("airdrop: detached wreck=%08x height=%.1f tick=%u",id,drop.fall.height,tick);
}
inline void advance_debris(unsigned tick){
    for(auto it=debris.begin();it!=debris.end();){
        auto& d=*it;
        if(rd::naval::lookup(d.id)!=d.visual){it=debris.erase(it);continue;}
        if(!d.fx && tick-d.born<5){
            d.fx=rd::weapon_targets::native::play_attached_fx(d.visual,"Fx_Cadavre_OnCrash");
            if(d.fx&&log_event)log_event("airdrop: crash fx wreck=%08x tick=%u",d.id,tick);
        }
        const bool expired=d.motion.advance(tick-d.tick);
        d.tick=tick;
        if(expired){
            if(log_event)log_event("airdrop: wreck retired=%08x z=%.1f fx=%u tick=%u",d.id,d.motion.height,d.fx?1u:0u,tick);
            remove_marker(d.id,d.visual);it=debris.erase(it);continue;
        }
        auto point=d.ground;
        point.z+=static_cast<float>(d.motion.height*kUnitsPerMetre);
        pose(d.visual,point,static_cast<float>(d.motion.speed*kUnitsPerMetre));
        ++it;
    }
}
inline void advance(unsigned tick){
    // The first native update can correct XY to a passable cell and reset
    // pitch/roll. Sample that final cell once, leaving later motion alone.
    for(const auto& [id,identity]:settle_slope){
        UnitPose p{};
        if(!resolve_entity(id,p,false)||p.unit!=identity||!field<unsigned char>(p.unit,0x40))continue;
        auto* loc=factory::module_by_vtable(p.unit,0x19a1184);
        if(!loc)continue;
        const auto v=field<Float3>(loc,0x3c);
        if(v.x==0&&v.y==0&&v.z==0)pose(p.unit,p.position,0,&p,0);
    }
    settle_slope.clear();
    for(auto it=descending.begin();it!=descending.end();){
        auto& drop=it->second;
        UnitPose p{};
        const bool alive=resolve_entity(it->first,p,false)&&p.unit==drop.identity&&field<unsigned char>(p.unit,0x40);
        if(drop.drowning){
            if(alive){++it;continue;}
            it=descending.erase(it);continue;
        }
        auto point=drop.ground;
        const bool landed=alive&&drop.fall.advance(tick-drop.tick);
        drop.tick=tick;
        point.z+=static_cast<float>(drop.fall.height*kUnitsPerMetre);
        // B55CB0 runs the same all-layer query as the position module, at
        // the actual exit XY, before native pathing can snap a truck inland.
        const auto surface=landed?surface_at(point):0u;
        const auto state=contact(alive,landed,surface,drop.amphibious);
        if(alive)pose(p.unit,point,landed?0.f:static_cast<float>(drop.fall.speed*kUnitsPerMetre),&p,drop.fall.height);
        if(state==Contact::Destroyed||state==Contact::Drowned)crash(drop,tick);
        if(drop.visual && rd::naval::lookup(drop.canopy_id)==drop.visual){
            if(!alive||landed){
                remove_marker(drop.canopy_id,drop.visual);
            }else pose_canopy(drop,point,static_cast<float>(drop.fall.speed*kUnitsPerMetre));
        }
        if(state==Contact::Falling){++it;continue;}
        if(state==Contact::Landed){
            if(surface==1)settle_slope.emplace(it->first,p.unit);
            if(auto* visibility=factory::module_by_vtable(p.unit,0x19aabfc)){
                const float value=drop.cover.native;
                if(value!=field<float>(visibility,0x1c)){
                    set_cover(visibility,value);
                    if(log_event)log_event("airdrop: cover restored entity=%08x terrain=%.3f tick=%u",
                                           it->first,value,tick);
                }
            }
        }
        if(log_event){
            void* heli=alive&&wt::cargo_catalog[drop.vehicle].helicopter?factory::module_by_vtable(p.unit,0x19ba3fc):nullptr;
            log_event("airdrop: movement entity=%08x blocked=%u heli_mode=%u",it->first,
                      drop.suppressed,heli?field<unsigned>(heli,0x160):~0u);
        }
        if(log_event)log_event("mp-event: tick=%u airborne contact=%u vehicle=%u ground=%u pos=%08x",
            tick,static_cast<unsigned>(state),drop.vehicle,surface,mp::location(point));
        if(log_event)log_event("airdrop: %s entity=%08x tick=%u surface=%u amphibious=%u xy=%.1f,%.1f",
            state==Contact::Drowned?"drowned":alive?"landed":"destroyed",it->first,tick,surface,
            drop.amphibious?1u:0u,point.x,point.y);
        if(state==Contact::Drowned){
            const unsigned id=it->first,environment=~0u;
            drop.drowning=true;
            at<void (__cdecl*)(const unsigned*,unsigned,const unsigned*)>(0xafe8c0)(&id,0,&environment);
            ++it;continue;
        }
        it=descending.erase(it);
    }
    advance_debris(tick);
}
// B31620 is the same command dispatcher as a ground right-click. Use a
// private copy of the 36-byte command (ABA270), never change the HUD order.
inline void route(const UnitPose& p,Flight& plane,unsigned tick){
    const auto& target=plane.destination;
    const double dx=target.x-p.position.x,dy=target.y-p.position.y;
    const double dist=std::hypot(dx,dy);
    if(dist<85*kUnitsPerMetre)return;
    const double extension=std::max(3200.,plane.loads.size()*105.+1500.)*kUnitsPerMetre;
    Float3 point{static_cast<float>(target.x+extension*dx/dist),
                 static_cast<float>(target.y+extension*dy/dist),target.z};
    if(plane.next && std::hypot(plane.waypoint.x-point.x,plane.waypoint.y-point.y)<30*kUnitsPerMetre)return;
    plane.next=tick+4;
    plane.waypoint=point;
    using Selection=rd::salvo::Selection;
    const Selection source{&plane.source,1},empty{};
    using Dispatch=void (__cdecl*)(const Selection*,const Selection*,Float3*,void*,void*,unsigned,unsigned,unsigned,unsigned);
    const float inf=std::numeric_limits<float>::infinity();
    Float3 dir{inf,inf,inf};
    at<Dispatch>(0xb31620)(&source,&empty,&point,&dir,plane.movement.data(),1,plane.owner,plane.flags,0);
    if(log_event)log_event("airdrop: flyover tick=%u distance=%.1f waypoint=%.1f,%.1f",tick,dist/kUnitsPerMetre,point.x,point.y);
}
inline void evacuate(const UnitPose& p,Flight& plane,unsigned tick){
    plane.run.abort();
    using Selection=rd::salvo::Selection;
    const Selection source{&plane.source,1},empty{};
    // Retail EVAC is an immediate, non-positional order. Infinity is
    // the native sentinel for both unused position and facing vectors.
    const float inf=std::numeric_limits<float>::infinity();
    Float3 point{inf,inf,inf},dir=point;
    auto cmd=plane.movement;
    cmd[0]=0x100;cmd[1]=0x01000000;cmd[4]=0x27;cmd[5]=0x1e;
    using Dispatch=void (__cdecl*)(const Selection*,const Selection*,Float3*,void*,void*,unsigned,unsigned,unsigned,unsigned);
    at<Dispatch>(0xb31620)(&source,&empty,&point,&dir,cmd.data(),1,plane.owner,plane.flags,0);
    if(log_event)log_event("airdrop: auto EVAC aircraft=%08x tick=%u",p.entity,tick);
}
inline void release(const UnitPose& p,Flight& plane,unsigned tick){
    if(plane.loads.empty()||!plane.run.approach)return;
    if(!plane.run.open&&tick>=plane.next)route(p,plane,tick);
    auto* loc=factory::module_by_vtable(p.unit,0x19a1184);
    if(!loc)return;
    const auto v=field<Float3>(loc,0x3c);
    if(!plane.run.due(tick,p.position.x/kUnitsPerMetre,p.position.y/kUnitsPerMetre,
                      v.x/kUnitsPerMetre,v.y/kUnitsPerMetre))return;
    Float3 ground=p.position;
    if(!project_ground(ground)||ground.z>=p.position.z)return;
    const auto l=plane.loads.front();
    const auto& vehicle=wt::cargo_catalog[l.vehicle()];
    const bool splash=!vehicle.amphibious && surface_at(ground)==2 && vehicle.water!=wt::Guid{};
    // Anchor the helicopter's native landing search on the drop zone.
    // Its visible pose follows the same canopy trajectory as ground cargo.
    void* cargo_unit=deploy(p,vehicle.helicopter?ground:p.position,l,splash);
    if(!cargo_unit){plane.run.abort();if(log_event)log_event("airdrop: deployment unavailable");return;}
    plane.loads.pop_front();
    const auto id=field<unsigned>(cargo_unit,0x20);
    void* view=marker(p,p.position,wt::airlift_canopy);
    const unsigned visual=view?field<unsigned>(view,0x20):~0u;
    descending[id]={cargo_unit,factory::module_by_vtable(cargo_unit,0x19a1184),visual,view,ground,
                    {(p.position.z-ground.z)/kUnitsPerMetre,0},tick,
                    vehicle.amphibious,l.vehicle(),p.team,p.hull_forward};
    // Terrain can already have been registered during synchronous creation.
    if(auto* visibility=factory::module_by_vtable(cargo_unit,0x19aabfc))
        terrain_cover(visibility,field<float>(visibility,0x1c));
    pose(cargo_unit,p.position,0);
    if(view)pose_canopy(descending[id],p.position,0);
    if(log_event)log_event("mp-event: tick=%u airborne exit=%u ride=%u pos=%08x",tick,l.item,l.ride,mp::location(p.position));
    if(log_event)log_event("airdrop: exit %s tick=%u entity=%08x canopy=%08x height=%.1f active=%u",
        wt::cargo_catalog[l.item].label,tick,id,visual,descending[id].fall.height,field<unsigned char>(cargo_unit,0x40));
    if(plane.loads.empty())evacuate(p,plane,tick);
}

inline bool order(const rd::salvo::Selection& selection,const void* position,void* command,unsigned mode,
                  unsigned owner,unsigned flags){
    for(auto& pair:descending){
        if(rd::naval::lookup(pair.first)==pair.second.identity &&
           selection.contains(pair.first,factory::company_id(pair.second.identity)))return true;
    }
    for(auto& pair:planes){
        auto& plane=pair.second;
        UnitPose p{};
        if(!resolve_entity(pair.first,p,false)||p.unit!=plane.identity||
           !selection.contains(pair.first,factory::company_id(p.unit)))continue;
        if(log_event&&command)log_event("airdrop: command %08x/%08x type=%x token=%x mode=%u selected=%08x",
            field<unsigned>(command),field<unsigned>(command,4),field<unsigned>(command,16),field<unsigned>(command,20),mode,selected_plane);
        plane.run.abort();
        // The unarmed Y-20 uses the native Fire Position opcode, including
        // on peers and in replays with no local cursor or HUD state.
        if(!command||field<unsigned>(command,16)!=0x13||field<unsigned>(command,20)!=9)continue;
        selected_plane=~0u;
        if(!position||!command||!field<unsigned char>(command,3)||selection.size!=1||plane.loads.empty())continue;
        auto pt=field<Float3>(position);
        if(!std::isfinite(pt.x)||!std::isfinite(pt.y))continue;
        plane.source=selection.ids[0];plane.owner=owner;plane.flags=flags;
        std::memcpy(plane.movement.data(),command,sizeof(plane.movement));
        plane.movement[0]=0x00010100; // ground right click, clear forced fire (C97963)
        plane.destination=pt;plane.next=0;
        plane.run.order(pt.x/kUnitsPerMetre,pt.y/kUnitsPerMetre);
        if(log_event)log_event("airdrop: point aircraft=%08x xy=%.1f,%.1f",p.entity,pt.x,pt.y);
        return true;
    }
    return false;
}
inline void pump(unsigned tick){
    if(tick==last)return;
    last=tick;
    advance(tick);
    std::set<unsigned> seen;
    std::vector<UnitPose> local;
    UnitPose anchor{};
    bool pending=false;
    {
        std::lock_guard<std::recursive_mutex> lock(gate);
        pending=!mp::outbox.empty();
    }
    for(unsigned w=0;w<32;++w){
        const auto* table=reinterpret_cast<const void*>(0x2037d34+w*0x50);
        auto** entries=field<void**>(table);const auto n=field<unsigned>(table,4);
        if(!entries||n>65536)continue;
        for(unsigned j=0;j<n;++j){
            void* u=entries[j];
            if(!u||field<unsigned>(u)!=0x199440c||!field<unsigned char>(u,0x40))continue;
            if(pending&&!anchor.unit&&w==0&&field<unsigned>(u,0x1c)&&field<unsigned>(u,0x1c)!=~0u){
                UnitPose a{};
                if(resolve_entity(j,a)&&a.unit==u&&factory::company_id(u)!=~0u)anchor=a;
            }
            if(!carrier(field<void*>(u,0x28)))continue;
            UnitPose p{};
            if(resolve_entity((w<<16)|j,p,false)&&p.unit==u)local.push_back(p);
        }
    }

    for(const auto& p:local){
        seen.insert(p.entity);
        auto& plane=planes[p.entity];
        if(plane.identity!=p.unit){
            plane=Flight{};plane.identity=p.unit;
            std::lock_guard<std::recursive_mutex> lock(gate);
            mp::board(p);
        }
        release(p,plane,tick);
    }
    {
        std::lock_guard<std::recursive_mutex> lock(gate);
        mp::flush(tick,anchor);
    }
    publish_columns();
    for(auto it=planes.begin();it!=planes.end();){
        if(seen.count(it->first)){++it;continue;}
        if(selected_plane==it->first)selected_plane=~0u;
        it=planes.erase(it);
    }
}
} // namespace rd::airdrop

extern "C" __declspec(dllexport) bool __cdecl RDReadStandby(rd::standby::Snapshot* out,unsigned bytes){
    using namespace rd::airdrop;
    if(!out||bytes!=sizeof(*out))return false;
    std::lock_guard<std::recursive_mutex> lock(gate);
    if(out->revision==revision)return false;
    out->revision=revision;
    out->refund=&rd::airdrop::refund;
    const auto air=basket.totals(false),sea=basket.totals(true);
    out->total=air.units;out->points=air.points;
    out->landing_total=sea.units;out->landing_points=sea.points;
    out->size=0;
    for(unsigned i=0;i<packs.size();++i){
        if((i>=wt::air_count)!=out->landing)continue;
        const unsigned n=basket.count(i);
        if(!n||!packs[i].unit)continue;
        auto& c=out->cards[out->size++];
        c.pack=packs[i];c.quantity=n;c.item=i;
        const auto* s=wt::cargo_catalog[i].label;
        unsigned j=0;
        while(s[j]&&j+1<std::size(c.name)){c.name[j]=static_cast<wchar_t>(s[j]);++j;}
        c.name[j]=0;
    }
    return true;
}
