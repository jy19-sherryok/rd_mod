#pragma once
#include "full_salvo.h"

namespace rd::cruise {
// One real cruise launcher per profile, not one turret per vehicle. Smoke
// stock, including a whole turret of its own, must never become the launcher.
inline void* launcher(void* wm,const rd::weapon_targets::data::Guid& ammoKey,unsigned slot) {
    using rd::smoke::native::field;
    if(!wm || slot>=32)return nullptr;
    auto** turrets=field<void**>(wm,0x20);
    const unsigned n=field<unsigned>(wm,0x24);
    auto* racks=field<unsigned char*>(wm,0xc4);
    if(!turrets || !racks || n>64)return nullptr;
    void* result=nullptr;
    for(unsigned i=0;i<n;++i){
        if(!turrets[i])continue;
        const auto count=field<unsigned>(turrets[i],0x24);
        auto* records=field<unsigned char*>(turrets[i],0x20);
        if(!records || count>32)continue;
        for(unsigned j=0;j<count;++j){
            auto* record=records+0x70*j;
            if(field<void*>(record,0x6c)!=racks+0x50*slot)continue;
            void* mount=field<void*>(record,0x14);
            if(!mount || !rd::salvo::matches(field<void*>(mount,0xc),ammoKey))continue;
            if(result)return nullptr;
            result=record;
        }
    }
    return result;
}
}
