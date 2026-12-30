// The stock tactical AI excludes every ground factory if the map has no
// reinforcement road at all. That drops the defenders' command vehicles
// even during setup, before its assignment and terrain checks can run.
namespace ai_deploy {
using namespace ub::deployment;
static_assert(sizeof(Sectors)==16 && offsetof(Sectors,ids)==8);

__declspec(noinline) const Routes* __fastcall selection(unsigned char* ai,
        const unsigned short* player,const Routes* native) {
    static constexpr Routes initial={{},1,1};
    if (!ai || !player || !native || native->land || !native->sea ||
        !*reinterpret_cast<const unsigned*>(0x20237d8) || field<unsigned>(ai,0x464)!=1)
        return native;
    const int id=eligible(native,true,1,*player,field<const Sectors*>(ai,0x444),
                          field<unsigned>(ai,0x448),field<const Zone*>(ai,0x394),
                          field<unsigned>(ai,0x398));
    static unsigned reports=0;
    if (reports<8) {
        ++reports;
        api->log("UB AI initial deck player %u dry start %d land candidates %d",
                 unsigned(*player),id,id>=0 ? 1 : 0);
    }
    return id>=0 ? &initial : native;
}

// The loop at 1039BB0 reads EBX only for the two map-wide availability
// bytes, for direct units, transport pairs and landing triples. It restores
// EBX at 1039E0E. Keep all descriptors, stocks and native orders unchanged.
__declspec(naked) void entry() {
    __asm {
        mov ecx, [ebp-10h]
        mov edx, [ebp-20h]
        push ebx
        call selection
        mov ebx, eax
        mov eax, [ebp-1ch]
        mov eax, [eax+24h]
        ret
    }
}

template<size_t N> bool matches(unsigned at,const char (&expected)[N]) {
    unsigned char actual[N-1];
    return api->read_mem(at,actual,N-1)==WRG_OK && !std::memcmp(actual,expected,N-1);
}
void install() {
    constexpr unsigned site=0x1039b82;
    if (!matches(0x1039988,"\x8b\xd9\x89\x5d\xf0") ||
        !matches(0x10399d6,"\x8b\x70\x0c\x8b\x40\x10\x89\x75\xe0") ||
        !matches(0x1039b7b,"\x8b\x1c\x9a\xeb\x02\x33\xdb\x8b\x45\xe4\x8b\x40\x24\x8b\x48\x08\x8b\x78\x0c") ||
        !matches(0x1039bcb,"\x80\x7b\x31\x00\x74\x44\x83\x3d\xd8\x37\x02\x02\x00\x74\x17\x80\x7b\x30\x00") ||
        !matches(0x1039c46,"\x80\x7b\x31\x00\x74\x6a\x83\x3d\xd8\x37\x02\x02\x00\x74\x17\x80\x7b\x30\x00") ||
        !matches(0x1039d29,"\x80\x7b\x31\x00\x0f\x84\x98\x00\x00\x00\x83\x3d\xd8\x37\x02\x02\x00\x74\x17\x80\x7b\x30\x00") ||
        !matches(0x1039e0e,"\x8b\x5d\xf0\x83\xc6\x02\x89\x75\xe0") ||
        !matches(0x105743a,"\x0f\x2f\x05\xf4\xde\xda\x01\x76\x04\x83\x4b\x4c\x01") ||
        !matches(0x106a4d4,"\x83\xba\x64\x04\x00\x00\x01\x75\x16\x0f\xb7\x40\x08\xc1\xe0\x04\x03\x82\x44\x04\x00\x00")) {
        api->log("UB AI initial deck: incompatible retail layout");
        return;
    }
    unsigned char patch[6]={0xe8,0,0,0,0,0x90};
    field<unsigned>(patch,1)=reinterpret_cast<unsigned>(entry)-site-5;
    if (api->write_mem(site,patch,sizeof patch)==WRG_OK)
        api->log("UB AI initial deck installed");
}
}
