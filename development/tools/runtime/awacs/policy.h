#pragma once
#include <algorithm>
#include <cmath>
#include <vector>

namespace rd::awacs {
struct Bonus { float vision=1,range=1,accuracy=1; };
inline Bonus strongest(const std::vector<Bonus>& sources) {
    Bonus result;
    for(const auto& b:sources) {
        result.vision=std::max(result.vision,b.vision);
        result.range=std::max(result.range,b.range);
        result.accuracy=std::max(result.accuracy,b.accuracy);
    }
    return result;
}
inline float accuracy(float base,float multiplier=1.5f) {
    return multiplier>1 ? std::min(.9f,base*multiplier) : base;
}
inline constexpr Bonus kj2000_bonus{1.5f,1.25f,1.5f};
}
