#pragma once
namespace ub {
constexpr int carryDelta(unsigned left,unsigned current,unsigned maximum) {
    return int(left<maximum ? left : maximum)-int(current);
}
constexpr unsigned groundCost(unsigned base,unsigned cost) {
    return cost==200 && base<=0x3fffffff ? 2*base : base;
}
enum class Ride : unsigned { none, ship, plane };
constexpr bool landOnly(const unsigned* modes, unsigned count) {
    return count==1 && modes && modes[0]==1;
}
// UB's private arrow manager is available even before the camera attaches.
// The stock campaigns use 16000 x 6000. Ignore the tactical entrance flag.
constexpr bool hideStrategicArrow(float length, float breadth, const unsigned* modes, unsigned count) {
    return length==32000.f && breadth==12000.f && count==1 && modes && modes[0]==3;
}
template<class Terrain>
bool crossesWater(unsigned to,const unsigned* via,unsigned count,Terrain get) {
    if (get(to)==2 || count>128 || (count && !via)) return true;
    for (unsigned i=0;i<count;++i) if (get(via[i])==2) return true;
    return false;
}
constexpr Ride embark(unsigned from, unsigned to, unsigned sourceType, unsigned next,
                      bool port, bool airport) {
    if (sourceType!=1) return Ride::none;
    if (from==to) return airport ? Ride::plane : Ride::none;
    return port && next==2 ? Ride::ship : Ride::none;
}
constexpr bool landing(unsigned from, unsigned to) {
    return (from==2 && to==1) || (from==1 && to==2);
}
constexpr bool assaultModes(const unsigned* modes, unsigned count) {
    return count==2 && modes && modes[0]==1 && modes[1]==2;
}
template<class Native, class Air>
bool retreat(unsigned from,unsigned to,bool assault,Native native,Air air) {
    if (from==to) return native();
    return assault && landing(from,to) && (native() || air());
}
constexpr bool unload(Ride ride, unsigned from, unsigned to, unsigned sourceType, unsigned targetType) {
    if (targetType!=1) return false;
    if (ride==Ride::plane) return from==to && sourceType==1;
    return ride==Ride::ship && from!=to && sourceType==2;
}
}
