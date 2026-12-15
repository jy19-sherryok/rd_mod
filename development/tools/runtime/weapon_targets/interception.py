"""Global projectile ranges from retail AA ranges, preserving native DEF."""
from weapon_targets.classification import Kind, classify_in_db, AA_KINDS
from collections import defaultdict
from awacs.build_data import body

SHIP_AA = 'd7d295bb89010000'


def group(a, kind):
    if kind in (Kind.IR_AA, Kind.RADAR_AA) and a.get('TypeArme') == SHIP_AA:
        return 'SHIP_AA'
    if kind in (Kind.RADAR_AA, Kind.RADAR_AAM):
        return kind.name
    if (a.get('ProjectileType', 0) == 0 and a.get('Guidance') == 1 and
            a.get('Arme') == 3 and max(a.get('PorteeMaximaleHA', 0), a.get('PorteeMaximaleTBA', 0)) > 0):
        return 'RADAR_GUN'
    return None


def aa_mounts(d):
    # Airport membership distinguishes planes from helicopters even in NAV/SPECIAL.
    for uid in range(len(d.o)):
        if d.cls(uid) != 'TUniteAuSolDescriptor':
            continue
        u = d.read(uid)
        mods = dict(u.get('Modules', []))
        if 'WeaponManager' not in mods:
            continue
        wm = d.read(body(d, mods['WeaponManager']))
        for tr in wm.get('TurretDescriptorList', []):
            for mr in d.read(tr['ref']).get('MountedWeaponDescriptorList', []):
                aid = d.read(mr['ref']).get('Ammunition', {}).get('ref')
                if aid is None:
                    continue
                a = d.read(aid)
                if classify_in_db(d, a) in AA_KINDS:
                    yield uid, mr['ref'], aid, 'AttacheAeroport' in mods


def separate_air_targets(e, records, copies):
    # 89905 is shared by a helicopter and aircraft. Change only the non-plane
    # mount. The private copy retains the exact range and original game stats.
    d = e.db
    mounts = list(aa_mounts(d))
    air = {a for _, _, a, plane in mounts if plane}
    fixed = {d.read(a)['MissileDescriptor']['ref'] for a in air}
    shared = defaultdict(set)
    for _, mount, aid, plane in mounts:
        if not plane and d.read(aid)['MissileDescriptor']['ref'] in fixed:
            shared[aid].add(mount)
    splits = []
    for aid, owners in sorted(shared.items()):
        assert owners.isdisjoint(m for _, m, _, plane in mounts if plane)
        original = d.read(aid)
        kind = classify_in_db(d, original)
        assert kind == Kind.IR_AA and aid in air, 'Review new mixed-platform binding'
        old = original['MissileDescriptor']['ref']
        key = f'weapon-targets/non-plane/{aid}/'
        missile = e.clone(old, key+'projectile')
        e.patch(missile, **{k:v for k,v in e.changes[copies[old,kind]].items() if k != 'DescriptorId'})
        ammo = e.clone(aid, key+'ammo')
        maximum, _ = projectile_range(original, kind)
        e.patch(ammo, MissileDescriptor=e.ref(missile), PorteeMaximaleProjectile=maximum)
        for mount in owners:
            e.patch(mount, Ammunition=e.ref(ammo))
        records.append(dict(ammo=ammo, missile=missile, native_missile=old, kind=int(kind),
                            representation='missile'))
        splits.append(dict(source=aid, ammo=ammo, missile=missile, mounts=sorted(owners)))
    # AWACS/EW versions keep their source projectile but have distinct ammo GUIDs.
    return sorted({r['missile'] for r in records if r['native_missile'] in fixed and
                   r['kind'] in AA_KINDS} - {s['missile'] for s in splits}), splits

CANNONS = {'74ae2fe5ecf21e00', '74ae2f656aea1b00', '74ae2fe56e620000',
           '5d38350000000000', 'b31e95bb89010000', 'f46ca274ae2f0000'}
ROTARY = 'ececc6b919010000'

# TypeArme is stable across languages. The engine omits zero-valued Arme,
# and some sniper and heavy MG variants use other damage families.
FPV_ONLY_TYPES = {
    '5c99c7ba89e30b00', '6abcba1c00000000', 'b75abb7307000000',  # rifles
    'd1d5010000000000', 'e1d2010000000000',                     # SMG, SAW
    'd165010000000000', 'd175010000000000', 'd125010000000000',  # LMG, MMG, HMG
}
ROTARY_MG_CALIBERS = {'b23c1c2502000000', 'b28c948300000000'}


def fpv_only(a):
    family = a.get('TypeArme')
    return family in FPV_ONLY_TYPES or (family == ROTARY and a.get('Caliber') in ROTARY_MG_CALIBERS)


def projectile_range(a, kind):
    previous=a.get('PorteeMaximaleProjectile',0.)
    if previous>0: return previous,'native-DEF'
    maximum=max(a.get('PorteeMaximaleTBA',0.),a.get('PorteeMaximaleHA',0.))
    # Native rotary TypeArme includes miniguns: cannon damage Arme=3 excludes
    # those MG records. This is a field decision, never a translated name test.
    cannon=a.get('ProjectileType',0)==0 and (a.get('TypeArme') in CANNONS or
            (a.get('TypeArme')==ROTARY and a.get('Arme',0)==3))
    full=kind in AA_KINDS or cannon
    return maximum*(1. if full else .5),'full-AA' if full else 'half-AA'


def envelope(a, kind, multiplier):
    base, rule = projectile_range(a, kind)
    maximum = base * multiplier if group(a, kind) == 'RADAR_GUN' else base
    return base, maximum, rule


def recipe(e, multiplier):
    d=e.db;rows=[]
    for i in range(len(d.o)):
        if d.cls(i)!='TAmmunition': continue
        a=d.read(i);kind=classify_in_db(d,a)
        base,maximum,rule=envelope(a,kind,multiplier)
        previous=a.get('PorteeMaximaleProjectile',0.)
        if maximum!=previous:e.patch(i,PorteeMaximaleProjectile=maximum)
        if maximum>0:rows.append(dict(ammo=i,rule=rule,base_range=base,range=maximum,changed=maximum!=previous,group=group(a,kind)))
    return rows
