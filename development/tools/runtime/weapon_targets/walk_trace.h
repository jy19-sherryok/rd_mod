#pragma once
#include <cmath>
#include <array>

namespace rd::walk {
// Passive comparison only. A short detour or a stop is not sufficient.
struct Progress {
    double x{},y{},away{};
    unsigned samples{};
    bool step(double px,double py,double gx,double gy,double scale) {
        const double ax=gx-x, ay=gy-y, dx=px-x, dy=py-y;
        const double gap=std::hypot(ax,ay), step=std::hypot(dx,dy);
        x=px; y=py;
        if(step<.1*scale)return false;
        if(gap<5*scale || step>100*scale || ax*dx+ay*dy>-.85*gap*step) {
            samples=0;away=0;return false;
        }
        ++samples;
        away+=step/scale;
        return samples>=4 && away>=12;
    }
};
}
