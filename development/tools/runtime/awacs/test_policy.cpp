#include "policy.h"
#include <cassert>
using namespace rd::awacs;
int main() {
    assert(strongest({}).range==1);
    const auto one=strongest({kj2000_bonus});
    const auto two=strongest({kj2000_bonus,kj2000_bonus});
    assert(one.vision==1.5f && one.range==1.25f && one.accuracy==1.5f);
    assert(two.vision==one.vision && two.range==one.range && two.accuracy==one.accuracy);
    const auto mixed=strongest({kj2000_bonus,{2,1.1f,1.2f}});
    assert(mixed.vision==2 && mixed.range==1.25f && mixed.accuracy==1.5f);
    assert(std::abs(accuracy(.4f)-.6f)<.00001f);
    assert(accuracy(.6f)==.9f && accuracy(.8f)==.9f);
    assert(accuracy(.95f,1)==.95f);
    // Removing one identical source keeps the remaining effect; removing the
    // final source restores the exact baseline and does not invert percentages.
    std::vector<Bonus> sources{kj2000_bonus,kj2000_bonus};
    sources.pop_back();assert(strongest(sources).range==1.25f);
    sources.pop_back();assert(strongest(sources).vision==1);
}
