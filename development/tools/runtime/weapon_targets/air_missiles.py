"""Game-only air-to-air damage tiers. Use real mounts, not display-name matches alone."""
from collections import Counter
from awacs.build_data import body
from weapon_targets.weapon_icons import names

# Physical HE. Retail table row 3: 1, 1, .4, .3 against armour 0..3.
HE={
    'PL-17':12,
    'PL-15':11, 'AIM-120D AMRAAM':11,
    'AIM-120C-7 AMRAAM':10,
    'R-27R1':10, 'MICA EM':10, 'TC-2':9,
    'PL-10':8, 'AIM-9X Sidewinder':8, 'AIM-9X':8,
    'R-73M1':7, 'TC-1':6, 'Magic II':6, 'TY-90':6,
}
MAIN={'PL-15','AIM-120D AMRAAM'}


def mounts(d,uid):
    mods=dict(d.read(uid)['Modules'])
    if 'WeaponManager' not in mods:return
    wm=d.read(body(d,mods['WeaponManager']))
    for t in wm['TurretDescriptorList']:
        for m in d.read(t['ref'])['MountedWeaponDescriptorList']:
            mount=d.read(m['ref'])
            aid=mount['Ammunition']['ref']
            a=d.read(aid)
            if a.get('MissileDescriptor') and a.get('Arme')==3 and a.get('PorteeMaximaleHA',0)>0:
                count=wm['Salves'][mount.get('SalvoStockIndex',0)]*a.get('AffichageMunitionParSalve',1)
                if count>0:yield aid,count


def apply(e,r,stage):
    d=e.db
    labels=names(stage)
    rounds={}
    pl15_name=d.read(127438)['Name']
    legacy={127437:'PL-10',127438:'PL-15'}
    for link in r['full_salvo']['links']:
        if d.read(link['source'])['Name']==pl15_name:legacy[link['source']]='PL-15'
    assert len(legacy)==25
    def include(aid):
        name=labels[d.read(aid)['Name']]
        # The two earlier mod objects are private J-20 ammunition, introduced
        # before the unified build. Never modify a retail donor via its name.
        if aid<r.get('original_objects',133672):assert legacy[aid]==name
        assert name in HE and d.read(aid)['Arme']==3,(aid,name)
        rounds[aid]=name
    for card in r['china']['cards']+r['strait']['cards']:
        uid=card['unit']
        if d.read(uid).get('UnitMovingType')!=6:continue
        for aid,_ in mounts(d,uid):
            include(aid)
    # Retain the existing legacy range tiers behind the LINK/Full Salvo
    # clones. Current spectrum aliases are created after this pass.
    for link in r['full_salvo']['links']:
        if link['source'] not in legacy:continue
        include(link['source'])
        include(link['ammo'])
    assert set(rounds.values())==set(HE)
    for aid,name in rounds.items():
        e.patch(aid,PhysicalDamages=float(HE[name]))
    r['air055']['missiles']=[[aid,name,HE[name]] for aid,name in sorted(rounds.items())]


def verify(d,r):
    rows=r['air055']['missiles']
    rounds={aid:name for aid,name,_ in rows}
    for aid,name,he in rows:
        assert d.read(aid)['PhysicalDamages']==HE[name]==he
        if name in MAIN:assert 10<=he<12 and he*2>=13
    # Same display name, different ground launchers. They must stay intact.
    for c in r['strait']['cards']:
        if c['name'] in ('IFPC ENDURING SHIELD','TIEN CHIEN II'):
            assert all(a not in rounds for a,_ in mounts(d,c['unit']))
    ew=r['ew_balance']
    count=0
    for index,_,clone in ew['variants']:
        orig,role=ew['ammo'][index]
        if orig not in rounds:continue
        assert role=='aam' and d.read(clone)['PhysicalDamages']==HE[rounds[orig]]
        count+=1
    assert count>0
    bombers=[(hp,face) for _,name,hp,face,_,_ in r['air055']['airframes']
             if name.split()[0] in ('H-6K','H-6J','H-6N','B-52H','B-1B','B-2A','B-21')]
    assert len(bombers)==17 and set(bombers)=={(15,2)}
    capacities={}
    for uid,name,hp,_,_,_ in r['air055']['airframes']:
        if hp not in (13,15) or ' CAP' not in name:continue
        radar={aid:n for aid,n in mounts(d,uid) if d.read(aid).get('Guidance')==1}
        assert radar and all(a in rounds for a in radar),name
        capacities[name]=sum(d.read(a)['PhysicalDamages']*n*.4 for a,n in radar.items())
        assert capacities[name]>=15,(name,capacities[name])
    assert 'F-47 CAP' in capacities and len(capacities)==16 and min(capacities.values())==16
    print('PASS AAM tiers, EW variants and heavy CAP against bombers',
          Counter(rounds.values()),count,len(capacities))
