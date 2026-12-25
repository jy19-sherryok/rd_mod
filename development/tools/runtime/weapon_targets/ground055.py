"""0.55.0 ground balance. Preserve deck IDs; append four playable US variants."""
from copy import deepcopy
import json
import math
from pathlib import Path
from awacs.build_data import body
from airborne_ew.build_data import token
from weapon_targets.strait import Private
from weapon_targets.classification import Kind

M = 520. / 7
CFG = Path(__file__).resolve().parents[3]/'mod/ground_055.json'


def extend_blue(queue, draft):
    old = {a['code']:a for a in reversed(queue)}
    roster = json.loads(draft.read_bytes())
    spare = {u.get('campaign',{}).get('code'):u for u in roster['units']}
    library = {w['id']:w for w in roster['weapons']}
    for a in queue:
        f = a['fields']
        if a['code'] in ('US010','US011','US012','US013','US014','US015','US087'):
            f.update(speed=110 if a['code']=='US087' else 90)
            f.update(combat_speed=f['speed'],road_speed=max(110,f.get('road_speed') or 0))
        if a['code']=='TW026':
            a['slots']=deepcopy(old['US001']['slots'])
            f.update(armor_front=17,armor_sides=7,armor_rear=4,armor_top=3,speed=65,combat_speed=65,
                     road_speed=110,fuel=1900,endurance_s=435)
        if a['code']=='TW028':
            f['armor_front']=12
            for mag,_,_,ammo,_,_ in a['slots']:
                if mag=='gun':
                    ammo.update(ground_max_m=2275,ship_max_m=2275,salvo_interval_s=6)
    # Append only. Reordering the existing rows would change users' saved decks.
    for code,base,price,name in [('US063','US088',25,'M5 RIPSAW'),('US071','US001',225,'ABRAMSX')]:
        u=spare[code]
        load=u['loadouts'][0]
        a=deepcopy(old[base])
        a.update(code=code,source=code+'_1',id=load['id'],fields=deepcopy(u['fields']),
                 role=u['class'],name=name,price=price,smoke=8)
        if code=='US071':
            for j,slot in enumerate(load['slots']):
                w=library[slot['weapon_id']]
                ammo=w['fields']|slot['overrides']
                if j==0:ammo.update(arme_code=31,ap_rung=27)
                orig=a['slots'][j]
                a['slots'][j]=(orig[0],load['magazines'][slot['magazine']],orig[2],ammo,orig[4],orig[5])
            a['fields'].update(packs=1,available_rookie=0,available_trained=2,available_hardened=0,
                               available_veteran=0,available_elite=0,armor_front=25)
        queue.append(a)
    for index,price,suffix in [(1,30,'AGL'),(2,40,'JAV AGL')]:
        a=deepcopy(old['US010'])
        a.update(index=index,source=f'US010_{index+1}',id=f'L_US010_AGL_{index}',
                 name='M1296 '+suffix,price=price)
        a['slots']=a['slots'][:2]
        for bank,code in ([('jav','US086')] if index==2 else [])+[('agl','US089')]:
            slot=deepcopy(old[code]['slots'][0])
            a['slots'].append((bank,*slot[1:]))
        queue.append(a)
    return queue


class Ground:
    def __init__(self,packed,r,labels):
        self.e=Private(packed)
        self.db=self.e.db
        self.report=r
        self.cards={c['name']:c for c in r['china']['cards']}
        self.labels=labels
        self.armor={self.db.read(i)['BaseBlindage']-4:i for i in range(len(self.db.o))
                    if self.db.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in self.db.read(i)}
        self.meta=r['ground055']={'icon_keys':{},'config':json.loads(CFG.read_bytes()),'riders':[],
                                   'original':{},'units':{}}
        self.owners={a['ammo']:a for a in r['ammunition']}

    def module(self,link,key,**fields):
        e=self.e
        src=link['ref']
        if self.db.cls(src)=='TModuleSelector':
            return e.ref(e.selector(src,'055/'+key,**fields)[0])
        return e.ref(e.patch(e.clone(src,'055/'+key),**fields))

    def read(self,link):
        return self.db.read(body(self.db,link))

    def mounts(self,name):
        uid=self.cards[name]['unit']
        wm=self.read(dict(self.db.read(uid)['Modules'])['WeaponManager'])
        return [self.db.read(m['ref']) for t in wm['TurretDescriptorList']
                for m in self.db.read(t['ref'])['MountedWeaponDescriptorList']]

    def new_round(self,src,key,title=None,icon=None,**fields):
        e=self.e
        if title:
            k=token('055/'+title)
            self.labels[k]=title.encode('utf-16le')
            fields['Name']=k.hex()
        aid=e.patch(e.clone(src,'round055/'+key),**fields)
        if icon:self.meta['icon_keys'][str(aid)]=icon
        self.meta.setdefault('added',[]).append(aid)
        if src in self.owners:
            owner=dict(self.owners[src],ammo=aid)
            self.report['ammunition'].append(owner)
            self.report['categories'][Kind(owner['kind']).name]+=1
        return aid

    def scv(self,c,m,props):
        e,d=self.e,self.db
        m.pop('Transporter')
        donor=dict(d.read(self.cards['AFT-10']['unit'])['Modules'])
        props['UnitTypeTokens']=d.read(self.cards['AFT-10']['unit'])['UnitTypeTokens']
        m['TypeUnit']=self.module(donor['TypeUnit'],'scv/type',NameInMenuToken=c['name_token'])
        m['Transportable']=donor['Transportable']
        company=c['company']
        cm=dict(d.read(company)['Modules'])
        cm.pop('TransporterCompany')
        cm['ModernWarfareOrderable']=dict(d.read(self.cards['AFT-10']['company'])['Modules'])['ModernWarfareOrderable']
        cm['Label']=self.module(cm['Label'],'scv/label',IsTransporter=False)
        e.patch(company,Modules=list(cm.items()))
        for other in self.report['china']['cards']+self.report['airdrop']['cards']:
            i=other['unit']
            mods=dict(d.read(i)['Modules'])
            if 'GroupeCombat' not in mods:continue
            before=self.read(mods['Transportable'])['TransportListAvailableForSpawn']
            after=[a for a in before if a['ref']!=c['unit']]
            if after==before:continue
            assert after
            self.meta['riders'].append(i)
            mods['Transportable']=self.module(mods['Transportable'],f'rides/{i}',TransportListAvailableForSpawn=after)
            e.patch(i,Modules=list(mods.items()))

    def tune(self,name,c,spec):
        e,d=self.e,self.db
        uid=c['unit']
        row=d.read(uid)
        m=dict(row['Modules'])
        props={}
        cfg=self.meta
        cfg['units'][name]=uid
        cfg['original'][str(uid)]={k:deepcopy(c[k]) for k in ('stocks','tags','price','smoke','equipment') if k in c}
        if 'price' in spec:
            c['price']=spec['price']
            props['ProductionPrice']=[c['price']]*5
        if 'smoke' in spec:c['smoke']=spec['smoke']
        if name=='Type-100 SCV':self.scv(c,m,props)
        if 'ecm' in spec:props['HitRollECMModifier']=-spec['ecm']/100.
        if 'size' in spec:props['HitRollSizeModifier']=float(spec['size'])
        if 'speed' in spec:
            v=spec['speed']
            drive=self.read(m['MouvementHandler'])
            road=spec.get('road',max(v,round(drive['Maxspeed']*(1+drive.get('SpeedBonusOnRoad',0))/52)))
            m['MouvementHandler']=self.module(m['MouvementHandler'],name+'/move',Maxspeed=v*52.,SpeedBonusOnRoad=road/v-1)
            props['VitesseCombat']=v*52.
        if 'fuel' in spec:
            fuel,seconds=spec['fuel']
            m['Fuel']=self.module(m['Fuel'],name+'/fuel',FuelCapacity=float(fuel),FuelMoveDuration=float(seconds))
        if 'optics' in spec:
            m['ScannerConfiguration']=self.module(m['ScannerConfiguration'],name+'/scan',OpticalStrength=float(spec['optics']))
        if 'stealth' in spec:
            m['Visibility']=self.module(m['Visibility'],name+'/visibility',UnitStealthBonus=float(spec['stealth']))
        if 'armor' in spec:
            com=self.read(m['Damage'])['CommonDamageDescriptor']['ref']
            ar=d.read(com)['BlindageProperties']['ref']
            faces={'ArmorDescriptor'+k:e.ref(self.armor[n]) for k,n in
                   zip(('Front','Sides','Rear','Top'),spec['armor'],strict=True) if n is not None}
            layer=e.patch(e.clone(ar,name+'/armor'),**faces)
            health=e.patch(e.clone(com,name+'/health'),BlindageProperties=e.ref(layer))
            m['Damage']=self.module(m['Damage'],name+'/damage',CommonDamageDescriptor=e.ref(health))
        self.weapon(name,c,spec,m)
        e.patch(uid,Modules=list(m.items()),**props)
        if name in ('Type-100 SCV','ZTZ-100'):
            copy=next(x['unit'] for x in self.report['landing']['tickets'] if x['donor']==uid)
            clone=dict(d.read(copy)['Modules'])
            for key in ('Damage','WeaponManager'):clone[key]=m[key]
            e.patch(copy,Modules=list(clone.items()))

    def weapon(self,name,c,s,m):
        d,e=self.db,self.e
        wm=self.read(m['WeaponManager'])
        stock=wm['Salves'][:]
        turrets=[]
        def add(mount,aid,bank,key,display=None):
            return e.ref(e.patch(e.clone(mount,name+'/mount/'+key),Ammunition=e.ref(aid),
                SalvoStockIndex=bank,SalvoStockIndex_ForInterface=bank if display is None else display))
        for ti,t in enumerate(wm['TurretDescriptorList']):
            tr=d.read(t['ref'])
            mounts=[]
            for j,link in enumerate(tr['MountedWeaponDescriptorList']):
                mid=link['ref']
                mount=d.read(mid)
                aid=mount['Ammunition']['ref']
                a=d.read(aid)
                idx=mount.get('SalvoStockIndex',0)
                patch={}
                if s.get('t90') and idx==2:
                    stock[2]=-1
                    c['equipment']=[q for q in c['equipment'] if q['ammo']!=aid]
                    continue
                if s.get('t90') and idx==1:
                    patch.update(HitRollRule=d.read(81260)['HitRollRule'])
                    stock[1]=10
                if idx==0:
                    if s.get('ap') and 5<=a.get('Arme',0)<=34:patch.update(Arme=4+s['ap'])
                    if s.get('he') and a.get('Arme')==3:patch.update(PhysicalDamages=float(s['he']))
                    if s.get('range'):patch.update(PorteeMaximale=s['range']*M)
                    if s.get('accuracy'):
                        fixed,moving=s['accuracy']
                        patch['HitRollRule']=self.module(a['HitRollRule'],f'{name}/aim{j}',
                            HitProbability=fixed/100.,HitProbabilityWhileMoving=moving/100.)
                if name=='ZBD-04A':
                    if idx==0:
                        key=token('055/100mm GLATGM')
                        self.labels[key]='100mm GLATGM'.encode('utf-16le')
                        patch['Name']=key.hex()
                        self.meta['icon_keys'][str(aid)]='HJ-9'
                    if idx==1 and a.get('Arme')==3:patch['PhysicalDamages']=4.
                    if idx==2:patch['HitRollRule']=self.module(a['HitRollRule'],f'{name}/30mm{j}',
                         HitProbability=.30,HitProbabilityWhileMoving=.20)
                if name=='Type-100 SCV' and idx==2:
                    patch.update(PorteeMaximale=2800*M,PorteeMaximaleTBA=2800*M)
                if name=='AFT-10':
                    assert idx==0 and not mounts
                    patch.update(Arme=54,PhysicalDamages=1.,PorteeMaximale=2800*M,PorteeMaximaleTBA=2800*M,
                                 NbTirParSalves=2,AffichageMunitionParSalve=2,
                                 HitRollRule=self.module(a['HitRollRule'],'aft/aim',HitProbability=.8,HitProbabilityWhileMoving=.8))
                    stock[0]=4
                    he=self.new_round(aid,'aft/he',**dict(patch,Arme=3,PhysicalDamages=8.))
                    top=self.new_round(aid,'aft/top',**dict(patch,PhysicalDamages=.35))
                    self.meta['aft']=dict(primary=aid,he=he,top=top)
                    mounts.append(link)
                    link=add(mid,he,0,'he')
                if patch:e.patch(aid,**patch)
                mounts.append(link)
            if name=='ZTZ-100' and ti==1:
                mounts.append(add(133668,127476,3,'fpv',-1))
                stock[3]=1
                c['tags'].append('FPV')
            if name=='ZTL-11' and ti==0:
                src=self.mounts('ZBD-04A')[0]['Ammunition']['ref']
                missile=self.new_round(src,'ztl/gun','105mm GLATGM','HJ-9')
                mounts.append(add(tr['MountedWeaponDescriptorList'][0]['ref'],missile,2,'missile'))
                stock[2]=2
            if name=='ZBL-09' and ti==0:
                src=self.mounts('AFT-8')[0]['Ammunition']['ref']
                missile=self.new_round(src,'zbl/hj8',Arme=60)
                mounts.append(add(tr['MountedWeaponDescriptorList'][0]['ref'],missile,1,'hj8'))
                stock[1]=1
            if name=='VN20' and ti==0:
                src=self.read(dict(d.read(self.cards['ZBD-04A']['unit'])['Modules'])['WeaponManager'])
                guns=d.read(src['TurretDescriptorList'][0]['ref'])['MountedWeaponDescriptorList']
                for n,x in enumerate(guns[:3]):
                    bank=d.read(x['ref']).get('SalvoStockIndex',0)
                    mounts.append(add(x['ref'],d.read(x['ref'])['Ammunition']['ref'],2+bank,'cannon'+str(n)))
                stock[2:4]=src['Salves'][:2]
            turrets.append(self.module(t,name+'/turret'+str(ti),MountedWeaponDescriptorList=mounts))
        if name=='Type-100 SCV':
            e.patch(self.report['china']['hj10']['top'],PorteeMaximale=2800*M,PorteeMaximaleTBA=2800*M)
        if name=='ZTQ-15':
            aps=self.read(dict(d.read(self.cards['ZTZ-99A']['unit'])['Modules'])['WeaponManager'])['TurretDescriptorList'][2]
            turrets.append(aps)
            stock[3]=4
            c['tags'].append('APS')
        c['stocks']=stock
        m['WeaponManager']=self.module(m['WeaponManager'],name+'/manager',TurretDescriptorList=turrets,Salves=stock)

    def run(self):
        for name,s in self.meta['config'].items():
            self.tune(name,self.cards[name],s)
        return self.e.finish()


def previous(r):
    # The legacy component validators assert their own original loadouts.
    # Replay this separate, deterministic data layer and verify the output too.
    old=deepcopy(r)
    if 'lst' in old['landing']:
        old['landing']['cards']=[row for row in old['landing']['cards'] if row['serializer_id']<1277]
    for c in old['china']['cards']:
        c.update(old['ground055']['original'].get(str(c['unit']),{}))
    extra=old.pop('ground055')
    variants=set(extra['added'])
    for a in old['ammunition'][:]:
        if a['ammo'] in variants:
            old['ammunition'].remove(a)
            old['categories'][Kind(a['kind']).name]-=1
    return old

def verify(before,after,final,r,stage):
    from weapon_targets.aps import APSEditor
    from weapon_targets.air055 import mod
    from weapon_targets.elite_fire import operators
    from weapon_targets.card_rows import purchase_rows
    g=Ground(before,previous(r),{})
    assert g.run()[0]==after and g.meta==r['ground055']
    check=APSEditor(after).db
    assert all(g.db.o[i]==check.o[i] for i in range(r['original_objects']))
    del check,g
    d=APSEditor(final).db
    cfg=r['ground055']
    units=cfg['units']
    def armor(i):
        prop=d.read(mod(d,i,'Damage')['CommonDamageDescriptor']['ref'])['BlindageProperties']
        layer=d.read(prop['ref'])
        return [d.read(layer['ArmorDescriptor'+k]['ref'])['BaseBlindage']-4
                for k in ('Front','Sides','Rear','Top')]
    def banks(i):
        result={}
        for turret in mod(d,i,'WeaponManager')['TurretDescriptorList']:
            for item in d.read(turret['ref'])['MountedWeaponDescriptorList']:
                m=d.read(item['ref'])
                result.setdefault(m.get('SalvoStockIndex',0),[]).append(m['Ammunition']['ref'])
        return result
    for name,i in units.items():
        s=cfg['config'][name]
        if 'armor' in s:
            assert all(x in (None,y) for x,y in zip(s['armor'],armor(i),strict=True)),name
        if 'speed' in s:assert mod(d,i,'MouvementHandler')['Maxspeed']==52*s['speed'],name
        if 'optics' in s:assert mod(d,i,'ScannerConfiguration')['OpticalStrength']==s['optics']
        if 'smoke' in s:assert mod(d,i,'WeaponManager')['Salves'][28]==s['smoke']
        if 'ecm' in s:assert round(-100*d.read(i)['HitRollECMModifier'])==s['ecm']
        rounds=[d.read(a) for a in banks(i)[0]]
        if 'ap' in s:assert s['ap']+4 in {a['Arme'] for a in rounds},name
        if 'range' in s:assert all(round(a['PorteeMaximale']/M)==s['range'] for a in rounds),name
    scv=units['Type-100 SCV']
    company=next(c['company'] for c in r['china']['cards'] if c['unit']==scv)
    assert 'Transporter' not in dict(d.read(scv)['Modules']) and d.read(scv)['Factory']==8
    assert 'TransporterCompany' not in dict(d.read(company)['Modules']) and not mod(d,company,'Label')['IsTransporter']
    rides=purchase_rows(d,r)
    assert cfg['riders'] and all(scv not in v for v in rides.values())
    ops=operators(stage)
    for i,n in ((units['ZTZ-100'],1),(scv,2)):
        assert ops[d.read(i)['DescriptorId']]==3 and mod(d,i,'WeaponManager')['Salves'][3]==n
    assert mod(d,units['ZTQ-15'],'WeaponManager')['Salves'][3]==4
    assert banks(units['ZTQ-15'])[3]==banks(units['ZTZ-99A'])[3]
    for group in (cfg['aft'],r['china']['hj10']):
        for aid in group.values():
            a=d.read(aid)
            assert a['PorteeMaximale']==a['PorteeMaximaleTBA']==2800*520/7
    for key,code,scale in [('primary',54,1),('he',3,8),('top',54,.35)]:
        a=d.read(cfg['aft'][key])
        assert a['Arme']==code and math.isclose(a['PhysicalDamages'],scale,abs_tol=1e-5)
        assert a['NbTirParSalves']==2 and round(d.read(a['HitRollRule']['ref'])['HitProbability']*100)==80
    m5,x,agl,jav=r['strait']['cards'][-4:]
    assert 'UNMAN' in m5['tags'] and d.read(m5['unit'])['Factory']==8
    uid=x['unit']
    assert d.read(uid)['MaxPacks']==1 and d.read(uid)['MaxDeployableAmount']==[0,2,0,0,0]
    assert armor(uid)[0]==25 and 31 in {d.read(a)['Arme'] for a in banks(uid)[0]}
    for card,n in ((agl,2),(jav,3)):
        i=card['unit']
        assert len([k for k in banks(i) if k<28])==n and any(i in v for v in rides.values())
    print('PASS ground loadouts, transport lists, shared ammunition and new US cards',len(units))
