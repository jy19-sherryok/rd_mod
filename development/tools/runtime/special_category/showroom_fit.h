#pragma once
namespace showroom {
constexpr float hangarRadius(float extent) {
    return extent*1.01f>3880.f ? extent*1.01f : 3880.f;
}
constexpr float apronRadius(unsigned extent,bool paired) {
    return 1.45f*extent+(paired?8000.f:0.f);
}
// The camera translates along the full forward axis. Only its horizontal
// projection contributes to the separation used for framing.
constexpr float correction(float radius,float projected,float horizontalSquared) {
    return projected>0 && projected<radius && horizontalSquared>.5f
         ? (projected-radius)/horizontalSquared : 0.f;
}
}
