"""Balance modern fixed wings and AA before the EW tiers are generated."""
from collections import Counter
from awacs.build_data import body
from weapon_targets.strait import Private
from weapon_targets import air_missiles
from weapon_targets.weapon_icons import names

# HP, all faces, air optics, stealth. Other transports, UAVs and FPVs retain their own roles.
GROUPS={
 (15,2,900,3):'J-36 J-50 F-47',
 (15,2,300,3):'B-21',
 (13,1,450,2):'F-15SE',
 (13,1,450,3):'J-20 J-20A F-22A',
 (13,1,450,1):'J-11B J-15 J-15T J-16 Su-35 J-16D J-15D F-15E F-15EX F/A-18E/F EA-18G',
 (12,1,450,2.5):'J-35A J-35 F-35A F-35B F-35C',
 (12,1,400,1):'J-10C F-16V F-16C',
 (12,1,350,1):'MIRAGE',
 (10,0,300,1):'F-CK-1C',
 (15,2,300,1):'H-6K H-6J H-6N B-1B',
 (15,2,300,2.5):'B-2A',
 (15,2,300,.75):'B-52H',
}
STATS={name:stats for stats,names in GROUPS.items() for name in names.split()}
TOP_SEAD={'J-16D','J-15D','EA-18G'}
# Exact ammunition labels, scoped to private modern AA/ship mounts only.
# Zumwalt has two different batteries. TC-2 also has a separate airborne role.
SAM_GROUPS={
    9:('HQ-12','HQ-16A','HQ-16B','HQ-16FE','HQ-6A','NASAMS AIM-120C',
       'RIM-162 ESSM','TC-2','SM-1MR','TC-2N'),
    10:('MIM-104C','TK-II','SM-2'),
    11:('HQ-9','S-300PMU2','Patriot PAC-3','PAC-3 CRI'),
    12:('HQ-9B','S-400','Patriot PAC-3 MSE','SM-6','THAAD','TK-III'),
}
SAM_HE={label:he for he,labels in SAM_GROUPS.items() for label in labels}


def mod(d,uid,key):
    ref=dict(d.read(uid)['Modules']).get(key)
    return d.read(body(d,ref)) if ref else {}


def apply(data,r,stage):
    e=Private(data)
    d=e.db
    armor={d.read(i)['BaseBlindage']-4:i for i in range(len(d.o))
           if d.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in d.read(i)}
    info=r['air055']=dict(airframes=[],defence=[],sead=[])
    labels=names(stage)
    changed={}
    from weapon_targets.campaign_cards import SUPPORT
    extra = [dict(unit=r['landing']['support'][code], name=name, role='AIR')
             for _,code,name,*_ in SUPPORT if code in ('F47CAP','B21','F15SE')]
    for card in r['china']['cards']+r['strait']['cards']+extra:
        uid=card['unit']
        unit=d.read(uid)
        m=dict(unit['Modules'])
        name=card['name']
        model=name.split()[0]
        key=f'air055/{uid}/'
        def change(k,**fields):
            src=m[k]['ref']
            out=e.selector(src,key+k,**fields)[0] if d.cls(src)=='TModuleSelector' else e.patch(e.clone(src,key+k),**fields)
            m[k]=e.ref(out)
        if 'AttacheAeroport' in m and (model in STATS or card['role']=='AWACS'):
            if card['role']=='AWACS':
                hp,face,vision,stealth=None,None,900,1
            else:
                hp,face,vision,stealth=STATS[model]
                common=mod(d,uid,'Damage')['CommonDamageDescriptor']['ref']
                ar=d.read(common)['BlindageProperties']['ref']
                private=e.patch(e.clone(ar,key+'armor'),**{'ArmorDescriptor'+k:e.ref(armor[face])
                                  for k in ('Front','Rear','Top','Sides')})
                health=e.patch(e.clone(common,key+'health'),BlindageProperties=e.ref(private))
                change('Damage',MaxDamages=float(hp),MaxHPForHUD=hp,CommonDamageDescriptor=e.ref(health))
            scan=mod(d,uid,'ScannerConfiguration')
            opts=[[i,float(vision) if i==4 else v] for i,v in scan.get('SpecializedOpticalStrengths',[])]
            change('ScannerConfiguration',OpticalStrengthAltitude=float(vision),
                   **({'SpecializedOpticalStrengths':opts} if opts else {}))
            change('Visibility',UnitStealthBonus=float(stealth))
            e.patch(uid,Modules=list(m.items()))
            info['airframes'].append([uid,name,hp,face,vision,stealth])
        for item in card.get('equipment',[]):
            aid=item['ammo']
            a=d.read(aid)
            if 'AttacheAeroport' in m and a.get('Guidance')==2 and 'SEAD' in name:
                distance=6650 if model in TOP_SEAD else 6125
                fields=dict(PorteeMaximale=distance*520./7,PorteeMaximaleBateaux=distance*520./7)
                info['sead'].append([uid,name,aid,distance])
            elif 'AttacheAeroport' not in m and unit.get('UnitMovingType')!=6 and unit['Factory'] in (12,13,14) and a.get('Arme')==3 and a.get('PorteeMaximaleHA',0)>=4550*520/7:
                distance=round(a['PorteeMaximaleHA']*7/520)
                he=SAM_HE[labels[a['Name']]]
                top=he==12
                fields=dict(PhysicalDamages=float(he))
                info['defence'].append([uid,name,aid,distance,he,top])
            else:continue
            assert aid>=r.get('original_objects',127000) and changed.setdefault(aid,fields)==fields,(aid,name)
            e.patch(aid,**fields)
    assert len(info['sead'])==7 and len(info['airframes'])>90
    air_missiles.apply(e,r,stage)
    return e.finish()


def verify(before,pre_ew,final,r,stage):
    from weapon_targets.aps import APSEditor
    observed=dict(r)
    assert apply(before,observed,stage)[0]==pre_ew
    assert observed['air055']=={k:v for k,v in r['air055'].items() if k!='atgm'}
    d=APSEditor(final).db
    air_missiles.verify(d,r)
    tiers=r['air055']
    for uid,name,hp,face,optics,stealth in tiers['airframes']:
        if hp:
            damage=mod(d,uid,'Damage')
            assert damage['MaxDamages']==damage['MaxHPForHUD']==hp
            ar=d.read(d.read(damage['CommonDamageDescriptor']['ref'])['BlindageProperties']['ref'])
            assert len(ar)==4 and all(d.read(x['ref'])['BaseBlindage']==face+4 for x in ar.values())
        assert mod(d,uid,'ScannerConfiguration')['OpticalStrengthAltitude']==optics
        assert mod(d,uid,'Visibility')['UnitStealthBonus']==stealth
    assert mod(d,20614,'ScannerConfiguration')['OpticalStrengthAltitude']==900
    assert Counter((hp,ar) for _,_,hp,ar,_,_ in tiers['airframes'] if hp)=={
        (10,0):2,(12,1):50,(13,1):66,(15,2):28}
    assert all((hp,ar)==(15,2) for _,name,hp,ar,_,_ in tiers['airframes']
               if name.split()[0] in ('J-36','J-50','H-6K','H-6J','H-6N','B-52H','B-1B','B-2A'))
    labels=names(stage)
    sam={aid:he for _,_,aid,_,he,_ in tiers['defence']}
    assert Counter(sam.values())=={9:13,10:6,11:4,12:6}
    for uid,name,aid,distance,he,top in tiers['defence']:
        a=d.read(aid)
        assert a['PhysicalDamages']==he==SAM_HE[labels[a['Name']]],name
        assert a['Arme']==3 and he<13 and top==(he>=12)
        assert round(a['PorteeMaximaleHA']*7/520)==distance
    # Stock heavy SAMs, including Patriot, Buk, Buk-M1 and Hawk.
    for aid in (86718,81398,81406,85620):
        assert aid not in sam and d.read(aid)['PhysicalDamages']==9
    ew=r['ew_balance']
    # Fleet controllers replace the five US SAM descriptors before EW.
    copies={new:orig for orig,new,_ in r.get('fleet',{}).get('overrides',[]) if orig in sam}
    for new,orig in copies.items():
        assert d.read(new)['PhysicalDamages']==sam[orig]
    checked=Counter()
    for index,_,clone in ew['variants']:
        orig,role=ew['ammo'][index]
        orig=copies.get(orig,orig)
        if orig in sam:
            assert role=='defence' and d.read(clone)['PhysicalDamages']==sam[orig]
            checked[orig]+=1
    assert set(checked)==set(sam)
    print('PASS modern SAM HE',Counter(sam.values()),'EW copies',sum(checked.values()))
    high=max(v[3] for v in tiers['defence'] if 'THAAD' not in v[1])
    assert high==6300 and any(v[3]==7000 for v in tiers['defence'] if 'THAAD' in v[1])
    for uid,name,aid,distance in tiers['sead']:
        assert dict(r['ew_balance']['ammo'])[aid]=='sead'
        assert all(d.read(aid)[k]==distance*520./7 for k in ('PorteeMaximale','PorteeMaximaleBateaux'))
        if name.split()[0] in TOP_SEAD:assert high<distance<7000
    print('PASS air profiles, heavy SAM thresholds and SEAD', {k:len(v) for k,v in tiers.items()})
