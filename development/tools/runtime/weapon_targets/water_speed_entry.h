#pragma once
// 131544 terrain event: ECX = terrain, ESI = address of the current simulation
// ID, [esp+4] = movement type. Keep the native x87 result and callee cleanup.
__declspec(naked) void water_speed_entry() {
    __asm { mov edx, esi }
    __asm { jmp water_speed_factor }
}
