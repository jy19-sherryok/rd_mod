#include "controller.h"
#include "render_interpolation.h"
#include "motion.h"
#include "profile.h"
#include "inventory_display.h"
#include <cassert>
#include <functional>
#include <iostream>
#include <set>

using namespace rd::fpv;
namespace {
void test_contact() {
    CollisionReservation r;
    assert(!r.released(1,0,false) && !r.released(9,0,false));
    assert(!r.released(10,1,false) && !r.released(11,0,false));
    assert(!r.released(12,0,true) && !r.released(30,0,true));
    assert(!r.released(31,0,false) && !r.released(33,0,false));
    assert(r.released(34,0,false) && !r.released(45,0,false));
    assert(!r.released(47,1,false) && !r.released(48,0,false));
    assert(!r.released(49,1,false) && !r.released(53,1,false));
    struct P {float x,y,z;};
    std::array<std::uint8_t,0x68> shot{};
    shot[4]=91;
    const P acquired{100,500,7},moved{110,504,6};
    const std::array<P,3> path{{{30,11,50},{101,500,7},{98,501,8}}};
    std::memcpy(shot.data()+0x14,path.data(),sizeof(path));
    const auto miss=shot;
    assert(!follow_direct_hit(shot,91,false,acquired,moved) && shot==miss);
    shot[0x64]=7;
    const auto hit=shot;
    assert(!follow_direct_hit(shot,91,true,acquired,moved) && shot==hit);
    assert(!follow_direct_hit(shot,92,false,acquired,moved) && shot==hit);
    assert(!follow_direct_hit(shot,91,false,acquired,acquired) && shot==hit);
    assert(follow_direct_hit(shot,91,false,acquired,moved));
    P contact{};
    std::memcpy(&contact,shot.data()+0x2c,sizeof(contact));
    assert(contact.x==108 && contact.y==505 && contact.z==7);
    std::memcpy(shot.data()+0x14,path.data(),sizeof(path));
    assert(shot==hit);
}
void test_inventory_display() {
    InventoryDisplay empty;
    assert(empty.label()=="drone(0/0)");
    for(unsigned rounds=0;rounds<=5;++rounds) {
        InventoryDisplay display;display.include(rounds,5);
        assert(display.label()=="drone("+std::to_string(rounds)+"/5)");
    }
    InventoryDisplay mixed; mixed.include(5,5);mixed.include(3,5);
    assert(mixed.label()=="drone(3/5)");
    mixed.include(0,5);assert(mixed.label()=="drone(0/5)");
    InventoryDisplay old;old.include(2,2);assert(old.label()=="drone(2/2)");
    InventoryDisplay other;other.include(8,8);assert(other.label()=="drone(8/8)");
}
void test_native_motion() {
    Vec3 position{0,0,80},velocity{},goal{60000,0,0};
    const double speed=helicopter_speed(200);
    assert(speed==10400); // Same budget as the installed native Maxspeed.
    for (int tick=0;tick<5;++tick) {
        const auto before=position;
        assert(advance_motion(position,velocity,goal,speed,.2));
        assert(std::abs(distance(before,position)-2080)<1e-8);
        assert(position.x>before.x && position.z<before.z);
    }
    const auto braking_start=position;
    const auto direction=velocity;
    for (int tick=0;tick<5;++tick) {
        const double before=std::hypot(std::hypot(velocity.x,velocity.y),velocity.z);
        assert(brake_motion(position,velocity,10400,.2));
        const double after=std::hypot(std::hypot(velocity.x,velocity.y),velocity.z);
        assert(after<=before);
    }
    assert(distance(braking_start,position)>5199.99 && distance(braking_start,position)<5200.01);
    assert(std::hypot(std::hypot(velocity.x,velocity.y),velocity.z)<1e-8);
    const auto stopped=position;
    brake_motion(position,velocity,10400,10);
    assert(distance(position,stopped)<1e-8); // No reverse creep or pause aging.
    assert(advance_motion(position,velocity,goal,speed,.2));
    assert(distance(position,stopped)<=2080.0001); // Resume from the actual stop pose.
    advance_motion(position,velocity,goal,speed,100);
    assert(distance(position,goal)<1e-8); // Contact clamps, never overshoots and snaps back.
    assert(!advance_motion(position,velocity,goal,speed,0));
    assert(!brake_motion(position,velocity,0,.2));
    assert(direction.x>0 && direction.z<0);
}
void test_render_endpoints() {
    RenderEndpoints line;
    line.sample({0,0,0},{0,0,80},10,1000);
    assert(line.to(1000).z==80);
    line.sample({20,0,0},{200,0,40},11,1200);
    assert(line.to(1200).x==0); // Retargeting never jumps at a simulation tick.
    assert(line.to(1250).x==50 && line.to(1250).z==70);
    assert(line.from(1300).x==10 && line.to(1300).x==100);
    line.sample({20,0,0},{200,0,40},11,1300); // Repeated render frames cannot restart interpolation.
    assert(line.to(1350).x==150 && line.to(1400).x==200);
    assert(line.to(9000).x==200); // Pause/stale snapshots never extrapolate.
    line.sample({20,0,0},{400,0,0},12,3200); // Very Slow: two-second observed interval.
    assert(line.to(4200).x==300 && line.to(4200).z==20);
    assert(line.to(5200).x==400);
    line.sample({1,2,3},{4,5,6},1,5300); // Battle/tick reset has no old path leakage.
    assert(line.to(5300).x==4 && line.from(5300).x==1);
    line.sample({1,2,3},{5,5,6},2,5300); // Same wall timestamp is bounded, no divide by zero.
    assert(line.to(5301).x==5);
}
EntityKey key(unsigned id, unsigned generation = 1, unsigned battle = 1) { return {battle, id, generation}; }
struct FakeEngine final : Engine {
    std::map<EntityKey, Unit> units;
    std::map<EntityKey, int> ammo;
    std::set<EntityKey> consumed;
    std::optional<EntityKey> acquired;
    std::function<void()> during_spawn;
    bool spawn_ok = true, move_ok = true, impact_ok = true, remove_ok = true, consume_ok = true;
    double overshoot_x = 0;
    unsigned spawns = 0, hits = 0, removals = 0, consumes = 0, rolls = 0;
    bool roll_result = true;
    ArmorFace last_face = ArmorFace::Native;
    Warhead last_warhead = Warhead::HE5;
    EntityKey last_drone{};
    FakeEngine() { hunter(key(1)); }
    void hunter(EntityKey id) {
        units[id] = {id, {10, 20, 7}, 1, true, true, true, true, false}; ammo[id] = 2;
    }
    EntityKey target(bool armored, Vec3 position = {20, 20, 0}) {
        const auto id = key(500);
        units[id] = {id, position, 2, true, false, false, true, armored};
        return id;
    }
    std::optional<Unit> resolve(EntityKey id) override {
        const auto it = units.find(id);
        return it == units.end() ? std::nullopt : std::optional<Unit>(it->second);
    }
    std::optional<Unit> spawn_and_consume(const Unit& source, Vec3 position) override {
        if (during_spawn) during_spawn();
        if (!spawn_ok || !consume_ok) return std::nullopt;
        --ammo.at(source.key); ++consumes;
        ++spawns;
        last_drone = key(100+spawns);
        units[last_drone] = {last_drone, position, source.team, true, true, false, true, false};
        return units[last_drone];
    }
    std::optional<Unit> acquire(const Unit&, double) override {
        return acquired ? resolve(*acquired) : std::nullopt;
    }
    std::optional<Vec3> move(EntityKey id, Vec3 position) override {
        if (!move_ok) return std::nullopt;
        position.x += overshoot_x;
        units.at(id).position = position;
        return position;
    }
    bool impact(EntityKey drone, EntityKey target_id, Impact impact) override {
        if (!impact_ok) return false;
        assert(units.at(drone).alive && units.at(target_id).alive);
        if (impact.hit) ++hits; last_warhead = impact.warhead; last_face = impact.face;
        units.at(drone).alive = false;
        return true;
    }
    bool remove(EntityKey id, End) override {
        if (!remove_ok) return false;
        ++removals; units.at(id).alive = false; return true;
    }
    bool roll_hit(EntityKey, double probability) override {
        assert(probability == 0.5); ++rolls; return roll_result;
    }

};
EntityKey launch(Controller& c, FakeEngine& e, EntityKey source = key(1), std::uint64_t now_ms = 0) {
    assert(c.launch(source, now_ms, e) == Result::Launched);
    return e.last_drone;
}
Config instant_config() { Config cfg; cfg.launch_seconds=0; return cfg; }
void test_inventory() {
    Controller c(instant_config()); FakeEngine e;
    assert(c.launch(key(1), 0, e) == Result::NoBattle);
    c.begin_battle(1);
    e.spawn_ok = false;
    assert(c.launch(key(1), 0, e) == Result::SpawnFailed);
    assert(c.view(key(1)).available == 2 && e.ammo.at(key(1)) == 2);
    e.spawn_ok = true;
    e.consume_ok = false;
    assert(c.launch(key(1),0,e)==Result::SpawnFailed && e.ammo.at(key(1))==2);
    e.consume_ok = true;
    const auto a = launch(c,e);
    assert(c.view(key(1)).remaining==1 && c.view(key(1)).airborne==1);
    assert(c.view(key(1)).available==0 && e.ammo.at(key(1))==1);
    assert(c.launch(key(1),0,e)==Result::Busy);
    e.units.at(a).alive=false; c.pump(200,e); c.pump(200,e);
    assert(e.ammo.at(key(1))==1 && e.consumes==1 && c.view(key(1)).available==1);
    const auto b=launch(c,e,key(1),200);
    assert(e.ammo.at(key(1))==0 && e.consumes==2);
    e.units.at(b).alive=false; c.pump(400,e);
    assert(c.launch(key(1),400,e)==Result::Empty && !c.has_flights());
}
void test_spawn_and_orders() {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e);
    assert(distance(e.units.at(a).position, {10,20,87}) == 0);
    assert(c.view(key(1)).label() == "drone(1/2)");
    for (auto order : {Order::Land, Order::Ascend, Order::Descend})
        assert(c.order(a, order, {}, {}, e) == Result::InvalidOrder);
    assert(c.order(a, Order::Move, {1010,20,-9999}, {},e) == Result::Accepted);
    c.pump(3600,e);
    assert(std::abs(e.units.at(a).position.x-210) < 1e-6);
    assert(e.units.at(a).position.z == 87 && e.hits == 0);
    assert(!c.pump(3599,e)); // Paused/reversed clocks do not run a second simulation.
    c.order(a, Order::Stop, {}, {},e); c.pump(7200,e);
    assert(std::abs(e.units.at(a).position.x-210) < 1e-6);
}
void test_invalid_source_and_reentry() {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    e.units.at(key(1)).local = false;
    assert(c.launch(key(1), 0,e) == Result::InvalidSource);
    e.units.at(key(1)).local = true;
    e.units.at(key(1)).hunter = false;
    assert(c.launch(key(1), 0,e) == Result::InvalidSource);
    e.units.at(key(1)).hunter = true;
    e.units.at(key(1)).position.x = std::nan("");
    assert(c.launch(key(1), 0,e) == Result::InvalidPose);
    e.units.at(key(1)).position.x = 10;
    e.during_spawn = [&] { assert(c.launch(key(1), 0,e) == Result::Busy); };
    launch(c,e); assert(e.spawns == 1);
}
void test_impact(bool armored, Config::Terminal terminal) {
    Config cfg=instant_config(); cfg.terminal = terminal;
    Controller c(cfg); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e);
    const auto target = e.target(armored);
    assert(c.order(a, Order::AttackTarget, {}, target,e) == Result::Accepted);
    e.impact_ok = false;
    c.pump(10000,e);
    assert(e.hits == 0 && e.ammo.at(key(1)) == 1);
    e.impact_ok = true;
    c.pump(10200,e); c.pump(10400,e);
    assert(e.hits == 1 && e.ammo.at(key(1)) == 1 && e.consumes == 1);
    assert(e.last_warhead == (armored ? Warhead::HEAT10 : Warhead::HE5));
    assert(e.last_face == (armored ? ArmorFace::Top : ArmorFace::Native) && e.rolls==1);
    assert(!e.units.at(a).alive && !c.has_flights());
}
void test_target_visibility_and_move() {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e); const auto target = e.target(false);
    e.units.at(target).team = 1;
    assert(c.order(a, Order::AttackTarget, {}, target,e) == Result::InvalidOrder);
    e.units.at(target).team = 2; e.units.at(target).visible = false;
    assert(c.order(a, Order::AttackTarget, {}, target,e) == Result::InvalidOrder);
    e.units.at(target).visible = true;
    assert(c.order(a, Order::AttackTarget, {}, target,e) == Result::Accepted);
    e.units.at(target).visible = false; c.pump(200,e);
    assert(e.hits == 0 && distance(e.units.at(a).position,{10,20,87}) == 0);
    e.units.at(target).visible = true; e.acquired = target;
    c.order(a, Order::Move, {20,20,0}, {},e); c.pump(10000,e);
    assert(e.hits == 0); // Ordinary movement does not enable automatic attacks.
    c.order(a, Order::AttackMove, {100,20,0}, {},e); c.pump(20000,e);
    assert(e.hits == 1);
}
void test_range_and_failures() {
    Config cfg=instant_config(); cfg.range_m = 100;
    Controller c(cfg); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e);
    c.order(a, Order::Move, {1010,20,0}, {},e);
    e.move_ok = false; c.pump(200,e);
    assert(e.removals == 0 && e.ammo.at(key(1)) == 1);
    e.move_ok = true; e.remove_ok = false; c.pump(2000,e);
    assert(e.units.at(a).position.x==10 && e.ammo.at(key(1)) == 1);
    e.remove_ok = true; c.pump(2200,e); c.pump(2400,e);
    assert(e.removals == 1 && e.consumes == 1 && e.ammo.at(key(1)) == 1);
}
void test_identity_and_battle() {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e);
    e.units.at(key(1)).alive = false;
    e.hunter(key(1,2));
    e.units.at(a).alive = false; c.pump(200,e);
    assert(e.ammo.at(key(1,2)) == 2);
    assert(c.view(key(1,2)).available == 2);
    const auto b = launch(c,e,key(1,2),200);
    e.units.at(b).alive = false; e.consume_ok = false; c.pump(200,e);
    const auto before = e.consumes;
    c.begin_battle(2); e.consume_ok = true; c.pump(200,e);
    assert(e.consumes == before && !c.has_flights());
    assert(c.view(key(1)).available == 0 && c.view(key(1,1,2)).available == 2);
}
void test_swept_collision() {
    Config cfg=instant_config(); cfg.terminal = Config::Terminal::FixedHeight;
    Controller c(cfg); FakeEngine e; c.begin_battle(1);
    const auto a = launch(c,e); const auto target = e.target(false,{60,20,0});
    c.order(a,Order::AttackTarget,{},target,e);
    e.overshoot_x = 50;
    c.pump(3600,e);
    assert(e.units.at(a).position.x == 110);
    assert(e.hits == 1 && e.consumes == 1); // End point misses; swept path crosses the target.
    assert(!c.has_flights());
}
void test_mobile_operator(bool vehicle) {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    auto& source=e.units.at(key(1));
    source.moving=true;
    source.vehicle=vehicle;
    source.panicked=true;
    assert(c.launch(key(1),0,e)==Result::InvalidSource);
    source.panicked=false;
    const auto drone=launch(c,e);
    assert(c.order(drone,Order::Move,{100,20,87},{},e)==Result::Accepted);
    source.position.x-=2;
    c.pump(200,e);
    const auto here=e.units.at(drone).position;
    assert(here.x>10);
    source.panicked=true;
    c.pump(400,e);
    assert(distance(here,e.units.at(drone).position)==0);
    assert(c.order(drone,Order::Move,{120,20,87},{},e)==Result::InvalidOrder);
}
void test_link_loss_and_miss() {
    for (unsigned reason=0; reason<4; ++reason) {
        Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
        const auto d=launch(c,e);
        if (reason==0) e.units.at(key(1)).moving=true;
        if (reason==1) e.units.at(key(1)).panicked=true;
        if (reason==2) e.units.at(key(1)).position.x+=0.1;
        if (reason==3) e.units.at(key(1)).alive=false;
        const auto before=e.units.at(d).position;
        c.pump(200,e); c.pump(400,e);
        if (reason==3) {
            assert(e.removals==1 && !e.units.at(d).alive);
        } else {
            assert(e.removals==0 && e.units.at(d).alive && distance(before,e.units.at(d).position)==0);
            if (reason==1) assert(c.order(d,Order::Move,{100,20,87},{},e)==Result::InvalidOrder);
            e.units.at(key(1)).moving=false; e.units.at(key(1)).panicked=false;
            assert(c.order(d,Order::Move,{100,20,87},{},e)==Result::Accepted);
            c.pump(600,e);
            assert(distance(before,e.units.at(d).position)>0);
        }
        assert(e.ammo.at(key(1))==1 && e.consumes==1);
    }
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    const auto d=launch(c,e); const auto t=e.target(true);
    e.roll_result=false; c.order(d,Order::AttackTarget,{},t,e);
    c.pump(10000,e); c.pump(10200,e);
    assert(e.hits==0 && e.rolls==1 && !e.units.at(d).alive && e.ammo.at(key(1))==1);
    assert(link_visible(true,false) && link_visible(false,true) && !link_visible(false,false));
}
void test_hover_endurance() {
    Controller c(instant_config()); FakeEngine e; c.begin_battle(1);
    const auto d=launch(c,e,key(1),400);
    c.pump(3600399,e);
    assert(e.units.at(d).alive && e.removals==0);
    // Pausing at the same simulation time consumes no additional endurance.
    c.pump(3600399,e);
    assert(e.units.at(d).alive);
    e.remove_ok=false; c.pump(3600400,e);
    assert(e.units.at(d).alive && c.view(key(1)).available==0);
    e.remove_ok=true; c.pump(3600600,e); c.pump(3600800,e);
    assert(!e.units.at(d).alive && e.removals==1 && e.consumes==1);
    assert(c.view(key(1)).available==1);
}
void test_locked_ascent() {
    LaunchPhase profile;
    assert(profile.height_fraction()==0 && profile.vertical_speed(55)==0);
    profile.advance(.5);
    assert(profile.height_fraction()==.5 && profile.vertical_speed(55)==110);
    // With h=55 and T=1, acceleration is 220 and peak speed is 110 m/s.
    // The triangular velocity area is .5 * 1 * 110 = 55 metres.
    profile.advance(.5);
    assert(profile.height_fraction()==1 && profile.vertical_speed(55)==0);
    Controller c; FakeEngine e; c.begin_battle(1);
    const auto drone=launch(c,e);
    assert(distance(e.units.at(drone).position,{10,20,32})==0);
    assert(e.ammo.at(key(1))==1 && c.view(key(1)).available==0);
    const auto target=e.target(false);
    for (auto order:{Order::Move,Order::Stop,Order::AttackMove,Order::AttackTarget})
        assert(c.order(drone,order,{100,20,0},target,e)==Result::InvalidOrder);
    c.pump(200,e);
    assert(std::abs(e.units.at(drone).position.z-36.4)<1e-6 && e.hits==0);
    c.pump(200,e); // Paused simulation must not advance the climb.
    assert(std::abs(e.units.at(drone).position.z-36.4)<1e-6);
    e.units.at(key(1)).moving=true; c.pump(600,e);
    assert(std::abs(e.units.at(drone).position.z-69.4)<1e-6);
    e.units.at(key(1)).panicked=true; c.pump(800,e);
    assert(std::abs(e.units.at(drone).position.z-69.4)<1e-6);
    e.units.at(key(1)).panicked=false; c.pump(1200,e);
    assert(distance(e.units.at(drone).position,{10,20,87})<1e-6);
    c.pump(1600,e); // Climb-time input was rejected, never queued.
    assert(distance(e.units.at(drone).position,{10,20,87})<1e-6);
    assert(c.order(drone,Order::Move,{100,20,0},{},e)==Result::Accepted);
    c.pump(1800,e);
    assert(e.units.at(drone).position.x>10 && e.units.at(drone).position.z==87);
    assert(e.consumes==1 && e.rolls==0 && e.hits==0);
}

}
int main() {
    test_contact();
    const LinkScene active{1,2,3};
    assert(active.matches({1,2,3}));
    assert(!active.matches({0,2,3}) && !active.matches({4,2,3}));
    assert(!active.matches({1,0,3}) && !active.matches({1,4,3}));
    assert(!active.matches({1,2,0}) && !active.matches({1,2,4}));
    assert(!LinkScene{}.matches({}));
    assert(path_color(0xff141ebeu)==0xffbe1e14u);
    for (unsigned side=0;side<=4;++side) {
        assert(impact_side(true,side)==4);
        assert(impact_side(false,side)==side);
    }
    assert(helicopter_speed(cruise_speed(true))==7800 && endurance(true)==2400);
    assert(helicopter_speed(cruise_speed(false))==10400 && endurance(false)==1800);
    test_inventory_display();
    test_inventory(); test_spawn_and_orders(); test_invalid_source_and_reentry();
    for (bool armored : {false,true})
        for (auto terminal : {Config::Terminal::FixedHeight,Config::Terminal::Dive}) test_impact(armored,terminal);
    test_target_visibility_and_move(); test_range_and_failures(); test_identity_and_battle();
    test_mobile_operator(false); test_mobile_operator(true);
    test_swept_collision(); test_link_loss_and_miss(); test_hover_endurance(); test_locked_ascent(); test_render_endpoints(); test_native_motion();
    std::cout << "FPV lifecycle, orders, collision, range and inventory tests passed\n";
}
