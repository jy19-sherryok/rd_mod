"""Private fleet weapon managers, compiled before EW builds its ammunition variants."""
import math

from awacs.build_data import body
from airborne_ew.build_data import token
from weapon_targets.classification import Kind
from weapon_targets.aps import APSEditor
from weapon_targets.smoke_stock import SLOT

# Unit IDs are from the stable gameplay graph, before EW/role-only extensions.
# Do not infer ships from movement alone: parked helicopter options move as ships.
CAPACITY = 8
HE155 = 84302  # M185 HE, not the adjacent smoke shell
SCALE = 520 / 7
# CIWS reach in displayed metres. Keep the retail Sovremenny gun timing and
# independent ammunition stocks on the Chinese line, leaving each ASM intact.
CHINA = {139426:2100, 139408:2450, 139389:2625, 139370:2800,
         139332:3150, 139351:3150, 139313:3500}
US = {151715:3500, 151767:3150, 156123:3150, 151819:2800,
      151871:2450, 156075:2450, 156029:2100, 170656:2100}
LANDING = {162747:2100, 162777:2100, 170459:1750, 170479:1750}
SUPPORT = {162840:2100, 170541:2100, 170651:2100}
ESCORTS = {**CHINA, **US, **LANDING, **SUPPORT}
# The legacy carriers of the naval smoke ability and their playable deck forms.
LARGE = sorted(set(ESCORTS) | {20268,20275,20285,20288,20289,
                   162556,162579,159602,159654,159708,159760,159912,159962})
CIWS = {89686, 89763, 89765, 89675, 151756, 151808, 151854, 156066, 156113, 156164, 159999}
SAM = {151759,151811,151860,151863,156167}
RAM = {151912,156069}
ROUNDS = 28
VLS_SHIPS = {139313,139332,139351}
YJ18 = token('fleet/yj18a')


def anti_ship(e, records, report):
    # Private missile and movement. Keep the C802 model, flags, guidance and FX.
    # A game balance curve, not a physical Mach conversion.
    original = records[89764]
    modules = dict(e.db.read(original['missile'])['Modules'])
    movement = e.clone(modules['MouvementHandler']['ref'], 'fleet/yj18a/movement')
    modules['MouvementHandler'] = e.ref(e.patch(movement, Maxspeed=208000., MaxAcceleration=52000.))
    missile = e.patch(e.clone(original['missile'], 'fleet/yj18a/entity'),
                      Modules=list(modules.items()), ClassNameForDebug='Missile_YJ18A_WT_ANTISHIP',
                      _ShortDatabaseName='Descriptor_Missile_YJ18A_WT_ANTISHIP',
                      NameInMenuToken=YJ18.hex())
    ammo = e.patch(e.clone(89764, 'fleet/yj18a/ammo'), Name=YJ18.hex(), MissileDescriptor=e.ref(missile))
    report['ammunition'].append(dict(original, ammo=ammo, missile=missile))
    return ammo


def tomahawk(e, records, report):
    # The original TOMAHAWK shares its guided-bomb entity with air-delivered
    # weapons. Split both descriptors so the rest of those bombs stay bombs.
    src=records[151857]
    assert src['kind']==Kind.GUIDED_BOMB
    modules=dict(e.db.read(src['missile'])['Modules'])
    modules['TypeUnit']=e.ref(report['roles'][str(int(Kind.CRUISE))])
    missile=e.patch(e.clone(src['missile'],'fleet/tomahawk/entity'),
                    Modules=list(modules.items()),ClassNameForDebug='Missile_BGM109_WT_CRUISE',
                    _ShortDatabaseName='Descriptor_Missile_BGM109_WT_CRUISE',
                    NameInMenuToken=e.db.read(151857)['Name'])
    ammo=e.patch(e.clone(151857,'fleet/tomahawk/ammo'),MissileDescriptor=e.ref(missile))
    report['ammunition'].append(dict(src, ammo=ammo, missile=missile, kind=int(Kind.CRUISE)))
    return ammo


def wm(d, uid):
    return d.read(body(d, dict(d.read(uid)['Modules'])['WeaponManager']))


def mounts(d, uid):
    for tr in wm(d,uid)['TurretDescriptorList']:
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            mount=d.read(mr['ref'])
            yield tr['ref'],mount,mount['Ammunition']['ref']


def vertical_turrets(d, report):
    # Use real stock slots. The two side launchers share one UI stock index.
    slots = {int(uid): set(map(int, spec['vls']))
             for uid, spec in report['fleet']['spec']['loadouts'].items() if spec.get('vls')}
    slots[20268] = {2, 5}  # Kongo SM-2, not the two Harpoon racks
    orca = report['landing']['orca']
    slots[orca['ship']] = slots[orca['main']] = {1}
    tor = {c['unit'] for c in report['china']['cards'] if c['name'].strip() in ('HQ-17', 'HQ-17A')}
    assert len(tor) == 2
    slots.update({uid: {0} for uid in tor})
    turrets = set()
    for uid, wanted in slots.items():
        found = set()
        for t, m, a in mounts(d, uid):
            idx = m.get('SalvoStockIndex', 0)
            if idx not in wanted:
                continue
            assert idx not in found and d.read(a)['ProjectileType'] == 5, (uid, idx, a)
            found.add(idx)
            turrets.add(t)
        assert found == wanted, (uid, found, wanted)
    return turrets


def full_arcs(packed, report):
    e = APSEditor(packed)
    targets = vertical_turrets(e.db, report)
    for t in sorted(targets):
        old = e.db.read(t)
        fields = dict(AngleRotationMax=math.tau, AngleRotationMaxPitch=math.pi/2)
        if 'AngleRotationBase' in old:
            fields['AngleRotationBase'] = 0.
        changes = {k: v for k, v in fields.items() if not math.isclose(old[k], v, abs_tol=1e-6)}
        if changes:
            e.patch(t, **changes)
    packed, db = e.finish()
    verify_arcs(db, report)
    return packed, db


def verify_arcs(db, report):
    for t in vertical_turrets(db, report):
        row = db.read(t)
        assert math.isclose(row['AngleRotationMax'], math.tau, abs_tol=1e-6)
        assert math.isclose(row['AngleRotationMaxPitch'], math.pi/2, abs_tol=1e-6)
        assert row.get('AngleRotationBase', 0.) == 0.


def inventory(spec):
    vls=spec.get('vls',{})
    deck=spec.get('external',{})
    pack=spec.get('pack',{})
    assert sum(vls.values())+spec.get('reserve',0)==spec['cells']
    assert not (deck.keys() & vls.keys()) and pack.keys()<=vls.keys()
    return {int(k):n*pack.get(k,1) for k,n in (deck|vls).items()}


def apply(data, r):
    e=APSEditor(data)
    d=e.db
    assert d.read(20285)['ClassNameForDebug']=='Unit_Sovremenny'
    assert d.read(HE155)['PhysicalDamages']==7 and d.read(HE155)['SupplyCost']==240
    from weapon_targets.build_data import CONFIG
    import json
    spec=json.loads(CONFIG.read_bytes())['fleet']
    supply=spec['supply']
    ships=supply['units']
    assert set(ships)<=set(LARGE)
    donor=dict(d.read(supply['donor'])['Modules'])['Supply']
    baseline=d.read(body(d,donor))
    assert baseline['SupplyCapacity']==15000. and baseline['SupplyPriority']==10
    assert not baseline.get('DeploymentDuration') and not baseline.get('WithdrawalDuration')
    src=baseline['SupplyDescriptor']['ref']
    rates={k:v*supply['factor'] for k,v in d.read(src).items() if k.endswith('BySecond')}
    assert len(rates)==8 and supply['factor']==10
    speed=e.patch(e.clone(src,'fleet/supply/rates'),**rates)
    selector=e.selector(donor['ref'],'fleet/supply',SupplyDescriptor=e.ref(speed))[0]
    price=4*d.read(HE155)['SupplyCost']
    smoke=e.patch(e.clone(r['smoke_stock']['ammo'],'fleet/smoke'),SupplyCost=price)
    old_mount, = [m['ref'] for tr in wm(d,139313)['TurretDescriptorList']
                  for m in d.read(tr['ref'])['MountedWeaponDescriptorList']
                  if d.read(m['ref']).get('SalvoStockIndex')==SLOT]
    hidden=e.ref(e.patch(e.clone(old_mount,'fleet/smoke/mount'),Ammunition=e.ref(smoke)))
    # All four Sovremenny sectors, with separate stocks. These are logic
    # channels only. Keep the 056A's two existing physical FX points.
    arcs=[tr for tr,m,a in mounts(d,20285) if a==89686]
    assert len(arcs)==4
    records={x['ammo']:x for x in r['ammunition']}
    roles={x['ammo']:x for x in r['interceptors']}
    asm=anti_ship(e,records,r)
    bgm=tomahawk(e,records,r)
    overrides=[]
    copies={}
    def weapon(src, distance, key):
        if (src,distance) in copies:return copies[src,distance]
        # Native CIWS fire cadence and hit table, independent of the old AA gun.
        donor=89686 if src==89765 else src
        aid=e.clone(donor,key+'/round')
        patch=dict(PorteeMaximaleProjectile=float(round(distance*SCALE)))
        if src==89763 and distance>=2450:
            for k in ('TempsEntreDeuxTirs','TempsEntreDeuxSalves','NbTirParSalves','HitRollRule'):
                patch[k]=d.read(89686)[k]
        e.patch(aid,**patch)
        role=roles.get(src,{}).get('role')
        # Preserve the extended radar-gun and loitering permissions.
        role='NAVAL_AA' if src in SAM else 'RADAR_GUN' if role=='RADAR_GUN' else 'SHIP_DEF'
        radar=d.read(donor).get('Guidance')==1
        reach=patch['PorteeMaximaleProjectile']
        r['interceptors'].append(dict(ammo=aid,group=role,role=role,rule='radar' if radar else 'standard',
                                      base_range=reach/(1.5 if radar else 1.),range=reach,changed=True))
        if donor in records:
            r['ammunition'].append(dict(records[donor],ammo=aid))
        overrides.append([src,aid,distance])
        copies[src,distance]=aid
        return aid

    for uid in LARGE:
        unit=d.read(uid)
        assert unit['UnitMovingType']==9 and 'Option' not in unit.get('ClassNameForDebug','')
        mods=dict(unit['Modules'])
        if uid in ships:mods['Supply']=e.ref(selector)
        w=wm(d,uid)
        slots=list(w['Salves'])
        assert len(slots)==29 and slots[SLOT] in (-1,16),uid
        slots[SLOT]=CAPACITY
        if str(uid) in spec['loadouts']:
            counts=inventory(spec['loadouts'][str(uid)])
            for _,m,a in mounts(d,uid):
                idx=m.get('SalvoStockIndex',0)
                if idx not in counts:continue
                burst=d.read(a)['AffichageMunitionParSalve']
                assert burst==d.read(a)['NbTirParSalves'] and d.read(a)['ProjectileType']==5
                slots[idx],rem=divmod(counts.pop(idx),burst)
                assert rem==0 and slots[idx]>0
            assert not counts
        prefix=f'fleet/{uid}/'
        turrets=[]
        ciws=0
        for pos,row in enumerate(w['TurretDescriptorList']):
            tr=row['ref']
            mounts_in=d.read(tr)['MountedWeaponDescriptorList']
            out=[]
            key=prefix+str(pos)
            for mr in mounts_in:
                m=mr['ref']
                desc=d.read(m)
                stock=desc.get('SalvoStockIndex',0)
                if stock==SLOT:continue
                src=desc['Ammunition']['ref']
                if uid==139426 and src==89765:continue
                if uid in VLS_SHIPS and src==89764:
                    out.append(e.ref(e.patch(e.clone(m,key+'/asm'),Ammunition=e.ref(asm))))
                elif uid==151819 and src==151857:
                    out.append(e.ref(e.patch(e.clone(m,key+'/cruise'),Ammunition=e.ref(bgm))))
                elif uid in ESCORTS and (src in CIWS|RAM|SAM) and not (uid==139426 and src==89763):
                    dist=ESCORTS[uid]
                    if src in CIWS:
                        ciws+=1
                        if uid in CHINA:slots[stock]=ROUNDS
                    elif src in SAM:dist=round(d.read(src)['PorteeMaximaleProjectile']/SCALE)
                    elif src in RAM:dist=dist+1050
                    aid=weapon(src,dist,key)
                    out.append(e.ref(e.patch(e.clone(m,key+'/mount'),Ammunition=e.ref(aid))))
                else:out.append(mr)
            if not out:continue
            if uid==139426 and pos==2:
                # Attach smoke to an existing channel, not a new firing slot.
                out.append(hidden)
            elif uid!=139426 and pos+1==len(w['TurretDescriptorList']):
                out.append(hidden)
            edits=dict(MountedWeaponDescriptorList=out)
            if uid in US and any(d.read(m['ref'])['Ammunition']['ref'] in CIWS|RAM for m in mounts_in):
                # Several US cards inherited a single 60-degree side sector.
                edits.update(AngleRotationMax=math.tau,AngleRotationBase=0.)
            turrets.append(e.ref(e.patch(e.clone(tr,key+'/turret'),**edits)))
        if uid==139426:
            assert len(turrets)==3
            for j,tr in enumerate(arcs):
                key=prefix+'ciws'+str(j)
                idx=(2,4,5,6)[j]
                slots[idx]=ROUNDS
                source=d.read(tr)['MountedWeaponDescriptorList'][0]['ref']
                m=e.patch(e.clone(source,key+'/mount'),Ammunition=e.ref(weapon(89765,2100,key)),
                          EffectTag='weapon_effet_tag'+str(4+j%2),
                          SalvoStockIndex=idx,SalvoStockIndex_ForInterface=2)
                n=4+j
                turrets.append(e.ref(e.patch(e.clone(tr,key+'/turret'),TagIndex=n,Tag=f'tourelle{n}',
                    TargetPositionPhysicalPropertyName=f'TargetPositionTurret{n}',
                    FlyingTimeAndHitPhysicalPropertyName=f'FlyingTimeAndHit{n}',
                    MountedWeaponDescriptorList=[e.ref(m)])))
        if uid in CHINA and uid!=139426:assert ciws==4
        mods['WeaponManager']=e.ref(e.selector(mods['WeaponManager']['ref'],prefix+'manager',
                                    TurretDescriptorList=turrets,Salves=slots)[0])
        e.patch(uid,Modules=list(mods.items()))
    packed,after=e.finish()
    for row in r['ammunition'][len(records):]:
        r['categories'][Kind(row['kind']).name]+=1
    r['fleet']=dict(units=LARGE,spec=spec,yj18=asm,tomahawk=bgm,capacity=CAPACITY,ammo=smoke,price=price,source=HE155,
                    overrides=overrides,extensions=len(r['ammunition'])-len(records))
    return full_arcs(packed, r)

def header(report,guid):
    units=report['fleet']['units']
    return [f'inline constexpr unsigned fleet_capacity={CAPACITY};',
            'inline constexpr Guid oilers[]={'+','.join('Guid'+guid(i) for i in report['fleet']['spec']['supply']['units'])+'};',
            'inline constexpr Guid tomahawk'+guid(report['fleet']['tomahawk'])+';',
            'inline constexpr Guid yj18a'+guid(report['fleet']['yj18'])+';',
            'inline constexpr Guid fleet_smoke[]={'+','.join('Guid'+guid(i) for i in units)+'};']


def verify(before,actual,final,r,stage):
    old=APSEditor(before).db
    from copy import deepcopy
    check=deepcopy(r)
    cut=r['fleet']['ammo']
    for key in ('interceptors','ammunition'):
        if key=='ammunition':
            for row in check[key]:
                if row['ammo']>=cut:check['categories'][Kind(row['kind']).name]-=1
        check[key]=[row for row in check[key] if row['ammo']<cut]
    rebuilt,d=apply(before,check)
    assert check['categories']==r['categories']
    assert actual==rebuilt and check['fleet']=={k:v for k,v in r['fleet'].items() if k!='strike'}
    assert all(check[key]==r[key] for key in ('interceptors','ammunition'))
    affected = {t for t in vertical_turrets(d,r) if t<len(old.o)}
    assert {i for i in range(len(old.o)) if old.o[i]!=d.o[i]}==set(LARGE)|affected
    live=APSEditor(final).db
    verify_arcs(live,r)
    guid=lambda i:'{{'+','.join(map(str,bytes.fromhex(live.read(i)['DescriptorId'])))+'}}'
    assert '\n'.join(header(r,guid)) in (stage/'weapon_targets_data.h').read_text()
    assert live.read(cut)['SupplyCost']==960==live.read(HE155)['SupplyCost']*4
    assert not live.read(cut)['AffichageMenu'] and not live.read(cut)['TirReflexe']
    assert live.read(r['smoke_stock']['ammo'])['SupplyCost']==120
    perms={x['ammo']:x for x in r['interceptors']}
    origins={a:src for src,a,_ in r['fleet']['overrides']}
    for aid,src_id in origins.items():
        if src_id in (151854,156066):
            assert not live.read(aid).get('PorteeMaximaleHA') and not live.read(aid).get('Guidance')
            assert perms[aid]['role']=='SHIP_DEF'
    bgm=r['fleet']['tomahawk']
    assert [a for _,_,a in mounts(live,151819) if a in (bgm,151857)]==[bgm]
    entity=live.read(bgm)['MissileDescriptor']['ref']
    assert dict(live.read(entity)['Modules'])['TypeUnit']['ref']==r['roles'][str(int(Kind.CRUISE))]
    assert live.read(bgm)==dict(live.read(151857),DescriptorId=live.read(bgm)['DescriptorId'],MissileDescriptor={'ref':entity})
    aid=r['fleet']['yj18']
    assert VLS_SHIPS<=set(r['chi46']['vertical'])
    assert live.read(aid)['Name']==YJ18.hex()
    new=dict(live.read(live.read(aid)['MissileDescriptor']['ref'])['Modules'])
    src=dict(live.read(live.read(89764)['MissileDescriptor']['ref'])['Modules'])
    motion='MouvementHandler'
    assert {k for k in src if src[k]!=new[k]}=={motion}
    original=dict(d.read(d.read(89764)['MissileDescriptor']['ref'])['Modules'])
    assert live.read(body(live,new[motion]))==dict(d.read(body(d,original[motion])),Maxspeed=312000.,MaxAcceleration=62400.)
    for uid in LARGE:
        # No effect on models, embarkation, aircraft assignment or deck controllers.
        a,b=[dict(db.read(uid)['Modules']) for db in (old,d)]
        spec=r['fleet']['spec']
        oiler=uid in spec['supply']['units']
        assert {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}==({'WeaponManager','Supply'} if oiler else {'WeaponManager'})
        if oiler:
            current=live.read(body(live,dict(live.read(uid)['Modules'])['Supply']))
            original=old.read(body(old,dict(old.read(20272)['Modules'])['Supply']))
            assert current==dict(original,SupplyDescriptor=current['SupplyDescriptor'])
            fast=live.read(current['SupplyDescriptor']['ref'])
            assert fast.keys()==old.read(21).keys() and all(math.isclose(fast[k],v*10 if k.endswith('BySecond') else v,rel_tol=1e-6) for k,v in old.read(21).items())
            assert live.read(21)==old.read(21)
        if str(uid) in spec['loadouts']:
            expected=inventory(spec['loadouts'][str(uid)])
            for _,mount,ammo in mounts(live,uid):
                idx=mount.get('SalvoStockIndex',0)
                if idx in expected:
                    assert wm(live,uid)['Salves'][idx]*live.read(ammo)['AffichageMunitionParSalve']==expected.pop(idx)
            assert not expected
        assert wm(live,uid)==wm(d,uid)
        assert wm(live,uid)['Salves'][SLOT]==CAPACITY
        rows=list(mounts(live,uid))
        if uid in CHINA:
            expected=r['fleet']['yj18'] if uid in VLS_SHIPS else 89764
            assert [i for t,m,i in rows if i in (89764,r['fleet']['yj18'])]==[expected]*2
        s,=[m for _,m,aid in rows if m.get('SalvoStockIndex')==SLOT]
        assert s['Ammunition']['ref']==cut and s['SalvoStockIndex_ForInterface']==-1
        before_count=len(wm(old,uid)['TurretDescriptorList'])
        assert len(wm(live,uid)['TurretDescriptorList'])==before_count+(2 if uid==139426 else 0)
        for tr,m,aid in rows:
            if aid not in origins:continue
            perm=perms[aid]
            allowed=r['interception']['native_pairs'][perm['role']]
            assert {'SEAD','ATGM','ANTISHIP','CRUISE'}<=set(allowed)
            assert live.read(aid)['PorteeMaximaleProjectile']==perm['range']>0
            assert live.read(aid)['TirReflexe'] and not live.read(aid).get('InterdireTirReflexe')
        if uid in CHINA or uid in (162747,162777):
            guns=[(t,m.get('SalvoStockIndex',0),aid) for t,m,aid in rows if origins.get(aid) in CIWS]
            assert len(guns)==len({stock for _,stock,_ in guns})==4
            for j,(t,stock,aid) in enumerate(guns):
                assert wm(live,uid)['Salves'][stock]==28
                assert live.read(aid)['PorteeMaximaleProjectile']==round(ESCORTS[uid]*SCALE)
                if uid==139426:
                    assert all(live.read(aid)[k]==old.read(89686)[k] for k in
                               ('NbTirParSalves','HitRollRule','TempsEntreDeuxTirs','TempsEntreDeuxSalves'))
                    donor=[tr for tr,m,a in mounts(old,20285) if a==89686][j]
                    assert all(live.read(t)[k]==old.read(donor)[k] for k in
                               ('AngleRotationBase','AngleRotationMax','VitesseRotation'))
    print('PASS fleet private managers, 056A sectors, 071, smoke and 4-way permissions',len(LARGE))
