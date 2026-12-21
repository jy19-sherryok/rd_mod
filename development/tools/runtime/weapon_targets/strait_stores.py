"""Use the retail visibility controller for external ordnance on the current aircraft."""
from awacs.build_data import body
from weapon_targets.c625 import appearance,mesh
from weapon_targets.strait_catalog import PODS
from weapon_targets.type100 import resource

from weapon_targets.aps import APSEditor

class InventoryEditor(APSEditor):
    def template(self,source,field):
        if field=='SubDepictionGenerators' and not self.db.read(source).get(field):
            source=appearance(self.db,dict(self.db.read(126387)['Modules'])['ApparenceModel'])
        return super().template(source,field)

# Maximum visible anchors per family (AA, AS). Extra rounds remain internal.
RACKS={
    'US045':(2,4),'US046':(2,4),'US049':(6,2),'US050':(6,2),
    'US051':(2,4),'US057':(12,0),'US058':(4,0),'US059':(4,0),'US177':(4,0),
    'TW061':(2,4),'TW062':(2,4),'TW063':(2,2),'TW064':(2,4),'TW067':(2,0)}
# Physical missile rails only. Keep the matching helicopter's original
# pylon set and weapon index, including the single bank on the Seahawk.
ROTARY={'US033':(0,16),'US034':(0,16),'TW056':(0,16),
        'US035':(2,8),'TW057':(0,8),'US175':(0,4)}
RACKS.update(ROTARY)

def key_for(title):
    if title.startswith('AGM-179'):return 'HELL'
    return next((k for k,(name,*_) in PODS.items() if title.startswith(name)),None)

def magazine(code,title,idx):
    if code not in RACKS or not key_for(title):return idx
    if code=='US175':return 1
    if not RACKS[code][1]:return 2
    light=key_for(title) in ('WIND','TCONE','MAGIC')
    if code=='US049':return 2 if idx==1 else 3
    if code=='US050':
        return 2 if key_for(title)=='AMRA' else 3
    return 2 if light else 3

def bind(e,cards):
    d,ref=e.db,e.ref
    example=dict(d.read(126387)['Modules'])
    tid=appearance(d,example['ApparenceModel'])
    gen=d.read(tid)['SubDepictionGenerators'][0]['ref']
    rocket=d.read(gen)['Missiles'][0]['ref']
    controller=example['MissileCarriage']['ref']
    con=d.read(body(d,example['MissileCarriage']))['Connoisseur']['ref']
    weapon=d.read(con)['WeaponInfos'][0]['ref']
    art={k:ref(e.patch(e.clone(126581,'stores/'+k),FileName=resource('BU'+k))) for k in PODS}
    for c in cards:
        code=c['code']
        if code not in RACKS:continue
        def own(i,n,**patch):
            return ref(e.patch(e.clone(i,'stores/'+c['source']+'/'+n),**patch))
        mods=dict(d.read(c['unit'])['Modules'])
        orig=mods['ApparenceModel']
        app=body(d,orig)
        dep=d.read(app)['Depiction']['ref']
        tpl=d.read(dep)['DepictionTemplate']['ref']
        base=d.read(tpl)
        parts=list(base.get('SubDepictions',[]))
        frame,stock_controller,rack=con,controller,gen
        if code in ROTARY:
            donor=dict(d.read(c['donor'])['Modules'])
            stock_controller=donor['MissileCarriage']['ref']
            frame=d.read(body(d,donor['MissileCarriage']))['Connoisseur']['ref']
            assert d.read(frame)['MeshDescriptor']==mesh(d,base)
            rack=d.read(appearance(d,donor['ApparenceModel']))['SubDepictionGenerators'][0]['ref']
            assert d.read(frame)['PylonSet']==d.read(rack)['Pylons']
        specs=[];items=[];attached=[]
        for row in c['equipment']:
            key=key_for(row['name'])
            if not key:continue
            idx=row['stock']
            limit=RACKS[code][0 if idx==2 else 1]
            # Never attach a geometry to a missing socket. Dual racks on
            # legacy wings are limited to the physical sockets of the FBX.
            count=min(row['count'],limit)
            if not count:continue
            specs.append(own(weapon,'info'+str(idx),WeaponIndex=idx,Count=row['count'],MissileType=1 if idx==2 and code not in ROTARY else 2))
            for i in range(1,count+1):
                name=f'{idx}/{i}'
                high=own(107170,'visible'+name,MeshDescriptor=art[key])
                selector=own(105065,'status'+name,PhysicalProperty=f'tourelle{idx}_missile_{i}')
                child=own(101363,'depiction'+name,Selector=selector,DepictionAlternatives=[high,ref(100742)])
                items.append(own(rocket,'round'+name,WeaponIndex=idx,MissileIndex=i,Depiction=child))
                attached.append([idx,i,key])
        if not items:continue
        if code=='US050':
            pod=own(81681,'jam',Operators=[],DepictionAlternatives=[
                own(107170,'jamH',MeshDescriptor=art['JAM']),own(94632,'jamM',MeshDescriptor=art['JAM']),ref(94633),ref(94254)])
            for i in (5,6):
                parts.append(own(59727,'pod'+str(i),Anchor=f'AA_1_{i}',Depiction=pod))
        manager=own(frame,'inventory',MeshDescriptor=mesh(d,base),WeaponInfos=specs)
        mods['MissileCarriage']=ref(e.selector(stock_controller,'stores/controller/'+c['source'],Connoisseur=manager)[0])
        generator=own(rack,'racks',Missiles=items,MissileCarriageConnoisseur=manager)
        graph=own(tpl,'graph',SubDepictions=parts,SubDepictionGenerators=[generator])
        mods['ApparenceModel']=own(app,'visual',Depiction=own(dep,'carrier',DepictionTemplate=graph))
        e.patch(c['unit'],Modules=list(mods.items()))
        c['external']=attached

def verify(d,c):
    if c['code'] not in RACKS:return
    m=dict(d.read(c['unit'])['Modules'])
    tpl=d.read(appearance(d,m['ApparenceModel']))
    generator,=tpl['SubDepictionGenerators']
    gen=d.read(generator['ref'])
    con=d.read(body(d,m['MissileCarriage']))['Connoisseur']
    assert gen['MissileCarriageConnoisseur']==con
    assert d.read(con['ref'])['MeshDescriptor']==mesh(d,tpl)
    if c['code'] in ROTARY:
        assert gen['Pylons']==d.read(con['ref'])['PylonSet']
    seen={}
    for item in gen['Missiles']:
        r=d.read(item['ref'])
        idx,i=r['WeaponIndex'],r['MissileIndex']
        child=d.read(r['Depiction']['ref'])
        show,hide=child['DepictionAlternatives']
        assert d.read(hide['ref'])=={'SelectorId':'none'}
        assert d.read(child['Selector']['ref'])['PhysicalProperty']==f'tourelle{idx}_missile_{i}'
        assert (idx,i) not in seen
        seen[idx,i]=d.read(d.read(show['ref'])['MeshDescriptor']['ref'])['FileName']
    assert seen=={(idx,i):resource('BU'+k) for idx,i,k in c['external']}
    for descriptor in d.read(con['ref'])['WeaponInfos']:
        info=d.read(descriptor['ref'])
        idx=info['WeaponIndex']
        row,=[x for x in c['equipment'] if x['stock']==idx]
        assert info['Count']==row['count']
        assert seen[idx,1]==resource('BU'+key_for(row['name']))
