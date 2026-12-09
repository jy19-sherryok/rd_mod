#pragma once
#include "native_factory.h"
#include <map>

namespace rd::fpv::hud {
using namespace rd::smoke::native;
inline std::map<void*,float> original_y;
inline void forget() { original_y.clear(); }

// Mirror the retail advanced-row builder (11C5210), keeping retail orders on
// the bottom row and extension slots above. The HUD owns every child; its rebuild/destructor releases
// them through the normal native reference containers. No engine object is
// copied, resized, or freed by the plugin.
inline bool ensure_six_buttons(void* root) {
    static const bool supported=rd::fpv::native::supported_executable();
    if (!supported || !root) return false;
    const auto count=field<unsigned>(root,0x120);
    if (count==6) return false;
    if (count!=3 || !field<void*>(root,0xc4)) return false;
    void* resources=field<void*>(field<void*>(root,0xc0),0x14);
    void* style=field<void*>(resources,0x44);
    void* context=field<void*>(resources,0x48);
    using Allocate=void* (__cdecl*)(unsigned,unsigned,unsigned,unsigned);
    const auto allocate=[](unsigned size) {
        return at<Allocate>(0x528C00)(1,size,1,field<unsigned>(reinterpret_cast<void*>(0x1d6b084)));
    };
    using Construct=void* (__thiscall*)(void*,void*,void*);
    using RowConstruct=void* (__thiscall*)(void*,void*);
    using Add=void (__thiscall*)(void*,void*);
    using SetChild=void (__thiscall*)(void*,void*,unsigned);
    using Layout=void* (__thiscall*)(void*);
    using SetLayout=void (__thiscall*)(void*,const void*);
    using Grow=void (__thiscall*)(void*);
    using Hide=void (__thiscall*)(void*,unsigned);
    const auto offset=[](void* value,unsigned n) { return static_cast<std::uint8_t*>(value)+n; };
    const auto put=[](void* value,unsigned n,const auto& data) { std::memcpy(static_cast<std::uint8_t*>(value)+n,&data,sizeof(data)); };
    void* wrapper=allocate(0xb8);
    void* row=allocate(0xf4);
    if (!wrapper || !row) return false;
    wrapper=at<Construct>(0x116E710)(wrapper,style,context);
    row=at<RowConstruct>(0x10C8150)(row,context);
    void* bounds=at<Layout>(0x5CB300)(offset(row,0x68));
    for (unsigned n : {0x30u,0x34u,0x38u,0x3cu}) put(bounds,n,0.5f);
    std::array<unsigned,8> layout{}; layout[6]=1;
    at<SetLayout>(0x10D0F50)(row,layout.data());
    for (unsigned i=0;i<3;++i) {
        void* button=allocate(0x2d0);
        if (!button) return false;
        button=at<Construct>(0x116F070)(button,style,context);
        void* view=offset(button,8);
        at<Hide>(field<std::uintptr_t>(field<void*>(view),0x40))(view,0);
        unsigned n=field<unsigned>(root,0x120);
        if (n==field<unsigned>(root,0x114)) at<Grow>(0x7A9B60)(offset(root,0x110));
        put(field<void*>(root,0x11c),n*4,button);
        put(root,0x120,n+1);
        at<Add>(0x10CB4C0)(row,view);
        // Retail spacing is a native fixed-size spacer after every button.
        void* spacer=allocate(0x70);
        if (!spacer) return false;
        using Init=void (__thiscall*)(void*);
        at<Init>(0x10BC960)(spacer);
        put(spacer,0x28,std::uintptr_t{0x19b69d4});
        at<Init>(0x10C75F0)(offset(spacer,0x2c));
        put(spacer,0x6c,context);
        put(spacer,0,std::uintptr_t{0x19b69e0});
        put(spacer,0x28,std::uintptr_t{0x19b6a1c});
        put(at<Layout>(0x5CB300)(offset(spacer,0x28)),0x10,8.0f);
        at<Add>(0x10CB4C0)(row,spacer);
    }
    at<SetChild>(0x1173580)(wrapper,row,0);
    at<Add>(0x10CB2E0)(field<void*>(root,0xc4),wrapper);
    // The outer HUD anchor reserves the retail three-row panel. Move its
    // bottom anchor by one measured native button height for the extra row.
    using Rectangle=const float* (__thiscall*)(void*);
    const auto first=field<void**>(root,0x11c)[0];
    const float* rect=at<Rectangle>(0x5A3840)(offset(first,8));
    const float height=rect[3]-rect[1];
    if (std::isfinite(height) && height>0 && height<256) {
        void* root_bounds=at<Layout>(0x5CB300)(offset(root,0x68));
        const auto saved=original_y.emplace(root,field<float>(root_bounds,0xc));
        put(root_bounds,0xc,saved.first->second-height);
        using Invalidate=void (__thiscall*)(void*,unsigned);
        at<Invalidate>(0x10C11A0)(root,1);
    }
    // The stack appends the new physical row below the retail row. Bind the
    // first three orders there, and use the old physical row for extensions.
    // Only reorder the registry pointers; child ownership stays with the HUD.
    auto* buttons=field<void**>(root,0x11c);
    for (unsigned i=0;i<3;++i) std::swap(buttons[i],buttons[i+3]);
    // This binder uses root+120 as its limit and preserves native callbacks,
    // hotkeys and order availability across all six registered slots.
    using Bind=void (__thiscall*)(void*);
    at<Bind>(0x11CEBC0)(root);
    return true;
}
}
