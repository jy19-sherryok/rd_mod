"""Last pass on private weapon managers, after smoke, landing and deck copies."""
from awacs.build_data import body
from weapon_targets.aps import APSEditor


def apply(packed, report):
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    units = {c['name']: c['unit'] for c in report['china']['cards']}
    tank = units['ZTZ-100']
    ticket, = [c['unit'] for c in report['landing']['tickets'] if c['donor'] == tank]
    aps = report['aps']
    mount = e.patch(e.clone(aps['mount'], 'ztz100/aps/mount'),
                    SalvoStockIndex=4, EffectTag='weapon_effet_tag6')
    turret = e.patch(e.clone(aps['turret'], 'ztz100/aps/turret'),
                     MountedWeaponDescriptorList=[ref(mount)])
    assert d.read(aps['mount'])['Ammunition'] == ref(aps['ammo'])
    assert d.read(aps['turret'])['TagIndex'] == 3

    def module(uid, key):
        return body(d, dict(d.read(uid)['Modules'])[key])

    def template(uid):
        app = d.read(module(uid, 'ApparenceModel'))
        return d.read(app['Depiction']['ref'])['DepictionTemplate']['ref']

    for uid in (tank, ticket):
        wid = module(uid, 'WeaponManager')
        manager = d.read(wid)
        turrets = manager['TurretDescriptorList']
        assert [d.read(t['ref'])['TagIndex'] for t in turrets] == [1, 2]
        stock = manager['Salves'][:]
        assert stock[3:5] == [1, -1] and stock[28] == (8 if uid == tank else -1)
        stock[4] = aps['rounds']
        flags = manager['SalvoIsMainSalvo']
        assert len(flags) == 4
        e.patch(wid, Salves=stock, SalvoIsMainSalvo=flags+[False],
                TurretDescriptorList=turrets+[ref(turret)])
    tid = template(tank)
    assert template(ticket) == tid
    actions = d.read(tid)['Actions']
    assert not any(key[0] == 'weapon_effet_tag6' for key, _ in actions)
    e.patch(tid, Actions=actions+[[['weapon_effet_tag6', 'tir', '1'], ref(aps['effect'])]])

    # Slot 28 is a resupply counter only. Keep its no-reflex ammo off the
    # ATGM launcher, also for flight-deck copies sharing the same manager.
    separate = None
    for name in ('Z-10', 'Z-10 AT', 'Z-10A', 'Z-10A AT'):
        wid = module(units[name], 'WeaponManager')
        manager = d.read(wid)
        turrets = manager['TurretDescriptorList']
        assert manager['Salves'][28] == 2
        assert all(d.read(t['ref'])['TagIndex'] < 4 for t in turrets)
        launcher = turrets[-1]['ref']
        missile, reserve = d.read(launcher)['MountedWeaponDescriptorList']
        round_ = d.read(d.read(missile['ref'])['Ammunition']['ref'])
        assert round_['TirReflexe'] and 'MissileDescriptor' in round_
        assert d.read(reserve['ref'])['Ammunition'] == ref(report['smoke_stock']['ammo'])
        if separate is None:
            separate = reserve
            dummy = e.patch(e.clone(reserve['ref'], 'z10/smoke/mount'), EffectTag='weapon_effet_tag6')
            carrier = e.patch(e.clone(launcher, 'z10/smoke/turret'), Tag='tourelle4',
                              TagIndex=4, NbFX=1, MountedWeaponDescriptorList=[ref(dummy)])
        assert reserve == separate
        e.patch(launcher, MountedWeaponDescriptorList=[missile])
        e.patch(wid, TurretDescriptorList=turrets+[ref(carrier)])
    payload, db = e.finish()
    verify(db, report)
    return payload, db


def verify(db, report):
    """Read the actual combat modules, including the separate landing card."""
    units = {c['name']: c['unit'] for c in report['china']['cards']}

    def weapons(uid):
        manager = db.read(body(db, dict(db.read(uid)['Modules'])['WeaponManager']))
        groups = []
        for link in manager['TurretDescriptorList']:
            turret = db.read(link['ref'])
            groups.append([db.read(m['ref']) for m in turret['MountedWeaponDescriptorList']])
        return manager['Salves'], groups

    tank = units['ZTZ-100']
    ticket, = [c['unit'] for c in report['landing']['tickets'] if c['donor'] == tank]
    for uid in (tank, ticket):
        stock, groups = weapons(uid)
        assert stock[3:5] == [1, 4] and stock[28] == (8 if uid == tank else -1)
        aps, = groups[-1]
        assert aps['SalvoStockIndex'] == 4 and aps['Ammunition']['ref'] == report['aps']['ammo']
        assert all(m.get('SalvoStockIndex') != 4 for g in groups[:-1] for m in g)

    for name in ('Z-10', 'Z-10 AT', 'Z-10A', 'Z-10A AT'):
        stock, groups = weapons(units[name])
        missile, = groups[-2]
        smoke, = groups[-1]
        assert db.read(missile['Ammunition']['ref'])['TirReflexe']
        assert smoke['Ammunition']['ref'] == report['smoke_stock']['ammo']
        assert stock[28] == 2 and smoke['SalvoStockIndex'] == 28
        assert all(m.get('SalvoStockIndex') != 28 for g in groups[:-1] for m in g)
