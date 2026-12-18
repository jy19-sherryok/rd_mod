// Exercise the same x86 cursor bridge as the combined game plugin.
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
static unsigned testUnit[12]{};
static const unsigned char* __fastcall lookup(const unsigned* id,void*) {
    return *id==9 ? reinterpret_cast<const unsigned char*>(testUnit) : nullptr;
}
template<class T> T at(unsigned address) {
    assert(address==0xb00690);
    return reinterpret_cast<T>(reinterpret_cast<unsigned>(&lookup));
}
#include "infantry.h"
using infantry::assignPair;

__declspec(naked) static int __cdecl step(unsigned*,unsigned*) {
    __asm {
        push ebp
        mov ebp,esp
        sub esp,90h
        push edi
        push esi
        mov edi,9
        mov dword ptr [ebp-84h],4
        mov eax,[ebp+8]
        mov [ebp-74h],eax
        mov esi,[ebp+0ch]
        mov ecx,37
        call assignPair
        cmp eax,[ebp+8]
        jne fail
        cmp ecx,37
        jne fail
        mov eax,edi
        add eax,[ebp-84h]
        jmp finish
    fail:
        xor eax,eax
    finish:
        pop esi
        pop edi
        mov esp,ebp
        pop ebp
        ret
    }
}

int main() {
    unsigned group[0x4d4/4+1]{}, wm[10]{}, turrets[4]{}, desc[7]{};
    group[2]=testUnit[8]=9;
    group[0x4d4/4]=reinterpret_cast<unsigned>(wm);
    wm[8]=reinterpret_cast<unsigned>(turrets);
    wm[9]=4;
    testUnit[10]=reinterpret_cast<unsigned>(desc);
    for(const auto& p:infantry::pairs) {
        std::memcpy(desc+3,p.id.data(),16);
        assert(p.first+1<4);
        for(unsigned i=0;i<4;++i)
            assert(step(group,turrets+i)==(i==p.first ? 13 : 8));
        wm[9]=p.first+1;
        assert(step(group,turrets+p.first)==8);
        wm[9]=4;
    }
    group[2]=0;
    assert(step(group,turrets+1)==8);
    group[2]=9;
    std::memset(desc,0xff,sizeof(desc));
    assert(step(group,turrets+1)==8);
    std::puts("PASS native infantry actor cursor, register preservation and fallback");
}
