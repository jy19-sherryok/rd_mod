#pragma once
#include <map>
#include <string>

namespace air_panel {
inline void* offset(void* value,unsigned n) { return static_cast<std::uint8_t*>(value)+n; }
template<class T> void put(void* value,unsigned n,const T& data) {
    std::memcpy(offset(value,n),&data,sizeof(data));
}
inline unsigned bank_of(const void* descriptor) {
    if(!descriptor) return ~0u;
    for(const auto& key:descriptor_keys)
        if(!std::memcmp(static_cast<const std::uint8_t*>(descriptor)+0xc,key.guid.data(),16)) return key.bank;
    return ~0u;
}
struct Callback { const unsigned* vtable=nullptr; };
struct Panel { Callback callback; void* root=nullptr; unsigned selected=0; bool dirty=false; std::array<void*,bank_count> buttons{}; };
inline std::map<void*,Panel> panels;
inline void __fastcall clicked(void* self,void*,void*,unsigned action) {
    auto& panel=*static_cast<Panel*>(self);
    if(action<0xa100 || action>=0xa100+bank_count || !panel.root) return;
    panel.selected=action-0xa100;
    for(unsigned i=0;i<bank_count;++i) {
        using Select=void (__thiscall*)(void*,unsigned);
        at<Select>(0x11693e0)(panel.buttons[i],0); // release the previous selection lock
        at<Select>(0x1169490)(panel.buttons[i],i==panel.selected);
        at<Select>(0x11693e0)(panel.buttons[i],i==panel.selected);
    }
    panel.dirty=true;
    api->log("air-command: selected %ls",bank_names[panel.selected]);
}
inline const unsigned callback_vtable[]{reinterpret_cast<unsigned>(&clicked)};
inline void label(void* button,const wchar_t* value) {
    const unsigned length=static_cast<unsigned>(wcslen(value));
    struct Wide { union { wchar_t small[8]; const wchar_t* pointer; }; unsigned size,capacity; };
    Wide source{}; source.size=length; source.capacity=length>7?length:7;
    if(length>7) source.pointer=value; else std::memcpy(source.small,value,(length+1)*sizeof(wchar_t));
    unsigned shared=0;
    using MakeString=void* (__thiscall*)(unsigned*,const void*);
    at<MakeString>(0x4d7c80)(&shared,&source);
    struct Text { unsigned type=3,token=0,string=0,object=0; } text;
    using MakeText=void* (__thiscall*)(Text*,const unsigned*,unsigned);
    using SetText=void (__thiscall*)(void*,const Text*);
    at<MakeText>(0x731050)(&text,&shared,0);
    at<SetText>(0x11737a0)(offset(button,8),&text);
    using DestroyText=void (__thiscall*)(Text*);
    using DestroyString=void (__thiscall*)(unsigned*);
    at<DestroyText>(0x732230)(&text); at<DestroyString>(0x4f92a0)(&shared);
}
inline void ensure(void* root) {
    if(!field<std::uint8_t>(root,0xf4)) return;
    auto& panel=panels[root];
    if(panel.root) return;
    void* column=field<void*>(root,0xcc);
    if(!column || field<unsigned>(column,0xc8)!=3) return;
    void* resources=field<void*>(root,0xc8);
    void* style=field<void*>(root,0xc4);
    void* context=field<void*>(resources,0x48);
    using Allocate=void* (__cdecl*)(unsigned,unsigned,unsigned,unsigned);
    const auto allocate=[](unsigned size) {
        return at<Allocate>(0x528c00)(1,size,1,field<unsigned>(reinterpret_cast<void*>(0x1d6b084)));
    };
    using Row=void* (__thiscall*)(void*,void*);
    void* row=allocate(0xf4);
    if(!row) return;
    row=at<Row>(0x10c8150)(row,context);
    // Match the airport's native rows: size policy 1 measures child height.
    // A default-constructed row otherwise consumes zero vertical space.
    const std::array<unsigned,8> row_settings{{0,0x40a00000,0,0,0,0,1,0}};
    using Configure=void (__thiscall*)(void*,const void*);
    at<Configure>(0x10d0f50)(row,row_settings.data());
    using Layout=void* (__thiscall*)(void*);
    using Add=void (__thiscall*)(void*,void*);
    using Construct=void* (__thiscall*)(void*,void*,void*);
    using Bind=void (__thiscall*)(void*,void*,unsigned);
    using Enable=void (__thiscall*)(void*,unsigned);
    panel.root=root; panel.callback.vtable=callback_vtable;
    // Keep the original three aircraft rows and the same total tab width.
    constexpr float widths[]{63.f,80.f,102.f,119.f};
    static_assert(bank_count==3 || bank_count==4);
    for(unsigned i=0;i<bank_count;++i) {
        void* button=allocate(0x2d0);
        if(!button) return;
        button=at<Construct>(0x116ef50)(button,style,context);
        panel.buttons[i]=button;
        // Text buttons use the compact view's layout interface at +0x30;
        // +0x70 is a different interface and its +4 is the context pointer.
        void* bounds=at<Layout>(0x5cb300)(offset(button,0x30));
        put(bounds,0x10,bank_count==4?widths[i]:123.0f); put(bounds,0x14,24.0f);
        label(button,bank_names[i]);
        at<Bind>(0x1169380)(button,&panel.callback,0xa100+i);
        at<Enable>(0x1169360)(offset(button,8),1);
        at<Enable>(0x1169490)(button,i==0);
        at<Enable>(0x11693e0)(button,i==0);
        at<Add>(0x10cb4c0)(row,offset(button,8));
    }
    at<Add>(0x10cb2e0)(column,row);
    // Only rotate owned wrapper pointers. The engine keeps lifetime ownership.
    auto** children=field<void**>(column,0xc4);
    std::rotate(children,children+3,children+4);
    using Invalidate=void (__thiscall*)(void*,unsigned);
    at<Invalidate>(0x10c11a0)(column,1); at<Invalidate>(0x10c11a0)(root,1);
    using Reflow=void (__thiscall*)(void*);
    at<Reflow>(0x11d12f0)(root);
    api->log("air-command: attached %u tabs root=%p",bank_count,root);
}
inline unsigned selected(void* root) {
    const auto found=panels.find(root);
    return found==panels.end()?0:found->second.selected;
}
inline void __fastcall draw(void* root,void*,void* frame) {
    ensure(root);
    auto found=panels.find(root);
    if(found!=panels.end() && found->second.dirty) {
        found->second.dirty=false;
        using Refresh=void (__thiscall*)(void*);
        at<Refresh>(0x11c86d0)(root);
        at<Refresh>(0x11c8d20)(root);
        at<Refresh>(0x11d12f0)(root);
    }
    using Original=void (__thiscall*)(void*,void*);
    at<Original>(0x11d07b0)(root,frame);
}
inline void* __fastcall destroy(void* root,void*,unsigned flags) {
    panels.erase(root);
    using Original=void* (__thiscall*)(void*,unsigned);
    return at<Original>(0x11c4b10)(root,flags);
}
}
