#include "wrg_patcher.h"
#include <cstdint>

static const WrgApi *g_api = nullptr;
static std::uintptr_t g_base = 0;
static void *g_target_a = nullptr;
static void *g_target_b = nullptr;

static const char tagA[] = "site_A(0xB23268->0xB2ED60)";
static const char tagB[] = "site_B(0x1309167->0xB36490)";

extern "C" void log_args(const char *tag, unsigned ecx, const unsigned *args) {
    g_api->log("smoke_probe: %s ecx=%08x a0=%08x a1=%08x a2=%08x a3=%08x", tag, ecx,
               args[0], args[1], args[2], args[3]);
}

__declspec(naked) void stub_a() {
    __asm {
        pushad
        pushfd
        mov  eax, esp
        add  eax, 36
        add  eax, 4
        push eax
        push ecx
        push offset tagA
        call log_args
        add  esp, 12
        popfd
        popad
        jmp  dword ptr [g_target_a]
    }
}

__declspec(naked) void stub_b() {
    __asm {
        pushad
        pushfd
        mov  eax, esp
        add  eax, 36
        add  eax, 4
        push eax
        push ecx
        push offset tagB
        call log_args
        add  esp, 12
        popfd
        popad
        jmp  dword ptr [g_target_b]
    }
}

static bool patch_call(std::uintptr_t site, void *stub, const char *name) {
    std::uintptr_t addr = g_base + (site - 0x400000);
    unsigned char current[5] = {0};
    if (g_api->read_mem(addr, current, 5) != WRG_OK) {
        g_api->log("smoke_probe: %s read failed", name);
        return false;
    }
    if (current[0] != 0xE8) {
        g_api->log("smoke_probe: %s is not a call (opcode 0x%02x)", name, current[0]);
        return false;
    }
    std::int32_t rel = static_cast<std::int32_t>(
        reinterpret_cast<std::uintptr_t>(stub) - (addr + 5));
    unsigned char patch[5] = {0xE8, static_cast<unsigned char>(rel),
                              static_cast<unsigned char>(rel >> 8),
                              static_cast<unsigned char>(rel >> 16),
                              static_cast<unsigned char>(rel >> 24)};
    WrgResult result = g_api->write_mem(addr, patch, 5);
    g_api->log("smoke_probe: %s patch at %08x -> %08x result=%d", name,
               static_cast<unsigned>(addr), static_cast<unsigned>(
                   reinterpret_cast<std::uintptr_t>(stub)), static_cast<int>(result));
    return result == WRG_OK;
}

static void on_event(WrgEvent event, const void *data, void *user) {
    (void)data;
    (void)user;
    if (event != WRG_EV_GAME_LOADED) {
        return;
    }
    g_base = g_api->module_base("WarGame3.exe");
    g_target_a = reinterpret_cast<void *>(g_base + (0xB2ED60 - 0x400000));
    g_target_b = reinterpret_cast<void *>(g_base + (0xB36490 - 0x400000));
    g_api->log("smoke_probe: game loaded base=%08x targets %08x %08x",
               static_cast<unsigned>(g_base),
               static_cast<unsigned>(reinterpret_cast<std::uintptr_t>(g_target_a)),
               static_cast<unsigned>(reinterpret_cast<std::uintptr_t>(g_target_b)));
    patch_call(0xB23268, reinterpret_cast<void *>(stub_a), tagA);
    patch_call(0x1309167, reinterpret_cast<void *>(stub_b), tagB);
}

extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi *api, WrgPlugin *self) {
    if (!api || !self) {
        return -1;
    }
    g_api = api;
    self->api_version = (WRG_API_VERSION_MAJOR << 16) | WRG_API_VERSION_MINOR;
    self->name = "smoke_self_probe";
    self->version = "0.2";
    api->log("smoke_self_probe: init 0.2 (call-site arg logging)");
    api->on_event(on_event, nullptr);
    return 0;
}

