#include "ability.h"
#include "native_layout.h"
#include <cassert>
#include <iostream>

using namespace rd::smoke;

struct World : SpawnSink {
    bool success = true, terrain = true;
    unsigned count = 0;
    SpawnRequest last;
    std::vector<SpawnRequest> all;
    Ability* ability = nullptr;
    UnitSnapshot* unit = nullptr;
    Vec3 pose_position{100, 200, 30};
    Vec3 pose_forward{2, 0, 0};
    bool ground_height(double, double, double& z) override { z = 7; return terrain; }
    bool unit_pose(std::uint32_t, Vec3& position, Vec3& forward) override {
        position = pose_position; forward = pose_forward; return true;
    }
    bool spawn(const SpawnRequest& request) override {
        if (ability) assert(ability->activate(*unit, 0, *this) == Result::Busy);
        if (!success) return false;
        last = request; all.push_back(request); ++count; return true;
    }
};

int main() {
    native::CreateParams32 params{};
    params.bytes.fill(0xa5);
    native::fill_smoke_params(params, 0x12345678, {10, 20, 30});
    assert(params.bytes[0x14] == 0x78 && params.bytes[0x17] == 0x12);
    assert(params.bytes[0x34] == 1 && params.bytes[0x35] == 0xa5);
    assert(params.bytes[0x3c] == 0 && params.bytes[0x40] == 0xa5);
    native::SmokeProperties properties({10, 20, 30});
    assert(properties.values[0].tag == 1 && properties.values[1].tag == 5);
    assert(properties.values[2].tag == 0x40 && properties.values[2].scope == -1);
    Ability ability;
    Config tank;
    tank.descriptor = "Unit_Type_85_III_CHI";
    tank.smoke_descriptor = "smoke-test";
    ability.configure(tank);
    ability.begin_battle(1);
    UnitSnapshot a{{1, 10, 1}, tank.descriptor, {100, 200, 30}, {2, 0, 0}, {0, 4, 0}, true, true, true};
    World world;
    assert(ability.view(a, 0).label() == "smoke self(8/8)");
    assert(ability.activate(a, 0, world) == Result::Fired);
    assert(world.last.position.x == 100 && world.last.position.y == 220 && world.last.position.z == 7);
    assert(ability.view(a, 0).label() == "smoke self(7/8)");
    // Only one client inspects the selection between commands.
    const auto& hud=ability;
    assert(hud.view(a,9000,0).result==Result::Empty);
    assert(hud.view(a,9000,8).remaining==8);
    assert(hud.view(a,0).remaining==7 && hud.view(a,0).result==Result::CoolingDown);
    ability.sync_stock(a,8);
    assert(ability.view(a,0).remaining==8);
    assert(ability.activate(a, 4999, world) == Result::CoolingDown);
    ability.sync_stock(a,7);
    ability.sync_stock(a,9);
    assert(ability.view(a,4999).remaining==7);
    assert(ability.view(a, 4999).cooldown_left_ms == 1);
    assert(world.count == 1);
    assert(ability.activate(a, 5000, world) == Result::Fired);
    assert(ability.activate(a, 4999, world) == Result::ClockReversed);
    for (unsigned n = 2; n < 8; ++n)
        assert(ability.activate(a, n * 5000, world) == Result::Fired);
    assert(world.count == 8 && ability.view(a, 40000).remaining == 0);
    assert(ability.view(a, 40000).label() == "smoke self(0/8)");
    assert(ability.activate(a, 40000, world) == Result::Empty);
    UnitSnapshot b = a; b.key.entity = 11; b.has_turret_forward = false;
    assert(ability.activate(b, 40000, world) == Result::Fired);
    assert(world.last.position.x == 120 && world.last.position.y == 200);
    assert(ability.view(a, 40000).remaining == 0);
    assert(ability.view(b, 40000).remaining == 7);
    UnitSnapshot respawn = a; ++respawn.key.generation;
    world.success = false;
    assert(ability.activate(respawn, 40000, world) == Result::SpawnFailed);
    assert(ability.view(respawn, 40000).remaining == 8);
    world.success = true; world.terrain = false;
    assert(ability.activate(respawn, 40000, world) == Result::TerrainUnavailable);
    assert(ability.view(respawn, 40000).remaining == 8);
    world.terrain = true;
    auto enemy = respawn; enemy.locally_owned = false;
    assert(ability.activate(enemy, 40000, world) == Result::NotOwner);
    auto dead = respawn; dead.alive = false;
    assert(ability.activate(dead, 40000, world) == Result::Dead);
    auto unknown = respawn; unknown.descriptor = "unconfigured";
    assert(ability.activate(unknown, 40000, world) == Result::Unsupported);
    auto invalid = respawn; invalid.has_turret_forward = false; invalid.hull_forward = {};
    assert(ability.activate(invalid, 40000, world) == Result::InvalidPose);
    ability.end_battle();
    assert(ability.activate(respawn, 40000, world) == Result::WrongBattle);
    ability.begin_battle(2);
    assert(ability.activate(respawn, 0, world) == Result::WrongBattle);
    respawn.key.battle = 2;
    world.ability = &ability; world.unit = &respawn;
    assert(ability.activate(respawn, 0, world) == Result::Fired);
    assert(ability.view(respawn, 0).remaining == 7);
    // Different vehicle policies coexist without sharing inventory. An aerial
    // policy preserves source height and must not require ground projection.
    Ability policies;
    policies.configure(tank);
    Config aerial{"helicopter-fixture", "aerial-smoke", 2, 10000, 5,
                  Direction::Hull, Placement::SourceHeight};
    policies.configure(aerial);
    policies.begin_battle(3);
    World air;
    air.terrain = false;
    UnitSnapshot helicopter{{3, 42, 1}, aerial.descriptor, {10, 20, 100},
                            {1, 0, 0}, {}, false, true, true};
    assert(policies.activate(helicopter, 0, air) == Result::Fired);
    assert(air.last.position.x == 15 && air.last.position.z == 100);
    assert(air.last.smoke_descriptor == aerial.smoke_descriptor);
    assert(policies.view(helicopter, 0).remaining == 1);
    assert(policies.activate(helicopter, 9999, air) == Result::CoolingDown);
    assert(policies.activate(helicopter, 10000, air) == Result::Fired);
    assert(policies.activate(helicopter, 20000, air) == Result::Empty);
    // One click releases two main puffs plus four delayed side puffs (two
    // overlapping on each side); the spread is free of charge and uses the
    // activation-time pose.
    Ability spread;
    Config fan{"fan-fixture", "fan-smoke", 8, 5000, 75, Direction::Hull,
               Placement::GroundProjected, 4, 50, 50, 200, 2, 0};
    spread.configure(fan);
    spread.begin_battle(4);
    World fan_world;
    UnitSnapshot car{{4, 77, 1}, fan.descriptor, {100, 200, 30}, {2, 0, 0}, {},
                     true, true, true};
    assert(spread.view(car, 0).label() == "smoke self(8/8)");
    assert(spread.activate(car, 0, fan_world) == Result::Fired);
    assert(fan_world.count == 2);
    assert(fan_world.all[0].position.x == 175 && fan_world.all[1].position.x == 175);
    assert(fan_world.all[0].position.y == 200 && fan_world.all[1].position.z == 7);
    assert(spread.view(car, 0).label() == "smoke self(7/8)");
    assert(spread.has_pending());
    assert(spread.pump(199, fan_world) == 0 && fan_world.count == 2);
    assert(spread.pump(200, fan_world) == 4 && fan_world.count == 6);
    assert(!spread.has_pending());
    assert(fan_world.all[2].position.x == 150 && fan_world.all[2].position.y == 250);
    assert(fan_world.all[3].position.x == 150 && fan_world.all[3].position.y == 150);
    assert(fan_world.all[4].position.x == 150 && fan_world.all[4].position.y == 250);
    assert(fan_world.all[5].position.x == 150 && fan_world.all[5].position.y == 150);
    assert(spread.view(car, 200).remaining == 7);
    assert(spread.view(car, 4999).result == Result::CoolingDown);
    assert(spread.view(car, 5000).result == Result::Ready);
    // Helicopter: two charges, puffs 25 m below the airframe but never under
    // the ground beneath them; same spread geometry plus two puffs straight
    // below the airframe, spawn in the air.
    Ability heli;
    Config z9{"heli-fixture", "heli-smoke", 2, 5000, 75, Direction::Hull,
              Placement::AboveGroundClamped, 4, 50, 50, 200, 2, 25, 2};
    heli.configure(z9);
    heli.begin_battle(5);
    World heli_world;
    UnitSnapshot z9a{{5, 88, 1}, z9.descriptor, {100, 200, 100}, {2, 0, 0}, {},
                     true, true, true};
    assert(heli.view(z9a, 0).label() == "smoke self(2/2)");
    assert(heli.activate(z9a, 0, heli_world) == Result::Fired);
    assert(heli_world.count == 4);
    assert(heli_world.all[0].position.x == 175 && heli_world.all[1].position.x == 175);
    assert(heli_world.all[2].position.x == 100 && heli_world.all[3].position.x == 100);
    for (unsigned i = 0; i < 2; ++i) assert(heli_world.all[i].position.z == 75);
    assert(heli_world.all[2].position.z == 7 && heli_world.all[3].position.z == 7);
    assert(heli.pump(200, heli_world) == 4 && heli_world.count == 8);
    for (unsigned i = 4; i < 8; ++i) assert(heli_world.all[i].position.z == 75);
    assert(heli.view(z9a, 0).label() == "smoke self(1/2)");
    // Low flight: the puff clamps at the terrain instead of going underground.
    heli.begin_battle(6);
    UnitSnapshot low{{6, 89, 1}, z9.descriptor, {100, 200, 10}, {2, 0, 0}, {},
                     true, true, true};
    World low_world;
    assert(heli.activate(low, 0, low_world) == Result::Fired);
    assert(low_world.all[0].position.z == 7);
    // Warship barrage: ten one-second waves of three points, each point two
    // surface puffs plus two puffs 150 m up 0.2 s later; one charge, 15 s cd.
    Ability ship;
    Config kongo{"ship-fixture", "ship-smoke", 16, 15000, 0, Direction::Hull,
                 Placement::SourceHeight, 0, 0, 0, 0, 2, 0, 0, Pattern::Barrage,
                 10, 1000, 200, 100, 75, 2, 150, 200};
    ship.configure(kongo);
    ship.begin_battle(7);
    World sea;
    sea.pose_position = {100, 200, 7};
    sea.pose_forward = {2, 0, 0};
    UnitSnapshot kongo_unit{{7, 99, 1}, kongo.descriptor, {100, 200, 7}, {2, 0, 0}, {},
                            true, true, true};
    assert(ship.view(kongo_unit, 0).label() == "smoke self(16/16)");
    assert(ship.activate(kongo_unit, 0, sea) == Result::Fired);
    assert(sea.count == 6);
    assert(sea.all[0].position.x == 300 && sea.all[1].position.x == 300);
    assert(sea.all[2].position.y == 275 && sea.all[3].position.y == 275);
    assert(sea.all[4].position.y == 125 && sea.all[5].position.y == 125);
    // The ship moves; later waves and air copies must use the live position.
    sea.pose_position = {500, 600, 7};
    assert(ship.pump(199, sea) == 0);
    assert(ship.pump(200, sea) == 2);                 // wave 0 air copy, ahead only
    assert(sea.all[6].position.x == 700 && sea.all[6].position.y == 600);
    assert(sea.all[6].position.z == 157);
    assert(ship.pump(1000, sea) == 6);                // wave 1 surface at new pose
    assert(sea.all[8].position.x == 700 && sea.all[8].position.y == 600);
    assert(sea.all[10].position.y == 675 && sea.all[11].position.y == 675);
    assert(ship.pump(1200, sea) == 2);                // wave 1 air, ahead only
    assert(sea.all[14].position.z == 157);
    assert(ship.view(kongo_unit, 15000).result == Result::Ready);
    std::cout << "PASS: charges, cooldown, placement, identity, failure, ownership, reentry, spread, heli clamp, live barrage\n";
}
