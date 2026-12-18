"""Game-field taxonomy. Guidance=0 AA is named IR by the user's convention."""
from enum import IntEnum


class Kind(IntEnum):
    OTHER = 0
    RADAR_AA = 1
    IR_AA = 2
    ATGM = 3
    SEAD = 4
    INDIRECT = 5
    BOMB = 6
    GUIDED_BOMB = 7
    ANTISHIP = 8
    RPG = 9
    LOITERING = 10
    RADAR_AAM = 11
    CRUISE = 15  # 12..14 are runtime target subtypes.


ROLE_FPV = 38
ROLE_BASE = 38  # ammunition roles 39..49; preserve all pre-0.23 identities.
AA_KINDS = (Kind.RADAR_AA, Kind.IR_AA, Kind.RADAR_AAM)
LABELS = {
    Kind.CRUISE: 'CRUISE MISSILE',
    Kind.RADAR_AAM: 'RADAR AIR-TO-AIR MISSILE',
    Kind.RADAR_AA: 'RADAR AA MISSILE', Kind.IR_AA: 'IR AA MISSILE',
    Kind.ATGM: 'ATGM', Kind.SEAD: 'SEAD MISSILE',
    Kind.INDIRECT: 'ARTILLERY / ROCKET PROJECTILE', Kind.BOMB: 'BOMB',
    Kind.GUIDED_BOMB: 'PRECISION GUIDED BOMB', Kind.ANTISHIP: 'ANTI-SHIP MISSILE',
    Kind.RPG: 'ROCKET LAUNCHER PROJECTILE', Kind.LOITERING: 'LOITERING MUNITION',
}
RPG_TOKEN = 'e162010000000000'
ROCKET_POD = '295d975ec5010000'
GUIDED_BOMB_TOKEN = '32e3ea116e5a0000'
AAM_TOKEN = 'd7b2000000000000'
AA_TOKENS = {'d7d2010000000000', 'd7d295bb89010000', AAM_TOKEN, 'd7d245de02000000'}
ATGM_TOKENS = {'57e42d0000000000', '57b4000000000000'}
ANTISHIP_TOKEN = '57d7010000000000'


def classify(a, native_antiship=False):
    projectile = a.get('ProjectileType', 0)
    if a.get('TypeArme') == RPG_TOKEN and projectile == 0:
        return Kind.RPG
    if projectile == 1 or (projectile == 0 and a.get('TypeArme') == ROCKET_POD):
        return Kind.INDIRECT
    if projectile == 4:
        return Kind.BOMB
    if projectile != 5:
        return Kind.OTHER
    if not any(a.get(k,0)>0 for k in ('PorteeMaximale','PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux')):
        return Kind.OTHER  # non-firing radar/inventory control records
    if a.get('Guidance', 0) == 2:
        return Kind.SEAD
    if a.get('TypeArme') == GUIDED_BOMB_TOKEN:
        return Kind.GUIDED_BOMB
    weapon = a.get('TypeArme')
    if native_antiship:
        return Kind.ANTISHIP
    if weapon in ATGM_TOKENS:
        return Kind.ATGM
    if weapon in AA_TOKENS:
        if weapon == AAM_TOKEN and a.get('Guidance') == 1:
            return Kind.RADAR_AAM
        return Kind.RADAR_AA if a.get('Guidance', 0) == 1 else Kind.IR_AA
    if weapon == ANTISHIP_TOKEN:
        return Kind.ANTISHIP
    if max(a.get('PorteeMaximaleTBA', 0), a.get('PorteeMaximaleHA', 0)) > 0:
        return Kind.RADAR_AA if a.get('Guidance', 0) == 1 else Kind.IR_AA
    if a.get('PorteeMaximaleBateaux', 0) > 0:
        return Kind.ANTISHIP
    return Kind.ATGM


def classify_in_db(db, a):
    """Preserve existing ASM identity, including the AGM-labelled YJ-7 graph."""
    native_antiship = False
    mid = a.get('MissileDescriptor', {}).get('ref')
    if mid is not None:
        modules = dict(db.read(mid).get('Modules', []))
        if 'Damage' in modules and 'Flags' in modules:
            flags = modules['Flags']['ref']
            if db.cls(flags) == 'TModuleSelector':
                flags = db.read(flags)['Default']['ref']
            native_antiship = 57 in db.read(flags).get('InitialFlagSet', [])
    return classify(a, native_antiship=native_antiship)
