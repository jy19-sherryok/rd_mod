#pragma once
namespace air_purchase {
inline thread_local unsigned bank=~0u;
inline bool __fastcall check(void* menu,void*) {
    using Descriptor=void* (__thiscall*)(void*);
    const void* descriptor=at<Descriptor>(0xbcead0)(air_panel::offset(menu,0x178));
    const unsigned previous=bank;
    bank=air_panel::bank_of(descriptor);
    using Original=bool (__thiscall*)(void*);
    const bool result=at<Original>(0x11d7260)(menu);
    api->log("air-command: purchase bank=%u allowed=%u",bank,result?1u:0u);
    bank=previous;
    return result;
}
inline bool __cdecl pending_plane(const void* descriptor) {
    using Original=bool (__cdecl*)(const void*);
    return at<Original>(0xcbf980)(descriptor) &&
           (bank==~0u || air_panel::bank_of(descriptor)==bank);
}
inline void __fastcall existing(void* root,void*,void* output) {
    using Original=void (__thiscall*)(void*,void*);
    at<Original>(0x11c9790)(root,output);
    if(bank==~0u) return;
    const unsigned count=field<unsigned>(root,0x124)&0x7ffffff;
    const auto* entries=field<const std::uint8_t*>(root,0x128);
    unsigned* ids=field<unsigned*>(output,0xc);
    const unsigned old=field<unsigned>(output,0x10);
    if(count>256 || old>256) return;
    unsigned kept=0;
    for(unsigned i=0;i<old;++i) {
        bool match=false;
        for(unsigned j=0;j<count;++j) {
            const auto* entry=entries+j*0x30;
            if(field<unsigned>(entry)==ids[i]) {
                match=air_panel::bank_of(field<void*>(entry,8))==bank; break;
            }
        }
        if(match) ids[kept++]=ids[i];
    }
    air_panel::put(output,0x10,kept);
}
}
