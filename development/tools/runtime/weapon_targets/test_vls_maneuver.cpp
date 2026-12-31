#include "vls_maneuver.h"
#include <cassert>
#include <cstdio>

int main(){
    namespace wt=rd::weapon_targets;
    using namespace wt::land_vls;
    static_assert(std::size(wt::data::land_vls)==10);
    static_assert(wt::data::land_vls_delay==.5 && wt::data::land_vls_radius==50);
    unsigned internal=0;
    for(const auto& r:wt::data::land_vls){
        const auto* tag=wt::tags::find(wt::data::ammo,r.ammo);
        assert(tag && tag->kind==unsigned(wt::Kind::RadarAA));
        assert(profile(r.ammo)==&r);
        const auto& rounds=rd::spectrum::data::rounds;
        const auto* row=rd::spectrum::lookup(rounds,r.ammo);
        assert(row && row->defence);
        const auto index=static_cast<unsigned>(row-rounds.data());
        for(unsigned i=0;i<std::size(rd::spectrum::data::tiers);++i)
            assert(profile(rd::spectrum::variant(index,i))==&r);
        internal+=r.check_pitch;
        for(const auto& ship:wt::data::chi_vertical)assert(ship!=r.unit);
    }
    assert(internal==2 && !profile(wt::data::yj18a) && !profile(wt::data::chi_asm));
    assert(upright(Vec3{0,0,1}) && !upright(Vec3{1,0,1}) && !upright(Vec3{0,0,-1}));
    assert(active_fraction(0)==0 && active_fraction(1)==0);
    assert(active_fraction(2)==.5 && active_fraction(3)==1);
    constexpr double units=520./7.;
    const Vec3 origin{340000,840000,41000};
    const Vec3 up{0,0,1};
    Bend curve{};
    const auto end=origin+up*(80*units);
    assert(!bend(origin,end,origin+Vec3{50000,0,0},0,curve));
    assert(!bend(origin,end,end,.5,curve));
    assert(!bend(origin,origin,end,1,curve));
    assert(!bend(origin,end,Vec3{NAN,0,0},1,curve));
    // Half the third tick's 80 m is unchanged, followed by a 40 m arc.
    assert(bend(origin,end,origin+Vec3{50000,0,0},.5,curve));
    const auto point=end+curve.offset-origin;
    assert(!curve.aligned && std::abs(curve.direction.z-std::cos(.8))<1e-9);
    assert(std::abs(point.z/units-40-50*std::sin(.8))<1e-9);
    assert(std::abs(point.x/units-50*(1-std::cos(.8)))<1e-9);
    // Check hand-off in each horizontal direction and above and below the round.
    for(int i=0;i<360;++i)for(int h:{-800,0,250,1200}){
        const double radians=i*3.141592653589793/180;
        const Vec3 aim=origin+Vec3{3000*std::cos(radians),3000*std::sin(radians),double(h)}*units;
        const Vec3 last=origin+up*(300*units);
        assert(bend(origin,last,aim,.5,curve) && curve.aligned);
        const Vec3 delta=aim-(last+curve.offset);
        assert(std::abs(length(curve.direction)-1.)<1e-9);
        assert(std::abs(dot(delta,curve.direction)/length(delta)-1.)<1e-9);
    }
    std::puts("PASS land SAM: 10 mounts, EW aliases, 0.5s split tick, 50m turn, 1440 hand-offs");
}
