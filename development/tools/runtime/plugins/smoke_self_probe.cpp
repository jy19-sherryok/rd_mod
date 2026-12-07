#include "wrg_patcher.h"

static const WrgApi *g_api = nullptr;

static void on_event(WrgEvent event, const void *data, void *user) {
    (void)user;
    if (event == WRG_EV_GAME_LOADED) {
        unsigned long long base =
            static_cast<unsigned long long>(g_api->module_base("WarGame3.exe"));
        g_api->log("smoke_self_probe: game loaded, WarGame3 base=0x%llx", base);
    } else {
        g_api->log("smoke_self_probe: event %d", static_cast<int>(event));
    }
}

extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi *api, WrgPlugin *self) {
    if (!api || !self) {
        return -1;
    }
    g_api = api;
    self->api_version = (WRG_API_VERSION_MAJOR << 16) | WRG_API_VERSION_MINOR;
    self->name = "smoke_self_probe";
    self->version = "0.1";
    api->log("smoke_self_probe: init (api %u.%u)", WRG_API_VERSION_MAJOR, WRG_API_VERSION_MINOR);
    api->on_event(on_event, nullptr);
    return 0;
}
