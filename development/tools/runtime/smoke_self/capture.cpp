// Bounded development bridge at the original smoke-impact call.
// The optional offline proof invokes the factory once. Never ship either build.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdint>
#include <cstring>
#include "wrg_patcher.h"
#include "native_layout.h"
#if defined(SMOKE_CREATE_PROOF) || defined(SMOKE_UNIT_PROOF)
#include "native_spawn.h"
#endif
#ifdef SMOKE_UNIT_PROOF
#include "native_unit.h"
#endif

using namespace rd::smoke::native;
namespace {
using Create = void* (__cdecl*)(void*, void*, void*, unsigned, unsigned);
Create original = nullptr;
const WrgApi* patcher = nullptr;
HANDLE output = INVALID_HANDLE_VALUE;
volatile LONG count = 0;
struct Record {
    std::uint32_t magic = 0x534d4b31, size = sizeof(Record), sequence = 0;
    std::uint32_t thread = 0, team = 0, descriptor = 0, result = 0;
    std::uint32_t team_bytes = 0, descriptor_bytes = 0, result_bytes = 0;
    std::uint8_t params[0xac]{}, properties[0x10]{};
    std::uint8_t team_data[0x200]{}, descriptor_data[0x60]{}, result_data[0x80]{};
};
bool copy(const void* src, void* dest, SIZE_T n) {
    SIZE_T got = 0;
    return ReadProcessMemory(GetCurrentProcess(), src, dest, n, &got) && got == n;
}
#ifdef SMOKE_UNIT_PROOF
void __cdecl observe_order(unsigned order, PropertyList32* selection, unsigned queued) {
    using Order = void (__cdecl*)(unsigned, PropertyList32*, unsigned);
    at<Order>(0xCFE1D0)(order, selection, queued);
    static unsigned records = 0;
    if (records >= 8 || !selection || selection->count > 256) return;
    ++records;
    patcher->log("smoke unit proof: thread=%lu order=%u selected=%u", GetCurrentThreadId(), order, selection->count);
    for (unsigned i = 0; i < selection->count; ++i) {
        const auto id = reinterpret_cast<const unsigned*>(selection->data)[i];
        UnitPose pose;
        if (!resolve_ui_unit(id, pose)) {
            patcher->log("smoke unit proof: ui=%08x unresolved", id);
            continue;
        }
        const bool supported = is_ztz100(pose);
        patcher->log("smoke unit proof: ui=%08x entity=%08x unit=%p descriptor=%p team=%p ztz100=%d pos=(%.2f,%.2f,%.2f) forward=(%.4f,%.4f,%.4f)",
                     id, pose.entity, pose.unit, pose.descriptor, pose.team, supported,
                     pose.position.x, pose.position.y, pose.position.z,
                     pose.hull_forward.x, pose.hull_forward.y, pose.hull_forward.z);
        static bool attempted = false;
        if (supported && order == 0 && !attempted) {
            attempted = true;
            Float3 position = forward_point(pose, 20);
            void* result = project_ground(position) ? spawn(pose.team, kSmokeGuid, position) : nullptr;
            patcher->log("smoke unit proof: direct20 result=%p pos=(%.2f,%.2f,%.2f)",
                         result, position.x, position.y, position.z);
        }
    }
}
#endif
#ifdef SMOKE_CREATE_PROOF
// Explicit offline-only proof build. Use one locally owned 155 mm impact to
// supply a known simulation callback and place a separate 60 mm cloud nearby.
void prove_creation(const Record& record) {
    constexpr std::array<std::uint8_t, 16> control_guid{
        0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0xed, 3, 0, 0};
    if (!record.result || !record.team_bytes || !record.descriptor_bytes
        || std::memcmp(record.descriptor_data + 0xc, control_guid.data(), control_guid.size())) return;
    const auto* team = reinterpret_cast<void*>(record.team);
    if (!is_local_team(team)) return;
    static volatile LONG proof_attempted = 0;
    if (InterlockedExchange(&proof_attempted, 1)) return;
    Float3 position = field<Float3>(record.params, 0x18);
    position.x += static_cast<float>(165 * kUnitsPerMetre);
    const bool grounded = project_ground(position);
    void* descriptor = find_smoke(kSmokeGuid);
    void* result = grounded && descriptor ? spawn(team, kSmokeGuid, position) : nullptr;
    patcher->log("smoke creation proof: team=%p smoke60=%p result=%p XY Z=(%.1f,%.1f,%.1f)",
                 team, descriptor, result, position.x, position.y, position.z);
}
#endif
void* __cdecl observe(void* params, void* props, void* descriptor,
                      unsigned a, unsigned b) {
    // Exact cdecl wrapper: compiler preserves nonvolatile registers and stack.
    // Original always runs, irrespective of observational failures.
    void* result = original(params, props, descriptor, a, b);
    LONG previous = InterlockedCompareExchange(&count, 0, 0);
    for (;;) {
        if (previous >= 8 || output == INVALID_HANDLE_VALUE) return result;
        const LONG seen = InterlockedCompareExchange(&count, previous + 1, previous);
        if (seen == previous) break;
        previous = seen;
    }
    const LONG seq = previous + 1;
    Record r;
    r.sequence = static_cast<unsigned>(seq);
    r.thread = GetCurrentThreadId();
    r.descriptor = reinterpret_cast<unsigned>(descriptor);
    r.result = reinterpret_cast<unsigned>(result);
    if (copy(params, r.params, sizeof(r.params))) {
        std::memcpy(&r.team, r.params + 0x14, 4);
        if (copy(reinterpret_cast<void*>(r.team), r.team_data, sizeof(r.team_data)))
            r.team_bytes = sizeof(r.team_data);
    }
    copy(props, r.properties, sizeof(r.properties));
    if (copy(descriptor, r.descriptor_data, sizeof(r.descriptor_data)))
        r.descriptor_bytes = sizeof(r.descriptor_data);
    if (copy(result, r.result_data, sizeof(r.result_data)))
        r.result_bytes = sizeof(r.result_data);
    // At most 8 fixed-size writes in the entire process, no formatted logging.
    DWORD written = 0;
    WriteFile(output, &r, sizeof(r), &written, nullptr);
#ifdef SMOKE_CREATE_PROOF
    prove_creation(r);
#endif
    return result;
}
int install(const WrgApi* api) {
    auto base = api->module_base("WarGame3.exe");
    if (base != kImageBase) return WRG_ERR_VERSION;
    IMAGE_DOS_HEADER dos{};
    IMAGE_NT_HEADERS32 nt{};
    if (!copy(reinterpret_cast<void*>(base), &dos, sizeof(dos)) || dos.e_magic != IMAGE_DOS_SIGNATURE ||
        !copy(reinterpret_cast<void*>(base + dos.e_lfanew), &nt, sizeof(nt)) ||
        nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.TimeDateStamp != 1725971169 ||
        nt.OptionalHeader.SizeOfImage != 0x1e68000) return WRG_ERR_VERSION;
    constexpr unsigned at = 0xcf946c;
    std::uint8_t expected[5]{0xe8, 0x8f, 0xfc, 0xdf, 0xff}, actual[5]{};
    if (!copy(reinterpret_cast<void*>(at), actual, 5) || std::memcmp(actual, expected, 5))
        return WRG_ERR_VERSION;
#ifdef SMOKE_UNIT_PROOF
    constexpr unsigned order_site = 0x1359d1f;
    constexpr std::uint8_t order_expected[5]{0xe8, 0xac, 0x44, 0x9a, 0xff};
    if (!copy(reinterpret_cast<void*>(order_site), actual, 5) || std::memcmp(actual, order_expected, 5))
        return WRG_ERR_VERSION;
#endif
    wchar_t path[MAX_PATH]{};
    const DWORD path_length = GetModuleFileNameW(nullptr, path, MAX_PATH);
    if (!path_length || path_length >= MAX_PATH) return WRG_ERR_RANGE;
    wchar_t* slash = wcsrchr(path, L'\\');
    if (!slash) return WRG_ERR;
    if (wcscpy_s(slash + 1, MAX_PATH - (slash + 1 - path), L"smoke-self-capture.bin"))
        return WRG_ERR_RANGE;
    // Never overwrite previous evidence. Remove/rename it explicitly before a new session.
    output = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_NEW, 0, nullptr);
    if (output == INVALID_HANDLE_VALUE) {
        api->log("smoke capture: cannot open capture file (Win32 %lu)", GetLastError());
        return WRG_ERR;
    }
    original = reinterpret_cast<Create>(kCreateUnit);
    std::uint8_t patch[5]{0xe8};
    const auto displacement = reinterpret_cast<unsigned>(&observe) - at - 5;
    std::memcpy(patch + 1, &displacement, 4);
    const auto result = api->write_mem(at, patch, sizeof(patch));
    if (result != WRG_OK) {
        api->log("smoke capture: cannot redirect call (%d, Win32 %lu)",
                 static_cast<int>(result), GetLastError());
        CloseHandle(output);
        output = INVALID_HANDLE_VALUE;
        return result;
    }
    FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(at), sizeof(patch));
#ifdef SMOKE_UNIT_PROOF
    const auto order_displacement = reinterpret_cast<unsigned>(&observe_order) - order_site - 5;
    std::memcpy(patch + 1, &order_displacement, 4);
    const auto order_result = api->write_mem(order_site, patch, sizeof(patch));
    if (order_result != WRG_OK) {
        api->write_mem(at, expected, sizeof(expected));
        FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(at), sizeof(expected));
        return order_result;
    }
    FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(order_site), sizeof(patch));
#endif
    return WRG_OK;
}

void on_event(WrgEvent event, const void*, void*) {
    if (event != WRG_EV_GAME_LOADED) return;
    const int result = install(patcher);
    patcher->log("smoke capture: verified call site 0xCF946C, install result=%d; max 8 records", result);
}
}

extern "C" __declspec(dllexport) int WrgPluginInit(const WrgApi* api, WrgPlugin* self) {
    if (!api || !self || api->api_version != 0x10000) return WRG_ERR_VERSION;
    patcher = api;
    const auto result = api->on_event(on_event, nullptr);
    if (result != WRG_OK) return result;
    self->api_version = 0x10000;
#ifdef SMOKE_UNIT_PROOF
    self->name = "Smoke selected-unit proof (offline development only)";
    self->version = "0.3.0-unit-proof";
#elif defined(SMOKE_CREATE_PROOF)
    self->name = "Smoke native creation proof (offline development only)";
    self->version = "0.2.0-proof";
#else
    self->name = "Smoke native call capture (development only)";
    self->version = "0.1.2";
#endif
    return WRG_OK;
}
