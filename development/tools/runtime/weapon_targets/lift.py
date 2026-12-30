"""Campaign tactical transports and independent air-drop inventory. No map edits."""
import re

from airborne_ew.build_data import token
from awacs.build_data import body
from special_category.build import export_units
from weapon_targets.aps import APSEditor

# One card per loadout, including two independent transport variants of the same squad.
AIR = [(135290,0,'Y-20 (82nd)'),(155955,0,'C-5M'),
       (154222,0,'M1152 CV'),(152177,0,'JLTV TOW AT'),(152351,0,'M1151 MK 19'),
       (154379,0,'M1152 LOG'),(152964,152040,'AB 20 HMMWV'),(152964,148055,'AB 20 JLTV'),
       (153481,152040,'AT4 20 HMMWV'),(153775,152040,'STINGER 20 HMMWV')]
# Append only. The ten original US exports and serializer numbers are stable.
CN = [(135290,0,'Y-9'), (135290,0,'IL-76MD'),
      (139489,0,'MENGSHI CMD'), (138661,0,'MENGSHI LOG'), (139587,0,'MENGSHI AT'),
      (139629,0,'MENGSHI REC'), (139789,0,'ZBL-09 REC'), (140184,0,'PLL-05'),
      (140415,0,'PCP-001'), (135921,0,'ZTQ-15'),
      (135229,138684,'QING XING MS'), (135229,138898,'QING XING ZSL-92'),
      (135546,138684,'LV ZHIHUI MS'), (135585,138684,'KONG JIANG MS'),
      (135624,135755,'HUOLI ZU ZBL-09'), (135624,138684,'HUOLI ZU MS'),
      (135665,138684,'FANG KONG MS'), (135665,138877,'FANG KONG ZSL-92B'),
      (135706,138684,'QING FAN TAN MS'), (135859,138684,'WU ZHEN MS'),
      (135898,138684,'LIJIAN MS'), (138318,138684,'MOTUOHUA MS'),
      (138318,138877,'MOTUOHUA ZSL-92B'), (138524,138684,'GONG BING MS'),
      (138564,138684,'FPV ZU MS')]
PLANE_COST = {'Y-20 (82nd)':150, 'C-5M':190, 'Y-9':75, 'IL-76MD':120}

SEA = [(135268,138835,'MARINES ZBD-05'),(135268,139246,'MARINES ZBD-05A'),
       (135731,0,'ZBL-09 CMD'),(153068,151963,'MARINES ACV-P'),(155826,0,'ACV-C')]


def labels(db):
    from weapon_targets.china import menu_name
    return {token('lift/'+name):menu_name(name if name in PLANE_COST else name+' [Airborne]',
                                          dict(db.read(src)['Modules'])).encode('utf-16le')
            for src,_,name in AIR+CN}


def armory(db,report,cards):
    # Each factory-15 purchase belongs to exactly one national row.
    # A mounted AA team follows its weapon, other squads follow their ride.
    rows={}
    base={c['unit']:c for c in report['airdrop']['cards']+cards}
    for ref in db.read(report['c625']['catalog'])['PlayableUnits']:
        uid=ref['ref']
        u=db.read(uid)
        nation=u['MotherCountry']
        if nation not in ('US','CHI') or u.get('Factory')!=15:continue
        c=base.get(uid,{})
        donor=c.get('donor',uid)
        ride=c.get('attachment') or c.get('transport')
        if 'AttacheAeroport' in dict(u['Modules']):group='transport'
        elif c.get('helicopter'):group='helicopter'
        elif c.get('tank'):group='tank'
        elif donor in (135665,153775):group='aa'
        elif donor in (19832,128043,138661,140184,140415,154379,138564,138524):group='support'
        elif donor==138856 or ride in (138856,135755,138877,138898):group='ifv'
        else:group='vehicle'
        rows.setdefault(nation+'/'+group,[]).append(uid)
    for units in rows.values():
        units.sort(key=lambda uid:(db.read(uid)['ProductionPrice'][0],uid))
    return rows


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
    for j,(src,ride,text) in enumerate(AIR+CN):
        chi=j>=len(AIR)
        country='CHI' if chi else 'US'
        index=j-len(AIR) if chi else j
        serial_id=1284+index if chi else 1825+j
        u=d.read(src)
        key=('LiftCN_' if chi else 'Lift82_')+str(index)
        label=token('lift/'+text).hex()
        m=mods(src)
        plane=text in PLANE_COST
        # Keep the transport sensors, flight and weapons. Borrow only the Y-9 view.
        visual=141133 if text=='Y-9' else src
        if visual!=src:
            m['ApparenceModel']=mods(visual)['ApparenceModel']
        company=d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm=mods(company)
        cm['Label']=ref(e.selector(cm['Label']['ref'],key+'/label',CompanyName=label)[0])
        co=copy(company,key+'/co',Modules=list(cm.items()),ClassNameForDebug='Company_RD_SPECIAL_'+key,
                _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+key)
        m['CompanyUnit']=ref(e.selector(m['CompanyUnit']['ref'],key+'/link',CompanyDescriptor=ref(co))[0])
        src_type=mods(155955 if plane and not chi else src)['TypeUnit']['ref']
        filters=dict(d.read(body(d,ref(src_type)))['Filters'])
        tokens=d.read(135290 if chi else 155955)['UnitTypeTokens'] if plane else d.read(162633)['UnitTypeTokens']
        filters[3]=tokens
        def typ(index,suffix):
            return ref(copy(index,key+'/type'+suffix,NameInMenuToken=label,MotherCountry=country,Filters=list(filters.items())))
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
        price=PLANE_COST.get(text,u['ProductionPrice'][0])
        uid=copy(src,key+'/unit',Modules=list(m.items()),ClassNameForDebug='Unit_RD_SPECIAL_'+key,
                 _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+key,Factory=15,
                 NameInMenuToken=label,AliasName=text,Nationalite=int(chi),MotherCountry=country,
                 TextureForInterface=d.read(visual)['TextureForInterface'],
                 TextureMotherCountryForInterface=d.read(135290 if chi else 155955)['TextureMotherCountryForInterface'],
                 MaxPacks=1,UnitTypeTokens=tokens,ProductionPrice=[price]*5,MaxDeployableAmount=available)
        cards.append(dict(source=key,unit=uid,company=co,donor=src,attachment=ride,serializer_id=serial_id,
                          country=country,visual=visual,
                          name=text,role='TRANSPORT_PLANE' if plane else 'AIR_CARGO',
                          wreck=wreck,water=water,priority=j,amphibious=d.read(ride or src)['UnitMovingType'] in (7,8),
                          helicopter=False,tank=src==135921))
    serial,cat=(report['c625'][k] for k in ('serializer','catalog'))
    updates={}
    for country,field in [('US','OtanUnitIds'),('CHI','PactUnitIds')]:
        ids=d.read(serial)[field]
        updates[field]=ids+[[c['serializer_id'],ref(c['unit'])] for c in cards if c['country']==country]
        assert len(dict(updates[field]))==len(updates[field])
    e.patch(serial,**updates)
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
    for c in cards:
        c['guid']=d.read(c['unit'])['DescriptorId']
    e=APSEditor(packed)
    groups=report['lift']['rows']=armory(e.db,report,cards)
    for row in groups.values():
        assert all('UpgradeRequire' not in e.db.read(i) for i in row)
        for parent,child in zip(row,row[1:]):
            e.patch(child,UpgradeRequire=e.ref(parent))
    packed,d=e.finish()
    return export_units(packed,cards),d


def copies(report, originals):
    return [c['unit'] for c in report['lift']['cards']
            if c['country']=='CHI' and c['donor'] in originals]


def pairs(report, rows):
    base={r['unit']:r for r in rows}
    return rows+[dict(base[c['donor']],unit=c['unit']) for c in report['lift']['cards']
                 if c['country']=='CHI' and c['donor'] in base]


def link_classes(text, report, guid):
    """Clone donor LINK classes after the independent AIR_CARGO IDs exist."""
    lines = text.splitlines()
    start, = (i for i, line in enumerate(lines) if ' classes{{' in line)
    end = lines.index('}};', start)
    rows = {}
    for line in lines[start+1:end]:
        key, kind = line[len('TargetClass{'):-2].rsplit(',', 1)
        assert line == 'TargetClass{' + key + ',' + kind + '},' and kind in ('0', '1', '2')
        assert key not in rows
        rows[key] = kind
    assert f'<TargetClass,{len(rows)}>' in lines[start]
    for card in report['lift']['cards']:
        if card['role'] != 'AIR_CARGO':
            continue
        # The clone has the AIRBORNE factory, so deriving kind from that
        # factory would turn its light tanks into ordinary vehicles.
        key, donor = guid(card['unit']), guid(card['donor'])
        assert donor in rows and key != donor
        rows[key] = rows[donor]
    def binary(key):
        value = bytes(map(int, key[2:-2].split(',')))
        assert len(value) == 16
        return value
    lines[start] = re.sub(r'<TargetClass,\d+>', f'<TargetClass,{len(rows)}>', lines[start])
    lines[start+1:end] = ['TargetClass{' + key + ',' + rows[key] + '},'
                          for key in sorted(rows, key=binary)]
    return '\n'.join(lines)+'\n'


def extend_operators(stage,report,guid):
    link = stage/'datalink_data.h'
    link.write_text(link_classes(link.read_text(), report, guid))
    path=stage/'fpv_variants_data.h'
    lines=path.read_text().splitlines()
    rows=[s for s in lines if s.startswith('Operator{')]
    added=[]
    for c in report['lift']['cards']:
        if c['country']!='CHI':continue
        src=guid(c['donor'])[1:-1]
        for line in rows:
            if line.startswith('Operator{'+src+','):
                added.append(line.replace(src,guid(c['unit'])[1:-1],1))
    assert len(added)==4
    end=lines.index('}};')
    lines[end:end]=added
    path.write_text(('\n'.join(lines)+'\n').replace(f'array<Operator,{len(rows)}>',
                                                   f'array<Operator,{len(rows)+len(added)}>'))


def verify(before, actual, final, r, stage):
    import copy
    from fpv.build_data import Edat
    from formats import dictionary
    replay=copy.deepcopy(r)
    assert apply(before,replay)[0]==actual and replay['lift']==r['lift']
    db=APSEditor(final).db
    def guid(i):
        return '{{'+','.join(map(str, bytes.fromhex(db.read(i)['DescriptorId'])))+'}}'
    targets=(stage/'datalink_data.h').read_text()
    assert link_classes(targets,r,guid)==targets, 'Missing or stale AIR_CARGO LINK classes'
    serial=db.read(r['c625']['serializer'])
    catalog=db.read(r['c625']['catalog'])['PlayableUnits']
    loc=Edat(stage/'ZZ_Win.dat')
    words=labels(db)
    for key in loc.entries:
        if key.endswith(r'\localisation\unites.dic'):
            table=dictionary(loc.get(key))
            assert all(table[t]==v for t,v in words.items())
    for c in r['lift']['cards']:
        u=db.read(c['unit'])
        assert u['Factory']==15 and u['MotherCountry']==c['country'] and u['DescriptorId']==c['guid']
        ids=dict(serial['PactUnitIds' if c['country']=='CHI' else 'OtanUnitIds'])
        assert ids[c['serializer_id']]=={'ref':c['unit']} and ids[c['serializer_id']] in catalog
        m=dict(u['Modules'])
        assert db.read(body(db,m['CompanyUnit']))['CompanyDescriptor']['ref']==c['company']
        assert db.read(body(db,m['TypeUnit']))['NameInMenuToken']==u['NameInMenuToken']
        donor=dict(db.read(c['donor'])['Modules'])
        for key in ('WeaponManager','MouvementHandler','Scanner','Supply','CommandManager'):
            assert m.get(key)==donor.get(key),(c['name'],key)
        if 'GroupeCombat' in m:
            assert m['GroupeCombat']==donor['GroupeCombat'] and c['attachment']
        else:
            assert m['ApparenceModel']==dict(db.read(c['visual'])['Modules'])['ApparenceModel']
        if c['role']=='AIR_CARGO':
            options=db.read(body(db,m['Transportable']))['TransportListAvailableForSpawn']
            assert options==([{'ref':c['attachment']}] if c['attachment'] else [])
    groups=r['lift']['rows']
    assert groups==armory(db,r,r['lift']['cards'])
    members={i for row in groups.values() for i in row}
    assert len(members)==sum(map(len,groups.values()))==45
    assert {k:len(v) for k,v in groups.items()}=={
        'CHI/tank':1, 'CHI/ifv':7, 'CHI/vehicle':12, 'CHI/aa':3, 'CHI/support':7, 'CHI/transport':3,
        'US/vehicle':6, 'US/aa':1, 'US/support':1, 'US/transport':4}
    assert groups['CHI/transport']==[172696,172706,135290]
    assert groups['US/transport']==[155914,155955,172532,172542]
    assert groups['CHI/tank']==[172850]
    for key,row in groups.items():
        for j,i in enumerate(row):
            u=db.read(i)
            assert u.get('UpgradeRequire')==({'ref':row[j-1]} if j else None),(key,i)
    for ref in catalog:
        if ref['ref'] not in members:
            assert db.read(ref['ref']).get('UpgradeRequire',{}).get('ref') not in members
    assert db.read(body(db,dict(db.read(139500)['Modules'])['Supply']))['SupplyCapacity']==50000
    for i in (20837,20848,154368,156372):
        assert db.read(body(db,dict(db.read(i)['Modules'])['Supply']))['SupplyCapacity']==16000
    print('PASS airborne corps + 82nd transport identities, separate air cargo, rides and FOB isolation')
