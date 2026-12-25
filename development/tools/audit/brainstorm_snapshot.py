"""Export editable 0.55.3 stats offline. No game writes, packaging or server entry point."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "modern data"
STAGE = ROOT / "development/build/weapon-targets"
sys.path[:0] = [str(p) for p in (BASE / "brainstorm", BASE / "tools", ROOT / "development/tools",
                                 ROOT / "development/tools/controller", ROOT / "development/tools/runtime")]
from retail_reference import mechanics, vision_ranges
import model
from formats import Edat, dictionary
from weapon_targets.aps import APSEditor
from weapon_targets.elite_fire import operators
from awacs.build_data import body
from fpv.build_data import MEMBER

branches = {3:'LOG',6:'INF',7:'AIR',8:'VHC',9:'TNK',10:'REC',11:'HEL',12:'NAV',13:'SUP',14:'AA',15:'AIRBORNE'}
version = "0.55.3-air"


def number(x):
    if not isinstance(x, float):
        return x
    n = round(x, 5)
    return int(n) if n.is_integer() else n


def metres(x):
    return number(x * 7 / 520)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Snapshot:
    def __init__(self):
        r = self.report = json.loads((STAGE / "report.json").read_bytes())
        assert r['version'] == version
        assert sha(STAGE / "NDF_Win.dat") == r['ndf_sha256']
        assert sha(STAGE / "ZZ_Win.dat") == r['loc_sha256']
        self.db = APSEditor(Edat(STAGE / "NDF_Win.dat").get(MEMBER)).db
        loc = Edat(STAGE / 'ZZ_Win.dat').get(r'pc\localisation\dev\localisation\unites.dic')
        self.labels = {k.hex(): v.decode('utf-16le').strip() for k,v in dictionary(loc).items()}
        self.armor = {c['unit']:c['group'] for c in r['infantry_armor']['cards']}
        self.fire = {c['unit']:c['mode'] for c in r['infantry_fire']}
        self.tags = {c['id']:c for c in r['ammo_tags']['ammo']}
        self.ew = dict(r['ew_balance']['ammo'])
        self.top = {x['ammo']:x['top_ammo'] for x in (r['missile'],r['missile']['hj8'])}
        self.top[r['china']['hj10']['primary']] = r['china']['hj10']['top']
        self.top[r['ground055']['aft']['primary']] = r['ground055']['aft']['top']
        tiers = {9:'medium',10:'standard',11:'advanced',12:'top'}
        self.sam_tiers = {aid:tiers[he] for _,_,aid,_,he,_ in r['air055']['defence']}
        self.sead_tiers = {aid:('top' if distance==6650 else 'standard') for _,_,aid,distance in r['air055']['sead']}
        self.salvo = {(c['unit'], c['ammo']) for c in r['full_salvo']['planes']}
        self.training = {self.module(i,'TypeUnit')['Training']:key for key,i in
                         dict(regular=20107,shock=20106,elite=20111,reserve=18890).items()}
        header = (STAGE/'weapon_targets_data.h').read_text(encoding='utf8')
        guids = header.split(' chi_ew_units{{')[1].split('}};')[0]
        self.local = {bytes(map(int,row.split(','))).hex() for row in re.findall(r'Guid\{\{([\d,]+)', guids)}
        assert len(self.local) == 3
        self.scv = bytes(map(int, header.split(' scv_unit{{')[1].split('}}')[0].split(','))).hex()
        self.base = BASE/'data/brainstorm_2030.json'
        assert sha(self.base) == r['strait']['source'], 'Draft changed since this build. Review edits first.'
        self.doc = json.loads(self.base.read_bytes())
        self.library = {w['id']:w for w in self.doc['weapons']}
        self.operators = operators(STAGE)

    def module(self,i,key):
        ref = dict(self.db.read(i).get('Modules',[])).get(key)
        return self.db.read(body(self.db,ref)) if ref else {}

    def name(self,i):
        raw = self.labels[self.db.read(i)['NameInMenuToken']]
        return raw.replace('#command ', '✪ ')

    def export_roads(self,path):
        import csv
        from weapon_targets.road_speed import vehicles,MOVEMENT
        spec=json.loads((ROOT/'development/mod/weapon_targets.json').read_bytes())['road_speed']
        original={row[0]:row[-2] for row in self.report['road_speed']['edits']}
        water={x['unit']:x['water'] for x in self.report['water_speed']}
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            out.writerow(['单位ID','英文名','移动模块ID','底盘','原生移动类型','按车型覆盖供体分类',
                          '越野km/h','原公路km/h','现公路km/h','变化km/h','独立水速km/h'])
            for i,mid,debug,kind,group,land,road in vehicles(self.db,self.report,spec):
                road=number(road)
                assert road==spec[group]
                before=original.get(i,road)
                name=self.labels.get(self.db.read(i).get('NameInMenuToken'),'').replace('#command ','✪ ')
                out.writerow([i,name or debug,mid,'轮式' if group=='wheeled' else '履带',kind,
                              '是' if group!=MOVEMENT[kind] else '',number(land),before,road,
                              road-before,water.get(i,'')])

    def fields(self,i):
        row = self.db.read(i)
        mod = lambda k:self.module(i,k)
        mv,dam,scan = mod('MouvementHandler'),mod('Damage'),mod('ScannerConfiguration')
        fields = dict(command='CommandManager' in dict(row['Modules']),prototype=row.get('IsPrototype',False),
                      ecm=number(-100*row.get('HitRollECMModifier',0)))
        for block,keys in [
            (row,dict(year='ProductionYear',packs='MaxPacks',deploy_time_s='ProductionTime',size_modifier='HitRollSizeModifier')),
            (mv,dict(turn_time_s='TempsDemiTour',acceleration_raw='MaxAcceleration',deceleration_raw='MaxDeceleration')),
            (mod('Fuel'),dict(fuel='FuelCapacity',endurance_s='FuelMoveDuration')),
            (dam,dict(hp='MaxDamages')), (mod('Visibility'),dict(stealth='UnitStealthBonus')),
            (scan,dict(optics='OpticalStrength',air_optics='OpticalStrengthAltitude'))]:
            fields.update({k:number(block[v]) for k,v in keys.items() if v in block})
        for label,n in zip(('rookie','trained','hardened','veteran','elite'),row.get('MaxDeployableAmount',[])):
            fields['available_'+label] = n
        if scan:
            fields.update(vision_ranges(scan))
            optical = dict(scan.get('SpecializedOpticalStrengths',[]))
            fields['sea_optics'] = number(optical.get(6) or scan.get('OpticalStrength'))
            if optical.get(4,0)>0:
                fields['air_optics'] = number(optical[4])
        if 'CommonDamageDescriptor' in dam:
            ar = self.db.read(dam['CommonDamageDescriptor']['ref']).get('BlindageProperties')
            if ar:
                armor = self.db.read(ar['ref'])
                for side in ['Front','Sides','Rear','Top']:
                    v = armor.get('ArmorDescriptor'+side)
                    if v and 'ref' in v:
                        fields['armor_'+side.lower()] = max(0,self.db.read(v['ref']).get('BaseBlindage',4)-4)
        if mod('GroupeCombat'):
            fields['squad_size'] = self.db.read(mod('GroupeCombat')['BehaviourDescriptor']['ref'])['NbSoldatInGroupeCombat']
            train = self.training.get(mod('TypeUnit').get('Training'))
            if train:
                fields['training'] = train
        typ = row.get('UnitMovingType')
        factor = 78 if mod('GroupeCombat') else 520 if typ==9 else 52
        if 'Maxspeed' in mv:
            speed = mv['Maxspeed']/factor
            fields.update(speed=number(speed),combat_speed=number(row.get('VitesseCombat',mv['Maxspeed'])/factor),
                          speed_unit='kt' if typ==9 else 'km/h',road_speed=None)
            if 'SpeedBonusOnRoad' in mv and typ not in (1,6,9):
                fields['road_speed'] = number(speed*(1+mv['SpeedBonusOnRoad']))
            if 'endurance_s' in fields:
                fields['autonomy_km'] = round(speed*(1.852 if typ==9 else 1)*fields['endurance_s']/3600,2)
        if 'FlyingAltitude' in mv:
            fields['altitude_m'] = metres(mv['FlyingAltitude'])
        if 'LowAltitudeFlyingAltitude' in mod('Position'):
            fields['spawn_altitude_m'] = metres(mod('Position')['LowAltitudeFlyingAltitude'])
        if not mod('Transporter'):
            fields['transport_capacity'] = 0
        fields['supply_capacity'] = number(mod('Supply').get('SupplyCapacity',0))
        return fields

    def ammo_fields(self,aid,base):
        a = self.db.read(aid)
        hit = self.db.read(a['HitRollRule']['ref']) if 'HitRollRule' in a else {}
        role = self.ew.get(aid,'none')
        f = dict(radar=a.get('Guidance')==1, radar_asm=role=='asm', indirect=bool(a.get('TirIndirect')),
                 fire_and_forget=bool(a.get('IsFireAndForget')), ew_role=role)
        for key,name in [('accuracy','HitProbability'),('moving_accuracy','HitProbabilityWhileMoving')]:
            f[key] = number(100*hit[name]) if name in hit else None
        for key,name in dict(physical='PhysicalDamages',suppression='SuppressDamages',aim_s='TempsDeVisee',
                             shots_per_salvo='NbTirParSalves',shot_interval_s='TempsEntreDeuxTirs',
                             salvo_interval_s='TempsEntreDeuxSalves',display_rounds='AffichageMunitionParSalve',
                             simultaneous='NbrProjectilesSimultanes',initial_speed_raw='FX_vitesse_de_depart',
                             friction='FX_frottement',supply_cost='SupplyCost').items():
            if name in a and (a[name]>0 or model.WEAPON_BY_KEY[key]['min']==0):
                f[key] = number(a[name])
        for key,name in dict(blast_radius_m='RadiusSplashPhysicalDamages',suppression_radius_m='RadiusSplashSuppressDamages',
                             pinned_radius_m='RayonPinned',dispersion_max_m='DispersionAtMaxRange',
                             dispersion_min_m='DispersionAtMinRange').items():
            f[key] = metres(a.get(name,0))
        for kind,suffix in [('ground',''),('helo','TBA'),('air','HA'),('ship','Bateaux')]:
            for length,prefix in [('min','PorteeMinimale'),('max','PorteeMaximale')]:
                f[f'{kind}_{length}_m'] = metres(a.get(prefix+suffix,0))
        if 'MissileDescriptor' in a:
            motion = self.module(a['MissileDescriptor']['ref'],'MouvementHandler')
            for k,v in dict(max_speed_raw='Maxspeed',acceleration_raw='MaxAcceleration',turn_time_s='TempsDemiTour').items():
                if v in motion:
                    f[k] = number(motion[v])
        code = a.get('Arme',0)
        if 5<=code<=64:
            f.update(arme_code=code,damage_type='KE' if code<=34 else 'HEAT',ap_rung=code-(4 if code<=34 else 34))
        elif code in (0,1,3):
            f.update(arme_code=code,damage_type={0:'SMALL_ARMS',1:'HMG',3:'HE'}[code],ap_rung=None)
        tags = self.tags.get(aid,{}).get('tags',[])
        link = 'DATALINK' in tags
        mode = next((label for t,label in [('CRUISE','cruise_missile'),('MISSILE','missile'),('BOMB','guided_bomb'),
                                              ('SHELL','shell'),('DIRECT','direct_fire')] if t in tags), 'none')
        if link:
            assert mode!='none', (aid,tags)
        f.update(datalink_enabled=link,datalink_mode=mode if link else 'none',datalink_ballistic=link and mode=='guided_bomb')
        # Identify the in-game guidance before applying any approximate design names.
        for tag,guidance in [('SARH','SARH'),('SALH','SALH'),('ECM_EXEMPT_IR','IR')]:
            if tag in tags:
                f['guidance'] = guidance
        if role=='defence' and 'SARH' not in tags:
            f['guidance'] = 'RADAR'
        if 'DIRECT' in tags and role=='none' and 'ROCKET' not in tags and 'SALH' not in tags:
            f['guidance'] = '原版继承'
        if 'TOP_ATTACK' in tags:
            f['attack_profile'] = 'top' if 'FPV_PAYLOAD' in tags else 'conditional_top'
            if aid in self.top:
                f['top_physical'] = number(self.db.read(self.top[aid])['PhysicalDamages'])
        elif 'top' in base.get('attack_profile','') and 'CLUSTER' not in tags:
            f.update(attack_profile='direct',top_physical=None)
        return f

    def equipment(self,i,card):
        manager = self.module(i,'WeaponManager')
        stocks = manager.get('Salves',[])
        order = {x['ammo']:j for j,x in enumerate(card.get('equipment',[]))}
        rows = {}
        for ti,turret in enumerate(manager.get('TurretDescriptorList',[])):
            for mount in self.db.read(turret['ref'])['MountedWeaponDescriptorList']:
                m = self.db.read(mount['ref'])
                idx = m.get('SalvoStockIndex',0)
                aid = m['Ammunition']['ref']
                a = self.db.read(aid)
                title = self.labels.get(a.get('Name'))
                if not title or title.lower()=='radar' or not a.get('AffichageMenu',True):
                    continue
                if idx>=min(28,len(stocks)) or stocks[idx]<=0:
                    continue
                tag = self.tags.get(aid,{})
                entry = dict(turret=ti,name=title,ammo=aid,pool=idx,stock=stocks[idx]*(a.get('AffichageMunitionParSalve') or 1),
                             tags=tag.get('tags',[]),moving=m.get('TirEnMouvement',False))
                if turret['ref'] in self.report['ew_balance']['turrets']:
                    assert self.ew[aid]=='sead'
                    entry['arc_deg']=60
                if (i,aid) in self.salvo:
                    entry['full_salvo']=True
                if 'OWN_VISION' in entry['tags'] and 'entity' in tag:
                    scan = self.module(tag['entity'],'ScannerConfiguration')
                    if scan:
                        entry['observer']=dict(vision_ranges(scan),air_optics=scan.get('OpticalStrengthAltitude'))
                rows.setdefault((idx,aid),entry)
        return sorted(rows.values(),key=lambda x:order.get(x['ammo'],999))

    def match(self,old,item,source,paired):
        def score(s):
            w = self.library[s['weapon_id']]
            name = s.get('display_name') or w['name']
            rank = 12*(name.casefold()==item['name'].casefold())+7*(w['retail_ammo_id']==source)
            if 'GUN_AUTOCANNON' in item['tags'] and ('高炮' in name or '空爆弹' in name):
                rank += 4
            return rank+3*(s.get('live_ammo')==item['ammo'])
        if old:
            slot = max(old,key=score)
            if score(slot)>0:
                old.remove(slot)
                return slot
        # A single draft gun can have separate in-game AP and HE rows. Never
        # consume the next missile slot for a second round on the same gun.
        if paired:
            return dict(weapon_id=paired['weapon_id'],hardpoint_cost=0,overrides={})
        if source:
            available = [w for w in self.library.values() if w.get('retail_ammo_id')==source]
            if available:
                return dict(weapon_id=available[0]['id'],hardpoint_cost=0,overrides={})
        if old and not ('FPV_ONLY' in item['tags'] and
                        all(self.library[s['weapon_id']]['fields']['damage_type'] not in ('SMALL_ARMS','HMG') for s in old)):
            return old.pop(0)
        return None

    def loadout(self,load,c):
        i = c['unit']
        row = self.db.read(i)
        wm = self.module(i,'WeaponManager')
        stocks = wm.get('Salves',[])
        smoke = max(0,stocks[28]) if len(stocks)>28 else 0
        items = self.equipment(i,c)
        original = {e['ammo']:e.get('source') for e in c.get('equipment',[])}
        old = list(load['slots'])
        pools,counts,slots = {},{},[]
        for item in items:
            aid = item['ammo']
            source = original.get(aid) or (aid if aid<self.report['original_objects'] else None)
            pair = next((s for s in slots if s['magazine']==pools.get(item['pool'])
                         and s['display_name']==item['name']),None)
            slot = self.match(old,item,source,pair)
            if slot is None:
                wid = f'LIVE_{aid}'
                if wid not in self.library:
                    fields = deepcopy(next(iter(self.library.values()))['fields'])
                    fields.update(caliber='',guidance='原版继承',effect_kind='direct',attack_profile='direct',top_physical=None,
                                  effect_radius_m=0,effect_duration_s=0,fire_radius_m=0,smoke_radius_m=0,fire_probability_pct=0)
                    fields.update(self.ammo_fields(aid,fields))
                    self.library[wid] = dict(id=wid,name=item['name'],fields=fields,retail_ammo_id=source,
                                             retail_name='',status='live_0553')
                    self.doc['weapons'].append(self.library[wid])
                slot = dict(weapon_id=wid,hardpoint_cost=0,overrides={})
            # Preserve aliases and design-only values where the game has no equivalent.
            w = self.library[slot['weapon_id']]
            current = dict(w['fields'],**slot['overrides'])
            updated = self.ammo_fields(aid,current)
            current.update(updated)
            idx = item['pool']
            key = pools.setdefault(idx,slot.get('magazine','m'+str(idx)))
            if key in counts and len(set(pools.values()))<len(pools):
                key = pools[idx] = 'pool_'+str(idx)
            if key in counts and counts[key]!=item['stock']:
                # The raw stock is shared, the number shown per salvo can differ.
                item['shared_display_stock'] = item['stock']
            counts.setdefault(key,item['stock'])
            slot.update(id='s'+str(len(slots)),magazine=key,fire_on_move=item['moving'],display_name=item['name'],
                        live_tags=item['tags'],live_ammo=aid,turret=item['turret'],
                        overrides={k:v for k,v in current.items() if v!=w['fields'].get(k)})
            for field in ['arc_deg','observer','full_salvo','shared_display_stock']:
                if field in item:
                    slot[field] = item[field]
            if aid in self.sam_tiers:slot['sam_tier']=self.sam_tiers[aid]
            if aid in self.sead_tiers:slot['sead_tier']=self.sead_tiers[aid]
            slots.append(slot)
        read_name = self.name(i)
        load.setdefault('design_name',load['name'])
        load.update(unit=i,name=read_name,serializer_id=c['serializer_id'],price=row['ProductionPrice'][0],
                    status='live_partial',equipment=items,slots=slots,magazines=counts,smoke=smoke,
                    branch=branches.get(row['Factory'],c.get('branch')),armory_only=bool(c.get('armory_only')))
        load['live_rides'] = [self.name(t['ref']) for t in self.module(i,'Transportable').get('TransportListAvailableForSpawn',[])]
        kind = 1 if 'AttacheAeroport' in dict(row['Modules']) else {9:2,6:3,7:3}.get(row.get('UnitMovingType'),0)
        load['ew_kind'] = kind
        radar = any(self.ew.get(self.db.read(m['ref'])['Ammunition']['ref'])=='defence'
                    for t in wm.get('TurretDescriptorList',[])
                    for m in self.db.read(t['ref'])['MountedWeaponDescriptorList'])
        load['ew_scan'] = kind==1 or kind in (0,2) and (i==self.report['landing']['agi815']['unit'] or radar)
        load['features'] = [tag for tag in ('APS','UNMAN') if tag in c.get('tags',[])]
        for profile in self.report['water_speed']:
            if i==profile['unit']:
                load['water_speed_kmh'] = profile['water']
        load['parallel_fire'] = self.fire.get(i)
        load['protection'] = 'shield' if c['id']=='L_WUJING20' else self.armor.get(i)
        return self.fields(i)

    def apply(self,u,cards):
        ls = u['loadouts']
        assert all(l['id'] in cards for l in ls)
        fields = []
        for l in ls:
            fields.append(self.loadout(l,cards[l['id']]))
        u['fields'].update(fields[0])
        for l,f in zip(ls,fields):
            l['variant_fields'] = {k:v for k,v in f.items() if v!=u['fields'].get(k)}
        first = ls[0]
        i = first['unit']
        u.update(branch=first['branch'],status='live_partial',prototype=u['fields']['prototype'],
                 recon=(u['fields'].get('optics') or 0)>=170)
        u['name'] = u['base_name']+(' ⌖' if u['recon'] else '')
        u['campaign'].update(stage='实装',model='0.55.3')
        for k in ['work','donor']:
            u['campaign'].pop(k,None)
        u['abilities'] = [a for a in u['abilities'] if a['mechanism_id'] not in
                          ('awacs','air_ew','ground_ew','infantry_armor') and not a['mechanism_id'].startswith('smoke_')]
        tags = [t for t in u['tags'] if not t.startswith(('主动烟雾','双向数据链','电子战','预警'))]
        tags = [t for t in tags if t not in ('攻顶','榴霰','APS','UNMAN')]
        tags.extend(first['features'])
        if any('TOP_ATTACK' in s['live_tags'] for l in ls for s in l['slots']):tags.append('攻顶')
        if any(model.effective_weapon(s,self.library)['fields']['effect_kind']=='canister' for l in ls for s in l['slots']):
            tags.append('榴霰')
        def ability(key,label,**extra):
            u['abilities'].append(dict(mechanism_id=key,enabled=True,overrides=extra,status='live_0553'))
            tags.append(label)
        src = self.report['ew_balance']['sources']
        providers = [src.get(str(l['unit']),{}) for l in ls]
        assert all(s==providers[0] for s in providers)
        for k,mechanism,tag in [('awacs','awacs','AEW'),('ew','air_ew','EW')]:
            if providers[0].get(k):
                pct = providers[0][k]
                ability(mechanism,f'{tag} {pct}%',strength_pct=pct)
        guid = self.db.read(i)['DescriptorId']
        if guid in self.operators:
            amount = self.module(i,'WeaponManager')['Salves'][self.operators[guid]]
            fpv = next((a for a in u['abilities'] if a['mechanism_id']=='fpv'),None)
            if fpv is None:
                ability('fpv','FPV',carried=amount,airborne_per_operator=1)
                fpv = u['abilities'][-1]
            fpv['overrides']['carried'] = amount
        elif u['class']!='FPV':
            u['abilities'] = [a for a in u['abilities'] if a['mechanism_id']!='fpv']
            tags = [t for t in tags if 'FPV' not in t]
        if guid in self.local or i==self.report['landing']['agi815']['unit'] or i==self.report['airdrop']['cards'][1]['unit']:
            ship = self.report['landing']['agi815']
            radius = ship['radius_m'] if i==ship['unit'] else 1500 if guid==self.scv else 2000
            mult = ship['ew_multiplier'] if i==ship['unit'] else 0 if guid in self.local else 1
            ability('ground_ew','电子战',radius_m=radius,local_multiplier=mult)
        if first['protection']:
            assert all(l['protection']==first['protection'] for l in ls)
            level = 1 if first['protection']=='shield' else self.report['infantry_armor']['level']
            ability('infantry_armor','武警盾牌' if level==1 else '步兵防护 0.5',level=level)
        if first.get('parallel_fire'):
            tags.append('二三号并用')
        if any('DATALINK' in s['live_tags'] for l in ls for s in l['slots']):
            tags.append('双向数据链')
        u['active_smoke_count'] = first['smoke']
        if first['smoke']:
            key = {'sea':'naval','heli':'heli'}.get(u['domain'],'land')
            ability('smoke_'+key,'主动烟雾 ×'+str(first['smoke']),capacity=first['smoke'])
        u['tags'] = list(dict.fromkeys(tags))
        if not model.ground_squads(u):
            u.pop('transport_squads',None)
        u.pop('recommended_transports',None)
        u.pop('variant_fields',None)
        u.pop('live',None)

    def sync_air_damage(self):
        # Make the common value editable in the weapon library too. Preserve
        # the effective values on planned units and mismatched legacy donors.
        rounds={aid:he for aid,_,he in self.report['air055']['missiles']}
        rounds.update({aid:he for _,_,aid,_,he,_ in self.report['air055']['defence']})
        slots=[s for u in self.doc['units'] for l in u['loadouts'] for s in l['slots']]
        bases={w['id']:w for w in self.doc['weapons']}
        values={}
        for s in slots:
            aid=s.get('live_ammo')
            if aid not in rounds:
                continue
            wid=s['weapon_id']
            assert model.effective_weapon(s,bases)['fields']['physical']==rounds[aid]
            values.setdefault(wid,Counter())[rounds[aid]]+=1
        for wid,counts in values.items():
            common=counts.most_common(1)[0][0]
            base=bases[wid]
            # PAC-2 and TK-II share a protected stock reference. Keep their
            # actual HE on the individual mounts and the retail table intact.
            if base['status']=='retail_exact':
                continue
            for s in slots:
                if s['weapon_id']!=wid:
                    continue
                f=s['overrides']
                old=f.get('physical',base['fields']['physical'])
                if old==common:
                    f.pop('physical',None)
                else:
                    f['physical']=old
            base['fields']['physical']=common

    def build(self):
        doc,r = self.doc,self.report
        doc['mechanisms'] = mechanics()
        doc['revision_note'] = '0.55.3 英文实装快照。草案编辑与游戏构建输入隔离。'
        doc['sync'] = dict(version=version,ndf=r['ndf_sha256'],localisation=r['loc_sha256'],
                           ew_ammo_counts=dict(Counter(self.ew.values())))
        for w in doc['weapons']:
            w['fields']['ew_role']='auto'
        cards = {c['id']:c for k in ['china','strait'] for c in r[k]['cards']}
        aux = doc.pop('scenario_cards')
        assert len(aux)==14
        for meta,c in zip(aux+[dict(code='CHI155',role='武警盾牌班',name='武警')],
                          r['landing']['cards']+r['airdrop']['cards']+[cards['L_WUJING20']],strict=True):
            code = meta['code']
            uid = 'CHI_'+code
            lid = c.get('id','L_'+uid)
            cards[lid] = dict(c,id=lid)
            i = c['unit']
            typ = self.db.read(i).get('UnitMovingType')
            domain = {6:'air',7:'heli',9:'sea'}.get(typ,'ground')
            role = 'INFANTRY' if self.module(i,'GroupeCombat') else 'AUX'
            name = meta['name']
            f = dict.fromkeys(model.UNIT_BY_KEY)
            f.update(speed_unit='km/h',hardpoint_capacity=None)
            u = dict(id=uid,base_name=name,name=name,country='CHI',branch=meta.get('branch','INF'),
                     domain=domain,planning_roster=True,fields=f,retail_name='',retail_unit_id=c.get('donor'),
                     notes=[],abilities=[],tags=[],loadouts=[dict(id=lid,name=name,magazines={},slots=[])],
                     campaign=dict(code=code,role=meta['role'],parent=meta.get('parent','')))
            u['class'] = role
            if code in ('AUX02','AUX07'):
                u['campaign']['payload_unit'] = (r['landing'] if code=='AUX02' else r['landing']['orca'])['heli']
            doc['units'].append(u)
        roster = {u.get('campaign',{}).get('code'):u for u in doc['units']}
        for code in ('US063','US071'):
            u = roster[code]
            u['planning_roster'] = True
            u['loadouts'] = u['loadouts'][:1]
        variants = roster['US010']['loadouts']
        for index in (1,2):
            l = deepcopy(variants[0])
            l['id'] = f'L_US010_AGL_{index}'
            l['name'] = cards[l['id']]['name']
            l['slots'] = l['slots'][:2]
            for key, donor in ([('jav','US086')] if index==2 else [])+[('agl','US089')]:
                slot = deepcopy(roster[donor]['loadouts'][0]['slots'][0])
                slot['magazine'] = key
                l['slots'].append(slot)
            variants.append(l)
        for u in doc['units']:
            if any(l['id'] in cards for l in u['loadouts']):
                self.apply(u,cards)
            else:
                for a in u['abilities']:
                    if a['mechanism_id']=='air_ew' and 'strength' in a['overrides']:
                        a['overrides']['strength_pct'] = round(10*a['overrides'].pop('strength'))
        self.sync_air_damage()
        live = [l for u in doc['units'] if u.get('status')=='live_partial' for l in u['loadouts']]
        assert len(live)==len({l['unit'] for l in live})==len(cards)==574
        assert sum(l['protection'] in ('special','heavy') for l in live)==29
        assert sum(s.get('arc_deg')==60 for l in live for s in l['slots'])==7
        return doc


if __name__=='__main__':
    snapshot = Snapshot()
    document = snapshot.build()
    report = model.evaluate(document)
    print(report['counts'],report['errors'][:25])
    print([x['name'] for x in report['checks'] if not x['passed']])
    path = BASE/'.local/sync0553/brainstorm_0553.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    if not report['valid']:
        raise ValueError('Invalid snapshot')
    snapshot.export_roads(path.with_name('road_speeds.csv'))
    path.write_bytes(model.encode_document(document))
    print(path)
