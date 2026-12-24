"""只读提取原版数值及项目新机制；不导入编辑器、构建器或部署器。"""
import ast
import copy
import hashlib
import json
import math
import re
import sqlite3
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
DB = PROJECT/'development/baseline/131544/RedDragon_131544.sqlite'
DISTANCE = 7/520

def vision_ranges(scan):
    """Keep unavailable channels distinct from an explicit zero."""
    specialized = dict(scan.get('SpecializedDetections', []))
    distances = (scan.get('PorteeVision'), specialized.get(4), specialized.get(6))
    return {key+'_vision_m': round(raw*DISTANCE, 4) if raw is not None else None
            for key,raw in zip(('ground','air','sea'), distances)}

def radar_asm_prefixes():
    """只解析项目资格表常量，不执行其构建器或导入运行时。"""
    source=PROJECT/'development/tools/runtime/awacs/eligibility.py'
    for node in ast.parse(source.read_text(encoding='utf-8')).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='RADAR_ASM_PREFIXES' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('未找到雷达反舰弹资格表')

RADAR_ASM_PREFIXES=radar_asm_prefixes()


class Retail:
    def __init__(self):
        self.con = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
        self.con.row_factory = sqlite3.Row
        self.units = {r['unit_id']:dict(r) for r in self.con.execute('select * from units where category is not null')}
        self.ammo = {r['ammo_id']:dict(r) for r in self.con.execute('select * from ammo')}
        self.mounts = {}
        for r in self.con.execute('select * from mounts'):
            self.mounts.setdefault(r['unit_id'], []).append(dict(r))
        self.cache = {}
        self.used_units, self.used_ammo = set(), set()
        self.full_db=None
        self.matrix = {(r['row_code'],r['column_index']):r['value'] for r in self.con.execute('select * from damage_matrix where container=112746')}

    def obj(self, oid):
        if oid is None: return {}
        if oid not in self.cache:
            row=self.con.execute('select properties from raw_objects where object_id=?',(oid,)).fetchone()
            self.cache[oid]=json.loads(row[0]) if row else {}
        return self.cache[oid]

    def module(self, uid, name):
        oid=dict(self.obj(uid).get('Modules',[])).get(name,{}).get('ref')
        obj=self.obj(oid)
        return self.obj(obj['Default'].get('ref')) if 'Default' in obj else obj

    def find(self, term, country=None, category=None):
        candidates=[r for r in self.units.values() if term.casefold() in (r['name_en'] or '').casefold()
                    and (not country or r['country']==country) and (not category or r['category']==category)]
        if not candidates: raise ValueError(f'原版单位未找到：{term}/{country}/{category}')
        return min(candidates,key=lambda r:(len(r['name_en']),r['unit_id']))['unit_id']

    def unit(self, uid):
        self.used_units.add(uid)
        u=self.units[uid]; obj=self.obj(uid); move=self.module(uid,'MouvementHandler')
        scan=self.module(uid,'ScannerConfiguration'); fuel=self.module(uid,'Fuel')
        fields={
          'year':u['year'] or 1990, 'hp':u['hp'] or 10,
          **{f'armor_{s}':u.get(f'armor_{s}_game',0) or 0 for s in ('front','sides','rear','top')},
          'speed':u['ship_kt_est'] if u['category']=='NAV' else u['base_kmh_est'],
          'road_speed':u['road_kmh_est'], 'combat_speed':None,
          'fuel':u['fuel'], 'endurance_s':u['fuel_move_raw'],
          'autonomy_km':None, 'ecm':round(-100*(u['ecm_raw'] or 0),3),
          **vision_ranges(scan),
          'optics':u['optics'] or 0,'air_optics':u['air_optics'] or 0,
          'sea_optics':dict(scan.get('SpecializedOpticalStrengths',[])).get(6,0),
          'stealth':u['stealth'] or 1, 'size_modifier':obj.get('HitRollSizeModifier',0),
          'packs':obj.get('MaxPacks',1), 'deploy_time_s':obj.get('ProductionTime',0),
          'available_rookie':0,'available_trained':0,'available_hardened':0,'available_veteran':0,'available_elite':0,
          'transport_capacity':0,'supply_capacity':0,'squad_size':0,
          'turn_time_s':move.get('TempsDemiTour'),
          'acceleration_raw':move.get('MaxAcceleration'), 'deceleration_raw':move.get('MaxDeceleration'),
          'spawn_altitude_m':None,
          'altitude_m':(move.get('FlyingAltitude',0)*DISTANCE if u['category']=='PLN' else None),
          'prototype':bool(obj.get('IsPrototype',False)),
        }
        factor=520*1.852 if u['category']=='NAV' else (78 if u['move_type']==1 else 52)
        fields['combat_speed']=(u['combat_speed_raw']/factor if u['combat_speed_raw'] else fields['speed'])
        if fields['speed'] is not None and fields['endurance_s'] is not None:
            fields['autonomy_km']=round(fields['speed']*fields['endurance_s']/3600,2)
        for key,value in zip(['available_rookie','available_trained','available_hardened','available_veteran','available_elite'],json.loads(u['availability'] or '[0,0,0,0,0]')):
            fields[key]=value
        return fields

    def reference_fields(self, uid):
        fields=self.unit(uid)
        if self.units[uid]['category']=='PLN':
            db=self.full()
            position=db.read(dict(db.read(uid)['Modules'])['Position']['ref'])
            if 'Default' in position:
                position=db.read(position['Default']['ref'])
            height=position.get('LowAltitudeFlyingAltitude')
            fields['spawn_altitude_m']=height*DISTANCE if height is not None else None
        return fields

    def weapon(self, aid):
        self.used_ammo.add(aid)
        a=self.ammo[aid]; obj=self.obj(aid)
        missile=self.obj(obj.get('MissileDescriptor',{}).get('ref'))
        hit=self.obj(obj.get('HitRollRule',{}).get('ref'))
        movement={}
        if missile:
            movement=self.obj(dict(missile.get('Modules',[])).get('MouvementHandler',{}).get('ref'))
            if 'Default' in movement: movement=self.obj(movement['Default'].get('ref'))
        fields={
          'damage_type':a['family'] or 'SMALL_ARMS', 'arme_code':a['arme_raw'] if a['arme_raw'] is not None else 1,
          'ap_rung':a['ap_rung'], 'physical':a['physical'] if a['physical'] is not None else 1,
          'suppression':a['suppression'] or 0,
          'accuracy':a['accuracy_pct'], 'moving_accuracy':a['moving_accuracy_pct'],
          'aim_s':a['aim_s'] if a['aim_s'] is not None else 0,
          'shots_per_salvo':a['shots_per_salvo'] or 1,'display_rounds':a['display_rounds'] or 1,
          'simultaneous':a['simultaneous'] or 1,
          'shot_interval_s':a['shot_interval_s'] or 0.1,'salvo_interval_s':a['salvo_interval_s'] or 1,
          'supply_cost':a['supply_cost'] or 0,
          'indirect':bool(a['indirect']), 'fire_and_forget':bool(obj.get('IsFireAndForget',False)),
          'radar':bool(obj.get('Guidance',0)),
          'radar_asm':bool(a['ship_max_m'] and missile.get('ClassNameForDebug','').startswith(RADAR_ASM_PREFIXES)),
          'initial_speed_raw':obj.get('FX_vitesse_de_depart'),
          'max_speed_raw':movement.get('Maxspeed'), 'acceleration_raw':movement.get('MaxAcceleration'),
          'turn_time_s':movement.get('TempsDemiTour'), 'friction':obj.get('FX_frottement',0),
          'blast_radius_m':obj.get('RadiusSplashPhysicalDamages',0)*DISTANCE,
          'suppression_radius_m':obj.get('RadiusSplashSuppressDamages',0)*DISTANCE,
          'pinned_radius_m':obj.get('RayonPinned',0)*DISTANCE,
          'dispersion_min_m':obj.get('DispersionAtMinRange',0)*DISTANCE,
          'dispersion_max_m':obj.get('DispersionAtMaxRange',0)*DISTANCE,
          'caliber':a['caliber_en'] or '', 'guidance':'原版继承',
          'attack_profile':'direct', 'top_physical':None,
        }
        fields.update(self.effect_fields(obj))
        for channel,prefix in [('ground','ground'),('helo','helo'),('air','air'),('ship','ship')]:
            fields[channel+'_min_m']=a[prefix+'_min_m'] or 0
            fields[channel+'_max_m']=a[prefix+'_max_m'] or 0
        return fields

    def full(self):
        """只读审计解析器补读SQLite未收录的烟/火模块；它校验原版归档哈希。"""
        if self.full_db is None:
            source=PROJECT/'development/build/source-game'
            old=os.environ.get('WGRD_GAME_DIR');os.environ['WGRD_GAME_DIR']=str(source)
            audit=str(PROJECT/'development/tools/audit');sys.path.insert(0,audit)
            try:
                spec=importlib.util.spec_from_file_location('brainstorm_retail_reader',PROJECT/'development/tools/audit/reader.py')
                module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
                if module.source.resolve()!=(source/'Data/WarGame/PC/131544/NDF_Win.dat').resolve():raise ValueError('原版归档路径不符')
                self.full_db=module.db
            finally:
                sys.path.remove(audit)
                if old is None:os.environ.pop('WGRD_GAME_DIR',None)
                else:os.environ['WGRD_GAME_DIR']=old
        return self.full_db

    def effect_fields(self,obj):
        f={'effect_kind':'blast' if obj.get('Arme')==3 else 'direct','effect_radius_m':obj.get('RadiusSplashPhysicalDamages',0)*DISTANCE if obj.get('Arme')==3 else 0,'effect_duration_s':0,
           'smoke_radius_m':0,'smoke_duration_s':0,'fire_radius_m':0,'fire_duration_s':0,
           'fire_tick_s':0,'fire_damage_tick':0,'fire_probability_pct':100*obj.get('FireTriggeringProbability',0)}
        for key,kind,module_name in [('SmokeDescriptor','smoke','SmokeModule'),('FireDescriptor','fire','FireModule')]:
            ref=obj.get(key,{}).get('ref')
            if ref is None:continue
            db=self.full();descriptor=db.read(ref);mid=dict(descriptor.get('Modules',[])).get(module_name,{}).get('ref')
            if mid is None:continue
            m=db.read(mid);f[kind+'_radius_m']=m.get('Radius',0)*DISTANCE;f[kind+'_duration_s']=m.get('TimeToLive',0)
            if kind=='smoke':f.update(effect_kind='smoke',effect_radius_m=f['smoke_radius_m'],effect_duration_s=f['smoke_duration_s'])
            else:
                f['fire_tick_s']=m.get('TimeBetweenBurns',0)
                burn=db.read(m['AmmunitionForBurn']['ref']) if m.get('AmmunitionForBurn') else {}
                f['fire_damage_tick']=burn.get('PhysicalDamages',0)
                if f['fire_probability_pct']>=99 and f['effect_kind']!='smoke':f.update(effect_kind='incendiary',effect_radius_m=f['fire_radius_m'],effect_duration_s=f['fire_duration_s'])
        return f

    def damage(self, weapon, armor, top=False):
        f=weapon.get('fields',weapon)
        code=f['arme_code']
        physical=f['top_physical'] if top and f.get('top_physical') is not None else f['physical']
        return self.matrix.get((code,armor+4),0)*physical

    def snapshot(self):
        return {'source':'原版131544 SQLite只读；未叠加combat_changes、editor_changes或equipment_polish',
                'units':{str(i):{'name':self.units[i]['name_en'],'fields':self.reference_fields(i)} for i in sorted(self.used_units)},
                'weapons':{str(i):{'name':self.ammo[i]['name_en'],'fields':self.weapon(i)} for i in sorted(self.used_ammo)},
                'damage_matrix':{f'{r}:{c-4}':v for (r,c),v in self.matrix.items() if c>=4}}


def mechanics():
    records=[]
    def add(key,label,paths,params,status='project_mechanic',note=''):
        sources=[]
        for path in paths:
            content=(PROJECT/path).read_bytes()
            sources.append({'path':path,'sha256':hashlib.sha256(content).hexdigest()})
        records.append({'id':key,'name':label,'status':status,'sources':sources,
                        'reference_parameters':copy.deepcopy(params),'parameters':copy.deepcopy(params),'note':note})
    def recipe(name): return json.loads((PROJECT/'development/mod'/name).read_text(encoding='utf-8'))
    def constants(path,patterns):
        text=(PROJECT/path).read_text(encoding='utf-8')
        return {k:float(re.search(p,text).group(1)) for k,p in patterns.items()}
    source='development/tools/runtime/smoke_self/bindings.h'
    smoke=constants(source,{'capacity':r'c.capacity = (\d+);','cooldown_ms':r'c.cooldown_ms = (\d+);',
                            'forward_m':r'c.forward_m = (\d+);','extra_forward_m':r'c.extra_forward_m = (\d+);',
                            'extra_lateral_m':r'c.extra_lateral_m = (\d+);','extra_delay_ms':r'c.extra_delay_ms = (\d+);'})
    # 原版60mm/155mm烟模块：Radius3900/9100，TimeToLive70。
    smoke.update(smoke_radius_m=52.5,smoke_duration_s=70)
    add('smoke_land','主动烟幕：陆地',[source],smoke)
    add('smoke_heli','主动烟幕：直升机',[source],dict(smoke,capacity=2,clearance_m=25,below_count=2))
    add('smoke_naval','主动烟幕：舰船',[source],{'capacity':16,'cooldown_ms':15000,'waves':10,'wave_interval_ms':1000,'ahead_m':200,'side_ahead_m':100,'side_m':75,'air_m':150,'smoke_radius_m':122.5,'smoke_duration_s':70},note='Kongo参考模板；舰船按10波连续布烟。')
    cfg=recipe('weapon_targets.json')
    ew=cfg['electronic_warfare']
    runtime='development/tools/runtime/'
    spectrum=['development/mod/weapon_targets.json',runtime+'airborne_ew/spectrum.h',
              runtime+'awacs/native.h',runtime+'weapon_targets/ew_balance.py']
    add('awacs','预警支援 AEW',spectrum,dict(strength_pct=ew['awacs'],stack_mode='strongest'),
        note='己方在场预警取最高值。待命、返场后或已损失的单位不计。')
    add('air_ew','机群及舰载干扰 EW',spectrum,dict(strength_pct=ew['jammer'],stack_mode='strongest_four'),
        note='敌方干扰按强度排序，前四个依次计入 1、1/3、1/6、1/10。J-15D 为 18%，815A 为 30%。')
    add('spectrum','电磁环境计算',spectrum+[runtime+'weapon_targets/test_salvo.cpp'],
        dict(vision_exponent=2,defence_share=.25,sead_share=.5,accuracy_cap_pct=90,
             full_salvo_range=1.5,modern_sead_half_angle_deg=ew['modern_sead_half_angle_deg']),
        note='M = (100 + 己方最强预警) ÷ (100 + 敌方加权干扰)。对空海侦察按 M²，雷达空空和反舰弹按 M，防空和反辐射弹只取部分差值。LINK 普通锁定和选点齐射均有独立视野。')
    add('ground_ew','地面与舰艇局部电磁保护',[runtime+'electronic_warfare/native.h',*spectrum[:2]],
        dict(radius_m=2000,blocks_radio_fpv=True,protects_against_sead=True,local_multiplier=0,
             stack_mode='no_stack',enemy_ring_requires_detection=True),
        note='圈内地面和舰艇受压时 M 调为 (1+M)/2，净增益不变。反 FPV 和反辐射保护独立生效，敌方须发现单位才能看到紫圈。')
    add('infantry_armor','步兵防护',[spectrum[0],runtime+'weapon_targets/infantry_armor.py',runtime+'weapon_targets/wujing.py'],
        dict(level=cfg['infantry_armor']['level'],shield_small_arms=.1,shield_hmg=.5),
        note='0 为普通步兵，0.5 为重装和部分特战班，1 为武警盾牌。枪弹与重机枪按盾牌减伤幅度线性插值。高爆、直接压制和选弹不变。')
    fpv=recipe('fpv_variants.json')
    add('fpv','操作者/FPV链',['development/tools/runtime/fpv/controller.h','development/mod/fpv_variants.json','development/docs/FPV_VARIANTS.md'],{'carried':fpv['carried'],'airborne_per_operator':1,'drone_hp':1,'strike_variant':{k:fpv['strike'][k] for k in ['health','speed_kmh','optical_strength']},'speed_kmh':200,'range_m':100000,'launch_height_m':25,'cruise_height_m':80,'launch_seconds':1,'dive_start_m':750,'he':5,'heat_ap':10,'accuracy_pct':50,'move_breaks_control':True,'panic_breaks_control':True,'fiber_bypass_implemented':False})
    link=recipe('datalink.json')
    keys=['optical_strength','search_radius_metres','search_angle_degrees','release_interval_seconds','release_range_metres','inherit_carrier_velocity','target_limits','damage_he']
    add('datalink','双向数据链：独立视野/共享目标登记',['development/mod/datalink.json','development/tools/runtime/datalink/native.h','development/tools/runtime/datalink/policy.h','development/docs/DATALINK.md'],{**{k:link[k] for k in keys},'ballistic':True,'missile_ballistic':False,'share_allies':True,'keep_last_position':True},note='制导炸弹已实测；导弹/巡航弹使用ballistic=false适配原生运动。')
    for key,name,file,keys in [
      ('illumination','照明压制弹','illumination.json',['suppression','physical_damage','radius_metres','duration_seconds','stealth_factor','overlap']),
      ('engineer','自动清障','engineer.json',['radius_metres','interval_seconds','contact_metres','aim_seconds','tools_stock']),
      ('firefighter','灭火投弹','firefighter.json',['bomb_damage','bomb_suppression','smoke_seconds'])]:
        r=recipe(file)
        add(key,name,['development/mod/'+file,'development/docs/'+{'illumination':'ILLUMINATION','engineer':'ENGINEER','firefighter':'FIREFIGHTER'}[key]+'.md'],{k:r[k] for k in keys})
    add('top_attack','条件攻顶：HJ-9参考',['development/tools/runtime/missile/trajectory.h','development/tools/runtime/missile/build_data.py'],{'direct_range_m':500,'dive_range_m':300,'climb_seconds':2.5,'height_m':250,'terminal_multiplier':1.2,'separate_top_ammunition':True},'source_candidate','HJ-9轨迹模板；攻顶倍率按载荷配置。')
    return records
