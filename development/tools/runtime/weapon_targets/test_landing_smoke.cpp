// Compile against the integrated weapon_targets_data.h. No game callbacks.
#ifndef RD_WEAPON_TARGETS
#define RD_WEAPON_TARGETS
#endif
#include "../smoke_self/bindings.h"
#include <cassert>
#include <iostream>

using namespace rd::smoke;
namespace wt = rd::weapon_targets::data;

struct Sea final : SpawnSink {
    std::vector<SpawnRequest> puffs;
    Vec3 position{10, 20, 2};
    Vec3 forward{1, 0, 0};
    bool ground_height(double, double, double&) override { return false; }
    bool unit_pose(std::uint32_t, Vec3& p, Vec3& f) override {
        p = position; f = forward;
        return true;
    }
    bool spawn(const SpawnRequest& puff) override {
        assert(puff.smoke_descriptor == kFleetBinding.config.smoke_descriptor);
        puffs.push_back(puff);
        return true;
    }
};

static const Binding* lookup(const wt::Guid& id) {
    std::array<std::uint8_t, 28> descriptor{};
    std::memcpy(descriptor.data() + 12, id.data(), id.size());
    return binding_for(descriptor.data());
}

int main() {
    static_assert(std::size(wt::landing_smoke) == 7);
    static_assert(wt::smoke_stock == 28 && wt::landing_smoke_capacity == 2);
    for (const auto& id : wt::landing_smoke) assert(lookup(id) == &kLandingBinding);
    for (const auto& id : wt::fleet_smoke) assert(lookup(id) == &kFleetBinding);
    assert(lookup(wt::zubr_ship) == &kLandingBinding);
    assert(kLandingBinding.smoke_guid == kFleetBinding.smoke_guid);
    assert(kFleetBinding.config.capacity == 8 && kNavalBinding.config.capacity == 16);

    Ability ability;
    for (auto* b : kBindings) ability.configure(b->config);
    ability.begin_battle(1);
    Sea sea;
    UnitSnapshot craft{{1, 101, 1}, kLandingBinding.config.descriptor,
                       sea.position, sea.forward, {}, false, true, true};
    auto other = craft;
    other.key.entity = 102;
    assert(ability.view(craft, 0).label() == "smoke self(2/2)");
    assert(ability.activate(craft, 0, sea) == Result::Fired);
    assert(sea.puffs.size() == 6 && sea.puffs.front().position.x == 210);
    sea.position = {100, 200, 9};
    sea.forward = {0, 1, 0};
    assert(ability.pump(200, sea) == 2);
    assert(sea.puffs.back().position.y == 400 && sea.puffs.back().position.z == 159);
    for (int i = 1; i < 10; ++i) {
        assert(ability.pump(i * 1000, sea) == 6);
        assert(sea.puffs.back().position.y == 300);
        assert(ability.pump(i * 1000 + 200, sea) == 2);
    }
    assert(sea.puffs.size() == 80 && !ability.has_pending());
    assert(ability.activate(craft, 14999, sea) == Result::CoolingDown);
    assert(ability.view(craft, 15000).remaining == 1);
    assert(ability.activate(craft, 15000, sea) == Result::Fired);
    assert(ability.pump(25000, sea) == 74 && sea.puffs.size() == 160);
    assert(ability.activate(craft, 30000, sea) == Result::Empty);
    assert(ability.view(other, 30000).remaining == 2);
    ability.sync_stock(craft, 1);
    assert(ability.view(craft, 30000).label() == "smoke self(1/2)");
    assert(ability.activate(craft, 30000, sea) == Result::Fired);
    std::cout << "PASS: distinct craft bindings, two charges, moving naval barrage, cooldown and resupply\n";
}
