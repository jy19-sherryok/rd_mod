#pragma once

#include "native_layout.h"
#include <cmath>

namespace rd::smoke::native {

// Calls must run in an active local battle on a native simulation callback,
// after the caller has verified the executable and callback site.
using Create = void* (__cdecl*)(CreateParams32*, PropertyList32*, void*, unsigned, unsigned);

template<class Function>
Function at(std::uintptr_t address) {
    return reinterpret_cast<Function>(address);
}

template<class T>
T field(const void* object, std::size_t offset = 0) {
    T value;
    std::memcpy(&value, static_cast<const std::uint8_t*>(object) + offset, sizeof(value));
    return value;
}

inline void* global(std::uintptr_t address) {
    return field<void*>(reinterpret_cast<const void*>(address));
}

inline bool is_local_team(const void* team) {
    void* world = global(0x201D31C);
    if (!world || !team || field<std::uintptr_t>(team) != kTeamVtable) return false;
    using IsLocal = bool (__cdecl*)(const void*);
    return at<IsLocal>(0xB3A3A0)(team);
}

inline void* find_smoke(const std::array<std::uint8_t, 16>& guid) {
    if (!global(0x203A8D0)) return nullptr;
    using Find = void* (__cdecl*)(const void*, int);
    alignas(4) const auto key = guid;
    void* descriptor = at<Find>(0xB59D70)(key.data(), 0);
    if (!descriptor || field<std::uintptr_t>(descriptor) != kSmokeDescriptorVtable
        || field<std::uint32_t>(descriptor, 0x20) != kSmokeWorld) return nullptr;
    return std::memcmp(static_cast<const std::uint8_t*>(descriptor) + 0xc, key.data(), key.size()) == 0
               ? descriptor : nullptr;
}

namespace detail {
using Free = void (__cdecl*)(int, void*);
using Destroy = void (__thiscall*)(void*);

struct NativeParams {
    CreateParams32 params{};
    NativeParams() {
        using Init = void* (__thiscall*)(CreateParams32*);
        at<Init>(kInitCreateParams)(&params);
    }
    ~NativeParams() {
        auto* bytes = params.bytes.data();
        // The two other calls in the original destructor are no-op stubs.
        at<Destroy>(0x9748A0)(bytes + 0x64);
        if (field<std::uint32_t>(bytes, 0x50)) at<Free>(0x528B40)(0, field<void*>(bytes, 0x58));
    }
};

struct NativeProperties {
    PropertyList32 list{};
    explicit NativeProperties(const Float3& position) {
        using Init = void* (__thiscall*)(PropertyList32*);
        using Vector = void (__thiscall*)(PropertyList32*, const Float3*, int);
        using Mode = void (__thiscall*)(PropertyList32*, const std::uint32_t*, int);
        at<Init>(0x597650)(&list);
        at<Vector>(0xAF41E0)(&list, &position, -1);
        const Float3 orientation{1, 0, 0};
        at<Vector>(0xAF42F0)(&list, &orientation, -1);
        const std::uint32_t mode = 2;
        at<Mode>(0xAF4580)(&list, &mode, -1);
    }
    ~NativeProperties() {
        at<Destroy>(0x9D58A0)(&list.data);
        if (list.capacity) at<Free>(0x528B40)(0, reinterpret_cast<void*>(list.data));
    }
};
}

inline bool project_ground(Float3& position) {
    if (!std::isfinite(position.x) || !std::isfinite(position.y) || !global(0x201D31C)) return false;
    using Project = void (__cdecl*)(Float3*);
    at<Project>(kProjectGround)(&position);
    return std::isfinite(position.z);
}

inline void* spawn(const void* team, const std::array<std::uint8_t, 16>& guid, const Float3& position) {
    if (!std::isfinite(position.x) || !std::isfinite(position.y) || !std::isfinite(position.z)
        || !team || field<unsigned>(team)!=kTeamVtable) return nullptr;
    void* descriptor = find_smoke(guid);
    if (!descriptor) return nullptr;
    detail::NativeProperties properties(position);
    detail::NativeParams native;
    fill_smoke_params(native.params, reinterpret_cast<std::uint32_t>(team), position);
    void* result = at<Create>(kCreateUnit)(&native.params, &properties.list, descriptor, 1, 0);
    return result && field<void*>(result, 0x28) == descriptor ? result : nullptr;
}

} // namespace rd::smoke::native
