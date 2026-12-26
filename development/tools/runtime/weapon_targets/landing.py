"""Type 071, optional pair of deck helicopters and one-way well-deck tickets."""
from airborne_ew.build_data import token
from awacs.build_data import body
from special_category.build import export_units
from weapon_targets.aps import APSEditor
from weapon_targets.naval import preview_route, verify_route, CATEGORY as DECK

HULL='LPD071'
GATE='GATE071'
STATIONS=(1,7,8,9,10)


def mesh_path(key,level=0):
    stem=f'ZZ_XJU9_{key}_CHI'
    if level==2:
        return f'GameData:/Assets/3D/Units/CHI/LODS/{stem}_low.Ase2NdfBin'
    if level==1:
        stem+='_mid'
    return f'GameData:/Assets/3D/Units/{stem}/{stem}.Ase2NdfBin'


def build(packed,r,cfg,labels,*,extension=False):
    e=APSEditor(packed)
    d,ref=e.db,e.ref
    prefix='landing/071/v1/'
    def mods(i):
        return dict(d.read(i)['Modules'])
    def cp(i,k,**v):
        return ref(e.patch(e.clone(i,prefix+k),**v))
    def sel(i,k,**v):
        return ref(e.selector(i['ref'],prefix+k,**v)[0])
    def name(k,text):
        t=token(prefix+k)
        labels[t]=text.encode('utf-16le')
        return t.hex()
    def company(i):
        return d.read(body(d,mods(i)['CompanyUnit']))['CompanyDescriptor']['ref']
    deployed=[]
    cards=[]
    def make(i,k,m,cm,number=None,**extra):
        co=cp(company(i),k+'/co',Modules=list(cm.items()),ClassNameForDebug='Company_RD_SPECIAL_'+k,
              _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+k)
        m=dict(m,CompanyUnit=sel(mods(i)['CompanyUnit'],k+'/member',CompanyDescriptor=co))
        u=cp(i,k+'/unit',Modules=list(m.items()),ClassNameForDebug='Unit_RD_SPECIAL_'+k,
             _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+k,**extra)
        row=dict(source=k,company=co['ref'],unit=u['ref'])
        deployed.append(row)
        if number is not None:
            row.update(serializer_id=number)
            cards.append(row)
        return u
    def visual(key):
        meshes=[cp(75490,f'{key}/mesh/{j}',FileName=mesh_path(key,j)) for j in range(3)]
        return [cp(75480+j,f'{key}/view/{j}',MeshDescriptor=mesh) for j,mesh in enumerate(meshes)]+[ref(100742)]
    def marker(k,template):
        dep=cp(44294,k+'/dep',DepictionTemplate=template)
        art=cp(31397,k+'/art',Depiction=dep,PickableObject=False)
        source=r['naval']['parked']
        return cp(source,k+'/marker',ClassNameForDebug='Marker_RD_'+k,_ShortDatabaseName='Descriptor_Marker_RD_'+k,
                  Modules=list(dict(mods(source),ApparenceModel=art).items()))['ref']
    if extension:
        from weapon_targets import landing_craft
        landing_craft.extend(e,r,mods,company,cp,sel,make,marker,name,visual)
        return landing_craft.finish(e,r,cards,deployed)
    ship,heli=cfg['hull'],cfg['helicopter']
    gate=cp(89825,'gate',DepictionAlternatives=visual(GATE),Operators=[ref(58991)])
    parked=cp(89825,'parked',DepictionAlternatives=[ref(i) for i in (77001,77002,77003,100742)],
              Operators=[ref(58991)])
    hulls=[cp(89780,f'ship/mesh/{j}',FileName=mesh_path(HULL,j)) for j in range(3)]
    hullmesh=hulls[0]
    hullviews=[cp(74415+j,f'ship/view/{j}',MeshDescriptor=hulls[j%3]) for j in range(6)]
    door=cp(74519,'preview/door',Anchor='SternGate',Depiction=gate)
    # Preserve the stock naval channel numbers through the effect graph.
    # AK-176 on Tarantul III, four individual AK-630 mounts on Sovremenny.
    turrets=[]
    operators=[ref(58991)]
    actions=[]
    for slot,tag in enumerate(STATIONS):
        donor=mods(20286 if not slot else 20285)
        wm=d.read(body(d,donor['WeaponManager']))
        tr,=[p for p in wm['TurretDescriptorList'] if d.read(p['ref'])['TagIndex']==tag]
        mounted,=d.read(tr['ref'])['MountedWeaponDescriptorList']
        weapon=d.read(mounted['ref'])
        assert weapon['Ammunition']['ref']==(89686 if slot else 89683)
        arm=cp(mounted['ref'],f'gun/{tag}',SalvoStockIndex=slot,SalvoStockIndex_ForInterface=int(slot!=0))
        # FBX reflects Y in the game coordinate system. The two sides of our
        # deck are reversed relative to the stock channel numbers.
        facing={'AngleRotationBase':-d.read(tr['ref'])['AngleRotationBase']} if slot else {}
        turrets.append(cp(tr['ref'],f'mount/{tag}',MountedWeaponDescriptorList=[arm],**facing))
        app=d.read(body(d,donor['ApparenceModel']))
        source=d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
        op,=[a for a in source['Operators'] if d.read(a['ref']).get('OperatorId')==f'tourelle{tag}']
        operators.append(op)
        event,=[a for a in source['Actions'] if a[0][0]==weapon['EffectTag']]
        actions.append(event)
    def art(key,sub):
        tpl=cp(55563,key+'/tpl',DepictionAlternatives=hullviews,Operators=operators,SubDepictions=sub,Actions=actions)
        return cp(30758,key+'/art',Depiction=cp(43659,key+'/dep',DepictionTemplate=tpl))
    # The ship's native transport slot is helicopter-only. No barge passenger
    # can get into it. Well-deck cargo is owned by a separate manifest.
    title=name('hull/name','TYPE 071')
    m,cm=mods(ship),mods(company(ship))
    m.update(TypeUnit=sel(m['TypeUnit'],'071/type',NameInMenuToken=title,GenerateName=False),
             Transporter=sel(m['Transporter'],'071/slot',Categories=DECK),
             Damage=sel(m['Damage'],'071/hp',MaxDamages=250.,MaxHPForHUD=17,IsTargetableAsBoat=True),
             MouvementHandler=mods(20285)['MouvementHandler'],
             TurretSkeleton=cp(30727,'071/axes',MeshDescriptor=hullmesh),
             WeaponManager=sel(m['WeaponManager'],'071/transport',TurretDescriptorList=turrets,
                               HasMainSalvo=True,SalvoIsMainSalvo=[True,False,False,False],
                               Salves=[8,28,28,28,28]+[-1]*24),
             ApparenceModel=art('sea',[]))
    cm.update(Label=sel(cm['Label'],'071/label',CompanyName=title),UnitListCompany=ref(59731),
              TransporterCompany=sel(cm['TransporterCompany'],'071/load',LoadRadius=26000.),
              ModernWarfareOrderable=sel(cm['ModernWarfareOrderable'],'071/orders',CanMerge=False,CanShoot=True,
                                         CanAttack=True,CanMoveAndAttack=True))
    attr=dict(NameInMenuToken=title,ProductionYear=2007,ProductionPrice=[cfg['price']]*5,
              MaxDeployableAmount=cfg['available'],MaxPacks=1,ShowInMenu=[True]*5,VitesseCombat=26000.)
    live=make(ship,'LPD071_Sea',m,cm,**attr)
    # The paired order mirrors Sovremenny. Both variants resolve to the
    # same physical hull, including ships that start with an empty deck.
    hm,hc=mods(heli),mods(company(heli))
    # TransportedTexture is drawn next to the world-space label in both
    # pack orders. Full card portraits belong to the purchase menu only.
    badge=d.read(body(d,hc['Label']))['RTSTexture']
    tpl=cp(56769,'z9/tpl',SubDepictions=[])
    hm.update(ApparenceModel=cp(32229,'z9/view',Depiction=cp(45126,'z9/dep',DepictionTemplate=tpl)),
              Transportable=cp(22559,'z9/slot',Categories=DECK,TransportListAvailableForSpawn=[],
                               TransportedTexture=badge))
    hc.update(UnitListCompany=cp(74508,'z9/single',NbUniteInCompagnieMax=1),
              ModernWarfareOrderable=sel(hc['ModernWarfareOrderable'],'z9/orders',CanLoadIntoTransport=True,CanMerge=False))
    helicopter_price=d.read(heli)['ProductionPrice'][0]
    flyer=make(heli,'Z9_071',hm,hc,ProductionPrice=[helicopter_price]*5)
    menu=mods(heli)
    preview_route(menu,m)
    menu.update(Transporter=sel(mods(ship)['Transporter'],'z9/choice',Categories=['rd_071_choice']),
                ApparenceModel=cp(34313,'z9/hidden',Selection=[ref(34410)],Default=hm['ApparenceModel']))
    option=make(heli,'Z9_071_Option',menu,dict(hc,Label=cm['Label']),1024,Factory=12,UnitMovingType=9,
                ProductionPrice=[2*helicopter_price]*5,
                NameInMenuToken=name('z9/option','2x Z-9 HJ-8 [DECK]'),ShowInMenu=[False,True,True,True,True],
                TextureTransportForInterface=d.read(heli)['TextureForInterface'],MaxDeployableAmount=cfg['available'])
    # A naval primary with Transporter is filtered as an attachment by the
    # deck builder. Only the operational hull owns the actual flight deck.
    regular=20289
    primary=mods(regular)
    # Type 068 has no showroom filters. Keep a complete Chinese naval
    # role/era filter set even when the player has not checked a filter.
    main=dict(primary,TypeUnit=sel(primary['TypeUnit'],'preview/type',NameInMenuToken=title,GenerateName=False),
              ApparenceModel=art('preview',[door]),Damage=m['Damage'],WeaponManager=m['WeaponManager'],
              TurretSkeleton=m['TurretSkeleton'],
              MouvementHandler=m['MouvementHandler'],
              Transportable=cp(22559,'071/choice',Categories=['rd_071_choice'],
                               TransportListAvailableForSpawn=[option],TransportedTexture=badge))
    for k in ('CommandManager','MissileCarriage'):
        main.pop(k,None)
    mc=mods(company(regular))
    mc['Label']=sel(mc['Label'],'preview/label',CompanyName=title)
    make(regular,'LPD071',main,mc,1023,HitRollECMModifier=0.,AliasName='TYPE 071',
         TextureTransportForInterface=d.read(regular)['TextureForInterface'],**attr)
    choice=cards[-1]['unit']
    cards.sort(key=lambda row:row['serializer_id'])
    catalog={c['name']:c['unit'] for c in r['china']['cards']}
    tickets=[]
    for idx,kind in enumerate(cfg['loads']):
        donor=catalog[kind] if kind in catalog else cfg['amphibious']
        old=d.read(donor)
        amphi=donor==cfg['amphibious']
        assert (old['UnitMovingType']==8)==amphi
        key='Landing_'+str(idx)
        label=name(key+'/title',kind+' [Landing]')
        tm,tc=mods(donor),mods(company(donor))
        # The SCV is a passenger here. Its operational descriptor retains
        # its own infantry compartment, independent of this purchase card.
        tm.pop('Transporter',None)
        tc.pop('TransporterCompany',None)
        if not amphi:
            tc['ModernWarfareOrderable']=mods(company(catalog['ZTZ-100']))['ModernWarfareOrderable']
            tm['Flags']=mods(18891)['Flags']
        tm['Transportable']=cp(tm['Transportable']['ref'],key+'/direct',
                               Categories=['barge'] if amphi else ['infanterie','barge'],
                               TransportListAvailableForSpawn=[] if amphi else [ref(ship)])
        tm['TypeUnit']=sel(tm['TypeUnit'],key+'/type',NameInMenuToken=label)
        tc['Label']=sel(tc['Label'],key+'/label',CompanyName=label,IsTransporter=False)
        price=old['ProductionPrice'][0]+(0 if amphi else d.read(ship)['ProductionPrice'][0])
        unit=make(donor,key,tm,tc,1025+idx,Factory=12,NameInMenuToken=label,MaxPacks=1,
                  ProductionPrice=old['ProductionPrice'])
        tickets.append(dict(name=kind,unit=unit['ref'],donor=donor,priority=idx,amphibious=amphi,
                            helicopter=False,tank=False,water=None,wreck=None,price=price))
    # Keep only the old export paths for profiles that once used ticket 1027.
    # The original ZTS-63-I and the ship's inert swimmer visual remain independent.
    swimmer=cfg['amphibious']
    retired=make(swimmer,'Landing_2',mods(swimmer),mods(company(swimmer)),
                 ShowInMenu=[False]*5,MaxPacks=0,MaxDeployableAmount=[0]*5)
    # The well-deck views have neither pathing nor a collision body.
    # Copy only intact LODs. The real units retain their own controllers.
    views={}
    for key,uid in [('Barge',ship),('Swimmer',cfg['amphibious'])]:
        app=d.read(body(d,mods(uid)['ApparenceModel']))
        source=d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
        lod=source['DepictionAlternatives'][:3]
        assert [d.read(a['ref'])['SelectorId'] for a in lod]==['high','mid','low']
        template=cp(89825,key+'/tpl',DepictionAlternatives=lod+[ref(100742)],Operators=[ref(58991)])
        views[key.lower()]=marker('Exit'+key,template)
    from weapon_targets import coast
    new=coast.build(e,r,cfg,mods,company,cp,sel,make,marker,name)
    cards.sort(key=lambda row:row["serializer_id"])
    serial,cat=(r['c625'][k] for k in ('serializer','catalog'))
    ids=d.read(serial)['PactUnitIds']
    assert not set(dict(ids)).intersection(a['serializer_id'] for a in cards)
    e.patch(serial,PactUnitIds=ids+[[a['serializer_id'],ref(a['unit'])]for a in cards])
    e.patch(cat,PlayableUnits=d.read(cat)['PlayableUnits']+[ref(a['unit']) for a in cards])
    r['landing']=dict(**views,**new,cards=cards,retired=retired['ref'],main=choice,option=option['ref'],ship=live['ref'],heli=flyer['ref'],
                      parked=marker('Z9Parked',parked),gate=marker('SternGate',gate),boat=ship,fare=d.read(ship)['ProductionPrice'][0],tickets=tickets)
    return export_units(e.finish()[0],deployed)


def header(info,guid,extra=()):
    from weapon_targets import landing_craft
    lines=[f'inline const Guid landing_{k}{guid(info[k])};' for k in ('main','option','ship','heli','parked','gate','boat','barge','swimmer')]
    lines.append(f'inline constexpr unsigned landing_fare={info["fare"]};')
    loads=info['tickets']+info['us_tickets']+list(extra)
    lines+=['inline const std::array<Guid,'+str(len(loads))+'> landing_loads{{'+','.join('Guid'+guid(c['donor']) for c in loads)+'}};']
    lines.extend(f'inline const Guid orca_{k}{guid(info["orca"][k])};' for k in ('main','option','ship','heli','parked'))
    agi=info['agi815']
    lines.extend([f'inline const Guid agi815_unit{guid(agi["unit"])};',
                  f'inline constexpr float agi815_radius_m={float(agi["radius_m"])}f;',
                  f'inline constexpr float agi815_ew_multiplier={float(agi["ew_multiplier"])}f;'])
    return lines+landing_craft.header(info,guid)


def verify(d,r,cfg,*,final=None):
    info=r['landing']
    from weapon_targets import coast
    coast.verify(d,r,cfg)
    verify_route(d,info)
    def mods(i):
        return dict(d.read(i)['Modules'])
    def tpl(i):
        app=d.read(body(d,mods(i)['ApparenceModel']))
        return d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
    from weapon_targets import landing_craft
    landing_craft.verify(d,info)
    assert [c['serializer_id'] for c in info['cards']]==list(range(1023,1027))+[1268,1269,1270]+list(range(1277,1284))+list(range(1810,1825))
    assert [t['name'] for t in info['tickets']]==['ZTZ-100','Type-100 SCV']
    assert 1027 not in dict(d.read(r['c625']['serializer'])['PactUnitIds'])
    assert {'ref':info['retired']} not in d.read(r['c625']['catalog'])['PlayableUnits']
    assert not any(d.read(info['retired'])['ShowInMenu'])
    label=mods(d.read(body(d,mods(cfg['helicopter'])['CompanyUnit']))['CompanyDescriptor']['ref'])['Label']
    badge=d.read(body(d,label))['RTSTexture']
    assert '/LabelIcons/RTS/' in d.read(badge['ref'])['FileName']
    for k in ('main','heli'):
        assert d.read(mods(info[k])['Transportable']['ref'])['TransportedTexture']==badge
    for key,uid in [('barge',info['boat']),('swimmer',cfg['amphibious'])]:
        view=info[key]
        assert set(mods(view))==set(mods(info['gate']))
        assert tpl(view)['DepictionAlternatives']==tpl(uid)['DepictionAlternatives'][:3]+[{'ref':100742}]
        assert tpl(view)['Operators']==[{'ref':58991}]
        assert not d.read(body(d,mods(view)['ApparenceModel']))['PickableObject']
    assert d.read(info['heli'])['ProductionPrice']==[60]*5
    assert d.read(info['option'])['ProductionPrice']==[120]*5
    assert cfg['price']+d.read(info['option'])['ProductionPrice'][0]==420
    assert not tpl(info['heli']).get('SubDepictions')
    assert not tpl(info['ship']).get('SubDepictions')
    for k in ('ship','main','gate'):
        for level,alt in enumerate(tpl(info[k])['DepictionAlternatives'][:3]):
            mesh=d.read(alt['ref'])['MeshDescriptor']['ref']
            assert d.read(mesh)['FileName']==mesh_path(GATE if k=='gate' else HULL,level)
    for k in ('ship','main'):
        u=d.read(info[k])
        assert u['MaxDeployableAmount']==cfg['available'] and u['ProductionPrice'][0]==cfg['price']
        parts=mods(info[k])
        sk=d.read(parts['TurretSkeleton']['ref'])
        assert d.read(sk['MeshDescriptor']['ref'])['FileName']==mesh_path(HULL)
        manager=d.read(body(d,parts['WeaponManager']))
        assert manager['Salves']==[8,28,28,28,28]+[-1]*24
        mounts=[d.read(t['ref']) for t in manager['TurretDescriptorList']]
        assert tuple(t['TagIndex'] for t in mounts)==STATIONS
        model=tpl(info[k])
        ops=[d.read(t['ref']) for t in model['Operators'][1:]]
        assert len(ops)==len(model['Actions'])==len(mounts)
        for slot,(mount,op,event) in enumerate(zip(mounts,ops,model['Actions'])):
            tag=mount['TagIndex']
            if slot: assert (mount['AngleRotationBase']>0)==(tag in (7,10))
            gun,=mount['MountedWeaponDescriptorList']
            arm=d.read(gun['ref'])
            assert arm['Ammunition']['ref']==(89686 if slot else 89683)
            assert arm.get('SalvoStockIndex',0)==slot and arm.get('SalvoStockIndex_ForInterface',0)==int(slot!=0)
            assert op['ZAxisNode']==f'Tourelle_{tag:02}' and op['YAxisNode']==f'Axe_Canon_{tag:02}'
            assert event[0][0]==arm['EffectTag']==f'weapon_effet_tag{tag}'
            fx=d.read(d.read(event[1]['ref'])['SubHappenings'][0]['ref'])
            assert d.read(fx['ActionDescriptor']['ref'])['SousMobile'].lower()==f'fx_tourelle{tag}_tir_01'
    orders=mods(d.read(body(d,mods(info['ship'])['CompanyUnit']))['CompanyDescriptor']['ref'])
    commands=d.read(body(d,orders['ModernWarfareOrderable']))
    assert all(commands[k] for k in ('CanShoot','CanAttack','CanMoveAndAttack','CanUnloadFromTransport'))
    assert d.read(body(d,mods(info['ship'])['Transporter']))['Categories']==DECK
    # Check weapon donors before the fleet pass, but category badges after it.
    if final is not None:
        d=final
    filters = dict(d.read(body(d,mods(info['main'])['TypeUnit']))['Filters'])
    expected = dict(d.read(body(d,mods(20289)['TypeUnit']))['Filters'])
    if 'role-badges' in r['components']:
        from airborne_ew.build_data import token
        from weapon_targets.role_badges import PROTO
        expected[1] = [token('unit-role/v1/Ship: Landing Ship').hex()]
        expected[4] = [v for v in expected[4] if v!=PROTO]
        if d.read(info['main']).get('IsPrototype'):
            expected[4].append(PROTO)
    assert filters==expected
    for i in [info['main']]+[t['unit'] for t in info['tickets']]:
        cm=mods(d.read(body(d,mods(i)['CompanyUnit']))['CompanyDescriptor']['ref'])
        assert 'Transporter' not in mods(i) and 'TransporterCompany' not in cm
        assert not d.read(body(d,cm['Label'])).get('IsTransporter')
    assert d.read(mods(info['heli'])['Transportable']['ref'])['Categories']==DECK
    assert d.read(mods(info['main'])['Transportable']['ref'])['TransportListAvailableForSpawn']==[{'ref':info['option']}]
    for t in info['tickets']:
        u=d.read(t['unit'])
        boat=info['boat']
        assert u['Factory']==12 and u['ProductionPrice'][0]+(0 if t['amphibious'] else d.read(boat)['ProductionPrice'][0])==t['price']
        assert d.read(mods(t['unit'])['Transportable']['ref'])['TransportListAvailableForSpawn']==([] if t['amphibious'] else [{'ref':boat}])
        assert 'barge' in d.read(mods(t['donor'])['Transportable']['ref'])['Categories']
    print('PASS: Type 071 deck pairing, isolated landing cards and detached gate')
