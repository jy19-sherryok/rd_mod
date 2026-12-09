#include "wrg_patcher.h"
#include <cstdint>
#include <cstring>

struct Site {
    std::uint32_t at;      // call-site VA (E8)
    std::uint32_t target;  // original callee VA
    const char *name;
};

static const Site kSites[] = {
    {0xB23231, 0xB2F1A0, "factory:0xB2F1A0"},
    {0xB2323C, 0xB2E240, "factory:0xB2E240"},
    {0xB23247, 0xB2F650, "factory:0xB2F650"},
    {0xB23252, 0xB2E330, "factory:0xB2E330"},
    {0xB23268, 0xB2ED60, "launchFumigene:0xB2ED60"},
    {0xB36161, 0xB361B0, "giveOrder2:0xB361B0"},
    {0xCFAE97, 0xCFA970, "shootOrderA:0xCFA970"},
    {0xD2BEBF, 0xAC0DB0, "makeTargetFromPos:0xAC0DB0"},
    {0xB59D7E, 0xB597D0, "spawnHelper:0xB597D0"},
};

static const WrgApi *g_api = nullptr;
static std::uintptr_t g_base = 0;

static void log_dwords_force(const char *label, std::uint32_t value, int lines) {
    std::uint32_t words[64] = {0};
    if (g_api->read_mem(value, words, sizeof(words)) != WRG_OK) {
        g_api->log("    %s=%08x (unreadable)", label, value);
        return;
    }
    for (int line = 0; line < lines; ++line) {
        const std::uint32_t *w = words + line * 8;
        g_api->log("    %s+%02x: %08x %08x %08x %08x  %08x %08x %08x %08x",
                   label, line * 32, w[0], w[1], w[2], w[3], w[4], w[5], w[6], w[7]);
    }
}

static void log_dwords(const char *label, std::uint32_t value) {
    if (value < 0x00100000) {
        g_api->log("    %s=%08x", label, value);
        return;
    }
    std::uint32_t words[32] = {0};
    if (g_api->read_mem(value, words, sizeof(words)) != WRG_OK) {
        g_api->log("    %s=%08x (unreadable)", label, value);
        return;
    }
    for (int line = 0; line < 4; ++line) {
        const std::uint32_t *w = words + line * 8;
        g_api->log("    %s+%02x: %08x %08x %08x %08x  %08x %08x %08x %08x",
                   label, line * 32, w[0], w[1], w[2], w[3], w[4], w[5], w[6], w[7]);
    }
}

extern "C" unsigned log_and_lookup(const unsigned *sp, unsigned ecx) {
    std::uint32_t ret = sp[0];
    std::uint32_t site = ret - 5;
    const Site *found = nullptr;
    for (const Site &s : kSites) {
        if (s.at == site) { found = &s; break; }
    }
    if (!found) {
        g_api->log("smoke_probe: unknown site=%08x ret=%08x ecx=%08x", site, ret, ecx);
        return 0;
    }
    g_api->log("smoke_probe: %s site=%08x ecx=%08x a0=%08x a1=%08x a2=%08x a3=%08x",
               found->name, site, ecx, sp[1], sp[2], sp[3], sp[4]);
    float f0, f1, f2, f3;
    std::memcpy(&f0, &sp[1], 4); std::memcpy(&f1, &sp[2], 4);
    std::memcpy(&f2, &sp[3], 4); std::memcpy(&f3, &sp[4], 4);
    g_api->log("    floats: %g %g %g %g", f0, f1, f2, f3);
    g_api->log("    stack : %08x %08x %08x %08x %08x %08x %08x %08x",
               sp[1], sp[2], sp[3], sp[4], sp[5], sp[6], sp[7], sp[8]);
    g_api->log("            %08x %08x %08x %08x %08x %08x %08x %08x",
               sp[9], sp[10], sp[11], sp[12], sp[13], sp[14], sp[15], sp[16]);
    {
        float fv[8];
        std::memcpy(fv, &sp[1], sizeof(fv));
        g_api->log("    f1..8 : %g %g %g %g %g %g %g %g",
                   fv[0], fv[1], fv[2], fv[3], fv[4], fv[5], fv[6], fv[7]);
        std::memcpy(fv, &sp[9], sizeof(fv));
        g_api->log("    f9..16: %g %g %g %g %g %g %g %g",
                   fv[0], fv[1], fv[2], fv[3], fv[4], fv[5], fv[6], fv[7]);
        log_dwords_force("s1", sp[1], 4);
        log_dwords_force("s3", sp[3], 4);
    }
    log_dwords("ecx", ecx);
    log_dwords("a0", sp[1]);
    log_dwords("a1", sp[2]);
    return static_cast<unsigned>(g_base + (found->target - 0x400000));
}

__declspec(naked) void generic_stub() {
    __asm {
        pushad
        pushfd
        mov  eax, esp
        add  eax, 36
        push ecx
        push eax
        call log_and_lookup
        add  esp, 8
        mov  dword ptr [esp + 32], eax
        popfd
        popad
        jmp  eax
    }
}

static bool patch_call(unsigned index) {
    std::uintptr_t addr = g_base + (kSites[index].at - 0x400000);
    unsigned char current[5] = {0};
    if (g_api->read_mem(addr, current, 5) != WRG_OK || current[0] != 0xE8) {
        g_api->log("smoke_probe: #%u at %08x opcode %02x, skipped", index,
                   (unsigned)addr, current[0]);
        return false;
    }
    std::int32_t rel = static_cast<std::int32_t>(
        reinterpret_cast<std::uintptr_t>(generic_stub) - (addr + 5));
    unsigned char patch[5] = {0xE8, static_cast<unsigned char>(rel),
                              static_cast<unsigned char>(rel >> 8),
                              static_cast<unsigned char>(rel >> 16),
                              static_cast<unsigned char>(rel >> 24)};
    WrgResult result = g_api->write_mem(addr, patch, 5);
    g_api->log("smoke_probe: #%u %s patch %08x -> %08x result=%d", index,
               kSites[index].name, (unsigned)addr,
               (unsigned)(std::uintptr_t)generic_stub, (int)result);
    return result == WRG_OK;
}

static void *g_target_ctor_b = nullptr;
static void *g_target_give = nullptr;
static unsigned g_saved_give_eax = 0;

static void scan_coords(const char *label, unsigned base) {
    if (base < 0x00100000) return;
    std::uint32_t words[512] = {0};
    if (g_api->read_mem(base, words, sizeof(words)) != WRG_OK) {
        g_api->log("    %s=%08x (unreadable)", label, base);
        return;
    }
    int found = 0;
    for (int i = 0; i < 512; ++i) {
        float f;
        std::memcpy(&f, &words[i], 4);
        if (f > 100000.0f && f < 2500000.0f) {
            g_api->log("    %s[%02x]=%08x %g", label, i * 4, words[i], f);
            if (++found >= 12) break;
        }
    }
}

extern "C" void dump_post_give(unsigned action, unsigned arg) {
    g_api->log("smoke_probe: POST giveOrder action=%08x arg=%08x", action, arg);
    log_dwords_force("give.action", action, 8);
    log_dwords_force("give.arg", arg, 8);
    if (arg > 0x00100000) {
        std::uint32_t head[8] = {0};
        if (g_api->read_mem(arg, head, sizeof(head)) == WRG_OK) {
            scan_coords("buf4", head[1]);
            scan_coords("bufc", head[3]);
            scan_coords("buf10", head[4]);
            scan_coords("buf18", head[6]);
            scan_coords("buf1c", head[7]);
        }
    }
}

__declspec(naked) void post_stub_give() {
    __asm {
        pushad
        pushfd
        push dword ptr [esp + 40]
        call dword ptr [g_target_give]
        add  esp, 4
        mov  dword ptr [g_saved_give_eax], eax
        push dword ptr [esp + 40]
        push dword ptr [g_saved_give_eax]
        call dump_post_give
        add  esp, 8
        popfd
        popad
        mov  eax, dword ptr [g_saved_give_eax]
        ret
    }
}

static unsigned g_saved_ecx = 0;
static unsigned g_saved_eax = 0;

extern "C" void dump_post(unsigned thisp, unsigned arg) {
    g_api->log("smoke_probe: POST shootOrderB this=%08x arg=%08x", thisp, arg);
    log_dwords_force("unit", thisp, 32);
    log_dwords_force("post.arg", arg, 8);
}

__declspec(naked) void post_stub() {
    __asm {
        pushad
        pushfd
        mov  dword ptr [g_saved_ecx], ecx
        push dword ptr [esp + 40]
        call dword ptr [g_target_ctor_b]
        add  esp, 4
        mov  dword ptr [g_saved_eax], eax
        push dword ptr [esp + 40]
        push dword ptr [g_saved_ecx]
        call dump_post
        add  esp, 8
        popfd
        popad
        mov  eax, dword ptr [g_saved_eax]
        ret
    }
}

static bool patch_site(std::uint32_t site, void *stub, const char *name) {
    std::uintptr_t addr = g_base + (site - 0x400000);
    unsigned char current[5] = {0};
    if (g_api->read_mem(addr, current, 5) != WRG_OK || current[0] != 0xE8) {
        g_api->log("smoke_probe: %s at %08x opcode %02x, skipped", name,
                   (unsigned)addr, current[0]);
        return false;
    }
    std::int32_t rel = static_cast<std::int32_t>(
        reinterpret_cast<std::uintptr_t>(stub) - (addr + 5));
    unsigned char patch[5] = {0xE8, static_cast<unsigned char>(rel),
                              static_cast<unsigned char>(rel >> 8),
                              static_cast<unsigned char>(rel >> 16),
                              static_cast<unsigned char>(rel >> 24)};
    WrgResult result = g_api->write_mem(addr, patch, 5);
    g_api->log("smoke_probe: %s patch %08x -> %08x result=%d", name,
               (unsigned)addr, (unsigned)(std::uintptr_t)stub, (int)result);
    return result == WRG_OK;
}
static void on_event(WrgEvent event, const void *data, void *user) {
    (void)data; (void)user;
    if (event != WRG_EV_GAME_LOADED) return;
    g_base = g_api->module_base("WarGame3.exe");
    g_api->log("smoke_probe: game loaded base=%08x stub=%08x", (unsigned)g_base,
               (unsigned)(std::uintptr_t)generic_stub);
    if (g_base == 0x400000) {
        for (unsigned i = 0; i < sizeof(kSites) / sizeof(kSites[0]); ++i) {
            patch_call(i);
        }
        g_target_ctor_b = reinterpret_cast<void *>(g_base + (0xCFB170 - 0x400000));
        patch_site(0xD2BEE0, reinterpret_cast<void *>(post_stub), "shootOrderB-post");
        g_target_give = reinterpret_cast<void *>(g_base + (0xB2E9F0 - 0x400000));
        patch_site(0xB2325D, reinterpret_cast<void *>(post_stub_give), "giveOrder-post");
    } else {
        g_api->log("smoke_probe: unexpected base, hooks disabled");
    }
}

extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi *api, WrgPlugin *self) {
    if (!api || !self) return -1;
    g_api = api;
    self->api_version = (WRG_API_VERSION_MAJOR << 16) | WRG_API_VERSION_MINOR;
    self->name = "smoke_self_probe";
    self->version = "1.2";
    api->log("smoke_self_probe: init 1.2 (spawn helper probe)");
    api->on_event(on_event, nullptr);
    return 0;
}










