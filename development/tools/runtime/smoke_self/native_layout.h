#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace rd::smoke::native {

// Layout evidence: native smoke-impact sequence at 0xCF9342..0xCF9471 in
// WarGame3.exe SHA-256 5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d.
// These constants are NOT a generic public SDK. Keep executable guards at the
// adapter boundary and validate the live source context before calling them.
inline constexpr std::uintptr_t kImageBase = 0x400000;
inline constexpr std::uintptr_t kProjectGround = 0xBB0C20;
inline constexpr std::uintptr_t kInitCreateParams = 0xAF57C0;
inline constexpr std::uintptr_t kCreateUnit = 0xAF9100;
inline constexpr std::uintptr_t kSmokeDescriptorVtable = 0x19A8CC8;
inline constexpr std::uintptr_t kTeamVtable = 0x1993D9C;
inline constexpr std::uint32_t kSmokeWorld = 8;
inline constexpr double kUnitsPerMetre = 520.0 / 7.0;
inline constexpr std::array<std::uint8_t, 16> kSmokeGuid{
    0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0xef, 3, 0, 0};
// 155 mm smoke entity, as produced by the Paladin's smoke shell.
inline constexpr std::array<std::uint8_t, 16> kNavalSmokeGuid{
    0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0xed, 3, 0, 0};
inline constexpr std::array<std::uint8_t, 16> kZtz100Guid{
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x96, 7, 0, 0};
// Z-9A HJ-8 (unit 20544, Unit_WZ_9_HJ8_CHI).
inline constexpr std::array<std::uint8_t, 16> kZ9aGuid{
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xf6, 8, 0, 0};
// Kongo (unit 20268); naval Smoke Self test ship.
inline constexpr std::array<std::uint8_t, 16> kKongoGuid{
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x2e, 8, 0, 0};

struct Float3 { float x, y, z; };

// Native property-list entries are 0xB4 bytes each. Property helpers at
// 0xAF41E0, 0xAF42F0, 0xAF4580 confirm tags 1, 5 and 0x40 respectively.
struct Property {
    std::uint32_t tag;
    std::int32_t scope;
    std::array<std::uint8_t, 0xac> value;
};
static_assert(sizeof(Property) == 0xb4);

struct PropertyList32 {
    std::uint32_t capacity;
    std::uint32_t flags;
    std::uint32_t data;
    std::uint32_t count;
};
static_assert(sizeof(PropertyList32) == 0x10);

struct alignas(4) CreateParams32 { std::array<std::uint8_t, 0xac> bytes; };
static_assert(sizeof(CreateParams32) == 0xac);

struct SmokeProperties {
    std::array<Property, 3> values{};
    explicit SmokeProperties(Float3 position) {
        values[0].tag = 1;
        values[1].tag = 5;
        values[2].tag = 0x40;
        for (auto& property : values) property.scope = -1;
        std::memcpy(values[0].value.data(), &position, sizeof(position));
        const Float3 orientation{1, 0, 0};
        std::memcpy(values[1].value.data(), &orientation, sizeof(orientation));
        const std::uint32_t mode = 2;
        std::memcpy(values[2].value.data(), &mode, sizeof(mode));
    }
};

// Fill only the fields written by the original smoke-impact caller, AFTER the
// native constructor has initialized all managed members. The impact's team
// pointer at +0x14 supplies the owner index and team ID to the new entity.
inline void fill_smoke_params(CreateParams32& params, std::uint32_t team,
                              Float3 position) {
    std::memcpy(params.bytes.data() + 0x14, &team, sizeof(team));
    std::memcpy(params.bytes.data() + 0x18, &position, sizeof(position));
    const Float3 direction{1, 0, 0};
    std::memcpy(params.bytes.data() + 0x24, &direction, sizeof(direction));
    const std::uint32_t one = 1, zero = 0;
    std::memcpy(params.bytes.data() + 0x30, &one, sizeof(one));
    params.bytes[0x34] = 1;
    std::memcpy(params.bytes.data() + 0x3c, &zero, sizeof(zero));
}

} // namespace rd::smoke::native
