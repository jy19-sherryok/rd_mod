"""Additional CHI barges, Type 072 flight deck and independent Zubr purchase."""
from awacs.build_data import body
from special_category.build import export_units
from weapon_targets.landing import mesh_path
from weapon_targets.naval import CATEGORY, preview_route, verify_route

YUQING = 20290
CHOICE = ['rd_072_choice']


def extend(e,r,mods,company,cp,sel,make,marker,name,visual):
    d,ref=e.db,e.ref
    info=r['landing']
    cards={a['name']:a['unit'] for a in r['china']['cards']}
    assert info['boat']==YUQING
    def template(i):
        app=d.read(body(d,mods(i)['ApparenceModel']))
        return d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])

    # Export a standalone resource for the strategic pawn, with no tactical card.
    info['hex']=cp(89780,'hexbase',FileName=mesh_path('HEXBASE'))['ref']
    assert info['hex'] in e.topo
    def vessel(key,label,arms,hp,sub=()):
        meshes=[cp(89780,f'{key}/sea/{j}',FileName=mesh_path(key,j)) for j in range(3)]
        views=[cp(74415+j,f'{key}/lod/{j}',MeshDescriptor=meshes[j%3]) for j in range(6)]
        ops=[ref(58991)]
        actions=[]
        mounts=[]
        salves=[-1]*29
        for slot,(ammo,stock,ui) in enumerate(arms):
            tag=slot+1
            src=20286
            k=f'{key}/gun/{tag}'
            gun=cp(74424,k+'/weapon',Ammunition=ref(ammo),EffectTag=f'weapon_effet_tag{tag}',
                   SalvoStockIndex=slot,SalvoStockIndex_ForInterface=ui)
            mounts.append(cp(55564,k+'/turret',Tag=f'tourelle{tag}',TagIndex=tag,
                             TargetPositionPhysicalPropertyName=f'TargetPositionTurret{tag}',
                             FlyingTimeAndHitPhysicalPropertyName=f'FlyingTimeAndHit{tag}',
                             MountedWeaponDescriptorList=[gun],AngleRotationBasePitch=0.))
            salves[slot]=stock
            src_tpl=template(src)
            ops.append(next(x for x in src_tpl['Operators'] if d.read(x['ref']).get('OperatorId')==f'tourelle{tag}'))
            # Single muzzle per weapon channel. Preserve the native continuous-fire graph.
            fx=d.read(74422)
            burst=fx['SubHappenings'][0]['ref']
            action=d.read(burst)['ActionDescriptor']['ref']
            muzzle=cp(action,k+'/muzzle',SousMobile=f'Fx_Tourelle{tag}_Tir_01')
            fire=cp(burst,k+'/fire',ActionDescriptor=muzzle)
            actions.append([[f'weapon_effet_tag{tag}','tir_c','1'],cp(74422,k+'/fx',SubHappenings=[fire]+fx['SubHappenings'][1:])])
        def art(suffix,children):
            args=dict(DepictionAlternatives=views,Operators=ops,SubDepictions=list(children),Actions=actions)
            tpl=cp(55563,key+suffix+'/template',**args)
            return cp(30758,key+suffix+'/art',Depiction=cp(43659,key+suffix+'/dep',DepictionTemplate=tpl))
        m=mods(YUQING)
        m.update(TypeUnit=sel(m['TypeUnit'],key+'/type',NameInMenuToken=label,GenerateName=False),
                 ApparenceModel=art('/sea',[]),
                 Damage=sel(m['Damage'],key+'/hp',MaxDamages=hp,IsTargetableAsBoat=True),
                 TurretSkeleton=cp(30727,key+'/axes',MeshDescriptor=meshes[0]),
                 WeaponManager=sel(m['WeaponManager'],key+'/guns',TurretDescriptorList=mounts,Salves=salves))
        cm=mods(company(YUQING))
        cm['Label']=sel(cm['Label'],key+'/label',CompanyName=label)
        cm['UnitListCompany']=ref(59731)
        cm['ModernWarfareOrderable']=sel(cm['ModernWarfareOrderable'],key+'/orders',CanMerge=False,
                CanShoot=bool(arms),CanAttack=bool(arms),CanMoveAndAttack=bool(arms),CanUnloadFromTransport=key!='ZUBR')
        if key=='YEMA726':
            info['barge']=marker('Exit726',cp(89825,'726/view',DepictionAlternatives=views[:3]+[ref(100742)],Operators=[ref(58991)]))
            return m,cm,None,None
        main=mods(20289)
        for k in ('CommandManager','MissileCarriage'):
            main.pop(k,None)
        main.update({k:m[k] for k in ('Damage','TurretSkeleton','MouvementHandler','WeaponManager')})
        main['TypeUnit']=sel(main['TypeUnit'],key+'/menu',NameInMenuToken=label,GenerateName=False)
        main['ApparenceModel']=art('/menu',sub) if sub else m['ApparenceModel']
        mc=mods(company(20289))
        mc['Label']=sel(mc['Label'],key+'/card',CompanyName=label,IsTransporter=False)
        return m,cm,main,mc

    title=name('726/name',' TYPE 726')
    twin=cp(81287,'726/twin',Name=name('726/mg','Twin 7.62 mm'),NbrProjectilesSimultanes=2)
    m,cm,_,_=vessel('YEMA726',title,[(89734,24,0),(89734,24,0),(twin['ref'],32,1)],60.)
    m['Transporter']=mods(YUQING)['Transporter']
    cm=mods(company(YUQING))
    cm['Label']=sel(cm['Label'],'726/transport',CompanyName=title)
    boat=make(YUQING,'YEMA726',m,cm,1277,NameInMenuToken=title,AliasName='TYPE 726')
    info['boat']=boat['ref']
    changed=[]
    for row in d.read(r['c625']['catalog'])['PlayableUnits']:
        i=row['ref']
        u=d.read(i)
        if i<135000 or u.get('MotherCountry')!='CHI' or 'Transportable' not in mods(i):continue
        t=mods(i)['Transportable']['ref']
        opts=d.read(t).get('TransportListAvailableForSpawn',[])
        if ref(YUQING) not in opts:continue
        module=cp(t,f'726/passenger/{i}',TransportListAvailableForSpawn=[boat if x==ref(YUQING) else x for x in opts])
        e.patch(i,Modules=list(dict(mods(i),Transportable=module).items()))
        changed.append(i)
    info['replaced']=changed

    title=name('072/name',' TYPE 072')
    gate=cp(89825,'072/gate',DepictionAlternatives=visual('BOW072'),Operators=[ref(58991)])
    door=cp(74519,'072/door',Anchor='BowGate',Depiction=gate)
    m,cm,main,mc=vessel('LST072',title,[(89675,30,0)],170.,[door])
    m['MouvementHandler']=mods(info['ship'])['MouvementHandler']
    main['MouvementHandler']=m['MouvementHandler']
    m['Transporter']=mods(info['ship'])['Transporter']
    cm['TransporterCompany']=mods(company(info['ship']))['TransporterCompany']
    attrs=dict(NameInMenuToken=title,ProductionYear=1997,ProductionPrice=[210]*5,
               MaxDeployableAmount=[0,2,1,0,0],MaxPacks=1,ShowInMenu=[True]*5,VitesseCombat=26000.)
    ship=make(YUQING,'LST072_Sea',m,cm,**attrs)
    heli=cards['Z-10 AT']
    hm,hc=mods(heli),mods(company(heli))
    badge=d.read(body(d,hc['Label']))['RTSTexture']
    hm['Transportable']=cp(22559,'072/rider',Categories=CATEGORY,TransportListAvailableForSpawn=[],TransportedTexture=badge)
    hc.update(UnitListCompany=cp(74508,'072/single',NbUniteInCompagnieMax=1),
              ModernWarfareOrderable=sel(hc['ModernWarfareOrderable'],'072/land',CanLoadIntoTransport=True,CanMerge=False))
    flyer=make(heli,'Z10_072',hm,hc)
    menu=mods(heli)
    preview_route(menu,m)
    menu.update(Transporter=sel(mods(YUQING)['Transporter'],'072/choice',Categories=CHOICE),
                ApparenceModel=cp(34313,'072/hidden',Selection=[ref(34410)],Default=hm['ApparenceModel']))
    opt=make(heli,'Z10_072_Option',menu,dict(hc,Label=cm['Label']),1279,Factory=12,UnitMovingType=9,
             NameInMenuToken=name('072/option',' Z-10 AT [DECK]'),ShowInMenu=[False,True,True,True,True],
             TextureTransportForInterface=d.read(heli)['TextureForInterface'],MaxDeployableAmount=attrs['MaxDeployableAmount'])
    main['Transportable']=cp(22559,'072/slot',Categories=CHOICE,TransportListAvailableForSpawn=[opt],TransportedTexture=badge)
    card=make(20289,'LST072',main,mc,1278,HitRollECMModifier=0.,AliasName='TYPE 072',
              TextureTransportForInterface=d.read(20289)['TextureForInterface'],**attrs)
    parked=cp(89825,'072/park',DepictionAlternatives=template(heli)['DepictionAlternatives'][:3]+[ref(100742)],Operators=[ref(58991)])
    info['lst']=dict(main=card['ref'],option=opt['ref'],ship=ship['ref'],heli=flyer['ref'],
                     parked=marker('Z10Parked',parked),gate=marker('Bow072',gate))

    title=name('zubr/name',' ZUBR + 99A + 04 [HEAVY]')
    m,cm,main,mc=vessel('ZUBR',title,[],100.)
    payload={k:cards[v] for k,v in [('tank','ZTZ-99A'),('ifv','ZBD-04'),('squad','ZHONG ZHUANG')]}
    price=70+sum(d.read(i)['ProductionPrice'][0] for i in payload.values())
    attrs.update(NameInMenuToken=title,ProductionPrice=[price]*5,ProductionYear=2013,VitesseCombat=19500.)
    live=make(YUQING,'ZUBR_Sea',m,cm,**attrs)
    card=make(20289,'ZUBR',main,mc,1280,AliasName='ZUBR',HitRollECMModifier=0.,**attrs)
    info['zubr']=dict(main=card['ref'],ship=live['ref'],**payload)
    from weapon_targets import campaign_cards
    campaign_cards.extend(e, r, mods, company, cp, sel, make, marker, name)
    info['swimmers']=[i for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor'
                      and d.read(i).get('UnitMovingType') in (7,8) and 'Transportable' in mods(i)]


def finish(e,r,cards,deployed):
    serial,cat=(r['c625'][k] for k in ('serializer','catalog'))
    cards.sort(key=lambda x:x['serializer_id'])
    for field, red in [('PactUnitIds', True), ('OtanUnitIds', False)]:
        ids=e.db.read(serial)[field]
        extra=[[x['serializer_id'],e.ref(x['unit'])] for x in cards if (x['serializer_id']<1500)==red]
        assert not set(dict(ids)).intersection(dict(extra))
        e.patch(serial, **{field:ids+extra})
    rows=e.db.read(cat)['PlayableUnits']
    last=r['landing']['cards'][-1]['unit']
    pos=rows.index(e.ref(last))+1
    e.patch(cat,PlayableUnits=rows[:pos]+[e.ref(x['unit']) for x in cards]+rows[pos:])
    r['landing']['cards'].extend(cards)
    from weapon_targets.aps import APSEditor
    from weapon_targets.strait import _clean
    clean=APSEditor(e.finish()[0])
    from weapon_targets import campaign_cards
    campaign_cards.appearances(clean, r['landing'])
    _clean(clean,{x['unit']:{'UpgradeRequire'} for x in cards if 'UpgradeRequire' in clean.db.read(x['unit'])})
    return export_units(clean.finish()[0],deployed)


def header(info,guid):
    swimmers=info['swimmers']
    return [f'inline const Guid {k}_{field}{guid(i)};' for k in ('lst','zubr','san') for field,i in info[k].items()]+[
        f'inline const Guid us_barge{guid(info["us_barge"])}, us_swimmer{guid(info["us_swimmer"])}, us_lcm{guid(info["lcm"])};',
        f'inline constexpr unsigned us_fare={info["lcm_fare"]}, us_first={len(info["tickets"])};',
        'inline const std::array<Guid,'+str(len(swimmers))+'> zubr_swimmers{{'+
        ','.join('Guid'+guid(i) for i in swimmers)+'}};']


def verify(d,info):
    def mod(i,k):
        return d.read(body(d,dict(d.read(i)['Modules'])[k]))
    from weapon_targets import campaign_cards
    campaign_cards.verify(d, info)
    campaign_cards.verify_air(d, info)
    verify_route(d,info['lst'])
    assert info['replaced'] and set(t['unit'] for t in info['tickets'] if not t['amphibious'])<=set(info['replaced'])
    for i in info['replaced']:
        opts=mod(i,'Transportable')['TransportListAvailableForSpawn']
        assert {'ref':info['boat']} in opts and {'ref':YUQING} not in opts
    z=info['zubr']
    assert {'ref':z['ifv']} in mod(z['squad'],'Transportable')['TransportListAvailableForSpawn']
    assert d.read(z['ifv'])['UnitMovingType']==8 and d.read(z['tank'])['UnitMovingType']!=8
    for i in [info['boat'],z['ship']]:
        assert mod(i,'Transporter')==mod(YUQING,'Transporter')
    for i in (info['boat'],z['ship'],info['lst']['ship'],info['lst']['gate'],info['lst']['parked']):
        dep=mod(i,'ApparenceModel')['Depiction']
        tpl=d.read(d.read(dep['ref'])['DepictionTemplate']['ref'])
        assert not tpl.get('SubDepictions')
    assert mod(info['lst']['heli'],'Transportable')['Categories']==CATEGORY
    assert len(mod(info['boat'],'WeaponManager')['TurretDescriptorList'])==3
    print('PASS landing craft and',len(info['replaced']),'barge choices')
