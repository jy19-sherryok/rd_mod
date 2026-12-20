#pragma once

#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace rd::smoke {

// Entity identity must include a spawn generation and battle identity. Engine
// object pointers alone may be recycled after death, or between battles.
struct EntityKey {
    std::uint64_t battle = 0;
    std::uint64_t entity = 0;
    std::uint32_t generation = 0;

    bool operator<(const EntityKey& rhs) const {
        if (battle != rhs.battle) return battle < rhs.battle;
        if (entity != rhs.entity) return entity < rhs.entity;
        return generation < rhs.generation;
    }
};

enum class Direction { TurretThenHull, Hull };
enum class Placement { GroundProjected, SourceHeight, AboveGroundClamped };
enum class Pattern { Spread, Barrage };

struct Config {
    std::string descriptor;
    std::string smoke_descriptor;
    unsigned capacity = 8;
    std::uint64_t cooldown_ms = 5000;
    double forward_m = 20;
    Direction direction = Direction::TurretThenHull;
    Placement placement = Placement::GroundProjected;
    // Optional spread released by the same click: extra puffs appear after
    // delay_ms, forward_m ahead and +/- lateral_m to the sides. They never
    // consume additional charges or extend the cooldown.
    unsigned extra_count = 0;
    double extra_forward_m = 0;
    double extra_lateral_m = 0;
    std::uint64_t extra_delay_ms = 0;
    // Immediate puffs released at the main point by the same click.
    unsigned main_count = 1;
    // AboveGroundClamped keeps each puff clearance_m below the source unit,
    // never below the ground beneath that puff.
    double clearance_m = 0;
    // Spread also drops puffs straight below the source (helicopters).
    unsigned below_count = 0;
    // Barrage repeats the three-point pattern every wave_interval_ms for
    // waves iterations; air_count copies sit air_m above each point and are
    // released air_delay_ms after their wave.
    Pattern pattern = Pattern::Spread;
    unsigned waves = 1;
    std::uint64_t wave_interval_ms = 0;
    double barrage_ahead_m = 0;
    double barrage_side_ahead_m = 0;
    double barrage_side_m = 0;
    unsigned air_count = 0;
    double air_m = 0;
    std::uint64_t air_delay_ms = 0;
};

// All positions are in metres, horizontal X/Y, height Z. The native adapter
// must convert the game's coordinate units at its boundary.
struct Vec3 { double x = 0, y = 0, z = 0; };
struct UnitSnapshot {
    EntityKey key;
    std::string descriptor;
    Vec3 position;
    Vec3 hull_forward;
    Vec3 turret_forward;
    bool has_turret_forward = false;
    bool alive = false;
    bool locally_owned = false;
};

enum class Result {
    Ready, Unsupported, NotOwner, Dead, WrongBattle, ClockReversed,
    Empty, CoolingDown, Busy, InvalidPose, TerrainUnavailable, SpawnFailed,
    Fired
};

struct View {
    Result result = Result::Unsupported;
    unsigned remaining = 0;
    unsigned capacity = 0;
    std::uint64_t cooldown_left_ms = 0;
    std::string label() const {
        return "smoke self(" + std::to_string(remaining) + "/"
               + std::to_string(capacity) + ")";
    }
};

struct SpawnRequest {
    EntityKey source;
    std::string smoke_descriptor;
    Vec3 position;
    // Opaque caller handle (the native team pointer) carried across a delayed
    // spread release; the core never interprets it.
    std::uintptr_t context = 0;
};

// Calls run on the simulation thread. Spawn must synchronously confirm that a
// real occluding smoke entity was accepted, not merely a visual effect or ping.
class SpawnSink {
public:
    virtual ~SpawnSink() = default;
    virtual bool ground_height(double x, double y, double& z) = 0;
    virtual bool spawn(const SpawnRequest& request) = 0;
    virtual std::uintptr_t context() const { return 0; }
    // Optional: resolve an entity's live pose for anchored (barrage) puffs.
    virtual bool unit_pose(std::uint32_t, Vec3&, Vec3&) { return false; }
};

class Ability {
    struct State {
        unsigned remaining;
        std::uint64_t next_ms = 0;
        bool busy = false;
    };
    struct Pending {
        EntityKey source;
        std::string smoke_descriptor;
        Vec3 position;            // used when !anchored
        std::uint64_t due_ms = 0;
        std::uintptr_t context = 0;
        bool anchored = false;    // re-resolve the source pose at release time
        double forward_m = 0;
        double lateral_m = 0;
        double lift_m = 0;
        const Config* config = nullptr;
    };
    std::map<std::string, Config> configs_;
    std::map<EntityKey, State> states_;
    std::vector<Pending> pending_;
    std::uint64_t battle_ = 0;
    std::uint64_t last_ms_ = 0;
    bool battle_active_ = false;

    static bool finite(const Vec3& v) {
        return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
    }
    static bool place_for(Placement placement, double clearance, const Vec3& unit_position,
                          Vec3& puff, SpawnSink& sink) {
        if (placement == Placement::GroundProjected)
            return sink.ground_height(puff.x, puff.y, puff.z) && std::isfinite(puff.z);
        if (placement == Placement::AboveGroundClamped) {
            double ground = 0;
            if (!sink.ground_height(puff.x, puff.y, ground) || !std::isfinite(ground))
                return false;
            puff.z = unit_position.z - clearance;
            if (puff.z < ground) puff.z = ground;
            return std::isfinite(puff.z);
        }
        return true;  // SourceHeight keeps the source altitude.
    }
    static bool resolve_entry(const Pending& entry, SpawnSink& sink, Vec3& out) {
        if (!entry.anchored) {
            out = entry.position;
            return finite(out);
        }
        if (!entry.config) return false;
        Vec3 unit_position, forward;
        if (!sink.unit_pose(static_cast<std::uint32_t>(entry.source.entity), unit_position, forward)) return false;
        const double length = std::hypot(forward.x, forward.y);
        if (!std::isfinite(length) || length < 1e-9) return false;
        const double fx = forward.x / length, fy = forward.y / length;
        const double lx = -fy, ly = fx;
        out = {unit_position.x + entry.forward_m * fx + entry.lateral_m * lx,
               unit_position.y + entry.forward_m * fy + entry.lateral_m * ly,
               unit_position.z};
        if (!place_for(entry.config->placement, entry.config->clearance_m,
                       unit_position, out, sink)) return false;
        out.z += entry.lift_m;
        return std::isfinite(out.z);
    }

public:
    void configure(const Config& config) {
        if (config.descriptor.empty() || config.smoke_descriptor.empty()
            || !config.capacity || config.capacity > 65535
            || !std::isfinite(config.forward_m) || config.forward_m < 0
            || config.forward_m > 1000 || config.cooldown_ms > 86400000) {
            throw std::invalid_argument("Invalid Smoke Self configuration");
        }
        if (config.extra_count > 8
            || !std::isfinite(config.extra_forward_m) || config.extra_forward_m < 0
            || config.extra_forward_m > 1000
            || !std::isfinite(config.extra_lateral_m) || config.extra_lateral_m < 0
            || config.extra_lateral_m > 1000
            || config.extra_delay_ms > 60000) {
            throw std::invalid_argument("Invalid Smoke Self configuration");
        }
        if (!config.main_count || config.main_count > 8
            || !std::isfinite(config.clearance_m) || config.clearance_m < 0
            || config.clearance_m > 1000) {
            throw std::invalid_argument("Invalid Smoke Self configuration");
        }
        if (config.below_count > 8
            || !config.waves || config.waves > 100
            || config.wave_interval_ms > 60000
            || !std::isfinite(config.barrage_ahead_m) || config.barrage_ahead_m < 0
            || config.barrage_ahead_m > 2000
            || !std::isfinite(config.barrage_side_ahead_m) || config.barrage_side_ahead_m < 0
            || config.barrage_side_ahead_m > 2000
            || !std::isfinite(config.barrage_side_m) || config.barrage_side_m < 0
            || config.barrage_side_m > 2000
            || config.air_count > 8
            || !std::isfinite(config.air_m) || config.air_m < 0 || config.air_m > 1000
            || config.air_delay_ms > 60000) {
            throw std::invalid_argument("Invalid Smoke Self configuration");
        }
        if (battle_active_) throw std::logic_error("Configure before battle");
        if (!configs_.emplace(config.descriptor, config).second)
            throw std::invalid_argument("Duplicate Smoke Self descriptor");
    }
    void begin_battle(std::uint64_t battle) {
        states_.clear();
        pending_.clear();
        battle_ = battle;
        last_ms_ = 0;
        battle_active_ = true;
    }
    void end_battle() {
        states_.clear();
        pending_.clear();
        battle_active_ = false;
    }
    void forget(const EntityKey& key) {
        states_.erase(key);
        for (auto it = pending_.begin(); it != pending_.end();) {
            if (it->source.entity == key.entity && it->source.battle == key.battle)
                it = pending_.erase(it);
            else ++it;
        }
    }

    // Import whole charges from the simulation inventory without resetting cooldown or pending waves.
    void sync_stock(const UnitSnapshot& unit, unsigned count) {
        const auto c=configs_.find(unit.descriptor);
        if(c==configs_.end() || !battle_active_ || unit.key.battle!=battle_ ||
           !unit.alive || !unit.locally_owned || count>c->second.capacity)return;
        State& state=states_.try_emplace(unit.key,State{count}).first->second;
        if(!state.busy)state.remaining=count;
    }

    View view(const UnitSnapshot& unit, std::uint64_t simulation_ms,
              unsigned observed_stock=~0u) const {
        auto c = configs_.find(unit.descriptor);
        if (c == configs_.end()) return {};
        View view{Result::Ready, c->second.capacity, c->second.capacity, 0};
        if (!battle_active_ || unit.key.battle != battle_) {
            view.result = Result::WrongBattle; return view;
        }
        if (!unit.alive) { view.result = Result::Dead; return view; }
        if (!unit.locally_owned) { view.result = Result::NotOwner; return view; }
        if (simulation_ms < last_ms_) { view.result = Result::ClockReversed; return view; }
        auto state = states_.find(unit.key);
        if (state != states_.end()) view.remaining = state->second.remaining;
        if (observed_stock <= view.capacity) view.remaining = observed_stock;
        if (state != states_.end() && state->second.busy) view.result = Result::Busy;
        else if (!view.remaining) view.result = Result::Empty;
        else if (state != states_.end() && simulation_ms < state->second.next_ms) {
            view.result = Result::CoolingDown;
            view.cooldown_left_ms = state->second.next_ms - simulation_ms;
        }
        return view;
    }

    Result activate(const UnitSnapshot& unit, std::uint64_t simulation_ms,
                    SpawnSink& sink) {
        const View status = view(unit, simulation_ms);
        // Only valid simulation requests advance the monotonic clock.
        if (status.result==Result::Ready || status.result==Result::CoolingDown ||
            status.result==Result::Empty || status.result==Result::Busy) last_ms_=simulation_ms;
        if (status.result != Result::Ready) return status.result;
        const Config& config = configs_.at(unit.descriptor);
        Vec3 forward = config.direction == Direction::TurretThenHull
                       && unit.has_turret_forward ? unit.turret_forward : unit.hull_forward;
        if (!finite(unit.position) || !finite(forward)) return Result::InvalidPose;
        const double length = std::hypot(forward.x, forward.y);
        if (!std::isfinite(length) || length < 1e-9) return Result::InvalidPose;
        const double fx = forward.x / length, fy = forward.y / length;
        const double lx = -fy, ly = fx;  // left-hand normal of the heading
        const std::uintptr_t context = sink.context();
        const auto max = std::numeric_limits<std::uint64_t>::max();
        if (config.pattern == Pattern::Spread) {
            Vec3 primary{unit.position.x + config.forward_m * fx,
                         unit.position.y + config.forward_m * fy,
                         unit.position.z};
            if (!finite(primary)) return Result::InvalidPose;
            if (!place_for(config.placement, config.clearance_m, unit.position, primary, sink))
                return Result::TerrainUnavailable;
        }
        std::vector<Pending> plan;
        const auto add = [&](double forward_m, double lateral_m, double lift_m,
                             std::uint64_t due, unsigned count, bool force_ground) {
            for (unsigned n = 0; n < count; ++n) {
                Pending entry;
                entry.source = unit.key;
                entry.smoke_descriptor = config.smoke_descriptor;
                entry.due_ms = due;
                entry.context = context;
                // Barrage puffs follow the source at release time; spread
                // puffs are fixed at the moment of the click.
                entry.anchored = config.pattern == Pattern::Barrage;
                entry.forward_m = forward_m;
                entry.lateral_m = lateral_m;
                entry.lift_m = lift_m;
                entry.config = &config;
                if (!entry.anchored) {
                    Vec3 puff{unit.position.x + forward_m * fx + lateral_m * lx,
                              unit.position.y + forward_m * fy + lateral_m * ly,
                              unit.position.z};
                    if (!finite(puff)) continue;
                    if (force_ground) {
                        if (!sink.ground_height(puff.x, puff.y, puff.z)
                            || !std::isfinite(puff.z)) continue;
                    } else if (!place_for(config.placement, config.clearance_m,
                                          unit.position, puff, sink)) {
                        continue;
                    }
                    puff.z += lift_m;
                    if (!std::isfinite(puff.z)) continue;
                    entry.position = puff;
                }
                plan.push_back(entry);
            }
        };
        if (config.pattern == Pattern::Spread) {
            add(config.forward_m, 0, 0, simulation_ms, config.main_count, false);
            // The pair straight below the airframe sits on the ground.
            add(0, 0, 0, simulation_ms, config.below_count, true);
            if (config.extra_count) {
                const auto due = simulation_ms > max - config.extra_delay_ms
                                 ? max : simulation_ms + config.extra_delay_ms;
                for (unsigned i = 0; i < config.extra_count; ++i) {
                    const double side = (i % 2) ? -1.0 : 1.0;
                    add(config.extra_forward_m, side * config.extra_lateral_m, 0, due, 1, false);
                }
            }
        } else {
            for (unsigned w = 0; w < config.waves; ++w) {
                const std::uint64_t t = simulation_ms > max - w * config.wave_interval_ms
                                        ? max : simulation_ms + w * config.wave_interval_ms;
                add(config.barrage_ahead_m, 0, 0, t, config.main_count, false);
                add(config.barrage_side_ahead_m, config.barrage_side_m, 0, t, config.main_count, false);
                add(config.barrage_side_ahead_m, -config.barrage_side_m, 0, t, config.main_count, false);
                if (config.air_count) {
                    const std::uint64_t at = t > max - config.air_delay_ms
                                             ? max : t + config.air_delay_ms;
                    // Only the straight-ahead point keeps its air copy.
                    add(config.barrage_ahead_m, 0, config.air_m, at, config.air_count, false);
                }
            }
        }
        // Reserve before entering the native adapter; reject reentrant clicks.
        State& state = states_.try_emplace(unit.key, State{config.capacity}).first->second;
        state.busy = true;
        bool accepted = false;
        try {
            for (const Pending& entry : plan) {
                if (entry.due_ms > simulation_ms) continue;
                Vec3 position;
                if (!resolve_entry(entry, sink, position)) continue;
                if (sink.spawn({entry.source, entry.smoke_descriptor, position,
                                entry.context}))
                    accepted = true;
            }
        } catch (...) {
            state.busy = false;
            return Result::SpawnFailed;
        }
        state.busy = false;
        if (!accepted) return Result::SpawnFailed;
        --state.remaining;
        state.next_ms = simulation_ms > max - config.cooldown_ms
                        ? max : simulation_ms + config.cooldown_ms;
        // The rest of the schedule waits for the simulation clock; it never
        // consumes another charge or extends the cooldown.
        for (const Pending& entry : plan)
            if (entry.due_ms > simulation_ms) pending_.push_back(entry);
        return Result::Fired;
    }

    // Releases queued puffs whose simulation due time has arrived. Anchored
    // barrage puffs resolve the source pose again at release time.
    unsigned pump(std::uint64_t simulation_ms, SpawnSink& sink) {
        unsigned spawned = 0;
        for (auto it = pending_.begin(); it != pending_.end();) {
            if (it->due_ms > simulation_ms) { ++it; continue; }
            Vec3 position;
            bool ok = resolve_entry(*it, sink, position);
            if (ok) {
                try {
                    ok = sink.spawn({it->source, it->smoke_descriptor, position,
                                     it->context});
                } catch (...) {
                    ok = false;
                }
            }
            it = pending_.erase(it);
            if (ok) ++spawned;
        }
        return spawned;
    }
    bool has_pending() const { return !pending_.empty(); }
};

} // namespace rd::smoke
