#pragma once

// Included next to the shared runtime's simulation/UI lock and aura manager.
// The information panel owns a static list of mounted descriptors. Render its
// native rows from the same private ammunition used by the selected live unit.
// Never mutate the global descriptor, its ammunition, or an enemy preview.
namespace awacs_panel {
struct Selection { const void* descriptor; rd::awacs::Bonus bonus; float suppression; };
inline std::vector<Selection> selected;
struct Panel { const void* descriptor; const void* company; bool boosted; float vision,suppression; };
inline std::map<void*,Panel> panels;
inline bool render_boost=false;
inline unsigned render_kind=~0u;
inline bool render_scanner=false;
inline float render_vision=1,render_suppression=0;
inline unsigned __fastcall air_optics(void* self,void*,float strength) {
    // 11ED509 reads ScannerConfiguration.OpticalStrengthAltitude (+2C).
    // Scope the classifier input to this selected allied aircraft's panel.
    using Original=unsigned (__thiscall*)(void*,float);
    const auto original=at<Original>(0x135f0f0);
    if(!render_boost || !render_scanner)return original(self,strength);
    const float boosted_strength=strength*render_vision;
    const unsigned base=original(self,strength),enhanced=original(self,boosted_strength);
    api->log("awacs: panel air optics %.1f -> %.1f category=%u -> %u",strength,boosted_strength,base,enhanced);
    return enhanced;
}
inline bool boosted(const void* descriptor) {
    if(!global(0x201d318) || !global(0x201d31c))return false;
    const auto* p=rd::awacs::native::platform(descriptor);
    if(!p || p->kind>3)return false;
    for(const auto& s:selected)
        if(s.descriptor==descriptor && s.bonus.range!=1)return true;
    return false;
}
inline Selection state(const void* descriptor) {
    for(const auto& s:selected)if(s.descriptor==descriptor)return s;
    return {descriptor,{},0};
}
inline void publish(unsigned ui_id) {
    using Convert=unsigned* (__cdecl*)(unsigned*,unsigned);
    unsigned entity=~0u;at<Convert>(0xb07460)(&entity,ui_id);
    UnitPose pose;
    if(resolve_entity(entity,pose,false)) {
#ifdef RD_WEAPON_TARGETS
        const auto* p=rd::awacs::native::platform(pose.descriptor);
        if(!p)return;
        const float incoming=rd::awacs::native::effective(pose.unit,pose.team,p->kind);
#else
        const float incoming=rd::awacs::native::suppression(pose.descriptor,pose.team);
#endif
        selected.push_back({pose.descriptor,awacs.bonus(pose.team,incoming),incoming});
    }
}
inline void build(void* root,const void* descriptor,const void* company,bool clear) {
    const auto* p=rd::awacs::native::platform(descriptor);
    const bool active=p && p->kind<=3 && boosted(descriptor);
    const auto current=state(descriptor);
    panels[root]={descriptor,company,active,current.bonus.vision,current.suppression};
    const bool previous=render_boost,previous_scanner=render_scanner;
#ifdef RD_WEAPON_TARGETS
    render_scanner=p && p->scanner;
#else
    render_scanner=p && p->kind==1;
#endif
    const unsigned previous_kind=render_kind;
    const float previous_vision=render_vision,previous_suppression=render_suppression;
    render_boost=active;render_kind=p?p->kind:~0u;
    render_vision=current.bonus.vision;render_suppression=current.suppression;
    using Original=void (__thiscall*)(void*,const void*,const void*,bool);
    at<Original>(0x11ec740)(root,descriptor,company,clear);
    render_boost=previous;render_kind=previous_kind;render_scanner=previous_scanner;
    render_vision=previous_vision;render_suppression=previous_suppression;
}
inline void __fastcall info(void* root,void*,const void* descriptor,const void* company,bool clear) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    build(root,descriptor,company,clear);
}
inline void __fastcall weapons(void* panel,void*) {
    using Original=void (__thiscall*)(void*);
    auto** list=field<const void**>(panel,0xf0);
    const unsigned count=field<unsigned>(panel,0xf4);
    if(!list || !count || count>128) { at<Original>(0x11ee650)(panel);return; }
    std::vector<const void*> replacements;
    for(unsigned i=0;i<count;++i){
#ifdef RD_WEAPON_TARGETS
        // The point picker shares the real R-77's rack. Exclude only the
        // synthetic mount before calculating both ranges and traits.
        if(count>1 && rd::weapon_targets::panel::point_order(list[i]))continue;
#endif
        replacements.push_back(render_boost?awacs.enhanced(list[i],render_kind,render_suppression):list[i]);
    }
    if(replacements.empty() || (!render_boost && replacements.size()==count)){
        at<Original>(0x11ee650)(panel);return;
    }
    const void* temporary=replacements.data();
    const auto size=static_cast<unsigned>(replacements.size());
    std::memcpy(static_cast<unsigned char*>(panel)+0xf0,&temporary,4);
    std::memcpy(static_cast<unsigned char*>(panel)+0xf4,&size,4);
    at<Original>(0x11ee650)(panel);
    std::memcpy(static_cast<unsigned char*>(panel)+0xf4,&count,4);
    std::memcpy(static_cast<unsigned char*>(panel)+0xf0,&list,4);
}
inline void __fastcall draw(void* root,void*,void* frame) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    const auto it=panels.find(root);
    if(it!=panels.end()) {
        const Panel saved=it->second;
        const auto current=state(saved.descriptor);
        if(saved.boosted!=boosted(saved.descriptor) || std::fabs(saved.vision-current.bonus.vision)>0.00001f || std::fabs(saved.suppression-current.suppression)>0.00001f) {
            build(root,saved.descriptor,saved.company,true);
            using Invalidate=void (__thiscall*)(void*,unsigned);
            at<Invalidate>(0x10c11a0)(root,1);
            api->log("awacs: selected unit information refreshed active=%u",panels[root].boosted?1u:0u);
        }
    }
    using Original=void (__thiscall*)(void*,void*);
    at<Original>(0x11f9ec0)(root,frame);
}
inline void* __fastcall destroy(void* root,void*,unsigned flags) {
    std::lock_guard<std::recursive_mutex> guard(state_lock);
    panels.erase(root);
    using Original=void* (__thiscall*)(void*,unsigned);
    return at<Original>(0x11eb4d0)(root,flags);
}
}
