"""Explicit projectile permissions derived from weapon family, platform and retail DEF."""
from weapon_targets.classification import Kind, classify_in_db, AA_KINDS
from weapon_targets.gun_classes import family, AUTOCANNON, NAVAL_GUN, LMG, MMG, HMG
from collections import defaultdict
from awacs.build_data import body

SHIP_AA = 'd7d295bb89010000'


def group(a,kind,*,fixed=False,ship_def=False,aps=False):
    if aps:
        return 'APS'
    if kind==Kind.RADAR_AAM:
        return 'RADAR_AAM'
    if ship_def:
        return 'SHIP_DEF'
    if kind==Kind.RADAR_AA:
        return 'RADAR_AA'
    if fixed:
        return None
    gun=family(a)
    if gun in (LMG,MMG):
        return 'LIGHT_MG'
    if gun==HMG:
        return 'HEAVY_GUN'
    # Ground-based Otomatic is catalogued as a naval gun by the game.
    if gun==AUTOCANNON or (a.get('TypeArme')==NAVAL_GUN and a.get('Guidance')==1):
        if a.get('Guidance')==1:
            return 'RADAR_GUN'
        return 'IR_GUN' if a.get('PorteeMaximaleHA',0)>0 else 'HEAVY_GUN'
    return None


def platforms(db):
    air,other,ships=set(),set(),set()
    for i in range(len(db.o)):
        if db.cls(i)!='TUniteAuSolDescriptor':continue
        unit=db.read(i)
        mods=dict(unit['Modules'])
        if 'WeaponManager' not in mods:continue
        wm=db.read(body(db,mods['WeaponManager']))
        for t in wm.get('TurretDescriptorList',[]):
            for m in db.read(t['ref']).get('MountedWeaponDescriptorList',[]):
                aid=db.read(m['ref'])['Ammunition']['ref']
                (air if 'AttacheAeroport' in mods else other).add(aid)
                if unit.get('UnitMovingType')==9:ships.add(aid)
    mixed=[i for i in air&other if family(db.read(i))]
    if mixed:raise ValueError(f'Split mixed aircraft gun mounts before classification: {mixed}')
    return air,ships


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
        maximum = 0.
        e.patch(ammo, MissileDescriptor=e.ref(missile), PorteeMaximaleProjectile=maximum)
        for mount in owners:
            e.patch(mount, Ammunition=e.ref(ammo))
        records.append(dict(ammo=ammo, missile=missile, native_missile=old, kind=int(kind),
                            representation='missile'))
        splits.append(dict(source=aid, ammo=ammo, missile=missile, mounts=sorted(owners)))
    # AWACS/EW versions keep their source projectile but have distinct ammo GUIDs.
    return sorted({r['missile'] for r in records if r['native_missile'] in fixed and
                   r['kind'] in AA_KINDS} - {s['missile'] for s in splits}), splits

RANGES=('PorteeMaximale','PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux')


def envelope(a,role,multiplier):
    base=max(a.get(k,0.) for k in RANGES) if role else 0.
    radar=a.get('Guidance')==1
    return base,base*(multiplier if radar else 1.),'radar' if radar else 'standard'


def plan(d,original,report,multiplier):
    air,ships=platforms(d)
    kinds={row['ammo']:Kind(row['kind']) for row in report['ammunition']}
    links={report['c625'][key]:'C625_'+key.upper() for key in ('gun','aa')} if 'c625' in report else {}
    # Include the two production guns in the same reservation policy as the test gun.
    links.update({aid:'C625_GUN' for aid in report.get('china',{}).get('link_guns',[])})
    for i in range(len(d.o)):
        if d.cls(i)!='TAmmunition':continue
        a=d.read(i)
        retail=original.read(i) if i<len(original.o) and original.cls(i)=='TAmmunition' else {}
        # Baseline AWACS copies also carry the unmodified naval DEF range.
        naval=retail.get('PorteeMaximaleProjectile',0)>0 and (
            i in ships or a.get('TypeArme')==SHIP_AA or a.get('TypeArme')=='5d38350000000000'
            or a.get('TypeArme')=='74ae2fe56e620000')
        role=group(a,kinds.get(i,Kind.OTHER),fixed=i in air,ship_def=naval,aps=i==report['aps']['ammo'])
        if i==report.get('full_salvo',{}).get('command'):role=None
        base,maximum,rule=envelope(a,role,multiplier)
        yield dict(ammo=i,base_range=base,range=maximum,rule=rule,group=links.get(i,role),role=role,
                   changed=maximum!=retail.get('PorteeMaximaleProjectile',0.))


def recipe(e,original,report,multiplier):
    rows=[]
    for row in plan(e.db,original,report,multiplier):
        aid=row['ammo']
        if e.db.read(aid).get('PorteeMaximaleProjectile',0.)!=row['range']:
            e.patch(aid,PorteeMaximaleProjectile=row['range'])
        if row['range']>0:rows.append(row)
    return rows
