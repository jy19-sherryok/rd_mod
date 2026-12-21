"""One gun family per weapon, independent of the damage row of each round."""
from collections import defaultdict


# Retail TypeArme and Caliber keys are shared by all localisations.
LMG = 'd165010000000000'
MMG = 'd175010000000000'
HMG = 'd125010000000000'
AUTOCANNON = 'f46ca274ae2f0000'
ROTARY = 'ececc6b919010000'
NAVAL_GUN = 'b31e95bb89010000'
AUTO_TYPES = {AUTOCANNON, '74ae2fe5ecf21e00', '74ae2f656aea1b00',  # single, twin, quad
              '74ae2fe56e620000', '5d38350000000000'}              # naval auto, CIWS
GUN_TYPES = AUTO_TYPES | {LMG, MMG, HMG, ROTARY}
TAGS = {LMG:'GUN_LMG', MMG:'GUN_MMG', HMG:'GUN_HMG', AUTOCANNON:'GUN_AUTOCANNON'}

CALIBER_MM = {
    'b27c18a501000000':5.56,
    'b26c940700000000':6.5, 'b23c1c2502000000':7.62, 'b28c940800000000':7.7,
    'b23c282502000000':7.92, 'b28c948300000000':12.7, 'b26c948500000000':14.5,
    'b21c0c0000000000':20, 'b24c0c0000000000':23, 'b26c0c0000000000':25,
    'b28c0c0000000000':27, 'b21c100000000000':30, 'b26c100000000000':35,
    'b28c100000000000':37, 'b21c140000000000':40, 'b26c140000000000':45,
    'b21c180000000000':50, 'b28c180000000000':57, 'b21c1c0000000000':60,
    'b27c200000000000':76,
    # Radar-labelled variants
    'a9c9c97230000000':20, 'a9c9c93231000000':23, 'a9c9c9b231000000':25,
    'a9c9c97240000000':30, 'a9c9c9b241000000':35, 'a9c9c93242000000':37,
    'a9c9c97250000000':40,
}


def is_ap(a):
    # The HMG damage row counts alongside explicit KE / HEAT penetrators.
    code = a.get('Arme', 0)
    return code == 1 or 5 <= code <= 64


def family(a, shared_ap=False):
    native = a.get('TypeArme')
    if native not in GUN_TYPES or a.get('ProjectileType', 0) != 0:
        return None
    # Reject unknown keys so a new caliber cannot silently acquire a wrong class.
    mm = CALIBER_MM[a['Caliber']]
    if mm >= 20:
        return AUTOCANNON
    if shared_ap or is_ap(a):
        return HMG
    return native if native in (LMG, MMG, HMG) else MMG


def reclassifications(db):
    rounds = {i:db.read(i) for i in range(len(db.o)) if db.cls(i)=='TAmmunition'}
    shared_ap = set()
    for i in range(len(db.o)):
        if not db.cls(i).startswith('TTurret'):
            continue
        groups = defaultdict(set)
        for link in db.read(i).get('MountedWeaponDescriptorList', []):
            mount = db.read(link['ref'])
            aid = mount['Ammunition']['ref']
            a = rounds[aid]
            if family(a):
                # Never group by display name, turret alone, or a stock index
                # reused by another turret. A coaxial MG is its own weapon.
                groups[mount.get('SalvoStockIndex', 0), CALIBER_MM[a['Caliber']]].add(aid)
        for ids in groups.values():
            if any(is_ap(rounds[aid]) for aid in ids):
                shared_ap.update(ids)
    updates = {}
    for aid, a in rounds.items():
        target = family(a, aid in shared_ap)
        if not target or target == a['TypeArme']:
            continue
        # Keep specialised native names (CIWS, twin, rotary...) when the
        # runtime family already agrees. Only repair conflicting identities.
        if a['TypeArme'] in TAGS or target == HMG:
            updates[aid] = target
    return updates
