#include "wrg_patcher.h"
#include <cstdio>
#include <cstdarg>
#include <windows.h>

static int log_count = 0;
static int event_count = 0;

static void api_log(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    std::printf("[api.log] ");
    std::vprintf(fmt, ap);
    std::printf("\n");
    va_end(ap);
    ++log_count;
}
static WrgResult api_redirect(const char *, const char *) { return WRG_OK; }
static WrgResult api_splice(const char *, uint64_t, const char *, const void *, uint32_t) { return WRG_OK; }
static WrgResult api_hook(const char *, void *, void **) { return WRG_OK; }
static WrgResult api_read(uintptr_t, void *, size_t) { return WRG_OK; }
static WrgResult api_write(uintptr_t, const void *, size_t) { return WRG_OK; }
static uintptr_t api_base(const char *) { return 0; }
static WrgResult api_event(WrgEventFn fn, void *user) {
    if (fn) {
        fn(WRG_EV_GAME_LOADED, nullptr, user);
        ++event_count;
    }
    return WRG_OK;
}
static const char *api_ver(void) { return "test-host"; }

int main(int argc, char **argv) {
    if (argc < 2) {
        std::printf("usage: host_test <plugin.dll>\n");
        return 2;
    }
    HMODULE image = LoadLibraryA(argv[1]);
    if (!image) {
        std::printf("LoadLibrary failed: %lu\n", GetLastError());
        return 1;
    }
    auto init = reinterpret_cast<int (*)(const WrgApi *, WrgPlugin *)>(
        reinterpret_cast<void *>(GetProcAddress(image, "WrgPluginInit")));
    if (!init) {
        std::printf("WrgPluginInit missing\n");
        return 1;
    }
    WrgApi api = {};
    api.api_version = (WRG_API_VERSION_MAJOR << 16) | WRG_API_VERSION_MINOR;
    api.log = api_log;
    api.redirect_pack = api_redirect;
    api.splice = api_splice;
    api.hook_import = api_hook;
    api.read_mem = api_read;
    api.write_mem = api_write;
    api.module_base = api_base;
    api.on_event = api_event;
    api.game_version = api_ver;
    WrgPlugin self = {};
    int result = init(&api, &self);
    std::printf("init result=%d name=%s version=%s api=%u\n", result,
                self.name ? self.name : "?", self.version ? self.version : "?", self.api_version);
    std::printf("log lines=%d events=%d\n", log_count, event_count);
    return result == 0 ? 0 : 1;
}
