"""Offline transport manifests. Keep all original Chinese descriptors intact."""
from awacs.build_data import body
from special_category.build import export_units
from special_category.airborne import AIRBORNE
from weapon_targets.aps import APSEditor

MESH='GameData:/Assets/3D/Units/ZZ_XJU9_ZCHUTE_CHI/ZZ_XJU9_ZCHUTE_CHI.Ase2NdfBin'
ORDER=[3,13,14,8,9,6,11]


# Never resolve a saved deck's former cargo number as a different unit.
OLD_CARGO = {1017:126643, 1018:20037, 1019:18880, 1020:18891, 1021:20470, 1022:18892}


def resolve(report,config):
    """Map durable production card numbers to this build's descriptor indices."""
    current={c['serializer_id']:c for c in report['china']['cards'] if not c['armory_only']}
    for entry in config:
        c=dict(entry)
        if 'production' in c:
            src=current[c['production']]
            assert src['name']==c['name']
            c['donor']=src['unit']
            if 'carrier' in c:
                c['transport']=current[c['carrier']]['unit']
        yield c


def build(packed,report,config):
    e=APSEditor(packed)
    d,ref=e.db,e.ref
    def copy(i,k,**values):
        return e.patch(e.clone(i,'airdrop/'+k),**values)
    def mods(i):
        return dict(d.read(i)['Modules'])
    # A cosmetic world entity has no collision, vision, independent HP or wreck.
    model=copy(75490,'canopy/mesh',FileName=MESH)
    views=[ref(copy(i,'canopy/'+str(i),MeshDescriptor=ref(model))) for i in (75480,75481,75482)]
    template=copy(89825,'canopy/template',DepictionAlternatives=views+[ref(100742)],Operators=[ref(58991)])
    dep=copy(44294,'canopy/view',DepictionTemplate=ref(template))
    app=copy(31397,'canopy/appearance',Depiction=ref(dep),PickableObject=False)
    marker=copy(report['naval']['parked'],'canopy/entity',ClassNameForDebug='Marker_RD_Parachute',
                _ShortDatabaseName='Descriptor_Marker_RD_Parachute',
                Modules=list(dict(mods(report['naval']['parked']),ApparenceModel=ref(app)).items()))
    # Keep the real HaloController. Mark its EW operator with a private
    # radius so the renderer can require an active landed EW source.
    ew=mods(128043)['Halo']
    dep_id=d.read(body(d,ew))['Depiction']['ref']
    template_id=d.read(dep_id)['DepictionTemplate']['ref']
    operators=d.read(template_id)['Operators']
    assert d.read(operators[-1]['ref'])['Property']=='haloElectronicSuppression'
    tagged=copy(operators[-1]['ref'],'ew/landed',DefaultRadius=104001.0)
    plain=copy(template_id,'ew/selection',Operators=operators[:-1]+[ref(tagged)])
    selection=copy(dep_id,'ew/select-view',DepictionTemplate=ref(plain))
    selector=e.selector(ew['ref'],'ew/selection-module',Depiction=ref(selection))[0]
    def debris(m,key):
        # Use the original wreck LODs and crash effect without registering a
        # second combat unit or handing a wreck back to the land pathfinder.
        depiction=d.read(body(d,m['ApparenceModel']))['Depiction']['ref']
        source=d.read(d.read(depiction)['DepictionTemplate']['ref'])
        wreck={d.read(v['ref'])['SelectorId']:v['ref'] for v in source['DepictionAlternatives']}
        lods=[ref(copy(wreck['wrecked'+lod],key+'/wreck/'+lod,SelectorId=lod)) for lod in ('high','mid','low')]
        fx=[row for row in source['Actions'] if row[0]==['Fx_Cadavre_OnCrash']]
        assert len(fx)==1
        template=copy(53227,key+'/wreck/template',DepictionAlternatives=lods+[ref(100742)],
                      Operators=[ref(58991)],Selector=ref(94256),SubDepictions=[],Actions=fx)
        dep=copy(44294,key+'/wreck/view',DepictionTemplate=ref(template))
        app=copy(31397,key+'/wreck/app',Depiction=ref(dep),PickableObject=False)
        return copy(report['naval']['parked'],key+'/wreck/entity',ClassNameForDebug='Marker_RD_Debris_'+key,
                    _ShortDatabaseName='Descriptor_Marker_RD_Debris_'+key,
                    Modules=list(dict(mods(report['naval']['parked']),ApparenceModel=ref(app)).items()))
    cards=[]
    # Old profiles import the AB_126643 unit and company by path and GUID.
    # Preserve those identities without creating a slot, cargo or wreck.
    from weapon_targets.china import DECK_TYPES, DISABLED
    retired=[]
    legacy=[dict(donor=i,removed=sid) for sid,i in OLD_CARGO.items()]
    for c in [*resolve(report,config),*legacy]:
        i=c['donor']
        u=d.read(i)
        assert u['MotherCountry']=='CHI' and u['Factory'] in ORDER
        key='AB_CARD_'+str(c['production']) if 'production' in c else 'AB_'+str(i)
        m=mods(i)
        if i==126643:
            tank,=[t['unit'] for t in report['china']['cards'] if t.get('vehicle')=='Q15']
            m['ApparenceModel']=mods(tank)['ApparenceModel']
        m.pop('Cadavre',None)
        if i==128043:
            m['Halo']=ref(selector)
        movement=d.read(body(d,m['MouvementHandler']))['UnitMovingType']
        assert movement in (1,2,5,6,8), 'Review water capability of the new cargo type'
        assert (movement==6)==(u['Factory']==11)
        company=d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        co=copy(company,key+'/company',ClassNameForDebug='Company_RD_SPECIAL_'+key,
                _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+key)
        m['CompanyUnit']=ref(e.selector(m['CompanyUnit']['ref'],key+'/link',CompanyDescriptor=ref(co))[0])
        transport=c.get('transport')
        options=[]
        if transport:
            assert 'GroupeCombat' in m and 'Transporter' in mods(transport)
            assert c['carrier']==1153 and c['production'] in (1035,1038,1040,1039)
            options=[ref(next(row['unit'] for row in cards if row['donor']==transport))]
        if 'Transportable' in m:
            m['Transportable']=ref(copy(m['Transportable']['ref'],key+'/ride',TransportListAvailableForSpawn=options))
        else:
            assert movement==6 and not options and 'Transporter' in m
        available=c.get('available',u['MaxDeployableAmount'])
        tokens=u['UnitTypeTokens']
        if 'production' in c:
            tokens=[DECK_TYPES['airborne']]
            filters=dict(d.read(body(d,m['TypeUnit']))['Filters'])
            filters[3]=tokens
            m['TypeUnit']=ref(e.selector(m['TypeUnit']['ref'],key+'/type',Filters=list(filters.items()))[0])
            if transport:
                # A purchased pack consumes both a squad and one real vehicle.
                cap=d.read(transport)['MaxDeployableAmount']
                available=[min(a,b) for a,b in zip(available,cap,strict=True)]
                assert any(available)
        uid=copy(i,key+'/unit',Factory=AIRBORNE,Modules=list(m.items()),ClassNameForDebug='Unit_RD_SPECIAL_'+key,
                 _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+key,MaxPacks=1,
                 UnitTypeTokens=tokens,MaxDeployableAmount=available)
        if 'removed' in c:
            e.patch(uid,Factory=u['Factory'],**DISABLED)
            retired.append(dict(source=key,unit=uid,company=co,removed=c['removed']))
            continue
        wreck=debris(m,key) if not transport else None
        water=None
        if movement in (2,5):
            # Only a locked, doomed load directly over water uses this private
            # variant. The amphibious movement controller admits the actual XY
            # and the separate wreck handles the cosmetic sinking phase.
            water_modules=dict(m,MouvementHandler=mods(20037)['MouvementHandler'])
            water=copy(i,key+'/splash',Modules=list(water_modules.items()),ClassNameForDebug='Unit_RD_Water_'+key,
                       _ShortDatabaseName='Descriptor_Unit_RD_Water_'+key)
        cards.append(dict(c,source=key,unit=uid,company=co,role='AIR_CARGO',wreck=wreck,water=water,
                          amphibious=movement==8,priority=ORDER.index(u['Factory']),
                          tank=u['Factory']==9,helicopter=movement==6))
    serial,catalog=(report['c625'][k] for k in ('serializer','catalog'))
    ids=d.read(serial)['PactUnitIds']
    assert not set(dict(ids)).intersection(c['serializer_id'] for c in cards)
    e.patch(serial,PactUnitIds=ids+[[c['serializer_id'],ref(c['unit'])] for c in cards])
    e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(c['unit']) for c in cards])
    plane,=[c['unit'] for c in report['china']['cards'] if c['role']=='TRANSPORT_PLANE']
    report['airdrop']=dict(cards=cards,retired=retired,plane=plane,marker=marker,mesh=model,halo=tagged)
    packed,_=e.finish()
    return export_units(packed,[*cards,*retired])


def header(info,guid,tickets,lift):
    air=info['cards']+[c for c in lift['cards'] if c['role']=='AIR_CARGO']
    cards=air+tickets+lift['sea']
    planes=[info['plane'],155914,155955,159367]+[c['unit'] for c in lift['cards'] if c['role']=='TRANSPORT_PLANE']
    rows=[f'inline const Guid airlift_plane{guid(info["plane"])};',
          f'inline const Guid airlift_canopy{guid(info["marker"])};',
          'struct Cargo { Guid guid; unsigned original,priority,ride; bool amphibious,tank,helicopter; const char* label; Guid wreck,water; };',
          'inline const std::array<Cargo,'+str(len(cards))+'> cargo_catalog{{']
    for c in cards:
        rows.append('    Cargo{'+guid(c['unit'])+','+str(c['donor'])+','+str(c['priority'])+','+
                    str(c.get('transport',0))+','+','.join(str(c[k]).lower() for k in ('amphibious','tank','helicopter'))+',"'+c['name']+'",'+
                    (guid(c['wreck']) if c['wreck'] else '{}')+','+(guid(c['water']) if c['water'] else '{}')+'},')
    rows+=['}};',f'inline constexpr unsigned air_count={len(air)}, shared_start={len(air)+len(tickets)};',
           'inline const Guid lift_planes[]={'+','.join('Guid'+guid(i) for i in planes)+'};',
           'inline const Guid paired_rides[]={'+','.join('Guid'+guid(c['attachment']) if c.get('attachment') else 'Guid{}' for c in cards)+'};']
    return rows


def verify(d,r,config):
    info=r['airdrop']
    assert d.read(info['mesh'])['FileName']==MESH
    assert set(dict(d.read(info['marker'])['Modules']))=={'TypeUnit','Position','LinkTeam','ApparenceModel'}
    cards=info['cards']
    # The old airborne tank slot stays vacant in existing decks.
    assert [c['serializer_id'] for c in cards]==[1015,1016,1271,1272,1273,1274,1275]
    assert [c['name'] for c in cards[2:]]==['ZBD-03','KONG JIANG','HUOLI ZU','QING FAN TAN','FANG KONG']
    assert not OLD_CARGO.keys() & dict(d.read(r['c625']['serializer'])['PactUnitIds']).keys()
    assert [c['removed'] for c in info['retired']]==list(OLD_CARGO)
    for rec in info['retired']:
        unit=d.read(rec['unit'])
        assert not any(unit['ShowInMenu']) and not unit['MaxPacks'] and not any(unit['MaxDeployableAmount'])
        assert {'ref':rec['unit']} not in d.read(r['c625']['catalog'])['PlayableUnits']
    retired=info['retired'][0]
    assert retired['source']=='AB_126643'
    unit=d.read(retired['unit'])
    assert unit['DescriptorId']=='793e66d979b8a475eed88ad946c577f8'
    assert d.read(retired['company'])['DescriptorId']=='6e53d9db381343eb112194dcb2aa535f'
    assert unit['Factory']==9 and not any(unit['ShowInMenu'])
    assert not unit['MaxPacks'] and not any(unit['MaxDeployableAmount'])
    assert {'ref':retired['unit']} not in d.read(r['c625']['catalog'])['PlayableUnits']
    def operators(module):
        view=d.read(module)['Depiction']['ref']
        return d.read(d.read(view)['DepictionTemplate']['ref'])['Operators']
    for row,c in zip(cards,resolve(r,config),strict=True):
        assert all(row[k]==v for k,v in c.items())
        old=d.read(c['donor'])
        u=d.read(row['unit'])
        m=dict(u['Modules'])
        assert row['amphibious']==(d.read(body(d,m['MouvementHandler']))['UnitMovingType']==8)
        assert row['tank']==(old['Factory']==9)
        assert row['helicopter']==(d.cls(body(d,m['MouvementHandler']))=='TMouvementHandlerHelicopterDescriptor')
        if row['helicopter']:
            assert not row['water'] and not row['amphibious']
            for k in ('Transporter','MouvementHandler','Position','HeliApparence'):
                assert m[k]==dict(old['Modules'])[k]
        if row['water']:
            water=d.read(row['water'])
            assert dict(water['Modules'])==dict(m,MouvementHandler=dict(d.read(20037)['Modules'])['MouvementHandler'])
            assert {'ref':row['water']} not in d.read(r['c625']['catalog'])['PlayableUnits']
            assert not row['amphibious'] and not c.get('transport')
        if not c.get('transport'):
            wreck=dict(d.read(row['wreck'])['Modules'])
            assert set(wreck)==set(dict(d.read(info['marker'])['Modules'])) and not d.read(wreck['Position']['ref'])['InGeoDb']
            app=d.read(wreck['ApparenceModel']['ref'])
            assert not app['PickableObject']
            t=d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
            assert t['Operators']==[{'ref':58991}] and t['Actions'][0][0]==['Fx_Cadavre_OnCrash']
            source=d.read(body(d,m['ApparenceModel']))['Depiction']['ref']
            src=d.read(d.read(source)['DepictionTemplate']['ref'])
            assert t['Actions'][0] in src['Actions']
            for a,b in zip(t['DepictionAlternatives'][:3],src['DepictionAlternatives'][3:],strict=True):
                assert d.read(a['ref'])['MeshDescriptor']==d.read(b['ref'])['MeshDescriptor']
        if row['donor']==128043:
            stock=operators(body(d,dict(old['Modules'])['Halo']))
            assert operators(body(d,m['Halo']))==stock[:-1]+[{'ref':info['halo']}]
            assert d.read(info['halo'])==dict(d.read(stock[-1]['ref']),DefaultRadius=104001.0)
            assert d.read(stock[-1]['ref'])['DefaultRadius']==104000.0
            assert d.read(stock[-1]['ref'])['Property']=='haloElectronicSuppression'
        available=c.get('available',old['MaxDeployableAmount'])
        if 'production' in c:
            from weapon_targets.china import DECK_TYPES
            assert u['UnitTypeTokens']==dict(d.read(body(d,m['TypeUnit']))['Filters'])[3]==[DECK_TYPES['airborne']]
            assert u['NameInMenuToken']==old['NameInMenuToken'] and m['WeaponManager']==dict(old['Modules'])['WeaponManager']
        if c.get('transport'):
            ride,=[v['unit'] for v in cards if v['donor']==c['transport']]
            assert ride==cards[2]['unit'] and m['GroupeCombat']==dict(old['Modules'])['GroupeCombat']
            available=[min(n,m) for n,m in zip(available,d.read(ride)['MaxDeployableAmount'],strict=True)]
        assert u['Factory']==AIRBORNE and u['MaxDeployableAmount']==available and any(available)
        assert u['DescriptorId']!=old['DescriptorId'] and old['Factory']!=AIRBORNE
        assert u['ProductionPrice']==old['ProductionPrice'] and 'Cadavre' not in m
        assert d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']=={'ref':row['company']}
        if 'Transportable' in m:
            assert d.read(m['Transportable']['ref'])['TransportListAvailableForSpawn']==[
                {'ref':v['unit']} for v in cards if v['donor']==c.get('transport')]
        else:
            assert row['helicopter'] and not c.get('transport')
    print('PASS: independent cargo cards, APC passengers, crash visuals, parachute and landed EW halo')
