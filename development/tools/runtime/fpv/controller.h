#pragma once

#include "../smoke_self/ability.h"
#include "launch_phase.h"
#include <algorithm>
#include <optional>

namespace rd::fpv {
using smoke::EntityKey;
using smoke::Vec3;
inline bool same(const EntityKey& a, const EntityKey& b) { return !(a < b) && !(b < a); }
inline bool finite(Vec3 p) { return std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.z); }
inline double distance(Vec3 a, Vec3 b) {
    return std::hypot(std::hypot(a.x-b.x, a.y-b.y), a.z-b.z);
}

struct Config {
    unsigned capacity = 2;
    double spawn_height_m = 80;
    double launch_height_m = 25;
    double launch_seconds = 1;
    double speed_kmh = 200;
    double range_m = 100000;
    double impact_radius_m = 5;
    double acquire_radius_m = 3500;
    // FixedHeight uses horizontal contact with the target's ground projection.
    // Dive allows an automatic terminal dive; manual altitude/land stay denied.
    enum class Terminal { FixedHeight, Dive } terminal = Terminal::Dive;
    double dive_start_m = 750;
};
struct Unit {
    EntityKey key;
    Vec3 position;
    unsigned team = 0;
    bool alive = false;
    bool local = false;
    bool hunter = false;
    bool visible = false;
    bool armored = false;
    bool moving = false;
    bool panicked = false;
    bool vehicle = false;
    bool suspended() const { return operator_suspended(vehicle,moving,panicked); }
};
enum class Warhead { HE5, HEAT10 };
enum class End { Impact, Destroyed, RangeExhausted, LinkLost };
enum class ArmorFace { Native, Top };
struct Impact { Warhead warhead; ArmorFace face; bool hit; };
inline bool link_visible(bool allied, bool source_visible) { return allied || source_visible; }
enum class Order { Stop, Move, AttackMove, AttackTarget, Land, Ascend, Descend };
enum class Result { Launched, InvalidSource, InvalidPose, NoBattle, Empty, Busy, SpawnFailed, InvalidOrder, Accepted };
struct View {
    unsigned remaining = 2; // Spent at launch; destruction never debits again.
    unsigned airborne = 0;
    unsigned available = 2;
    std::string label() const { return "drone(" + std::to_string(remaining) + "/2)"; }
};

// Simulation-thread adapter contract. Every key includes battle + generation;
// never use a bare pointer as a persistent handle. Implementations must use the
// engine's own position/command/damage/destruction and ammo-notification APIs.
// No method is implemented by writing hit points or freeing engine objects.
class Engine {
public:
    virtual ~Engine() = default;
    virtual std::optional<Unit> resolve(EntityKey) = 0;
    // Atomic spawn + debit stock 2. On failure neither unit nor debit survives.
    virtual std::optional<Unit> spawn_and_consume(const Unit& source, Vec3 position) = 0;
    virtual std::optional<Unit> acquire(const Unit& drone, double radius_m) = 0;
    // Atomic, idempotent, confirmed movement. Return the actual engine pose.
    virtual std::optional<Vec3> move(EntityKey drone, Vec3 destination) = 0;
    // Atomic impact transaction: native ammo damage + native removal of drone.
    // A false result means neither action committed, allowing a later retry.
    virtual bool impact(EntityKey drone, EntityKey target, Impact) = 0;
    // Offline adapter contract: supply the base chance; the native adapter
    // applies the operator's retail training/state modifiers. This reference
    // controller is not the installed live.h production path.
    virtual bool roll_hit(EntityKey drone, double base_probability) = 0;
    virtual bool remove(EntityKey drone, End) = 0;
};

class Controller {
    struct Stock { unsigned spent = 0, reserved = 0; bool busy = false; };
    struct Flight {
        EntityKey source, drone;
        unsigned team;
        Vec3 previous, destination;
        double height, travelled = 0;
        std::uint64_t last_ms;
        Order order = Order::Stop;
        std::optional<EntityKey> target;
        bool ended = false;
        Vec3 source_position;
        std::optional<bool> hit;
        double fuel_seconds = 0;
        LaunchPhase ascent;
        Vec3 launch_origin;
    };
    Config config_;
    std::uint64_t battle_ = 0, last_ms_ = 0;
    std::map<EntityKey, Stock> stocks_;
    std::map<EntityKey, Flight> flights_;
    bool pumping_ = false;

    bool valid(EntityKey key) const { return battle_ && key.battle == battle_; }
    static bool enemy(const Unit& drone, const Unit& target) {
        return target.alive && target.visible && target.team != drone.team && finite(target.position);
    }
    static Vec3 step(Vec3 from, Vec3 to, double amount) {
        const double len = distance(from, to);
        if (len <= amount || len == 0) return to;
        const double scale = amount / len;
        return {from.x+(to.x-from.x)*scale, from.y+(to.y-from.y)*scale, from.z+(to.z-from.z)*scale};
    }
    bool contact(Vec3 start, Vec3 finish, Vec3 target) const {
        if (config_.terminal == Config::Terminal::FixedHeight) start.z = finish.z = target.z;
        const Vec3 delta{finish.x-start.x, finish.y-start.y, finish.z-start.z};
        const double length2 = delta.x*delta.x+delta.y*delta.y+delta.z*delta.z;
        const double t = length2 == 0 ? 0 : std::clamp(
            ((target.x-start.x)*delta.x+(target.y-start.y)*delta.y+(target.z-start.z)*delta.z)/length2, 0.0, 1.0);
        return distance({start.x+t*delta.x, start.y+t*delta.y, start.z+t*delta.z}, target) <= config_.impact_radius_m;
    }
    void finish(Flight& f) {
        if (f.ended) return;
        f.ended = true;
        auto& stock = stocks_.at(f.source);
        --stock.reserved;
    }
    void settle() {
        for (auto it = flights_.begin(); it != flights_.end();) {
            if (it->second.ended) it = flights_.erase(it);
            else ++it;
        }
    }

public:
    explicit Controller(Config config = {}) : config_(config) {
        if (config.capacity != 2 || !std::isfinite(config.spawn_height_m) || config.spawn_height_m <= 0
            || !std::isfinite(config.launch_height_m) || config.launch_height_m<0 || config.launch_height_m>config.spawn_height_m
            || !std::isfinite(config.launch_seconds) || config.launch_seconds<0
            || !std::isfinite(config.speed_kmh) || config.speed_kmh <= 0
            || !std::isfinite(config.range_m) || config.range_m <= 0
            || !std::isfinite(config.impact_radius_m) || config.impact_radius_m < 0
            || !std::isfinite(config.acquire_radius_m) || config.acquire_radius_m < 0
            || !std::isfinite(config.dive_start_m) || config.dive_start_m < 0)
            throw std::invalid_argument("Invalid FPV configuration");
    }
    void begin_battle(std::uint64_t battle) {
        battle_ = battle; last_ms_ = 0; stocks_.clear(); flights_.clear(); pumping_ = false;
    }
    View view(EntityKey source) const {
        if (!valid(source)) return {0, 0, 0};
        const auto it = stocks_.find(source);
        if (it == stocks_.end()) return {};
        const auto& s = it->second;
        return {2-s.spent, s.reserved, s.reserved ? 0u : 2-s.spent};
    }
    bool has_flights() const { return !flights_.empty(); }
    Result launch(EntityKey source, std::uint64_t now_ms, Engine& engine) {
        if (!valid(source) || now_ms < last_ms_) return Result::NoBattle;
        auto& stock = stocks_[source];
        if (stock.busy || pumping_) return Result::Busy;
        if (stock.reserved) return Result::Busy;
        if (stock.spent >= 2) return Result::Empty;
        stock.busy = true;
        struct Reset { bool& busy; ~Reset() { busy = false; } } reset{stock.busy};
        const auto unit = engine.resolve(source);
        if (!unit || !same(unit->key, source) || !unit->hunter || !unit->alive || !unit->local
            || unit->suspended())
            return Result::InvalidSource;
        Vec3 position = unit->position;
        position.z += config_.launch_seconds==0 ? config_.spawn_height_m : config_.launch_height_m;
        if (!finite(position)) return Result::InvalidPose;
        const auto drone = engine.spawn_and_consume(*unit, position);
        if (!drone) return Result::SpawnFailed;
        // The adapter owns rollback if an incomplete native spawn is produced.
        if (!valid(drone->key) || same(source, drone->key) || !drone->alive || !drone->local
            || drone->team != unit->team || !finite(drone->position)
            || distance(position, drone->position) > 0.01 || flights_.count(drone->key))
            throw std::logic_error("FPV adapter returned an invalid spawn receipt");
        Flight flight{source, drone->key, drone->team, position, position, position.z, 0, now_ms};
        flight.source_position=unit->position;
        flight.height=unit->position.z+config_.spawn_height_m;
        flight.launch_origin=position;
        flight.ascent=LaunchPhase(config_.launch_seconds);
        flights_.emplace(drone->key, flight);
        ++stock.reserved;
        ++stock.spent;
        last_ms_ = now_ms;
        return Result::Launched;
    }
    Result order(EntityKey drone, Order order, Vec3 destination, std::optional<EntityKey> target, Engine& engine) {
        const auto it = flights_.find(drone);
        if (it == flights_.end() || it->second.ended || it->second.ascent.active || pumping_) return Result::InvalidOrder;
        if (order == Order::Land || order == Order::Ascend || order == Order::Descend) return Result::InvalidOrder;
        const auto unit = engine.resolve(drone);
        if (!unit || !same(unit->key, drone) || !unit->alive || !unit->local) return Result::InvalidOrder;
        const auto source=engine.resolve(it->second.source);
        if (!source || !source->alive || source->suspended()) return Result::InvalidOrder;
        if (order == Order::AttackTarget) {
            if (!target || !valid(*target)) return Result::InvalidOrder;
            const auto enemy_unit = engine.resolve(*target);
            if (!enemy_unit || !same(enemy_unit->key, *target) || !enemy(*unit, *enemy_unit)) return Result::InvalidOrder;
        } else if (order != Order::Stop && !finite(destination)) return Result::InvalidPose;
        auto& f = it->second;
        f.order = order;
        f.target = order == Order::AttackTarget ? target : std::nullopt;
        f.hit.reset();
        f.destination = order == Order::Stop ? unit->position : destination;
        f.destination.z = f.height;
        return Result::Accepted;
    }
    bool pump(std::uint64_t now_ms, Engine& engine) {
        if (!battle_ || now_ms < last_ms_ || pumping_) return false;
        pumping_ = true;
        struct Reset { bool& busy; ~Reset() { busy = false; } } reset{pumping_};
        last_ms_ = now_ms;
        for (auto& item : flights_) {
            auto& f = item.second;
            if (f.ended) continue;
            const auto drone = engine.resolve(f.drone);
            if (!drone || !same(drone->key, f.drone) || !drone->alive) { finish(f); continue; }
            const auto source=engine.resolve(f.source);
            if (!source || !same(source->key,f.source) || !source->alive || !source->local
                || !finite(source->position)) {
                if (engine.remove(f.drone,End::LinkLost)) finish(f);
                continue;
            }
            if (!drone->local || drone->team != f.team || !finite(drone->position)) continue;
            const double elapsed = static_cast<double>(now_ms-f.last_ms) / 1000;
            f.last_ms = now_ms;
            const double external = distance(f.previous, drone->position);
            f.travelled += external;
            f.previous = drone->position;
            const double endurance_seconds=config_.range_m/(config_.speed_kmh/3.6);
            const bool suspended=source->suspended();
            if (suspended) {
                f.order=Order::Stop; f.destination=drone->position;
                f.target.reset(); f.hit.reset();
            }
            // Native physics can move independently of our planner. An active
            // Move/Attack order also counts while accelerating or decelerating.
            const bool flying=!suspended && (f.ascent.active || external>0.01 || (f.order!=Order::Stop &&
                (f.target || distance(drone->position,f.destination)>0.01)));
            f.fuel_seconds += elapsed*(flying ? 1.0 : 0.5);
            if (f.travelled >= config_.range_m || f.fuel_seconds >= endurance_seconds) {
                if (engine.remove(f.drone, End::RangeExhausted)) finish(f);
                continue;
            }
            if (suspended) continue;
            if (f.ascent.active) {
                f.ascent.advance(elapsed);
                Vec3 position=f.launch_origin;
                position.z+=(f.height-f.launch_origin.z)*f.ascent.height_fraction();
                const auto actual=engine.move(f.drone,position);
                if (actual && finite(*actual)) {
                    f.travelled+=distance(drone->position,*actual);
                    f.previous=*actual;
                    if (f.ascent.ready() && distance(*actual,position)<.01) f.ascent.finish();
                }
                continue;
            }
            std::optional<Unit> target;
            if (f.target) {
                target = engine.resolve(*f.target);
                if (!target || !same(target->key, *f.target) || !enemy(*drone, *target)) {
                    target.reset(); f.target.reset(); f.hit.reset();
                    if (f.order == Order::AttackTarget) f.order = Order::Stop;
                }
            }
            if (!target && f.order == Order::AttackMove) {
                target = engine.acquire(*drone, config_.acquire_radius_m);
                if (target && (!valid(target->key) || !enemy(*drone, *target)
                    || distance(drone->position, target->position) > config_.acquire_radius_m)) target.reset();
                if (target) f.target = target->key;
            }
            Vec3 destination = f.order == Order::Stop ? drone->position : f.destination;
            destination.z = f.height;
            if (target) {
                destination = target->position;
                if (config_.terminal == Config::Terminal::FixedHeight
                    || std::hypot(destination.x-drone->position.x, destination.y-drone->position.y) > config_.dive_start_m)
                    destination.z = f.height;
            }
            const double movement = std::min(config_.speed_kmh / 3.6 * elapsed, config_.range_m-f.travelled);
            const Vec3 requested = step(drone->position, destination, movement);
            const auto actual = engine.move(f.drone, requested);
            if (!actual || !finite(*actual)) continue;
            f.travelled += distance(drone->position, *actual);
            f.previous = *actual;
            if (target && contact(drone->position, *actual, target->position)) {
                if (!f.hit) f.hit=engine.roll_hit(f.drone,0.5);
                const Impact impact{target->armored ? Warhead::HEAT10 : Warhead::HE5,
                                    target->armored ? ArmorFace::Top : ArmorFace::Native,*f.hit};
                if (engine.impact(f.drone,target->key,impact)) finish(f);
            } else if (f.travelled >= config_.range_m) {
                if (engine.remove(f.drone, End::RangeExhausted)) finish(f);
            }
        }
        settle();
        return true;
    }
};
} // namespace rd::fpv
