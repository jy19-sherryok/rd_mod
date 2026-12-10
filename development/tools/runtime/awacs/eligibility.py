"""Radar ASM families: aircraft/shore variants often omit the game's RAD tag."""
# Match the bound missile descriptor, never the unit's nation or menu name.
# Excludes infrared Penguin, ATGMs, anti-radiation weapons and naval guns.
RADAR_ASM_PREFIXES = (
    'Missile_RGM84_', 'Missile_AGM84_', 'Missile_Harpoon_',
    'Missile_AM39_', 'Missile_MM40_', 'Missile_Kh35', 'Missile_S35_',
    'Missile_P15_', 'Missile_P120_', 'Missile_P270_', 'Missile_C802_',
    'Missile_HaiYing_', 'Missile_C701R', 'Missile_YJ', 'Missile_Kh31A',
    'Missile_Sea_Eagle', 'Missile_Sea_Skua', 'Missile_AS34_Kormoran',
    'Missile_AS15TT',
)


def radar_asm(db, ammunition):
    if not ammunition.get('MissileDescriptor') or ammunition.get('PorteeMaximaleBateaux', 0) <= 0:
        return False
    missile = db.read(ammunition['MissileDescriptor']['ref'])
    return missile.get('ClassNameForDebug', '').startswith(RADAR_ASM_PREFIXES)
