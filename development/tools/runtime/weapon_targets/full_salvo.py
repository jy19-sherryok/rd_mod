"""Su-27PU only. The map order shares the original rack, never the flight range."""
import math
from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.classification import Kind


def loadout(d, unit):
    assert d.read(unit)['ClassNameForDebug']=='Unit_Su30_URSS'
    mods=dict(d.read(unit)['Modules'])
    wm=d.read(body(d,mods['WeaponManager']))
    flight=d.read(body(d,mods['MouvementHandler']))
    radius=d.read(flight['PhysicsConfiguration']['ref'])['AgilityRadiusInMeter']
    assert math.isfinite(radius) and radius>0
    return mods,wm,radius


def build(packed, report, config):
    e=APSEditor(packed)
    d,ref=e.db,e.ref
    unit=config['unit']
    mods,wm,radius=loadout(d,unit)
    records={r['ammo']:r for r in report['ammunition']}
    candidates=[]
    for tr in wm['TurretDescriptorList']:
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            mount=d.read(mr['ref'])
            aid=mount['Ammunition']['ref']
            if (records.get(aid,{}).get('kind')==Kind.RADAR_AAM
                    and d.read(aid).get('IsFireAndForget')):
                candidates.append((tr,mr,aid))
    # A future second radar rack must be accounted for explicitly.
    (tr,mr,source),=candidates
    original=d.read(source)
    stock=d.read(mr['ref'])['SalvoStockIndex']
    capacity=wm['Salves'][stock]
    assert original['Guidance']==1 and original['NbTirParSalves']==1 and capacity>0
    key='su27pu/full-salvo/'
    donor=original['MissileDescriptor']['ref']
    missile=e.clone(donor,key+'entity')
    mm=dict(d.read(donor)['Modules'])
    scan=e.clone(body(d,mods['ScannerConfiguration']),key+'scanner')
    air=dict(d.read(body(d,mods['ScannerConfiguration']))['SpecializedDetections'])[4]
    e.patch(scan,OpticalStrengthAltitude=float(config['air_optics']),OpticalStrength=0.,
            PorteeVision=0.,DetectionTBA=0.,PorteeVisionTBA=0.,
            SpecializedDetections=[[4,air]],SpecializedOpticalStrengths=[[6,0.]])
    mm.update(ScannerConfiguration=ref(scan),Scanner=ref(body(d,mods['Scanner'])),
              Visibility=ref(body(d,mods['Visibility'])))
    e.patch(missile,Modules=list(mm.items()),ClassNameForDebug='Missile_RD_FullSalvo',
            _ShortDatabaseName='Descriptor_Missile_RD_FullSalvo')
    ammo=e.clone(source,key+'link')
    e.patch(ammo,MissileDescriptor=ref(missile))
    assert ammo in e.topo
    report['ammunition'].append(dict(records[source],ammo=ammo,missile=missile))
    report['fixed_wing'].append(missile)
    report['categories'][Kind.RADAR_AAM.name]+=1

    # Smoke Pos owns the temporary point and cancellation. The private order
    # has no automatic or air channel. Its map extent never reaches the round.
    command=e.clone(source,key+'point-order')
    smoke=d.read(89035)
    minimum=2*radius*520/7
    e.patch(command,SmokeDescriptor=smoke['SmokeDescriptor'],WeaponCursorType=smoke['WeaponCursorType'],
            TirIndirect=True,TirReflexe=False,InterdireTirReflexe=True,AffichageMenu=False,
            PorteeMaximale=config['point_limit_units'],PorteeMinimale=minimum,
            PorteeMaximaleHA=0.,PorteeMinimaleHA=0.,PorteeMaximaleProjectile=0.,
            MissileDescriptor=ref(missile))
    mount=e.clone(mr['ref'],key+'mount')
    e.patch(mount,Ammunition=ref(command))
    turret=e.clone(tr['ref'],key+'turret')
    e.patch(turret,MountedWeaponDescriptorList=d.read(tr['ref'])['MountedWeaponDescriptorList']+[ref(mount)])
    turrets=[ref(turret) if t==tr else t for t in wm['TurretDescriptorList']]
    mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],key+'weapons',TurretDescriptorList=turrets)[0])
    e.patch(unit,Modules=list(mods.items()))
    report['full_salvo']=dict(unit=unit,stock=stock,capacity=capacity,source=source,ammo=ammo,
        command=command,missile=missile,mount=mount,turret=turret,scanner=scan,minimum=minimum)
    return e.finish()


def header(info,guid):
    return [f'inline const Guid salvo_{k}{guid(info[k])};' for k in ('unit','source','ammo','command')]+[
        f'inline constexpr unsigned salvo_{k}={info[k]};' for k in ('stock','capacity')]+[
        f'inline constexpr double salvo_minimum={info["minimum"]!r};']


def verify(old,d,report,config):
    r=report['full_salvo']
    assert 'full-salvo' in report['components'] and r['unit']==config['unit']==20809
    before,original,radius=loadout(old,r['unit'])
    after,wm,current=loadout(d,r['unit'])
    assert current==radius and r['minimum']==2*radius*520/7
    assert after==dict(before,WeaponManager=after['WeaponManager'])
    assert d.read(r['unit'])==dict(old.read(r['unit']),Modules=d.read(r['unit'])['Modules'])
    assert wm==dict(original,TurretDescriptorList=wm['TurretDescriptorList'])
    assert wm['Salves'][r['stock']]==r['capacity']==6 and r['stock']==3
    assert len(original['TurretDescriptorList'])==len(wm['TurretDescriptorList'])
    for a,b in zip(original['TurretDescriptorList'],wm['TurretDescriptorList']):
        if b['ref']!=r['turret']:
            assert a==b
            continue
        turret=old.read(a['ref'])
        mounts=turret['MountedWeaponDescriptorList']
        assert d.read(b['ref'])==dict(turret,MountedWeaponDescriptorList=mounts+[{'ref':r['mount']}])
        base=old.read(mounts[0]['ref'])
        assert base['Ammunition']['ref']==r['source'] and base['SalvoStockIndex']==r['stock']
        assert d.read(r['mount'])==dict(base,Ammunition={'ref':r['command']})
    assert {'ref':r['turret']} in wm['TurretDescriptorList']
    source=d.read(r['source'])
    command,ammo=d.read(r['command']),d.read(r['ammo'])
    assert len({a['DescriptorId'] for a in (source,command,ammo)})==3
    assert command['SmokeDescriptor']==d.read(89035)['SmokeDescriptor'] and command['TirIndirect']
    assert not command['TirReflexe'] and not command['AffichageMenu'] and not command['PorteeMaximaleHA']
    assert command['PorteeMaximale']==config['point_limit_units']
    assert math.isclose(command['PorteeMinimale'],r['minimum'],rel_tol=1e-6)
    assert ammo==dict(source,DescriptorId=ammo['DescriptorId'],MissileDescriptor={'ref':r['missile']})
    assert source['MissileDescriptor']!=ammo['MissileDescriptor'] and 'SmokeDescriptor' not in ammo
    mm=dict(d.read(r['missile'])['Modules'])
    native=dict(d.read(source['MissileDescriptor']['ref'])['Modules'])
    assert mm.keys()-native.keys()=={'ScannerConfiguration','Scanner','Visibility'}
    assert all(mm[k]==v for k,v in native.items() if k!='ApparenceModel')
    scanner=d.read(mm['ScannerConfiguration']['ref'])
    assert scanner['OpticalStrengthAltitude']==config['air_optics']
    assert not scanner['OpticalStrength'] and not scanner['DetectionTBA']
    assert scanner['SpecializedDetections']==[[4,dict(d.read(body(d,after['ScannerConfiguration']))['SpecializedDetections'])[4]]]
    assert mm['Scanner']=={'ref':body(d,after['Scanner'])} and mm['Visibility']=={'ref':body(d,after['Visibility'])}
    tags={row['id']:set(row['tags']) for row in report['ammo_tags']['ammo']}
    assert {'DATALINK','OWN_VISION','AUTO_ACQUIRE','FIXED_WING_AAM'}<=tags[r['ammo']]
    assert 'DATALINK' not in tags[r['source']] | tags[r['command']]
