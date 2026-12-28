"""CN003, CN013, CN034 and their purchase lists on the frozen TEST roster."""
import json
import math
from awacs.build_data import body
from weapon_targets.c625 import DIST, appearance, mesh
from weapon_targets.type100 import SCV, DISTANCE, resource
from weapon_targets.z20 import ammunition

KEYS=('Z09CMD','ZBL09','SX2300','PCL161','PCL161L')


def extend(selected,units,weapons,config):
    from weapon_targets.china import MOD
    rows={v['platform']:v for v in json.loads(MOD.read_bytes())['cards']}
    for entry in config['cards']:
        u=units[entry['platform']]
        row=rows[u['id']]
        spec={k:row[k] for k in ('platform','photo','name','donor','id')}
        spec.update(fields=u['fields'],domain=u['domain'],role=u['class'],branch=u['branch'],
                    slots=[],tags=[],smoke=u['active_smoke_count'])
        spec.update(entry)
        key=spec.get('vehicle')
        if key in ('ZBL09','Z09CMD'):
            load,=units['CHI_23c16994b5']['loadouts']
            ap,he,_,_=ammunition(load,weapons,['30mm','30mm','ATGM','GPMG'])
            assert ap['stock']==he['stock']==500
            spec.update(ground=True,slots=[ap,he],layout=['30mm'],mount_slots=[0,1])
            if key=='Z09CMD':
                spec['tags']=['CMD']
                spec['slots'].append(dict(label='HJ-73',stock=2,anchor=82145))
                spec.update(layout=['30mm','HJ-73'],mount_slots=[0,1,2],sources={'1':82145})
        elif key in ('PCL161','PCL161L'):
            load,=[l for l in u['loadouts'] if l['id']=='L_f24147dc0d67']
            shell,_=ammunition(load,weapons,['155mm HE','HMG'])
            assert shell['stock']==48
            link=key=='PCL161L'
            flash=dict(label='FLASH ILLUM',stock=shell['stock'],anchor=133437)
            spec.update(ground=True,slots=[shell,flash],mount_slots=[0,1],layout=['155mm'],
                        tags=['ILLUM','LINK'] if link else ['ILLUM'],pcl=True)
            if link:
                spec['impact_vision']=config['impact_vision']
        elif u['class']=='INFANTRY':
            load,=u['loadouts']
            slots=list(ammunition(load,weapons,entry['labels']))
            spec.update(ground=True,passenger=True,slots=slots,branch='INF',rides=[])
            if u['id']=='CHI_820f78522f':
                spec['scout']=next(a['overrides'] for a in u['abilities'] if a['mechanism_id']=='fpv' and a['enabled'])
            else:
                spec['sources']={'1':89965}
        else:
            assert entry['truck']=='SX2300' and u['fields']['supply_capacity']==2400
        selected.append(spec)
    by_id={s['serializer_id']:s for s in selected if 'serializer_id' in s}
    for group,name in [('zbl_passengers','ZBL-09'),('scv_passengers',SCV)]:
        for sid in config[group]:
            rides=by_id[sid]['rides']
            if name not in rides:
                rides.append(name)


def stations(spec,d,turrets,stocks,clone,ref):
    key=spec.get('vehicle')
    if key in ('Z09CMD','ZBL09'):
        tr=turrets[0]['ref']
        ap,he,missile=d.read(tr)['MountedWeaponDescriptorList']
        mounts=[ap,he]
        if key=='Z09CMD':
            mounts.append(ref(clone(missile['ref'],'hj73',Ammunition=ref(82145),SalvoStockIndex=1,
                                    SalvoStockIndex_ForInterface=1)))
        stocks[:]=[-1]*len(stocks)
        return [ref(clone(tr,'single',MountedWeaponDescriptorList=mounts))]
    if spec.get('pcl'):
        tr,=turrets
        mounts=d.read(tr['ref'])['MountedWeaponDescriptorList']
        assert [d.read(x['ref'])['Ammunition']['ref'] for x in mounts]==[82580,82581]
        stocks[:]=[-1]*len(stocks)
        return [ref(clone(tr['ref'],'single',AngleRotationBasePitch=0.,AngleRotationMaxPitch=math.radians(59)))]
    if 'scout' in spec:
        # Rifle, launcher and MG occupy counters 0..2. Keep the original
        # ten-man group and give its recon drones a separate reserve.
        inv=d.read(d.read(body(d,dict(d.read(18889)['Modules'])['WeaponManager']))['TurretDescriptorList'][1]['ref'])
        fpv=inv['MountedWeaponDescriptorList'][1]['ref']
        inv=clone(fpv,'scout-stock',SalvoStockIndex=3,SalvoStockIndex_ForInterface=3)
        tr=turrets[1]['ref']
        mounts=d.read(tr)['MountedWeaponDescriptorList']+[ref(inv)]
        stocks[3]=spec['scout']['carried']
        return [turrets[0],ref(clone(tr,'scout',MountedWeaponDescriptorList=mounts))]
    return turrets


def visuals(e,mods,high,own,original,key):
    d=e.db
    changes={}
    if key in ('ZBL09','Z09CMD'):
        changes['Operators']=[op for op in original['Operators']
                              if d.read(op['ref']).get('OperatorId')!='tourelle2']
        changes['Actions']=[x for x in original['Actions'] if x[0][0]!='weapon_effet_tag3'
                            and (key=='Z09CMD' or x[0][0]!='weapon_effet_tag4')]
    if key=='Z09CMD':
        # Keep the native BRDM HJ-73 selectors. The two stores are the
        # first missile bank, independent of the shared 30 mm counter.
        info=own(60516,'pair',Count=2)
        con=own(48085,'inventory',MeshDescriptor=high,WeaponInfos=[info])
        mods['MissileCarriage']=e.ref(e.selector(21889,'cn003/hj73',Connoisseur=con)[0])
        mods['TurretSkeleton']=own(21890,'skeleton',MeshDescriptor=high)
        changes['SubDepictionGenerators']=[own(60514,'display',MissileCarriageConnoisseur=con,
                                                Missiles=d.read(60514)['Missiles'][:2])]
    return changes


def shell(spec,idx,changes):
    f=spec['slots'][0]['ground_fields']
    changes.update(AffichageMunitionParSalve=f['display_rounds'],NbTirParSalves=f['shots_per_salvo'],
                   PorteeMaximale=f['ground_max_m']*DISTANCE,PorteeMinimale=f['ground_min_m']*DISTANCE,
                   PorteeMaximaleBateaux=0.,PorteeMinimaleBateaux=0.,TempsDeVisee=float(f['aim_s']),
                   TempsEntreDeuxTirs=float(f['shot_interval_s']),TempsEntreDeuxSalves=float(f['salvo_interval_s']),
                   DispersionAtMinRange=f['dispersion_min_m']*DISTANCE,
                   DispersionAtMaxRange=f['dispersion_max_m']*DISTANCE,
                   SupplyCost=f['supply_cost'],TirReflexe=False,InterdireTirReflexe=True)
    if idx==0:
        changes.update(PhysicalDamages=float(f['physical']),SuppressDamages=float(f['suppression']),
                       RadiusSplashPhysicalDamages=f['blast_radius_m']*DISTANCE,
                       RadiusSplashSuppressDamages=f['suppression_radius_m']*DISTANCE,RayonPinned=f['pinned_radius_m']*DISTANCE)
    else:
        changes.update(AffichageMenu=False)


def observer(e,report,specs):
    # A team-owned, short-lived scanner at the scattered hit, with no
    # selection, damage, movement, weapon, visibility or halo.
    d=e.db
    db=report['china']
    card,=[c for c in db['cards'] if c.get('vehicle')=='PCL161L']
    cfg=specs[card['id']]['impact_vision']
    radius=cfg['metres']*DISTANCE
    def own(src,key,**fields):
        return e.ref(e.patch(e.clone(src,'pcl/observer/'+key),**fields))
    mods=dict(d.read(133443)['Modules'])
    del mods['Halo']
    mods['Position']=own(133450,'position',Radius=0.,InGeoDb=True)
    donor=dict(d.read(18889)['Modules'])
    mods['ScannerConfiguration']=own(body(d,donor['ScannerConfiguration']),'vision',
        PorteeVision=radius,OpticalStrength=float(cfg['optics']),OpticalStrengthAltitude=0.,
        DetectionTBA=0.,PorteeVisionTBA=0.,SpecializedOpticalStrengths=[[4,0.],[6,0.]],
        SpecializedDetections=[[4,0.],[6,0.]])
    mods['Scanner']=donor['Scanner']
    marker=own(133443,'unit',Modules=list(mods.items()),ClassNameForDebug='Marker_RD_PCL',
               _ShortDatabaseName='Descriptor_Marker_RD_PCL')
    db['pcl']=dict(observer=marker['ref'],ticks=cfg['seconds']*5,
                   flash=[c['equipment'][1]['ammo'] for c in db['cards'] if specs[c['id']].get('pcl')],
                   link=[w['ammo'] for w in card['equipment']])


def registry(lines,db,guid):
    pcl=db.get('pcl')
    if pcl:
        lines.append('inline const Guid pcl_observer'+guid(pcl['observer'])+';')
        lines.append('inline constexpr unsigned pcl_ticks='+str(pcl['ticks'])+';')
        for name in ('link','flash'):
            lines.append('inline const std::array<Guid,2> pcl_'+name+'{{'+','.join('Guid'+guid(i) for i in pcl[name])+'}};')
        lines.append('#define RD_PCL_IMPACT 1')


def verify(d,db,specs,spk,stage,guid):
    from weapon_targets.wz8 import check_airframe_buffer
    roster={c['serializer_id']:c for c in db['cards']}
    units={c['unit']:sid for sid,c in roster.items()}
    def mods(sid):
        return dict(d.read(roster[sid]['unit'])['Modules'])
    def read(sid,key):
        return d.read(body(d,mods(sid)[key]))
    def weapons(sid):
        tr,=read(sid,'WeaponManager')['TurretDescriptorList']
        return [d.read(x['ref']) for x in d.read(tr['ref'])['MountedWeaponDescriptorList']]
    def ammo(sid):
        return [d.read(x['Ammunition']['ref']) for x in weapons(sid)]
    def rides(sid):
        return [units[x['ref']] for x in read(sid,'Transportable')['TransportListAvailableForSpawn']]
    header=(stage/'weapon_targets_data.h').read_text()
    for sid,key in enumerate(KEYS,1041):
        c=roster[sid]
        assert c.get('vehicle',c.get('truck'))==key
        assert d.read(c['unit'])['Factory']==[3,8,3,13,13][sid-1041]
        art=d.read(appearance(d,mods(sid)['ApparenceModel']))
        assert not art.get('SubDepictions') and len(art['DepictionAlternatives'])==6
        assert d.read(mesh(d,art)['ref'])['FileName']==resource(key)
        data=(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
        assert b'Deformer' in data and b'woodland_hd.png' not in data
        for side in 'GD':
            for n in range(1,5 if sid<1043 else 4):
                assert f'Roue_{side}{n}'.encode() in data
        check_airframe_buffer(spk,key.lower().encode())
        if sid==1043:
            assert read(sid,'Supply')['SupplyCapacity']==2400
            assert 'WeaponManager' not in mods(sid)
            continue
        assert b'Fx_Tourelle1_Tir_01' in data
        assert ('CommandManager' in mods(sid))==(sid==1041)
        assert ('Transporter' in mods(sid))==(sid==1042)
        if sid in (1041,1042):
            assert bool(read(sid,'Position').get('MustUpdateZoneIndice'))==(sid==1041)
            assert mods(sid)['Position']==dict(d.read(18709 if sid==1041 else 18708)['Modules'])['Position']
            assert all(a['Caliber']==d.read(89964)['Caliber'] for a in ammo(sid)[:2])
            assert c['smoke']==(6 if sid==1041 else 3)
            assert ('MissileCarriage' in mods(sid))==(sid==1041)
            assert [m.get('SalvoStockIndex',0) for m in weapons(sid)]==([0,0,1] if sid==1041 else [0,0])
            assert all((f'AA_1_{n}'.encode() in data)==(sid==1041) for n in (1,2))
            assert [v['AffichageMunitionParSalve']*c['stocks'][0] for v in ammo(sid)[:2]]==[500,500]
            if sid==1041:
                con=read(sid,'MissileCarriage')['Connoisseur']
                assert d.read(con['ref'])['MeshDescriptor']==mesh(d,art)
                gen,=art['SubDepictionGenerators']
                items=d.read(gen['ref'])['Missiles']
                assert [d.read(t['ref'])['MissileIndex'] for t in items]==[1,2]
                assert ammo(sid)[2]['MissileDescriptor']==d.read(82145)['MissileDescriptor']
                assert ammo(sid)[2]['AffichageMunitionParSalve']*c['stocks'][1]==2
                for n,item in enumerate(items,1):
                    dep=d.read(d.read(item['ref'])['Depiction']['ref'])
                    assert d.read(dep['Selector']['ref'])['PhysicalProperty']==f'tourelle1_missile_{n}'
            continue
        he,flash=ammo(sid)
        assert he['Name']!=flash['Name'] and he['AffichageMenu'] and not flash['AffichageMenu']
        assert he['Caliber']==flash['Caliber']==d.read(82580)['Caliber']
        assert he['PhysicalDamages']==7 and flash['PhysicalDamages']==0
        assert 'SmokeDescriptor' not in he and 'SmokeDescriptor' in flash
        assert all(m.get('SalvoStockIndex',0)==m.get('SalvoStockIndex_ForInterface',0)==0 for m in weapons(sid))
        assert c['stocks'][:2]==[16,-1]
        assert he['NbTirParSalves']==flash['NbTirParSalves']==he['AffichageMunitionParSalve']==flash['AffichageMunitionParSalve']==3
        assert he['PorteeMaximale']==flash['PorteeMaximale']==24500*520/7
    assert db['pcl']['link']==[m['Ammunition']['ref'] for m in weapons(1045)]
    assert db['link_indirect']==db['pcl']['link']+[
        item['ammo'] for c in db['cards']
        if specs[c['id']]['role'] in ('MLRS','HEAVY_MISSILE_TEL') and 'LINK' in specs[c['id']]['tags']
        for item in c['equipment']]
    assert db['pcl']['flash']==[weapons(i)[1]['Ammunition']['ref'] for i in (1044,1045)]
    observer=db['pcl']['observer']
    modules=dict(d.read(observer)['Modules'])
    assert set(modules)=={'Position','TypeUnit','Scanner','ScannerConfiguration','LinkTeam'}
    scan=d.read(body(d,modules['ScannerConfiguration']))
    assert scan['OpticalStrength']==220 and math.isclose(scan['PorteeVision'],1000*DISTANCE,rel_tol=1e-6)
    assert not scan['DetectionTBA'] and not any(r[1] for r in scan['SpecializedDetections'])
    assert 'pcl_observer'+guid(observer) in header and db['pcl']['ticks']==75
    assert [sid for sid in roster if 'GroupeCombat' in mods(sid) and 1042 in rides(sid)]==[1012,1013,1038,1039,1040,1046]
    assert [sid for sid in roster if 'GroupeCombat' in mods(sid) and 1009 in rides(sid)]==[1010,1011,1047]
    assert roster[1047]['name']=='lijian 20'
    assert roster[1046]['stocks'][3]==2
    assert all(read(sid,'Damage')['MaxDamages']==10 for sid in (1046,1047))
    print('PASS: ZBL-09 command/transport, HJ-73 pair, SX2300, PCL-161 shared stock, impact vision, SCV squads')
