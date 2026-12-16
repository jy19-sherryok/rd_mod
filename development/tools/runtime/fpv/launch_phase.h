#pragma once
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace rd::fpv {
inline bool operator_suspended(bool vehicle, bool moving, bool panicked) {
    return panicked || (moving && !vehicle);
}

// Simulation-time clock shared by the native adapter and reference controller.
// Completion remains locked until the caller publishes the final pose and
// releases weapon availability; paused simulation and a suspended operator do not age it.
struct LaunchPhase {
    double duration = 1.0, elapsed = 0;
    bool active = true;
    LaunchPhase(double seconds = 1.0):duration(seconds),active(seconds>0) {
        if (!std::isfinite(seconds) || seconds<0) throw std::invalid_argument("Invalid FPV ascent time");
    }
    void advance(double seconds, bool suspended=false) {
        if (active && !suspended && std::isfinite(seconds) && seconds>0)
            elapsed=std::min(duration,elapsed+seconds);
    }
    double fraction() const { return duration>0 ? std::clamp(elapsed/duration,0.0,1.0) : 1.0; }
    // Symmetric constant acceleration/braking: a=4*h/T^2, peak v=2*h/T.
    // Position and velocity remain continuous, with zero velocity at both ends.
    double height_fraction() const {
        const double t=fraction();
        return t<=0.5 ? 2*t*t : 1-2*(1-t)*(1-t);
    }
    double vertical_speed(double height) const {
        return duration>0 ? 4*height/duration*std::min(fraction(),1-fraction()) : 0;
    }
    bool ready() const { return fraction()>=1.0; }
    void finish() { elapsed=duration; active=false; }
};
} // namespace rd::fpv
