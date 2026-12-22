#include "camera_bounds.h"
#include <cassert>

int main() {
    for (float aspect : {4.f/3,16.f/9,21.f/9}) {
        for (int m=800; m<=14000; m+=100) {
            const float h=m*215.f;
            const float pitch=(m<=12000 ? 39+17.f*(m-800)/11200 : 56+3.f*(m-12000)/2000)
                              * .017453293f;
            for (float sx : {-1.f,1.f}) for (float sy : {-1.f,1.f}) {
                float v[14]={};
                v[9]=h+6450;
                v[12]=-std::cos(pitch);
                v[13]=-std::sin(pitch);
                for (int i : {1,4,7}) {
                    v[i]=sx*ub::terrain;
                    v[i+1]=sy*ub::terrain-(i==7 ? 0 : h/std::tan(pitch));
                }
                ub::constrain(v,aspect);
                const float x=v[7], y=v[8];
                assert(std::abs(v[1]-ub::offset-(sx>0 ? ub::width : 0))<4);
                assert(std::abs(v[2]-ub::offset-(sy>0 ? ub::height : 0))<4);
                assert(v[1]==x && v[4]==x && std::abs(y-v[2]-h/std::tan(pitch))<4);
                // Independent ray intersections at both vertical extremes.
                for (float angle : {-.39269908f,.39269908f}) {
                    const float farY=y-h/std::tan(pitch+angle);
                    const float extent=aspect*h*std::sin(std::abs(angle))/std::sin(pitch+angle);
                    assert(x-extent>0 && x+extent<ub::terrain);
                    assert(farY>0 && farY<ub::terrain);
                }
                ub::constrain(v,aspect);
                assert(std::abs(x-v[7])<4 && std::abs(y-v[8])<4);
                for (int i : {1,4,7}) {
                    v[i]-=sx*1024;
                    v[i+1]-=sy*1024;
                }
                ub::constrain(v,aspect);
                assert((x-v[7])*sx>1020 && (y-v[8])*sy>1020);
            }
        }
    }
}
