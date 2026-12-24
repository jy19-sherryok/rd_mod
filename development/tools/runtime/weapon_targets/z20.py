"""CN001 and CN002 airframes, China infantry and private native helicopter controllers."""
import json
import math

from awacs.build_data import body
from weapon_targets.c625 import DIST, appearance, mesh

KEYS=('Z20SUP','Z20TR','Z20AA','Z20AT','Z8LSUP','Z8LTR')


def ammunition(load,weapons,labels):
    for mount,label in zip(load['slots'],labels,strict=True):
        data=weapons[mount['weapon_id']]
        f=data['fields']|mount['overrides']
        stock=load['magazines'][mount['magazine']]
        f['display_rounds']=math.gcd(f['display_rounds'],stock)
        yield dict(anchor=data['retail_ammo_id'],label=label,ground_fields=f,
                   stock=stock,move=mount['fire_on_move'])


def extend(selected,units,weapons,config,z8l):
    from weapon_targets.china import MOD
    records={r['platform']:r for r in json.loads(MOD.read_bytes())['cards']}
    attack=units['CHI_69407e8226']
    mixed,=[l for l in attack['loadouts'] if l['id']=='L_ebd1c105e1c1']
    for row in config['airframes']+z8l['airframes']:
        key=row['key']
        u=units[row['platform']]
        load,=u['loadouts']
        f=dict(u['fields'])
        spec=dict(row,fields=f,domain='heli',role=u['class'],branch=u['branch'],
                  slots=[],tags=[],smoke=2)
        if not key.endswith('TR'):
            f['transport_capacity']=0
        if key.endswith('SUP'):
            assert not load['slots']
            reserve=z8l if key=='Z8LSUP' else config
            f['supply_capacity']=f['supply_capacity'] or reserve['supply']
        elif key=='Z8LTR':
            # Replace the draft machine gun with the two modeled pairs.
            for pod in z8l['pods']:
                rocket=weapons[pod['weapon']]
                n=pod['tubes']
                assert rocket['retail_ammo_id']==89861
                spec['slots'].append(dict(anchor=89861,stock=2*n,label=f'2x{n} Rockets',move=True,
                    ground_fields=dict(rocket['fields'],shots_per_salvo=n,display_rounds=n)))
            spec.update(sources={'0':89861,'1':89861},layout=[s['label'] for s in spec['slots']])
        elif key=='Z20TR':
            gun,=ammunition(load,weapons,['7.62mm'])
            assert gun['stock']%2==0
            spec.update(slots=[dict(gun,stock=gun['stock']//2) for _ in range(2)],layout=['L','R'])
        else:
            # No attack Z-20 in the draft. Use Z-10 pack sizes and the Z-20 hull.
            f.update({k:v for k,v in attack['fields'].items() if k=='packs' or k.startswith('available_')})
            spec.update(role='HEL_ATK',layout=['TY-90'],group='Z20_ATTACK')
            if key=='Z20AA':
                spec['slots']=[dict(label='TY-90',stock=8,anchor=91249)]
            else:
                ap,he,akd,rockets=ammunition(mixed,weapons,['30mm','30mm','AKD-10','Rockets'])
                assert akd['anchor']==89986 and rockets['stock']==38
                # Use both 19-shot pod counters from the native 38-round
                # helicopter. The draft's 8-round display cannot divide 38.
                rockets['ground_fields'].update(shots_per_salvo=19,display_rounds=19)
                spec.update(slots=[dict(akd,stock=4),ap,rockets,he],sources={'0':89986},
                            layout=['AKD-10','30mm','Rockets'])
        selected.append(spec)
    for squad in config['squads']+z8l['squads']:
        platform=squad['platform']
        u=units[platform]
        load,=u['loadouts']
        existing=[s for s in selected if s['platform']==platform]
        if existing:
            spec,=existing
            if 'labels' not in squad:
                assert spec['serializer_id']==squad['serializer_id'] and spec['rides']==['Z-20']
                spec['rides'].append('Z-8L')
                continue
        else:
            spec={k:records[platform][k] for k in ('name','price','photo','platform','donor','id')}
            spec.update(ground=True,domain='ground',fields=u['fields'],role=u['class'],
                        smoke=u['active_smoke_count'],tags=[],rides=[])
            selected.append(spec)
        assert load['id']==spec['id']
        spec.update(serializer_id=squad['serializer_id'],branch='INF',passenger=True,
                    slots=list(ammunition(load,weapons,squad['labels'])))
        if squad in z8l['squads']:
            spec.update(rides=['Z-8L'],passenger=u['class']=='INF_SUPPORT')
            if spec['passenger']:
                spec.update(donor=18881,layout=squad['labels'],sources={'1':89965,'2':81464})
        else:
            spec['rides']=['Z-20']
        if platform=='CHI_f1eba530db':
            spec['deck_types']=['airborne']
        if platform=='CHI_2760d4ea44':
            spec['donor']=18889
            spec['recon_fpv']=next(a['overrides'] for a in u['abilities'] if a['mechanism_id']=='fpv' and a['enabled'])


def passengers(spec,d,turrets,stocks,clone,ref):
    # Native rifle pair uses one counter. Keep the command module, and give
    # two-slot squads a second gun instead of the donor's anti-tank launcher.
    if len(spec['slots'])!=2:
        return turrets
    tr=turrets[1]['ref']
    if 'recon_fpv' in spec:
        launcher,inventory=d.read(tr)['MountedWeaponDescriptorList']
        marksman=clone(launcher['ref'],'marksman',Ammunition=ref(81782),TirContinu=True)
        mounts=[ref(marksman),inventory]
        stocks[2]=spec['recon_fpv']['carried']
    else:
        mg,=d.read(tr)['MountedWeaponDescriptorList']
        mounts=[ref(clone(mg['ref'],'command-mg',SalvoStockIndex=1,SalvoStockIndex_ForInterface=1))]
        stocks[2]=-1
    return [turrets[0],ref(clone(tr,'support',MountedWeaponDescriptorList=mounts))]


def configure(spec,d,m,changes,module,clone,ref):
    f=spec['fields']
    changes.update(ProductionTime=f['deploy_time_s'],HitRollSizeModifier=float(f['size_modifier']))
    m['Visibility']=module(m['Visibility']['ref'],'visibility',UnitStealthBonus=float(f['stealth']))
    if 'Fuel' in m:
        m['Fuel']=module(m['Fuel']['ref'],'fuel',FuelCapacity=float(f['fuel']),FuelMoveDuration=float(f['endurance_s']))
    common=d.read(body(d,m['Damage']))['CommonDamageDescriptor']['ref']
    armor=d.read(common)['BlindageProperties']['ref']
    tiers={d.read(i)['BaseBlindage']:i for i in range(len(d.o))
           if d.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in d.read(i)}
    sides={'ArmorDescriptor'+k:ref(tiers[4+f['armor_'+k.lower()]]) for k in ('Front','Sides','Rear','Top')}
    private=clone(common,'health',BlindageProperties=ref(clone(armor,'armor',**sides)))
    m['Damage']=module(m['Damage']['ref'],'damage',CommonDamageDescriptor=ref(private),
                       MaxDamages=float(f['hp']),MaxHPForHUD=f['hp'])
    m['MouvementHandler']=module(m['MouvementHandler']['ref'],'drive',Maxspeed=f['speed']*52.,
        TempsDemiTour=float(f['turn_time_s']),MaxAcceleration=float(f['acceleration_raw']),
        MaxDeceleration=float(f['deceleration_raw']))
    m['ScannerConfiguration']=module(m['ScannerConfiguration']['ref'],'scanner',
        OpticalStrength=float(f['optics']),OpticalStrengthAltitude=float(f['air_optics']),
        SpecializedOpticalStrengths=[[6,float(f['sea_optics'])]],PorteeVision=f['ground_vision_m']*520./7,
        SpecializedDetections=[[4,f['air_vision_m']*520./7],[6,f['sea_vision_m']*520./7]])


def stations(spec,d,turrets,clone,ref):
    if spec['key']=='Z8LTR':
        src,=turrets
        tr=src['ref']
        mount,=d.read(tr)['MountedWeaponDescriptorList']
        other=clone(mount['ref'],'outer-pods',EffectTag='weapon_effet_tag2',
                    SalvoStockIndex=1,SalvoStockIndex_ForInterface=1)
        return [ref(clone(tr,'inner',NbFX=2)),
                ref(clone(tr,'outer',NbFX=2,Tag='tourelle2',TagIndex=2,MountedWeaponDescriptorList=[ref(other)]))]
    if spec['key']=='Z20TR':
        src=turrets[0]['ref']
        mount,=d.read(src)['MountedWeaponDescriptorList']
        other=clone(mount['ref'],'right-gun',EffectTag='weapon_effet_tag2',
                    SalvoStockIndex=1,SalvoStockIndex_ForInterface=1)
        # Positive game yaw points towards negative Blender Y (port socket).
        return [ref(clone(src,'left',NbFX=1,AngleRotationBase=math.pi/2,AngleRotationMax=math.radians(150))),
                ref(clone(src,'right',NbFX=1,Tag='tourelle2',TagIndex=2,MountedWeaponDescriptorList=[ref(other)],
                          TargetPositionPhysicalPropertyName='TargetPositionTurret2',
                          FlyingTimeAndHitPhysicalPropertyName='FlyingTimeAndHit2',
                          AngleRotationBase=-math.pi/2,AngleRotationMax=math.radians(150)))]
    if spec['key']=='Z20AT':
        return [turrets[0],ref(clone(turrets[1]['ref'],'pods',NbFX=2)),
                ref(clone(turrets[2]['ref'],'akd',NbFX=4))]
    return turrets


def door_actions(d,own,art):
    # The UH-60JA has two firing events controlled by one turret. Route
    # the second event to its own target, tracer, muzzle and sound.
    first,second,*rest=art['Actions']
    assert first[1]['ref']==60681 and second[1]['ref']==76545
    action=own(94736,'muzzle2',SousMobile='Fx_Tourelle2_Tir_01')
    firing=own(81821,'firing2',ActionDescriptor=action,TargetPositionPhysicalPropertyName='TargetPositionTurret2',
               FlyingTimeAndHitPhysicalPropertyName='FlyingTimeAndHit2')
    fx=own(60681,'fx2',SubHappenings=[firing,{'ref':81283}])
    return [first,[['weapon_effet_tag2','tir_c','1'],fx],*rest]


def visuals(e,compiled,units,result,cards):
    from weapon_targets.china import store_visual
    d=e.db
    for card in result['cards']:
        spec=cards[card['id']]
        key=spec.get('key')
        if key not in KEYS:
            continue
        def own(i,part,**changes):
            return e.ref(e.patch(e.clone(i,'cn001/'+key+'/'+part),**changes))
        card['rotary']=key
        src=compiled.read(units['Unit_XJU9_'+key+'_CHI'])
        template=compiled.read(appearance(compiled,dict(src['Modules'])['ApparenceModel']))
        assert all(compiled.read(r['ref']).get('IdName')=='Landing Gear' for r in template.get('SubDepictions',[]))
        filename=compiled.read(mesh(compiled,template)['ref'])['FileName']
        assert 'XJU9_'+key+'_CHI' in filename
        mods=dict(d.read(card['unit'])['Modules'])
        root=body(d,mods['ApparenceModel'])
        dep=d.read(root)['Depiction']['ref']
        tid=appearance(d,mods['ApparenceModel'])
        art=d.read(tid)
        meshes,views={},[]
        for i,(v,w) in enumerate(zip(art['DepictionAlternatives'],template['DepictionAlternatives'],strict=True)):
            a,b=d.read(v['ref']),compiled.read(w['ref'])
            path=compiled.read(b['MeshDescriptor']['ref'])['FileName']
            assert a['SelectorId']==b['SelectorId'] and 'XJU9_'+key+'_CHI' in path
            if path not in meshes:
                meshes[path]=own(a['MeshDescriptor']['ref'],'mesh/'+str(i),FileName=path)
            views.append(own(v['ref'],'view/'+str(i),MeshDescriptor=meshes[path]))
        high=meshes[filename]
        counts=(6,5) if key.startswith('Z8L') else (5,4)
        rotors=[own(100172+i,'blade/'+str(i),NbBlade=n) for i,n in enumerate(counts)]
        motion=own(74534,'motion',RotorPack=own(89837,'pack',ListeRotor=rotors))
        ops=[motion if d.cls(v['ref'])=='TCosmeticRotorPortingDesc' else v for v in art['Operators']
             if not key.endswith('SUP') or d.cls(v['ref'])!='TCosmeticTurretOperatorDesc']
        assert motion in ops
        changes=dict(Operators=ops,DepictionAlternatives=views,SubDepictions=[])
        if key=='Z20TR':
            ops.append(own(75159,'other-gun',OperatorId='tourelle2',ZAxisNode='Tourelle_02',
                           YAxisNode='Axe_Canon_02',ZAxisPhysicalPropertyName='tourelle2',
                           YAxisPhysicalPropertyName='tourelle2axe'))
            changes['Actions']=door_actions(d,own,art)
        if key=='Z8LTR':
            # Retail Mi-8T fixed pods. Split its four events into two pairs.
            assert all(a[1]['ref']==75368 for a in art['Actions'][:4])
            changes['Actions']=[[[f'weapon_effet_tag{i}','tir',str(j)],{'ref':75368}]
                                for i in (1,2) for j in (1,2)]+art['Actions'][4:]
        if key.endswith('SUP'):
            changes['Actions']=[a for a in art['Actions'] if not a[0][0].startswith('weapon_')]
        # Preserve the AH-64's original heat events once. The third engine
        # on the Z-8L has a separate action and socket.
        actions=list(changes.get('Actions',art['Actions']))
        for i in range(1,4 if key.startswith('Z8L') else 3):
            name=f'chaleur{i}'
            if any(a[0]==[name] for a in actions):
                assert any(d.read(op['ref']).get('OperatorId')==name for op in art['Operators'])
                continue
            ops.append(own(74535,name+'/launch',OperatorId=name,ActionId=[name]))
            heat=own(89609,name+'/effect',SousMobile=f'FX_Chaleur_{i:02}')
            actions.append([[name],own(73966,name,ActionDescriptor=heat)])
        changes['Actions']=actions
        if 'MissileCarriage' in mods:
            old=mods['MissileCarriage']['ref']
            con=d.read(body(d,mods['MissileCarriage']))['Connoisseur']['ref']
            infos=list(d.read(con)['WeaponInfos'])
            index,count=(1,8) if key=='Z20AA' else (3,4)
            infos[-1]=own(infos[-1]['ref'],'rack',Count=count)
            private=own(con,'inventory',MeshDescriptor=high,WeaponInfos=infos)
            mods['MissileCarriage']=e.ref(e.selector(old,'cn001/'+key+'/rack-link',Connoisseur=private)[0])
            gen,=art['SubDepictionGenerators']
            group=d.read(gen['ref'])['Missiles']
            items=[store_visual(d,own,group[i]['ref'],index,i+1) for i in range(count)]
            changes['SubDepictionGenerators']=[own(gen['ref'],'pylons',Missiles=items,MissileCarriageConnoisseur=private)]
        visual=own(tid,'template',**changes)
        mods['ApparenceModel']=own(root,'art',Depiction=own(dep,'depiction',DepictionTemplate=visual))
        e.patch(card['unit'],Modules=list(mods.items()))


def recon(e,report,specs):
    """Separate the five-man squad's unarmed spotter from armed FPV units."""
    from fpv_variants.build_data import private_module
    d=e.db
    card,=[c for c in report['china']['cards'] if 'recon_fpv' in specs[c['id']]]
    f=specs[card['id']]['recon_fpv']
    assert f['variant']=='recon' and f['airborne_per_operator']==1 and not f['he'] and not f['heat_ap']
    src=127439
    mods=dict(d.read(src)['Modules'])
    company=e.clone(127440,'cn001/recon/company')
    e.patch(company,ClassNameForDebug='Company_RD_QING_FPV',_ShortDatabaseName='Descriptor_Company_RD_QING_FPV')
    private_module(e,mods,'CompanyUnit','cn001/recon/link',CompanyDescriptor=e.ref(company))
    private_module(e,mods,'Damage','cn001/recon/health',MaxDamages=float(f['drone_hp']),MaxHPForHUD=f['drone_hp'])
    private_module(e,mods,'TypeUnit','cn001/recon/type',MotherCountry='CHI')
    optics=float(f['optics'])
    private_module(e,mods,'ScannerConfiguration','cn001/recon/optics',OpticalStrength=optics,
                   OpticalStrengthAltitude=optics,SpecializedOpticalStrengths=[[6,optics]])
    private_module(e,mods,'WeaponManager','cn001/recon/empty',TurretDescriptorList=[],
                   Salves=[-1]*29,HasMainSalvo=False,SalvoIsMainSalvo=[])
    unit=e.clone(src,'cn001/recon/unit')
    e.patch(unit,Modules=list(mods.items()),MotherCountry='CHI',ClassNameForDebug='Unit_RD_QING_FPV',
            _ShortDatabaseName='Descriptor_Unit_RD_QING_FPV')
    report['fpv_units'].append(unit)
    armed,=[c for c in report['china']['cards'] if 'scout' in specs[c['id']]]
    scout=specs[armed['id']]['scout']
    assert all(f[k]==scout[k] for k in ('variant','optics','drone_hp','airborne_per_operator'))
    assert armed['stocks'][3]==scout['carried']==2
    report['china']['recon']=dict(operator=card['unit'],armed=armed['unit'],unit=unit,company=company)


def verify(d,cards,specs,spk,stage,guid,blue):
    display_names=blue["chi_names"]
    from weapon_targets.wz8 import check_airframe_buffer
    from formats import dictionary
    from fpv.build_data import Edat
    from equipment_polish.build_data import texture_entry
    fleet={c['rotary']:c for c in cards if c.get('rotary') in KEYS}
    assert tuple(fleet)==KEYS
    ids={c['unit'] for c in fleet.values()}
    header=(stage/'weapon_targets_data.h').read_text()
    from weapon_targets.chi46 import HELICOPTERS
    helicopters=[c for c in cards if c.get('rotary') and c['smoke']==2]
    assert len(helicopters)==len(fleet)+sum(s.get('rotary') in HELICOPTERS and s['smoke']==2 for s in specs.values())
    helicopters.extend(c for c in blue['cards'] if c['rotary'] and c['smoke']==2)
    assert 'std::array<Guid,'+str(len(helicopters))+'> chi_heli_units{{\n'+','.join(
        'Guid'+guid(c['unit']) for c in helicopters)+'\n}};' in header
    loc=Edat(stage/'ZZ_Win.dat')
    languages=[dictionary(loc.get(k)) for k in loc.entries if k.endswith(r'\localisation\unites.dic')]
    icons=Edat(stage/'c625/cards.ppk')
    def check_card(c):
        import hashlib
        from weapon_targets.china import menu_name
        unit=d.read(c['unit'])
        assert unit['MotherCountry']=='CHI' and unit['ProductionPrice'][0]==c['price']
        image=texture_entry(d.read(unit['TextureForInterface']['ref'])['FileName'])
        assert hashlib.sha256(icons.get(image)).hexdigest()==c['texture_sha256']
        for lang in languages:
            assert lang[bytes.fromhex(unit['NameInMenuToken'])].decode('utf-16le')==menu_name(display_names.get(c['name_token'],c['name']),dict(unit['Modules']))
            for item in c.get('equipment',[]):
                token=d.read(item['ammo'])['Name']
                assert lang[bytes.fromhex(token)].decode('utf-16le')==item['label']
    riders=set()
    for c in cards:
        u=d.read(c['unit'])
        m=dict(u['Modules'])
        def mod(k):
            return d.read(body(d,m[k]))
        if 'Transportable' in m:
            links=mod('Transportable').get('TransportListAvailableForSpawn',[])
            aircraft=[x['ref'] for x in links if x['ref'] in ids]
            if aircraft:
                expected=['Z20TR'] if c['serializer_id'] in (1012,1013,1034,1035) else []
                if c['serializer_id'] in (1012,1038,1039,1040):
                    expected.append('Z8LTR')
                assert aircraft==[fleet[k]['unit'] for k in expected]
                assert mod('Transportable')['Categories']==['infanterie','barge']
                riders.add(c['serializer_id'])
                assert u['Factory']==(3 if c['name']=='LV ZHIHUI' else 6)
                assert mod('Damage')['MaxDamages']==specs[c['id']]['fields']['squad_size']
                check_card(c)
        key=c.get('rotary')
        if key not in KEYS:
            continue
        check_card(c)
        check_airframe_buffer(spk,key.lower().encode())
        f=specs[c['id']]['fields']
        assert u['Factory']==(3 if key.endswith('SUP') else 11) and c['smoke']==2
        assert ('Transporter' in m)==key.endswith('TR')
        assert mod('Damage')['MaxDamages']==f['hp'] and mod('MouvementHandler')['Maxspeed']==f['speed']*52
        assert mod('ScannerConfiguration')['OpticalStrength']==f['optics']
        v=d.read(appearance(d,m['ApparenceModel']))
        assert not v.get('SubDepictions')
        names=[d.read(d.read(x['ref'])['MeshDescriptor']['ref'])['FileName'] for x in v['DepictionAlternatives']]
        assert len(names)==6 and len(set(names))==3 and all('XJU9_'+key+'_CHI' in s for s in names)
        data=(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
        assert b'Deformer' in data and b'woodland_hd.png' not in data
        rot,=[d.read(r['ref']) for r in v['Operators'] if d.cls(r['ref'])=='TCosmeticRotorPortingDesc']
        blades=d.read(rot['RotorPack']['ref'])['ListeRotor']
        large=key.startswith('Z8L')
        counts=(6,5) if large else (5,4)
        assert [d.read(b['ref']) for b in blades]==[dict(d.read(100172+i),NbBlade=n) for i,n in enumerate(counts)]
        for b in blades:
            for k in ('BladesBoneName','RotorBoneName'):
                assert d.read(b['ref'])[k].encode() in data
        for i in range(1,4 if large else 3):
            name=f'chaleur{i}'
            launch,=[d.read(r['ref']) for r in v['Operators'] if d.read(r['ref']).get('OperatorId')==name]
            assert launch['ActionId']==[name]
            fx,=[d.read(r['ref']) for event,r in v['Actions'] if event==[name]]
            heat=d.read(fx['ActionDescriptor']['ref'])
            assert heat==dict(d.read(89609),SousMobile=f'FX_Chaleur_{i:02}')
            assert heat['SousMobile'].encode() in data
        ops=[d.read(r['ref']) for r in v['Operators'] if d.cls(r['ref'])=='TCosmeticTurretOperatorDesc']
        assert len(ops)=={'Z8LSUP':0,'Z8LTR':0,'Z20SUP':0,'Z20TR':2,'Z20AA':0,'Z20AT':1}[key]
        for i,op in enumerate(ops,1):
            assert op['ZAxisPhysicalPropertyName']==f'tourelle{i}'
            assert op['YAxisPhysicalPropertyName']==f'tourelle{i}axe'
            assert all(op[k].encode() in data for k in ('ZAxisNode','YAxisNode'))
            assert f'Fx_Tourelle{i}_Tir_01'.encode() in data
        if large:
            assert (b'Rack' in data)==(key=='Z8LTR')
        if key.endswith('SUP'):
            assert not {'WeaponManager','Fuel','MissileCarriage'}&m.keys()
            assert mod('Supply')['SupplyCapacity']==f['supply_capacity']>0
            continue
        wm=mod('WeaponManager')
        turrets=[d.read(t['ref']) for t in wm['TurretDescriptorList']]
        mounts=[d.read(x['ref']) for t in turrets for x in t['MountedWeaponDescriptorList']]
        rounds=[wm['Salves'][x.get('SalvoStockIndex',0)]*d.read(x['Ammunition']['ref'])['AffichageMunitionParSalve']
                for x in mounts]
        assert rounds=={'Z8LTR':[14,36],'Z20TR':[1000,1000],'Z20AA':[8],'Z20AT':[1200,1200,38,4]}[key]
        if key=='Z8LTR':
            assert 'MissileCarriage' not in m and not v.get('SubDepictionGenerators')
            assert mod('Transporter')['Categories']==['infanterie']
            assert wm['Salves'][:2]==[2,2] and len(turrets)==len(mounts)==2
            for i,(t,w,n) in enumerate(zip(turrets,mounts,(7,18),strict=True),1):
                assert (t['TagIndex'],t['NbFX'])==(i,2)
                assert d.read(w['Ammunition']['ref'])['NbTirParSalves']==n
                for j in (1,2):
                    assert f'Fx_Tourelle{i}_Tir_{j:02}'.encode() in data
                    assert [[w['EffectTag'],'tir',str(j)],{'ref':75368}] in v['Actions']
            continue
        if key=='Z20TR':
            assert mod('Transporter')['Categories']==['infanterie']
            assert [t['TagIndex'] for t in turrets]==[1,2]
            for t,sign in zip(turrets,(1,-1),strict=True):
                assert math.isclose(t['AngleRotationBase'],sign*math.pi/2,abs_tol=1e-6)
            assert [x.get('SalvoStockIndex',0) for x in mounts]==[0,1]
            for i,t in enumerate(turrets,1):
                event,fx=v['Actions'][i-1]
                assert event==[mounts[i-1]['EffectTag'],'tir_c','1']
                fire=d.read(d.read(fx['ref'])['SubHappenings'][0]['ref'])
                assert fire['TargetPositionPhysicalPropertyName']==t['TargetPositionPhysicalPropertyName']
                assert d.read(fire['ActionDescriptor']['ref'])['SousMobile'].lower()==f'fx_tourelle{i}_tir_01'
            continue
        parent={'Z20AT':'Z-20 AA','Z20AA':'Z-20','Z8LTR':'Z-8G'}[key]
        assert u['UpgradeRequire']=={'ref':next(r['unit'] for r in cards if r['name']==parent)}
        con=mod('MissileCarriage')['Connoisseur']
        info=d.read(con['ref'])
        assert info['MeshDescriptor']==mesh(d,v)
        gen,=[d.read(x['ref']) for x in v['SubDepictionGenerators']]
        assert gen['MissileCarriageConnoisseur']==con and gen['Pylons']==info['PylonSet']
        groups=[d.read(x['ref']) for x in info['WeaponInfos']]
        assert [(g['WeaponIndex'],g['Count']) for g in groups]==([(1,8)] if key=='Z20AA' else [(2,38),(3,4)])
        if key=='Z20AT':
            assert groups[0]['MountingType']==1 and turrets[1]['NbFX']==2
            rocket=d.read(mounts[2]['Ammunition']['ref'])
            assert wm['Salves'][2]==2 and rocket['NbTirParSalves']==rocket['AffichageMunitionParSalve']==19
            assert all(f'AS_{g}_{n}'.encode() in data for g in (1,2) for n in (1,2))
            assert mounts[0]['SalvoStockIndex']==mounts[1]['SalvoStockIndex']==1
            assert d.read(mounts[-1]['Ammunition']['ref'])['IsFireAndForget']
        else:
            assert info['PylonSet']==d.read(56775)['PylonSet']
            assert all(f'AA_1_{n}'.encode() in data for n in range(1,9))
        idx=groups[-1]['WeaponIndex']
        assert len(gen['Missiles'])==rounds[-1]
        for n,item in enumerate(gen['Missiles'],1):
            r=d.read(item['ref'])
            assert (r['WeaponIndex'],r['MissileIndex'])==(idx,n)
            choice=d.read(r['Depiction']['ref'])
            show,hide=[d.read(x['ref']) for x in choice['DepictionAlternatives']]
            assert 'MeshDescriptor' in show and 'MeshDescriptor' not in hide
            assert d.read(choice['Selector']['ref'])['PhysicalProperty']==f'tourelle{idx}_missile_{n}'
    assert riders=={1012,1013,1034,1035,1038,1039,1040}
    print('PASS: CN001/CN002, six aircraft, heat events, guns, missiles, 2x7 + 2x18 pods, seven riders')
