// Optional local diagnostics for ground move orders. Uses the existing order
// observer and simulation census. No new dispatch, path or position writes.
namespace walk_log {
bool enabled=false;
void init(){
    wchar_t file[MAX_PATH]{};
    const DWORD n=GetModuleFileNameW(nullptr,file,MAX_PATH);
    if(!n || n>=MAX_PATH)return;
    auto* split=wcsrchr(file,L'\\');
    if(!split)return;
    *split=0;
    if(wcscat_s(file,L"\\mods\\infantry-trace.enabled"))return;
    enabled=GetFileAttributesW(file)!=INVALID_FILE_ATTRIBUTES;
    if(enabled)api->log("walk: local ground order diagnostics enabled");
}
struct Move {
    unsigned source=~0u,serial=0,tick=0,code=0,flags=0;
    Float3 goal{};
    bool point=false;
};
struct Trail {
    const void* identity=nullptr;
    unsigned serial=0,last=0;
    rd::walk::Progress progress{};
    bool reported=false;
};
struct Surface { unsigned id=~0u,mask=0; float factor=0; };
thread_local std::array<Surface,512> terrain{};
std::array<Move,64> orders{};
std::map<unsigned,Trail> trails;
unsigned sequence=0;
void clear(){
    orders={};trails.clear();sequence=0;terrain={};
}
void note(const rd::salvo::Selection& list,const rd::mp::Wire& wire,
          const void* position,bool point,unsigned tick){
    if(!list.ids || !list.size || list.size>64)return;
    Float3 goal{};
    if(point && position)goal=field<Float3>(position);
    const bool valid=point && position && std::isfinite(goal.x) && std::isfinite(goal.y)
        && goal.x>0 && goal.y>0 && goal.x<1.e7f && goal.y<1.e7f;
    for(unsigned i=0;i<list.size;++i){
        ++sequence;
        orders[sequence%orders.size()]={list.ids[i],sequence,tick,wire[4],wire[0],goal,valid};
    }
}
void observe(unsigned tick,unsigned id,void* unit,const void* desc,const void* damage,Float3 pos){
    if(!sequence || (tick&1u))return;
    const auto company=rd::fpv::native::company_id(unit);
    const Move* cmd=nullptr;
    for(const auto& m:orders){
        if(!m.serial || tick-m.tick>300 || (m.source!=id && (company==~0u || m.source!=company)))continue;
        if(!cmd || m.serial>cmd->serial)cmd=&m;
    }
    if(!cmd || !cmd->point)return;
    auto* mobile=rd::fpv::live::module(unit,0x199f658);
    if(!mobile)return;
    const auto* team=at<const void* (__cdecl*)(void*)>(0xb9c670)(unit);
    if(!is_local_team(team))return;
    if(trails.size()>512)trails.clear();
    auto& t=trails[id];
    const bool start=t.identity!=unit || cmd->serial!=t.serial;
    if(start)t={unit,cmd->serial,tick,{pos.x,pos.y},false};
    else if(t.last==tick)return;
    t.last=tick;
    const bool away=t.progress.step(pos.x,pos.y,cmd->goal.x,cmd->goal.y,kUnitsPerMetre);
    const bool alert=away && !t.reported;
    if(alert)t.reported=true;
    if(!start && !alert && tick%10!=0)return;
    const auto sim=field<Float3>(mobile,0x4c);
    const auto& s=terrain[id%terrain.size()];
    auto* rider=rd::fpv::live::module(unit,0x19be678);
    api->log("walk: %s tick=%u cmd=%u at=%u id=%08x company=%08x desc=%08x/%08x type=%x flags=%08x "
             "goal=%.0f,%.0f pos=%.0f,%.0f,%.0f sim=%.0f,%.0f mask=%u factor=%.2f parent=%08x stress=%u away=%.1f",
             start?"begin":alert?"opposite":"sample",tick,cmd->serial,cmd->tick,id,company,
             field<unsigned>(desc,12),field<unsigned>(desc,24),cmd->code,cmd->flags,
             cmd->goal.x,cmd->goal.y,pos.x,pos.y,pos.z,sim.x,sim.y,
             s.id==id?s.mask:~0u,s.id==id?s.factor:0.f,rider?field<unsigned>(rider,0x10):~0u,
             field<unsigned>(damage,0x1b0),t.progress.away);
}
}
