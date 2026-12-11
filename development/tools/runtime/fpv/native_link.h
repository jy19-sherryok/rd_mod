#pragma once
#include "live.h"
#include "render_interpolation.h"

namespace rd::fpv::drawing {
using namespace rd::smoke::native;
// Parameters of the retail B44C40 path factory (A55C99 call site).
struct Params {
    Float3 from{}, to{};
    unsigned color=0;
    // B44C70 intentionally returns no handle for auto-owned timed growth.
    // -2 requests immediate growth while retaining a usable owned handle.
    float grow=-2, wait=-2, fade=0, scale=-1, end=-1;
    unsigned char start=1, owned=1, padding[2]{};
};
static_assert(sizeof(Params)==0x34);
class Links {
    const char* style_="rd_fpv_link";
    unsigned fixed_color_=0;
    float opacity_=.22f;
    struct Entry {
        void* identity=nullptr;
        void* path=nullptr;
        ULONGLONG attempted=0;
        rd::fpv::RenderEndpoints endpoints;
    };
    std::map<unsigned,Entry> entries_;
    void* manager_=nullptr;
    bool contains(void* path) const {
        const auto count=field<unsigned>(manager_,0x18);
        auto* list=field<void**>(manager_,0x14);
        return path && list && count<10000 && std::find(list,list+count,path)!=list+count;
    }
    void close(Entry& entry) {
        // Auto-owned paths are destroyed by B47330 after the native Stop.
        // Membership is checked before dereferencing a retained visual handle.
        if (contains(entry.path)) {
            using Stop=void (__thiscall*)(void*);
            at<Stop>(0xB46120)(entry.path);
        }
        entry.path=nullptr;
    }
public:
    Links()=default;
    Links(const char* style,unsigned color,float opacity):style_(style),fixed_color_(color),opacity_(opacity){}
    void update(void* manager,const std::vector<live::LinkView>& links,live::Log log) {
        if (!manager || field<unsigned>(manager)!=0x19a09b0) return;
        if (manager_!=manager) { entries_.clear(); manager_=manager; }
        const auto now=GetTickCount64();
        for (auto it=entries_.begin();it!=entries_.end();) {
            const auto found=std::find_if(links.begin(),links.end(),[&](const auto& link) {
                return link.source==it->first && link.identity==it->second.identity;
            });
            if (found==links.end()) { close(it->second); it=entries_.erase(it); }
            else ++it;
        }
        for (const auto& link:links) {
            // Simulation snapshots already apply the hunter's native
            // visibility to the local viewer, independently of the FPV.
            if (!link.team || !global(0x201D31C) || !global(0x20237d4)) continue;
            auto& entry=entries_[link.source];
            entry.identity=link.identity;
            entry.endpoints.sample({link.from.x,link.from.y,link.from.z},{link.to.x,link.to.y,link.to.z},link.tick,now);
            const auto from=entry.endpoints.from(now),to=entry.endpoints.to(now);
            Params params;
            params.from={static_cast<float>(from.x),static_cast<float>(from.y),static_cast<float>(from.z)};
            params.to={static_cast<float>(to.x),static_cast<float>(to.y),static_cast<float>(to.z)};
            using Color=unsigned* (__cdecl*)(unsigned*,unsigned,const void*,unsigned);
            at<Color>(0xB50470)(&params.color,0,link.team,0);
            // Team badges pack ABGR; the path vertex color consumes ARGB.
            // Preserve the player's current alpha/green and exchange red/blue.
            params.color=(params.color&0xff00ff00u) |
                ((params.color&0x000000ffu)<<16) | ((params.color&0x00ff0000u)>>16);
            if(fixed_color_)params.color=fixed_color_;
            if (entry.path && !contains(entry.path)) entry.path=nullptr;
            if (!entry.path && GetTickCount64()-entry.attempted>=1000) {
                entry.attempted=GetTickCount64();
                unsigned key=0;
                using Key=void* (__thiscall*)(void*,const char*);
                using Destroy=void (__thiscall*)(void*);
                using CreatePath=void* (__thiscall*)(void*,const void*,const Params*);
                // A55C8E uses a shared narrow string, not the compact UI token
                // constructor 4F7420 (which cannot encode this path key).
                at<Key>(0x4E6B00)(&key,style_);
                entry.path=at<CreatePath>(0xB44C40)(manager,&key,&params);
                at<Destroy>(0x4F9270)(&key);
                if (log) log("fpv: native link source=%08x path=%p color=%08x",link.source,entry.path,params.color);
            }
            if (entry.path) {
                // Constructor multiplies alpha by descriptor opacity; Move
                // copies the packed color verbatim and needs that same factor.
                params.color=(params.color&0x00ffffffu) |
                    (static_cast<unsigned>((params.color>>24)*opacity_)<<24);
                using Move=void (__thiscall*)(void*,const Params*);
                at<Move>(0xB49140)(entry.path,&params);
            }
        }
    }
};
} // namespace rd::fpv::drawing
