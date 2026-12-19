#pragma once

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include "../smoke_self/native_unit.h"
#ifdef RD_WEAPON_TARGETS
#include "weapon_targets_data.h"
#endif
#include "fpv_data.h" // Generated in development/build/fpv/data by build_data.py.
#ifdef RD_FPV_VARIANTS
#include "fpv_variants_data.h"
#endif
#ifdef RD_EW
#include "ew_data.h"
#endif
#include <stdexcept>
#include <map>

namespace rd::fpv::native {
using namespace rd::smoke::native;

inline bool read(std::uintptr_t address, void* out, std::size_t length) {
    SIZE_T got = 0;
    return ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(address), out, length, &got)
        && got == length;
}
inline bool supported_executable() {
    const auto base = reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr));
    if (base != kImageBase) return false;
    IMAGE_DOS_HEADER dos{}; IMAGE_NT_HEADERS32 nt{};
    if (!read(base, &dos, sizeof(dos)) || dos.e_magic != IMAGE_DOS_SIGNATURE || dos.e_lfanew < 0
        || dos.e_lfanew > 0x100000 || !read(base+dos.e_lfanew, &nt, sizeof(nt))
        || nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.Machine != IMAGE_FILE_MACHINE_I386
        || nt.FileHeader.TimeDateStamp != 1725971169 || nt.OptionalHeader.SizeOfImage != 0x1e68000) return false;
    struct Signature { std::uintptr_t address; std::array<std::uint8_t, 8> bytes; };
    const Signature checks[]{
        {0xAF9100, {0x51,0x56,0x8b,0x74,0x24,0x14,0x8d,0x44}},
        {0xD0EF7F, {0x50,0xe8,0x7b,0xa1,0xde,0xff,0xc7,0x03}},
    };
    for (const auto& check : checks) {
        std::array<std::uint8_t, 8> actual{};
        if (!read(check.address, actual.data(), actual.size()) || actual != check.bytes) return false;
    }
    return true;
}

// Guarded gameplay-unit creation. B00CA0 dispatches params+30: type 4 calls
// B9A810 (TUniteFakeTarget); type 2 requires an existing factory module.
// Type 9 calls the team's CreateSpawnedUnit entry with a world pose.
// A fake target has sensors/HP/model but cannot become a controllable company.
inline bool is_hunter(const UnitPose& source) {
#ifdef RD_FPV_VARIANTS
    if(source.descriptor)for(const auto& op:variants::operators)
        if(!std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,op.guid.data(),16))return true;
#endif
#ifdef RD_EW
    if(source.descriptor)for(const auto& op:rd::ew::data::operators)
        if(!std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,op.guid.data(),16))return true;
#endif
    return source.descriptor &&
        std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,
                    data::hunter_guid.data(), 16) == 0;
}
inline unsigned inventory_slot(const UnitPose& source) {
#ifdef RD_FPV_VARIANTS
    if(source.descriptor)for(const auto& op:variants::operators)
        if(!std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,op.guid.data(),16))return op.stock;
#endif
#ifdef RD_EW
    if(source.descriptor)for(const auto& op:rd::ew::data::operators)
        if(!std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,op.guid.data(),16))return op.stock;
#endif
    (void)source;
    return 2;
}

inline void* find_descriptor(const std::array<std::uint8_t,16>& guid,std::uintptr_t vtable=0x19a8858) {
    if (!global(0x203A8D0)) return nullptr;
    using Find = void* (__cdecl*)(const void*, int);
    alignas(4) const auto key = guid;
    void* value = at<Find>(0xB59D70)(key.data(), 0);
    if (!value || field<std::uintptr_t>(value) != vtable
        || std::memcmp(static_cast<const std::uint8_t*>(value)+0xc, key.data(), 16)) return nullptr;
    return value;
}
inline bool is_drone_descriptor(const void* descriptor) {
    if(!descriptor)return false;
    const auto* guid=static_cast<const std::uint8_t*>(descriptor)+0xc;
#ifdef RD_WEAPON_TARGETS
    for(const auto& unit:rd::weapon_targets::data::chi_fpv_units)
        if(rd::weapon_targets::data::matches(guid,unit))return true;
#endif
#ifdef RD_FPV_VARIANTS
    for(const auto& op:variants::operators)if(!std::memcmp(guid,op.unit.data(),16))return true;
#endif
    return !std::memcmp(guid,data::unit_guid.data(),16);
}
inline const std::array<std::uint8_t,16>& drone_guid(const UnitPose& source,bool company=false) {
#ifdef RD_FPV_VARIANTS
    if(source.descriptor)for(const auto& op:variants::operators)
        if(!std::memcmp(static_cast<const std::uint8_t*>(source.descriptor)+0xc,op.guid.data(),16))return company?op.company:op.unit;
#else
    (void)source;
#endif
    return company?data::company_guid:data::unit_guid;
}
inline void* descriptor(const UnitPose& source) { return find_descriptor(drone_guid(source)); }

struct SpawnReceipt {
    unsigned entity = 0xffffffff;
    void* unit = nullptr; // Immediate inspection only; never retain across ticks.
    Float3 requested{};
    std::uintptr_t rejected_vtable = 0;
    unsigned company = ~0u;
};

// Company membership and the company's native unit list are separate modules.
inline unsigned company_id(void* unit) {
    const auto count=field<unsigned>(unit,0x30)&0x7ffffff;
    const auto modules=field<const std::uint8_t*>(unit,0x34);
    if (!modules || count>256) return ~0u;
    for (unsigned i=0;i<count;++i) {
        void* value=field<void*>(modules,i*8+4);
        if (value && field<std::uintptr_t>(value)==0x19b2350)
            return field<unsigned>(value,0x10);
    }
    return ~0u;
}
inline void* module_by_vtable(void* unit, std::uintptr_t vtable) {
    const auto count=field<unsigned>(unit,0x30)&0x7ffffff;
    const auto modules=field<const std::uint8_t*>(unit,0x34);
    if (!modules || count>256) return nullptr;
    for (unsigned i=0;i<count;++i) {
        void* value=field<void*>(modules,i*8+4);
        if (value && field<std::uintptr_t>(value)==vtable) return value;
    }
    return nullptr;
}
struct InitialTraining { unsigned level=0; int modifier=0; float experience=0; };
inline const InitialTraining* spawning_training=nullptr;
inline void* spawning_operator=nullptr;
inline std::map<void*,InitialTraining> hunter_initial_training;
inline void* training_world=nullptr;
inline bool remember_initial_training(void* experience) {
    void* world=global(0x201D31C);
    if (training_world!=world) { hunter_initial_training.clear(); training_world=world; }
    const unsigned entity=field<unsigned>(experience,8);
    using Resolve=void* (__thiscall*)(const unsigned*);
    void* unit=at<Resolve>(0xB00690)(&entity);
    if (!unit || field<unsigned>(unit,0x20)!=entity || field<unsigned>(unit)!=0x199440c) return false;
    UnitPose source{};
    source.descriptor=field<void*>(unit,0x28);
    if (!is_hunter(source)) return false;
    const InitialTraining value{field<unsigned>(experience,0x10),field<int>(experience,0x14),field<float>(experience,0x18)};
    if (value.level>4 || !std::isfinite(value.experience)) return false;
    hunter_initial_training[unit]=value;
    return true;
}
inline InitialTraining initial_training(void* unit) {
    const auto found=hunter_initial_training.find(unit);
    if (found!=hunter_initial_training.end()) return found->second;
    // A loaded battle may predate this adapter. Never invent Elite training.
    void* experience=module_by_vtable(unit,0x19b5a98);
    return experience ? InitialTraining{field<unsigned>(experience,0x10),field<int>(experience,0x14),field<float>(experience,0x18)}
                      : InitialTraining{};
}
inline void add_property(PropertyList32& list,unsigned tag,int scope,const void* value,std::size_t size) {
    if (list.count==list.capacity) {
        using Grow=void (__thiscall*)(PropertyList32*);
        at<Grow>(0x9D5C70)(&list);
    }
    auto* property=reinterpret_cast<Property*>(list.data)+list.count++;
    property->tag=tag; property->scope=scope;
    std::memcpy(property->value.data(),value,size);
}
inline void fill_params(detail::NativeParams& params,const UnitPose& source,const Float3& position,unsigned kind) {
    auto* bytes=params.params.bytes.data();
    const auto owner=reinterpret_cast<unsigned>(source.team);
    std::memcpy(bytes+0x14,&owner,4);
    std::memcpy(bytes+0x18,&position,sizeof(position));
    std::memcpy(bytes+0x24,&source.hull_forward,sizeof(Float3));
    std::memcpy(bytes+0x30,&kind,4);
    bytes[4]=1;
}
inline void* create_card(const UnitPose& source,const Float3& position,void* unit_descriptor) {
    void* company_descriptor=find_descriptor(drone_guid(source,true),0x19a8cc8);
    if (!company_descriptor) return nullptr;
    // Mirror C4EA40's company construction, using our own company descriptor.
    // Native split messages cannot attach a newly created unit: DB4133 first
    // requires it to occur in the source company's unit list.
    detail::NativeProperties properties(position);
    // Param team sets the player index, but LinkTeam independently consumes
    // property 3/global: a gameplay team entity UID, not the team pointer.
    // Without it the UI's team lookup (131B407) follows UID zero and crashes.
    void* team_link=module_by_vtable(source.unit,0x199cb64);
    if (!team_link || field<unsigned>(team_link,0x10)==~0u) return nullptr;
    const unsigned team_entity=field<unsigned>(team_link,0x10);
    add_property(properties.list,3,-1,&team_entity,sizeof(team_entity));
    add_property(properties.list,0x26,9,&unit_descriptor,sizeof(unit_descriptor));
    const unsigned char inactive=0;
    add_property(properties.list,0x39,9,&inactive,sizeof(inactive));
    const unsigned mode=1;
    using Mode=void (__thiscall*)(PropertyList32*,const unsigned*,int);
    at<Mode>(0xAF4580)(&properties.list,&mode,-1);
    detail::NativeParams params;
    fill_params(params,source,position,1);
    return at<Create>(kCreateUnit)(&params.params,&properties.list,company_descriptor,1,0);
}

// Must be called in a guarded simulation callback, never directly from a HUD
// click or DLL init. The caller must retain the returned entity even if company
// registration is still pending. Never treat delayed registration as permission
// to spawn a second object or as a reason to free the first object's memory.
inline SpawnReceipt spawn_for_probe(const UnitPose& source) {
    if (!supported_executable() || !is_hunter(source) || !source.team || field<unsigned>(source.team)!=kTeamVtable) return {};
    UnitPose current;
    if (!resolve_entity(source.entity, current,false) || current.unit != source.unit || current.team!=source.team || !is_hunter(current)) return {};
    const unsigned source_company=company_id(current.unit);
    if (source_company==~0u) return {};
    Float3 position = current.position;
    // Keep native helicopter initialization above the operator's terrain/tree
    // layer. live.h owns the locked one-second climb from 25 m to 80 m.
    position.z += static_cast<float>(data::launch_height_m*kUnitsPerMetre);
    if (!std::isfinite(position.x) || !std::isfinite(position.y) || !std::isfinite(position.z)) return {};
    void* unit_descriptor = descriptor(current);
    if (!unit_descriptor) return {};
    void* team_link=module_by_vtable(current.unit,0x199cb64);
    if (!team_link || field<unsigned>(team_link,0x10)==~0u) return {};
    const unsigned team_entity=field<unsigned>(team_link,0x10);
    void* card=create_card(current,position,unit_descriptor);
    if (!card) return {};
    const unsigned company=field<unsigned>(card,0x20);
    void* unit_list=module_by_vtable(card,0x19bf314);
    if (!unit_list) return {company,nullptr,position,field<std::uintptr_t>(card)};
    detail::NativeProperties properties(position);
    add_property(properties.list,3,-1,&team_entity,sizeof(team_entity));
    const auto training=initial_training(current.unit);
    // A971F0 consumes these native global creation properties. Passing the
    // deck-selected initial level prevents a transient Elite birth banner.
    add_property(properties.list,8,-1,&training.level,sizeof(training.level));
    add_property(properties.list,9,-1,&training.modifier,sizeof(training.modifier));
    // C4FF20 creates CompanyUnit only when tag 22/scope A already holds a
    // company UID. Its post-init dereferences that company, so it must already
    // exist: create the independent FPV company before constructing its unit.
    add_property(properties.list,0x22,0xa,&company,sizeof(company));
    using Direction = void (__thiscall*)(PropertyList32*, const Float3*, int);
    at<Direction>(0xAF42F0)(&properties.list, &current.hull_forward, -1);
    detail::NativeParams params;
    // Type 9 delegates to team vtable+5c (CreateSpawnedUnit).
    // Type 2 (CreateUnitFromFactory) requires a factory, absent on infantry.
    // Type 4 (D0EF34) is a virtual target and must never be used here.
    fill_params(params,current,position,9);
    struct TrainingContext {
        const InitialTraining* previous;
        void* previous_operator;
        TrainingContext(const InitialTraining& value,void* source):previous(spawning_training),previous_operator(spawning_operator) {
            spawning_training=&value; spawning_operator=source;
        }
        ~TrainingContext() { spawning_training=previous; spawning_operator=previous_operator; }
    } training_context(training,current.unit);
    void* created = at<Create>(kCreateUnit)(&params.params, &properties.list, unit_descriptor, 1, 0);
    if (!created) return {};
    // A mismatched factory result is an ABI failure, not an allocation we own.
    if (field<std::uintptr_t>(created) != 0x199440C || field<void*>(created, 0x28) != unit_descriptor)
        return {field<unsigned>(created,0x20),nullptr,position,field<std::uintptr_t>(created)};
    const unsigned entity=field<unsigned>(created,0x20);
    if (void* experience=module_by_vtable(created,0x19b5a98)) {
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x10,&training.level,4);
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x14,&training.modifier,4);
        std::memcpy(static_cast<std::uint8_t*>(experience)+0x18,&training.experience,4);
        using Publish=void (__thiscall*)(void*);
        at<Publish>(0xA969E0)(experience);
    }
    // IA creation precedes the company IATo3D UID assignment. C5A3C0 would
    // publish zero as the unit's UI company; selecting it then crashes in
    // 131B43A. Keep a valid source link until the manager observes the new
    // company's UI UID and commits the independent link with C582D0.
    if (!field<unsigned>(card,0x1c)) {
        void* membership=module_by_vtable(created,0x19b2350);
        using SetCompany=void (__thiscall*)(void*,const unsigned*);
        if (membership) at<SetCompany>(0xC582D0)(membership,&source_company);
    }
    // Mirror the native transfer consumer's successful insertion (DB41DA).
    // CompanyUnit already points at this company; D9AD40 publishes its list.
    using Attach=void (__thiscall*)(void*,const unsigned*);
    at<Attach>(0xD9AD40)(unit_list,&entity);
    return {entity, created, position,0,company};
}
} // namespace rd::fpv::native
