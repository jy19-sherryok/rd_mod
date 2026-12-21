"""Two independent Chinese vehicles and their squad options above the TEST baseline."""
import hashlib
import json
import math

from awacs.build_data import body
from fpv.build_data import ROOT, Edat, MEMBER
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import WORK, DIST, mesh, appearance

STOCK=ROOT/'development/build/source-game/Data/WarGame/PC'
RESTORE=(20061,20189,42368,54364,54366,54367,72152,
         20066,54386,20067,42407,72211,42405,72210,54394,88704,88703,54392,88699,42402,54391)
VEHICLES=('Z100','Z100FS')
PASSENGERS=('CHI_a49504d6e3','CHI_82e79bba01','CHI_2760d4ea44','CHI_4f0bbbfd9a')
SCV='Type-100 SCV'
DISTANCE=520/7
RACK_SIZE=4
# BMPT stock order -> SCV stock and interface order.
SCV_SLOTS=(2,1,0)


def plan(units,weapons):
    from weapon_targets.china import MOD
    records={v['platform']:v for v in json.loads(MOD.read_bytes())['cards']}
    for platform in ('CHI_80482d86e9','CHI_4663457c10',*PASSENGERS):
        u=units[platform]
        record=records[platform]
        load,=[l for l in u['loadouts'] if l['id']==record['id']]
        spec={k:record[k] for k in ('id','platform','name','price','donor','photo')}
        spec.update(fields=u['fields'],role=u['class'],domain=u['domain'],branch=u['branch'],
                    smoke=u['active_smoke_count'],tags=[],slots=[],ground=True)
        labels=['QBZ-191','GPMG','Light AT']
        if platform in PASSENGERS:
            spec.update(rides=[SCV],branch='INF',serializer_id=1010+PASSENGERS.index(platform))
            if len(load['slots'])==2:
                labels=['QBZ-192','QBU-191']
        elif record['vehicle']=='Z100':
            spec.update(price=220,vehicle='Z100',gun='105mm ZTZ-100')
            labels=[spec['gun'],spec['gun'],'QJC-89','7.62mm GPMG']
        else:
            abilities={v['mechanism_id']:v['overrides'] for v in u['abilities'] if v['enabled']}
            spec.update(name=SCV,price=80,vehicle='Z100FS',frame=18767,donor=20195,
                        layout=['AC','AGL','HJ-10'],mapping={'0':2,'1':1,'2':0},link_slot=0,
                        tags=['LINK','FPV','EW','TOP','ILLUM'],ew=abilities['ground_ew'],fpv=abilities['fpv'])
            labels=['30mm','AGL','HJ-10']
        for s,label in zip(load['slots'],labels,strict=True):
            w=weapons[s['weapon_id']]
            f=w['fields']|s['overrides']
            if spec.get('gun') and f['damage_type']=='KE':
                f.update(arme_code=27,ap_rung=23)
            if spec.get('vehicle')=='Z100FS' and label=='HJ-10':
                # Same two counters as the retail Chaparral. Supply stocks
                # are expressed in complete salvos, not single rounds.
                f.update(shots_per_salvo=RACK_SIZE,display_rounds=RACK_SIZE,salvo_interval_s=20)
                assert load['magazines'][s['magazine']]==8
            spec['slots'].append(dict(anchor=w['retail_ammo_id'],label=label,ground_fields=f,
                                      stock=load['magazines'][s['magazine']],move=s['fire_on_move']))
        yield spec


def restore(editor):
    # Use the pristine 131544 snapshot, not the already patched installation.
    retail=APSEditor(Edat(STOCK/'131544/NDF_Win.dat').get(MEMBER)).db
    for oid in RESTORE:
        old=editor.db.read(oid)
        target=retail.read(oid)
        assert editor.db.cls(oid)==retail.cls(oid) and not old.keys()-target.keys()
        editor.patch(oid,**{k:v for k,v in target.items() if old.get(k)!=v})


def configure(spec,d,m,changes,module):
    f=spec['fields']
    changes.update(IsPrototype=f['prototype'],ProductionTime=f['deploy_time_s'],HitRollSizeModifier=float(f['size_modifier']))
    if spec.get('vehicle'):
        m['Visibility']=module(m['Visibility']['ref'],'ground-visibility',UnitStealthBonus=float(f['stealth']))
        m['Fuel']=module(m['Fuel']['ref'],'fuel',FuelCapacity=float(f['fuel']),FuelMoveDuration=float(f['endurance_s']))
    if spec['name']==SCV:
        assert 'Transporter' in m and f['transport_capacity']==15
        m['Halo']=dict(d.read(128043)['Modules'])['Halo']
        changes['UnitTypeTokens']=list(dict.fromkeys(t for uid in (18880,18881) for t in d.read(uid)['UnitTypeTokens']))


def tune(e,src,path,slot,changes,aid,scv,idx,mount_changes):
    f=slot['ground_fields']
    rule=e.patch(e.clone(src['HitRollRule']['ref'],path+'rule'),HitProbability=f['accuracy']/100.,
                 HitProbabilityWhileMoving=f['moving_accuracy']/100.)
    assert slot['stock']%f['display_rounds']==0
    changes.update(PhysicalDamages=float(f['physical']),SuppressDamages=float(f['suppression']),
                   HitRollRule=e.ref(rule),NbTirParSalves=f['shots_per_salvo'],
                   AffichageMunitionParSalve=f['display_rounds'],NbrProjectilesSimultanes=f['simultaneous'],
                   TempsEntreDeuxTirs=float(f['shot_interval_s']),TempsEntreDeuxSalves=float(f['salvo_interval_s']),
                   TempsDeVisee=float(f['aim_s']),SupplyCost=f['supply_cost'])
    mount_changes['TirEnMouvement']=bool(slot['move'])
    if 'Arme' in src:
        changes['Arme']=f['arme_code']
    if aid==82055:
        changes.update(Arme=4+f['ap_rung'],PhysicalDamages=1.)
    if scv:
        mount_changes.update(SalvoStockIndex=SCV_SLOTS[idx],SalvoStockIndex_ForInterface=SCV_SLOTS[idx])
    if scv and idx==0:
        assert f['ap_rung']==30 and f['damage_type']=='HEAT'
        changes.update(Arme=64,PhysicalDamages=1.,IsFireAndForget=True)
    for suffix,prefix in [('','ground'),('TBA','helo'),('HA','air'),('Bateaux','ship')]:
        for word,bound in [('Maximale','max'),('Minimale','min')]:
            key='Portee'+word+suffix
            distance=f[prefix+'_'+bound+'_m']
            if distance or key in src:
                changes[key]=distance*DISTANCE
    for name,key in [('RadiusSplashPhysicalDamages','blast_radius_m'),
                     ('RadiusSplashSuppressDamages','suppression_radius_m'),('RayonPinned','pinned_radius_m')]:
        changes[name]=f[key]*DISTANCE


def appearance_for(e,link,own,filename):
    d=e.db
    app=body(d,link)
    dep=d.read(app)['Depiction']['ref']
    tid=appearance(d,link)
    art=d.read(tid)
    assert len(art['DepictionAlternatives'])==1
    alt=art['DepictionAlternatives'][0]['ref']
    resource=own(d.read(alt)['MeshDescriptor']['ref'],'asset',FileName=filename)
    view=own(alt,'view',MeshDescriptor=resource)
    tp=own(tid,'template',DepictionAlternatives=[view])
    return own(app,'app',Depiction=own(dep,'carrier',DepictionTemplate=tp))


def resource(name):
    return f'GameData:/Assets/3D/Units/ZZ_XJU9_{name}_CHI/ZZ_XJU9_{name}_CHI.Ase2NdfBin'


def missile(e,src,path,changes,fields):
    d=e.db
    def own(i,key,**kwargs):
        return e.ref(e.patch(e.clone(i,path+key),**kwargs))
    projectile=src['MissileDescriptor']['ref']
    m=dict(d.read(projectile)['Modules'])
    link=dict(d.read(d.read(133466)['MissileDescriptor']['ref'])['Modules'])
    for k in ('ScannerConfiguration','Scanner','Visibility'):
        m[k]=link[k]
    strength=float(fields['datalink_optics'])
    m['ScannerConfiguration']=own(body(d,m['ScannerConfiguration']),'vision',OpticalStrength=strength,
                                   OpticalStrengthAltitude=strength,SpecializedOpticalStrengths=[[6,strength]])
    m['ApparenceModel']=appearance_for(e,m['ApparenceModel'],own,resource('ZHJ10'))
    changes['MissileDescriptor']=own(projectile,'flight',Modules=list(m.items()),
        ClassNameForDebug='Projectile_RD_SCV',_ShortDatabaseName='Descriptor_Projectile_RD_SCV')


def stores(e,mods,high,own):
    d=e.db
    info=own(68155,'info',WeaponIndex=3,Count=RACK_SIZE)
    con=own(52199,'con',MeshDescriptor=high,WeaponInfos=[info])
    mods['MissileCarriage']=e.ref(e.selector(26883,'scv/rack',Connoisseur=con)[0])
    show,hide=d.read(97980)['DepictionAlternatives']
    asset=own(d.read(show['ref'])['MeshDescriptor']['ref'],'payload',FileName=resource('ZHJ10'))
    visible=own(show['ref'],'visible',MeshDescriptor=asset)
    entries=[]
    for n in range(1,RACK_SIZE+1):
        prop=own(105065,f'flag/{n}',PhysicalProperty=f'tourelle3_missile_{n}')
        choice=own(97980,f'choice/{n}',DepictionAlternatives=[visible,hide],Selector=prop)
        entries.append(own(86470,f'item/{n}',WeaponIndex=3,MissileIndex=n,Depiction=choice))
    return [own(68147,'display',Missiles=entries,MissileCarriageConnoisseur=con)]


def fpv(e,report,spec):
    d=e.db
    def own(i,key,**kwargs):
        return e.ref(e.patch(e.clone(i,'scv/fpv/'+key),**kwargs))
    def mod(m,k,**kwargs):
        i=m[k]['ref']
        if d.cls(i)=='TModuleSelector':
            m[k]=e.ref(e.selector(i,'scv/fpv/'+k,**kwargs)[0])
        else:
            m[k]=own(i,k,**kwargs)
    src=133646
    m=dict(d.read(src)['Modules'])
    company=own(133647,'company',ClassNameForDebug='Company_RD_SCV_FPV',
                _ShortDatabaseName='Descriptor_Company_RD_SCV_FPV')
    mod(m,'CompanyUnit',CompanyDescriptor=company)
    mod(m,'TypeUnit',MotherCountry='CHI')
    common=d.read(body(d,m['Damage']))['CommonDamageDescriptor']['ref']
    armor=d.read(common)['BlindageProperties']['ref']
    faces=d.read(armor)
    assert len(faces)==4 and all(d.read(v['ref'])['BaseBlindage']==5 for v in faces.values())
    assert d.read(81198)['BaseBlindage']==6
    private=own(armor,'armor',**{k:e.ref(81198) for k in faces})
    mod(m,'Damage',CommonDamageDescriptor=own(common,'health',BlindageProperties=private))
    f=spec['fpv']
    assert f['airborne_per_operator']==f['carried']==2 and f['speed_kmh']==200 and f['drone_hp']==5
    optics=float(f['strike_variant']['optical_strength'])
    mod(m,'ScannerConfiguration',OpticalStrength=optics,OpticalStrengthAltitude=optics,
        SpecializedOpticalStrengths=[[6,optics]])
    m['ApparenceModel']=appearance_for(e,m['ApparenceModel'],own,resource('ZFPV100'))
    chance=f['accuracy_pct']/100.
    accuracy=own(127467,'accuracy',HitProbability=chance,HitProbabilityWhileMoving=chance)
    mounts=[]
    params={}
    for row in d.read(127472)['MountedWeaponDescriptorList']:
        aid=d.read(row['ref'])['Ammunition']['ref']
        he=aid==127470
        k='he' if he else 'heat'
        ammo=own(aid,k,HitRollRule=accuracy,Arme=3 if he else 34+f['heat_ap'],
                 PhysicalDamages=float(f['he']) if he else 1.)
        mounts.append(own(row['ref'],k+'-mount',Ammunition=ammo))
        params[k]=ammo['ref']
    mod(m,'WeaponManager',TurretDescriptorList=[own(127472,'turret',MountedWeaponDescriptorList=mounts)])
    unit=own(src,'unit',MotherCountry='CHI',Modules=list(m.items()),ClassNameForDebug='Unit_RD_SCV_FPV',
             TextureMotherCountryForInterface=d.read(20195)['TextureMotherCountryForInterface'],
             _ShortDatabaseName='Descriptor_Unit_RD_SCV_FPV')
    report['fpv_units'].append(unit['ref'])
    report['china']['drone']=dict(unit=unit['ref'],company=company['ref'],**params)


def dual(e,report,slot,primary,mount,path,changes):
    # Native alternate ammunition. Both profiles share the third slot, as on
    # stock AP/HE turrets. Only the engine-selected profile fires.
    ref=e.ref
    he=e.patch(e.clone(89986,path+'he'),**dict(changes,Arme=3,
               PhysicalDamages=float(slot['ground_fields']['physical'])))
    top=e.patch(e.clone(89986,path+'top'),**dict(changes,PhysicalDamages=float(slot['ground_fields']['top_physical'])))
    report['china']['hj10']=dict(primary=primary,he=he,top=top)
    report['china']['link_air'].append(dict(ammo=he,bomb=False))
    return ref(e.patch(e.clone(mount,path+'he-mount'),Ammunition=ref(he),TirEnMouvement=slot['move'],
                       SalvoStockIndex=2,SalvoStockIndex_ForInterface=2))


def arrange(e,card,mid,turrets,key):
    # The showroom walks turret lists in order, even when the stock and
    # interface indices are explicit. Use the third logical group for
    # the rack (as on the retail Vidra). The sockets still ride the hull's
    # main turret and only group 2 animates the roof station.
    station,main=(t['ref'] for t in turrets)
    agl,=e.changes[station]['MountedWeaponDescriptorList']
    primary,ap,he,alternate=e.changes[main]['MountedWeaponDescriptorList']
    # Keep the registered INVENTORY guid. Hide the mount locally like
    # the fourth ZTZ-99A slot, without changing the infantry stock.
    hidden=e.patch(e.clone(133668,key+'fpv-mount'),SalvoStockIndex_ForInterface=-1)
    e.patch(main,MountedWeaponDescriptorList=[ap,he])
    e.patch(station,MountedWeaponDescriptorList=[agl],AngleRotationMax=math.tau)
    rack=e.patch(e.clone(e.sources[main],key+'rack-group'),Tag='tourelle3',TagIndex=3,
                 TargetPositionPhysicalPropertyName='TargetPositionTurret3',
                 FlyingTimeAndHitPhysicalPropertyName='FlyingTimeAndHit3',
                 MountedWeaponDescriptorList=[primary,alternate,e.ref(hidden)])
    stocks=card['stocks']
    stocks[:3]=[stocks[i] for i in SCV_SLOTS]
    for row in card['equipment']:
        row['slot']=SCV_SLOTS[row['slot']]
    card['equipment'].sort(key=lambda row:row['slot'])
    e.patch(mid,TurretDescriptorList=[e.ref(main),e.ref(station),e.ref(rack)],Salves=stocks,
            HasMainSalvo=True,SalvoIsMainSalvo=[True,False,False,False])


def add_reveal(packed,report):
    # Append after the rest of the graph so existing card and FX IDs stay stable.
    e=APSEditor(packed)
    d=e.db
    scv,=[c for c in report['china']['cards'] if c['name']==SCV]
    wm=d.read(body(d,dict(d.read(scv['unit'])['Modules'])['WeaponManager']))
    station,=[t['ref'] for t in wm['TurretDescriptorList'] if d.read(t['ref']).get('Tag')=='tourelle2']
    agl,=d.read(station)['MountedWeaponDescriptorList']
    mount=d.read(agl['ref'])
    assert mount['Ammunition']['ref']==scv['equipment'][2]['ammo']
    assert mount['SalvoStockIndex']==mount['SalvoStockIndex_ForInterface']==1
    source=133437  # YW-381 FLASH ILLUM command, not its impact descriptor
    assert d.read(source)['DescriptorId']=='0002412b19278b51c3f214dbd7c8c237'
    key='type100/scv/reveal/'
    ammo=e.patch(e.clone(source,key+'ammo'),PorteeMaximale=4000*DISTANCE,
                 PorteeMaximaleBateaux=4000*DISTANCE,NbTirParSalves=1,
                 AffichageMunitionParSalve=1,NbrProjectilesSimultanes=1,
                 TirReflexe=False,InterdireTirReflexe=True,AffichageMenu=False)
    # Inherit the station's FX, stock and display index. Only the AGL
    # represents the pool in the armory and retains continuous fire.
    secondary=e.patch(e.clone(agl['ref'],key+'mount'),Ammunition=e.ref(ammo),
                      TirContinu=False,TirEnMouvement=False)
    e.patch(station,MountedWeaponDescriptorList=[agl,e.ref(secondary)])
    row,=[a for a in report['ammunition'] if a['ammo']==source]
    # The roof AGL has no FX_Tir_Artillerie launch event. Its extra mode
    # uses the generic indirect proxy and the existing illumination impact.
    report['ammunition'].append(dict(row,ammo=ammo,missile=report['proxies']['5']))
    report['categories']['INDIRECT']+=1
    report['china']['scv_reveal']=dict(ammo=ammo,source=source,mount=secondary,station=station)
    return e.finish()


def registry(result,guid):
    lines=[]
    for group in ('drone','hj10'):
        for key,i in result[group].items():
            lines.append(f'inline const Guid scv_{group}_{key}{guid(i)};')
    scv,=[c for c in result['cards'] if c['name']==SCV]
    lines.append('inline const Guid scv_unit'+guid(scv['unit'])+';')
    lines.append('inline const Guid scv_reveal'+guid(result['scv_reveal']['ammo'])+';')
    return lines


def verify(d,report,stage,specs):
    from weapon_targets.china import check_carriage
    from equipment_polish.build_data import texture_entry
    from formats import dictionary
    from weapon_targets.wz8 import AIR, check_airframe_buffer
    paint=(WORK/'imports/wz8/ZFPV100_paint.png').read_bytes()
    assert paint!=(WORK.parent/'type100/Z100FS.png').read_bytes()
    assert paint in (DIST.parent/'assets/meshes/xju9_zfpv100_chi.fbx').read_bytes()
    # CN093 keeps its original independent sheet after the SCV repaint.
    tex=Edat(stage/'c625/130278/131544/ZZ_3b.dat')
    def paints(branch):
        return {hashlib.sha256(tex.get(k)).digest() for k in tex.entries if branch in k and k.endswith('.tgv')}
    assert not paints(AIR) & paints(r'\units\chi\000000'), 'air/ground atlas collision'
    del tex
    spk=Edat(stage/'c625/130278/131544/ZZ_1.dat').get(r'pc\mesh\pack\gfxdescriptor\mesh_all.spk')
    for name in (*VEHICLES,'ZHJ10','ZFPV100'):
        check_airframe_buffer(spk,name.lower().encode())
    del spk
    db=report['china']
    cards=[c for c in db['cards'] if specs[c['id']].get('ground') and c['serializer_id']<=1029]
    assert len(cards)==8
    from weapon_targets.zbd04a import verify_pair
    verify_pair(d,cards[-2:],specs,spk_path=stage/'c625/130278/131544/ZZ_1.dat')
    cards=cards[:-2]
    retail=APSEditor(Edat(STOCK/'131544/NDF_Win.dat').get(MEMBER)).db
    for i in RESTORE:
        assert d.read(i)==retail.read(i),i
    for number in (29410,30116,29439,29446):
        icon=texture_entry(d.read(number)['FileName'])
        assert Edat(stage/'c625/cards.ppk').get(icon)==Edat(stage/'c625/retail.ppk').get(icon)
    loc=Edat(stage/'ZZ_Win.dat')
    for n in loc.entries:
        if n.endswith(r'\localisation\unites.dic'):
            lang=dictionary(loc.get(n))
            for c in cards+[dict(name='ZTZ-85-IIA',name_token=d.read(20066)['NameInMenuToken']),dict(name='ZTZ-85-III',name_token=d.read(20067)['NameInMenuToken'])]:
                assert lang[bytes.fromhex(c['name_token'])].decode('utf-16le')==(' ' if c in cards else '')+report.get('strait',{}).get('chi_names',{}).get(c['name_token'],c['name'])
    tank,scv,*passengers=cards
    assert [c['name'] for c in cards[:2]]==['ZTZ-100',SCV]
    assert [c['price'] for c in cards[:2]]==[220,80]
    assert [specs[c['id']]['platform'] for c in passengers]==list(PASSENGERS)
    assert [c['serializer_id'] for c in cards]==list(range(1008,1014))
    for card in cards:
        unit=d.read(card['unit'])
        spec=specs[card['id']]
        f=spec['fields']
        m=dict(unit['Modules'])
        assert unit['ProductionPrice'][0]==card['price'] and unit['ProductionYear']==f['year']
        assert unit['MaxPacks']==f['packs'] and card['smoke']==8
        from weapon_targets.china import foot_speed
        expected=foot_speed(spec) if card in passengers else f['speed']*52.
        assert d.read(body(d,m['MouvementHandler']))['Maxspeed']==expected
        assert d.read(body(d,m['Damage']))['MaxDamages']==f['hp']
        assert unit['MaxDeployableAmount']==[f['available_'+level] for level in
                                              ('rookie','trained','hardened','veteran','elite')]
        if card in passengers:
            choices=d.read(body(d,m['Transportable']))['TransportListAvailableForSpawn']
            allowed={1010:[SCV],1011:[SCV],1012:['ZBL-09','Z-20','Z-8L'],1013:['ZBL-09','Z-20']}
            by_name={c['name']:c['unit'] for c in db['cards']}
            assert choices==[{'ref':by_name[name]} for name in spec['rides']]
            assert set(['MENGSHI APC']+allowed[card['serializer_id']])<=set(spec['rides'])
            continue
        wm=d.read(body(d,m['WeaponManager']))
        assert wm['Salves']==card['stocks']
        art=d.read(appearance(d,m['ApparenceModel']))
        key=card['vehicle']
        assert not art.get('SubDepictions')
        assert len(art['DepictionAlternatives'])==6
        assert d.read(mesh(d,art)['ref'])['FileName']==resource(key)
        master=WORK/'imports/chi-ground'/key/'cargo.fbx'
        assert b'\x89PNG' not in master.read_bytes()
        data=(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
        assert b'Chassis_geometry' in master.read_bytes()
        assert b'Deformer' in data and b'Deck_Trim' not in data
        assert (WORK/'imports/wz8'/(key+'_paint.png')).read_bytes() in data
        turrets=[d.read(t['ref']) for t in wm['TurretDescriptorList']]
        if card==tank:
            hmg,=[t for t in turrets if t.get('Tag')=='tourelle2']
            assert math.isclose(hmg['AngleRotationMax'],math.tau,rel_tol=1e-6)
            operators=[d.read(o['ref']) for o in art['Operators']]
            assert any(o.get('ZAxisNode')=='Tourelle_02' and o.get('ZAxisPhysicalPropertyName')=='tourelle2'
                       for o in operators)
            mount,=hmg['MountedWeaponDescriptorList']
            assert d.read(mount['ref'])['SalvoStockIndex']==1 and b'Tourelle_02' in data
            assert [d.read(e['ammo'])['Arme'] for e in card['equipment'] if e['slot']==0]==[27,3]
            assert wm['Salves'][:3]==[40,9,44]
        else:
            check_carriage(d,m,art,data)
            assert 'Transporter' in m and wm['Salves'][:4]==[80,24,2,2]
            assert wm['HasMainSalvo'] and wm['SalvoIsMainSalvo']==[True,False,False,False]
            assert [t['Tag'] for t in turrets]==['tourelle1','tourelle2','tourelle3']
            assert math.isclose(turrets[1]['AngleRotationMax'],math.tau,rel_tol=1e-6)
            assert any(d.read(o['ref']).get('ZAxisNode')=='Tourelle_02' and
                       d.read(o['ref']).get('ZAxisPhysicalPropertyName')=='tourelle2' for o in art['Operators'])
            assert b'AA_1_5' not in data
            assert len(d.read(art['SubDepictionGenerators'][0]['ref'])['Missiles'])==RACK_SIZE
            assert d.read(body(d,m['Transporter']))['Categories']==['infanterie']
            assert m['Halo']==dict(d.read(128043)['Modules'])['Halo']
            mounts=[d.read(v['ref']) for t in turrets for v in t['MountedWeaponDescriptorList']]
            assert [a.get('SalvoStockIndex',0) for a in mounts]==[0,0,1,1,2,2,3]
            assert [a.get('SalvoStockIndex_ForInterface',0) for a in mounts]==[0,0,1,1,2,2,-1]
            assert [v['label'] for v in card['equipment']]==['30mm','30mm','AGL','HJ-10']
            assert mounts[2]['Ammunition']['ref']==card['equipment'][2]['ammo']
            assert all(d.read(a['Ammunition']['ref']).get('AffichageMenu') for a in mounts[:3]+mounts[4:-1])
            reveal=db['scv_reveal']
            assert 'ILLUM' in scv['tags'] and wm['TurretDescriptorList'][1]=={'ref':reveal['station']}
            agl,command=turrets[1]['MountedWeaponDescriptorList']
            assert command=={'ref':reveal['mount']} and d.read(agl['ref'])==mounts[2]
            assert mounts[3]==dict(mounts[2],Ammunition={'ref':reveal['ammo']},TirContinu=False,TirEnMouvement=False)
            a=d.read(reveal['ammo'])
            src=d.read(reveal['source'])
            assert a['DescriptorId']!=src['DescriptorId'] and a['SmokeDescriptor']==src['SmokeDescriptor']
            assert a['TirIndirect'] and a['InterdireTirReflexe'] and not a.get('TirReflexe')
            assert not a.get('AffichageMenu') and a['WeaponCursorType']==7
            assert a['NbTirParSalves']==a['NbrProjectilesSimultanes']==a['AffichageMunitionParSalve']==1
            assert src['NbTirParSalves']==6 and src['PorteeMaximale']==572000
            assert all(math.isclose(a[k]/DISTANCE,4000,abs_tol=.001)
                       for k in ('PorteeMaximale','PorteeMaximaleBateaux'))
            assert wm['Salves'][1]*d.read(mounts[2]['Ammunition']['ref'])['AffichageMunitionParSalve']==360
            print('PASS: SCV single 4000 m Reveal Pos shares AGL turret, stock and display group')
            assert mounts[-1]['Ammunition']=={'ref':127476}
            assert d.read(127476)['AffichageMenu']
            assert [a['Ammunition']['ref'] for a in mounts if a.get('SalvoStockIndex')==2]==[
                db['hj10']['primary'],db['hj10']['he']]
    for k,code,hp in [('primary',64,1),('he',3,10),('top',64,.35)]:
        a=d.read(db['hj10'][k])
        for field in ('NbTirParSalves','AffichageMunitionParSalve','TempsEntreDeuxSalves'):
            assert a[field]==retail.read(85487)[field]
        assert a['AffichageMunitionParSalve']*scv['stocks'][2]==8
        assert a['Arme']==code and math.isclose(a['PhysicalDamages'],hp,rel_tol=1e-6)
        p=dict(d.read(a['MissileDescriptor']['ref'])['Modules'])
        assert d.read(mesh(d,d.read(appearance(d,p['ApparenceModel'])))['ref'])['FileName']==resource('ZHJ10')
    drone=db['drone']
    m=dict(d.read(drone['unit'])['Modules'])
    assert d.read(mesh(d,d.read(appearance(d,m['ApparenceModel'])))['ref'])['FileName']==resource('ZFPV100')
    damage=d.read(body(d,m['Damage']))
    assert damage['MaxDamages']==5
    for common,tier in [(damage['CommonDamageDescriptor']['ref'],6),(133654,5)]:
        faces=d.read(d.read(common)['BlindageProperties']['ref'])
        assert len(faces)==4 and all(d.read(v['ref'])['BaseBlindage']==tier for v in faces.values())
    assert d.read(body(d,m['MouvementHandler']))['Maxspeed']==200*52
    assert d.read(body(d,m['ScannerConfiguration']))['OpticalStrength']==220
    assert d.read(drone['heat'])['Arme']==49 and d.read(drone['he'])['PhysicalDamages']==5
    print('PASS: stock ZTZ-85-III, two dedicated tracked vehicles, four visible stores, two salvos, hidden FPV, AGL station, four SCV pairs and CN093')
