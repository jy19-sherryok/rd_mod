#include "wrg_patcher.h"
#include <cstdint>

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
    {0xB2325D, 0xB2E9F0, "giveOrder:0xB2E9F0"},
    {0xB23268, 0xB2ED60, "launchFumigene:0xB2ED60"},
    {0xB36161, 0xB361B0, "giveOrder2:0xB361B0"},
    {0xCFAE97, 0xCFA970, "shootOrderA:0xCFA970"},
    {0xD2BEE0, 0xCFB170, "shootOrderB:0xCFB170"},
};

static const WrgApi *g_api = nullptr;
static std::uintptr_t g_base = 0;

static void log_dwords(const char *label, std::uint32_t value) {
    if (value < 0x00100000 || value >= 0x80000000) {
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
    } else {
        g_api->log("smoke_probe: unexpected base, hooks disabled");
    }
}

extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi *api, WrgPlugin *self) {
    if (!api || !self) return -1;
    g_api = api;
    self->api_version = (WRG_API_VERSION_MAJOR << 16) | WRG_API_VERSION_MINOR;
    self->name = "smoke_self_probe";
    self->version = "0.3";
    api->log("smoke_self_probe: init 0.3 (order factory probe)");
    api->on_event(on_event, nullptr);
    return 0;
}

