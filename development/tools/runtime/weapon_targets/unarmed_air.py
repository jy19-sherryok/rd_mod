"""Exclude structurally unarmed aircraft from the native ammunition EVAC trigger."""
from awacs.build_data import body
from weapon_targets.aps import APSEditor


def unarmed(d, unit):
    # Never use current stock counts. An armed sortie with no rounds left
    # must still obey the player's regular automatic RTB preference.
    mods = dict(unit.get('Modules', []))
    if 'AttacheAeroport' not in mods:
        return False
    if 'WeaponManager' not in mods:
        return True
    wm = d.read(body(d,mods['WeaponManager']))
    return not any(d.read(t['ref']).get('MountedWeaponDescriptorList')
                   for t in wm.get('TurretDescriptorList',[]))


def apply(packed, db, report):
    units = [i for i in range(len(db.o)) if db.cls(i)=='TUniteAuSolDescriptor'
             and unarmed(db,db.read(i))]
    if not units:
        return packed,db
    e = APSEditor(packed)
    d = e.db
    # Use the existing AWACS stock convention, with no command or HUD row.
    wm = dict(d.read(127538)['Modules'])['WeaponManager']
    manager = d.read(body(d,wm))
    turret, = manager['TurretDescriptorList']
    mount, = d.read(turret['ref'])['MountedWeaponDescriptorList']
    source = d.read(mount['ref'])['Ammunition']['ref']
    key = 'aircraft/unarmed/'
    ammo = e.patch(e.clone(source,key+'reserve'),AffichageMenu=False)
    hidden = e.patch(e.clone(mount['ref'],key+'slot'),Ammunition=e.ref(ammo),
                     SalvoStockIndex=0,SalvoStockIndex_ForInterface=-1)
    support = e.patch(e.clone(turret['ref'],key+'turret'),MountedWeaponDescriptorList=[e.ref(hidden)])
    for uid in units:
        mods = dict(d.read(uid)['Modules'])
        name = key+d.read(uid)['DescriptorId']
        link,_ = e.selector(wm['ref'],name,TurretDescriptorList=[e.ref(support)],
                            HasMainSalvo=True,SalvoIsMainSalvo=[True],Salves=[1]+[-1]*28)
        mods['WeaponManager'] = e.ref(link)
        e.patch(uid,Modules=list(mods.items()))
    report['china']['evac_reserve'] = dict(units=units,ammo=ammo)
    for card in report['china']['cards']:
        if card['unit'] in units:
            card['stocks'] = [1]+[-1]*28
    return e.finish()


def verify(d,report):
    reserve = report['china'].get('evac_reserve')
    if not reserve:
        return
    aid = reserve['ammo']
    ammo = d.read(aid)
    assert not ammo['AffichageMenu'] and ammo['InterdireTirReflexe'] and not ammo['TirReflexe']
    assert ammo['SupplyCost']>0 and not ammo.get('MissileDescriptor')
    assert all(value==0 for k,value in ammo.items() if k.startswith('PorteeMaximale'))
    assert ammo['PhysicalDamages']==ammo['SuppressDamages']==ammo['FireTriggeringProbability']==0
    found = []
    for i in range(len(d.o)):
        if d.cls(i)!='TUniteAuSolDescriptor':
            continue
        mods = dict(d.read(i).get('Modules',[]))
        if 'AttacheAeroport' not in mods:
            continue
        wm = d.read(body(d,mods['WeaponManager']))
        mounts = [d.read(m['ref']) for t in wm['TurretDescriptorList']
                  for m in d.read(t['ref'])['MountedWeaponDescriptorList']]
        assert mounts
        if any(m['Ammunition']['ref']==aid for m in mounts):
            slot, = mounts
            assert slot['SalvoStockIndex']==0 and slot['SalvoStockIndex_ForInterface']==-1
            assert wm['HasMainSalvo'] and wm['SalvoIsMainSalvo']==[True]
            assert wm['Salves']==[1]+[-1]*28
            found.append(i)
    assert found==reserve['units']
    print('PASS: non-firing hidden main stock only on unarmed fixed wings',found)
