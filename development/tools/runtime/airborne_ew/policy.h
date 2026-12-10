#pragma once
#include <algorithm>
#include <cmath>
#include <map>
#include <vector>
namespace rd::air_ew {
inline float stacked(float x,unsigned count) {
    return std::isfinite(x) && x>0 && count?x*(1.0f+static_cast<float>(std::min(count,4u)-1)/3.0f):0.0f;
}
struct Contribution {unsigned model;float x;};
inline float strongest(const std::vector<Contribution>& sources) {
    struct Group {float x=0;unsigned count=0;};
    std::map<unsigned,Group> groups;
    for(const auto& s:sources) {auto& g=groups[s.model];g.x=std::max(g.x,s.x);++g.count;}
    float result=0;for(const auto& g:groups)result=std::max(result,stacked(g.second.x,g.second.count));
    return result;
}
inline float net(float ours,float theirs) {return std::max(0.0f,ours-theirs);}
inline float scale(float suppression) {return 1.0f/(1.0f+std::max(0.0f,suppression));}
inline float attenuate(float base,float enhanced,float suppression) {return base+(enhanced-base)*scale(suppression);}
}
