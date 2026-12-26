"""Campaign tactical transports and independent air-drop inventory. No map edits."""
from airborne_ew.build_data import token
from awacs.build_data import body
from special_category.build import export_units
from weapon_targets.aps import APSEditor

# One card per loadout, including two independent transport variants of the same squad.
AIR = [(135290,0,'Y-20 (82nd)'),(155955,0,'C-5M'),
       (154222,0,'M1152 CV'),(152177,0,'JLTV TOW AT'),(152351,0,'M1151 MK 19'),
       (154379,0,'M1152 LOG'),(152964,152040,'AB 20 HMMWV'),(152964,148055,'AB 20 JLTV'),
       (153481,152040,'AT4 20 HMMWV'),(153775,152040,'STINGER 20 HMMWV')]
SEA = [(135268,138835,'MARINES ZBD-05'),(135268,139246,'MARINES ZBD-05A'),
       (135731,0,'ZBL-09 CMD'),(153068,151963,'MARINES ACV-P'),(155826,0,'ACV-C')]


def labels(db):
    from weapon_targets.china import menu_name
    return {token('lift/'+name):menu_name(name if j<2 else name+' [Airborne]',
                                          dict(db.read(src)['Modules'])).encode('utf-16le')
            for j,(src,_,name) in enumerate(AIR)}


def apply(packed, report):
    e=APSEditor(packed)
    d,ref=e.db,e.ref
    def copy(i,key,**changes):
        return e.patch(e.clone(i,'lift/'+key),**changes)
    def mods(i):
        return dict(d.read(i)['Modules'])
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
    for j,(src,ride,text) in enumerate(AIR):
        u=d.read(src)
        key='Lift82_'+str(j)
        label=token('lift/'+text).hex()
        m=mods(src)
        plane=j<2
        company=d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm=mods(company)
        cm['Label']=ref(e.selector(cm['Label']['ref'],key+'/label',CompanyName=label)[0])
        co=copy(company,key+'/co',Modules=list(cm.items()),ClassNameForDebug='Company_RD_SPECIAL_'+key,
                _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+key)
        m['CompanyUnit']=ref(e.selector(m['CompanyUnit']['ref'],key+'/link',CompanyDescriptor=ref(co))[0])
        src_type=mods(155955 if plane else src)['TypeUnit']['ref']
        filters=dict(d.read(body(d,ref(src_type)))['Filters'])
        tokens=d.read(155955)['UnitTypeTokens'] if plane else d.read(162633)['UnitTypeTokens']
        filters[3]=tokens
        def typ(index,suffix):
            return ref(copy(index,key+'/type'+suffix,NameInMenuToken=label,MotherCountry='US',Filters=list(filters.items())))
        t=d.read(src_type)
        choices=[]
        for n,link in enumerate(t['Selection']):
            sel=d.read(link['ref'])
            if 'Descriptor' in sel:
                link=ref(copy(link['ref'],key+'/context'+str(n),Descriptor=typ(sel['Descriptor']['ref'],str(n))))
            choices.append(link)
        m['TypeUnit']=ref(copy(src_type,key+'/types',Default=typ(t['Default']['ref'],'main'),Selection=choices))
        wreck=water=None
        available=u['MaxDeployableAmount']
        if not plane:
            assert bool(ride)==('GroupeCombat' in m)
            m.pop('Cadavre',None)
            if ride:
                assert ref(ride) in d.read(body(d,m['Transportable']))['TransportListAvailableForSpawn']
                available=[min(a,b) for a,b in zip(available,d.read(ride)['MaxDeployableAmount'])]
            m['Transportable']=ref(copy(body(d,m['Transportable']),key+'/ride',
                                    TransportListAvailableForSpawn=[ref(ride)] if ride else []))
            wreck=debris(mods(ride or src),key)
        price=190 if j==1 else u['ProductionPrice'][0]
        uid=copy(src,key+'/unit',Modules=list(m.items()),ClassNameForDebug='Unit_RD_SPECIAL_'+key,
                 _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+key,Factory=15,
                 NameInMenuToken=label,AliasName=text,Nationalite=0,MotherCountry='US',
                 TextureMotherCountryForInterface=d.read(155955)['TextureMotherCountryForInterface'],
                 MaxPacks=1,UnitTypeTokens=tokens,ProductionPrice=[price]*5,MaxDeployableAmount=available)
        cards.append(dict(source=key,unit=uid,company=co,donor=src,attachment=ride,serializer_id=1825+j,
                          name=text,role='TRANSPORT_PLANE' if plane else 'AIR_CARGO',
                          wreck=wreck,water=water,priority=j,amphibious=False,helicopter=False,tank=False))
    serial,cat=(report['c625'][k] for k in ('serializer','catalog'))
    ids=d.read(serial)['OtanUnitIds']
    assert not set(dict(ids)).intersection(c['serializer_id'] for c in cards)
    e.patch(serial,OtanUnitIds=ids+[[c['serializer_id'],ref(c['unit'])] for c in cards])
    e.patch(cat,PlayableUnits=d.read(cat)['PlayableUnits']+[ref(c['unit']) for c in cards])
    packed,_=e.finish()
    # Remove the vehicle's original land-only upgrade chain from the new card.
    e=APSEditor(packed)
    for c in cards:
        i=c['unit']
        spans={}
        e.db.decode(i,spans)
        if 'UpgradeRequire' in spans:
            a,b=spans['UpgradeRequire']
            e.patch(i)
            e.objects[i]=e.objects[i][:a-4]+e.objects[i][b:]
    packed,d=e.finish()
    report['lift']=dict(cards=cards,sea=[dict(unit=i,donor=i,attachment=t,name=n,
        amphibious=True,helicopter=False,tank=False,priority=j+3,water=None,wreck=None)
        for j,(i,t,n) in enumerate(SEA)])
    return export_units(packed,cards),d


def verify(before, actual, final, r, stage):
    import copy
    from fpv.build_data import Edat
    from formats import dictionary
    replay=copy.deepcopy(r)
    assert apply(before,replay)[0]==actual and replay['lift']==r['lift']
    db=APSEditor(final).db
    ids=dict(db.read(r['c625']['serializer'])['OtanUnitIds'])
    catalog=db.read(r['c625']['catalog'])['PlayableUnits']
    loc=Edat(stage/'ZZ_Win.dat')
    words=labels(db)
    for key in loc.entries:
        if key.endswith(r'\localisation\unites.dic'):
            table=dictionary(loc.get(key))
            assert all(table[t]==v for t,v in words.items())
    for c in r['lift']['cards']:
        u=db.read(c['unit'])
        assert u['Factory']==15 and u['MotherCountry']=='US' and 'UpgradeRequire' not in u
        assert ids[c['serializer_id']]=={'ref':c['unit']} and ids[c['serializer_id']] in catalog
        m=dict(u['Modules'])
        assert db.read(body(db,m['CompanyUnit']))['CompanyDescriptor']['ref']==c['company']
        assert db.read(body(db,m['TypeUnit']))['NameInMenuToken']==u['NameInMenuToken']
        if c['role']=='AIR_CARGO':
            options=db.read(body(db,m['Transportable']))['TransportListAvailableForSpawn']
            assert options==([{'ref':c['attachment']}] if c['attachment'] else [])
    assert db.read(body(db,dict(db.read(139500)['Modules'])['Supply']))['SupplyCapacity']==50000
    for i in (20837,20848,154368,156372):
        assert db.read(body(db,dict(db.read(i)['Modules'])['Supply']))['SupplyCapacity']==16000
    print('PASS 82nd transport identities, separate air cargo, rides and FOB isolation')
