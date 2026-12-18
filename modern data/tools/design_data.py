"""六国兵牌数据初稿生成。

显式--replace才重建已存在的草案；普通运行不会覆盖brainstorm内的编辑。
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
from retail_reference import ROOT, Retail, mechanics
from six_nations import COUNTRIES,prepare_catalog,extend_bank,tune_platform,enrich
import area_effects


def identifier(prefix, text): return prefix+'_'+hashlib.sha256(text.encode()).hexdigest()[:12]


def zbd04a_gun(load,bank):
    """One low-pressure gun, one 22-round pool. Keep the other four mounts independent."""
    load['magazines']['gun100']=22
    for kind in ('HEAT','HE'):
        heat=kind=='HEAT'
        fields=dict(caliber='100mm',damage_type=kind,arme_code=51 if heat else 3,
                    physical=1 if heat else 3,ap_rung=17 if heat else None,
                    ground_max_m=2450,ship_max_m=2450,accuracy=70,moving_accuracy=50,
                    aim_s=1.4,shot_interval_s=60/9,salvo_interval_s=60/9,
                    shots_per_salvo=1,display_rounds=1,supply_cost=20,suppression=115)
        if not heat:
            fields.update(blast_radius_m=26.25,effect_radius_m=26.25,suppression_radius_m=87.5,pinned_radius_m=105)
        load['slots'].append(dict(id='gun100_'+kind,weapon_id=bank['light_ap' if heat else 'CHI_gun_he'],
                                  magazine='gun100',display_name='100mm '+kind,fire_on_move=True,
                                  hardpoint_cost=0,overrides=fields))


class Designer:
    def __init__(self):
        self.retail=Retail(); self.weapons={}
        self.catalog=json.loads((ROOT/'data/catalog_2030.json').read_text(encoding='utf-8'))
        self.anchors={'M1A2':19391,'Patriot':19664,'AH64D':20316,'F16':20635,'Harpoon':89612}

    def w(self,name,aid,**overrides):
        fields=self.retail.weapon(aid)
        fields.update({'datalink_enabled':False,'datalink_optics':220,'datalink_radius_m':6000,'datalink_angle_deg':120,
                       'datalink_mode':'none','datalink_ballistic':False,'datalink_release_interval_s':0.2,'datalink_release_range_m':4500,
                       'datalink_share_allies':True,'datalink_keep_last_position':True,
                       'datalink_tank_limit':8,'datalink_vehicle_limit':4,'datalink_infantry_limit':2,
                       'top_direct_range_m':500,'top_height_m':250,'top_climb_s':2.5,'top_dive_range_m':300,'top_terminal_multiplier':1.2})
        fields.update(overrides)
        key=identifier('W',name+json.dumps(fields,sort_keys=True,ensure_ascii=False))
        if key not in self.weapons:
            self.weapons[key]={'id':key,'name':name,'retail_ammo_id':aid,
                               'retail_name':self.retail.ammo[aid]['name_en'],'fields':fields,
                               'status':'retail_exact' if not overrides else 'design_estimate',
                               'notes':'原版字段只读提取；变更为初步设计，不代表真实武器性能。'}
        return key

    def template_ammo(self,word,fallback):
        hits=[a for a in self.retail.ammo.values() if word.casefold() in (a['name_en'] or '').casefold()]
        return min(hits,key=lambda a:a['ammo_id'])['ammo_id'] if hits else fallback

    def weapon_bank(self):
        w=self.w; self.b={}
        def add(key,name,aid,**kwargs): self.b[key]=w(name,aid,**kwargs)
        add('m256_ap','M256 120mm AP（原版锚点）',85292)
        add('m256_he','M256 120mm HE（原版锚点）',85293)
        add('m2','M2 12.7mm（原版锚点）',81464)
        add('coax','7.62mm同轴机枪（原版尺度）',81730)
        add('light_at','班组轻型反坦克火箭（原版尺度）',self.template_ammo('AT4',89986),arme_code=54,ap_rung=20,physical=1,ground_max_m=700,helo_max_m=0,air_max_m=0,ship_max_m=0,fire_and_forget=False,guidance='UNGUIDED',accuracy=55,moving_accuracy=0)
        add('m230_ap','M230 30mm AP（原版锚点）',89964)
        add('m230_he','M230 30mm HE（原版锚点）',89965)
        add('hellfire','AGM-114C Hellfire（原版锚点）',89986)
        add('patriot','MIM-104C（原版锚点）',86718)
        add('vulcan','M61A1（原版锚点）',91538)
        add('aim9m','AIM-9M（原版锚点）',89905)
        add('aim120a','AIM-120A（原版锚点）',91728)
        add('harpoon','RGM-84 Harpoon（原版锚点）',89612)
        for country,prefix in [('CHI','125mm'),('US','120mm')]:
            for grade,ap in [('modern',26),('top',28)]:
                add(country+'_gun_'+grade,prefix+' '+grade+' AP',85292,arme_code=ap+4,ap_rung=ap,ground_max_m=2450,ship_max_m=2450,accuracy=70 if grade=='modern' else 75,moving_accuracy=55 if grade=='modern' else 60)
            add(country+'_gun_he',prefix+'现代HE',85293,physical=4,ground_max_m=2450,ship_max_m=2450)
        add('light_ap','105mm轻坦/突击炮AP',85292,caliber='105mm',arme_code=25,ap_rung=21,ground_max_m=2275,ship_max_m=2275,accuracy=65,moving_accuracy=50)
        add('autocannon_ap','25/30mm自动炮AP',89964,arme_code=7,ap_rung=3,ground_max_m=1750,helo_max_m=0,accuracy=55,moving_accuracy=45)
        add('autocannon_he','25/30mm自动炮HE',89965,physical=1,ground_max_m=1750,helo_max_m=1575)
        add('agl','自动榴弹发射器',self.template_ammo('Mk 19',89965),arme_code=3,ap_rung=None,physical=2,ground_max_m=1225,helo_max_m=0,air_max_m=0,ship_max_m=0)
        for country,label in [('CHI','红箭/蓝箭'),('US','TOW/JAGM')]:
            add(country+'_atgm',label+'通用直攻反坦克弹',89986,arme_code=62,ap_rung=28,physical=1,ground_max_m=2975,accuracy=70,moving_accuracy=50,fire_and_forget=False,attack_profile='direct',guidance='SACLOS/LASER')
            add(country+'_top_ground',('HJ-12' if country=='CHI' else 'FGM-148 Javelin')+'顶级攻顶方案',89986,arme_code=64,ap_rung=30,physical=1.5,top_physical=0.35,ground_max_m=3150,accuracy=75,moving_accuracy=0,fire_and_forget=True,attack_profile='conditional_top',guidance='IIR',aim_s=2,shots_per_salvo=1,display_rounds=1,shot_interval_s=10,salvo_interval_s=10)
            add(country+'_top_air',('CM-502KG' if country=='CHI' else 'AGM-179 JAGM')+'固定翼顶级直攻方案',89986,arme_code=64,ap_rung=30,physical=1.5,ground_min_m=350,ground_max_m=4200,accuracy=75,moving_accuracy=75,fire_and_forget=True,attack_profile='direct',guidance='IIR/ARH',aim_s=1,shots_per_salvo=1,display_rounds=1,shot_interval_s=1,salvo_interval_s=1)
            add(country+'_helo_atgm',('AKD-10/改进弹' if country=='CHI' else 'AGM-179直升机方案'),89986,arme_code=62,ap_rung=28,physical=1,ground_max_m=3150,accuracy=75,moving_accuracy=60,fire_and_forget=True,guidance='LASER/ARH')
        for key,label,he,air,helo,radar in [
            ('sam_top','新一代远程防空弹',14,6300,0,True),('sam_mid','中程防空弹',10,4900,4200,True),
            ('sam_short','伴随近程防空弹',7,3150,4550,False),('manpads','便携防空弹',5,2450,2800,False)]:
            add(key,label,86718,physical=he,air_max_m=air,helo_max_m=helo,radar=radar,accuracy=70 if key!='manpads' else 60,moving_accuracy=0 if radar else 45,shots_per_salvo=1,display_rounds=1,shot_interval_s=6,salvo_interval_s=6,guidance='RADAR' if radar else 'IR',fire_and_forget=not radar)
        add('aa_gun','伴随高炮/反无人机炮',81233,physical=1.25,ground_max_m=1400,helo_max_m=3150,air_max_m=2800,accuracy=60,moving_accuracy=45)
        add('rocket_air','航空无制导火箭弹',self.template_ammo('Hydra',85293),physical=2,ground_max_m=2450,helo_max_m=0,air_max_m=0,ship_max_m=2450,accuracy=30,moving_accuracy=30,shots_per_salvo=8,display_rounds=8,shot_interval_s=0.2,salvo_interval_s=4,guidance='UNGUIDED')
        for country,labels in [('CHI',('PL-10','PL-15','PL-17（六代方案）')),('US',('AIM-9X','AIM-120D','AIM-260（六代方案）'))]:
            add(country+'_wvr',labels[0],89905,physical=8,air_max_m=4550,helo_max_m=2450,accuracy=70,moving_accuracy=70,fire_and_forget=True,guidance='IR')
            add(country+'_bvr',labels[1],91728,physical=13,air_max_m=8400,accuracy=70,moving_accuracy=70,fire_and_forget=True,radar=True,guidance='ARH')
            add(country+'_six_bvr',labels[2],91728,physical=13,air_max_m=9800,accuracy=75,moving_accuracy=75,fire_and_forget=True,radar=True,guidance='ARH')
        add('air_gun','20/30mm固定翼机炮',91538)
        add('harm','反辐射导弹',91700,guidance='ANTI_RADIATION',fire_and_forget=True,radar=False)
        for country,label in [('CHI','YJ-83/改进反舰弹'),('US','AGM-84空射Harpoon')]:
            add(country+'_asm',label,89612,accuracy=55,moving_accuracy=55,guidance='RADAR',fire_and_forget=True,radar=True)
        add('asm_modern','新一代雷达反舰导弹',89612,ship_max_m=10500,accuracy=60,moving_accuracy=60,guidance='RADAR',radar=True,fire_and_forget=True)
        add('lrasm','AGM-158C LRASM方案',89612,ship_max_m=10500,accuracy=65,moving_accuracy=65,guidance='PASSIVE_IIR',radar=False,fire_and_forget=True)
        add('nsm','NSM反舰弹（被动成像方案）',89612,ship_max_m=8750,accuracy=60,moving_accuracy=60,guidance='PASSIVE_IIR',radar=False,fire_and_forget=True)
        add('naval_gun','76/127/130mm舰炮',89611,physical=5,ground_max_m=5250,ship_max_m=5250)
        add('naval_sam','舰载远程防空弹',89633,physical=14,air_max_m=6300,helo_max_m=4550,radar=True,guidance='RADAR')
        add('ciws','近防炮CIWS',89614)
        add('bomb','通用航弹',91867,physical=15,accuracy=45,moving_accuracy=45,guidance='UNGUIDED',fire_and_forget=False)
        add('pgm','精确制导航弹',91867,physical=20,accuracy=65,moving_accuracy=65,guidance='LASER/GPS',fire_and_forget=True)
        add('cruise','常规巡航对地弹',91867,physical=25,ground_max_m=7000,ship_max_m=0,accuracy=70,moving_accuracy=70,guidance='GPS/TERMINAL',shots_per_salvo=1,display_rounds=1,shot_interval_s=2,salvo_interval_s=12,fire_and_forget=True)
        add('hypersonic','常规高超音速打击载荷',91867,physical=30,ground_min_m=3500,ground_max_m=10500,ship_max_m=0,accuracy=75,moving_accuracy=0,initial_speed_raw=550000,shots_per_salvo=1,display_rounds=1,shot_interval_s=30,salvo_interval_s=30,guidance='INERTIAL/TERMINAL',fire_and_forget=True,aim_s=8)
        spg=self.template_ammo('M284',85293); mortar=self.template_ammo('M121',85293)
        add('spg','155/152mm自行榴弹炮',spg,arme_code=3,ap_rung=None,physical=7,ground_min_m=350,ground_max_m=24500,ship_max_m=0,indirect=True,accuracy=None,moving_accuracy=None,dispersion_min_m=140,dispersion_max_m=245,aim_s=10,shots_per_salvo=3,display_rounds=3,shot_interval_s=6,salvo_interval_s=18)
        add('mortar','120mm自行迫击炮',mortar,arme_code=3,ap_rung=None,physical=5,ground_min_m=350,ground_max_m=7700,ship_max_m=0,indirect=True,accuracy=None,moving_accuracy=None,dispersion_min_m=105,dispersion_max_m=175,aim_s=5,shots_per_salvo=3,display_rounds=3,shot_interval_s=3,salvo_interval_s=8)
        add('mlrs','制导/常规火箭弹',self.template_ammo('M26',85293),arme_code=3,ap_rung=None,physical=8,ground_min_m=3500,ground_max_m=28000,helo_max_m=0,air_max_m=0,ship_max_m=0,indirect=True,accuracy=None,moving_accuracy=None,aim_s=12,shots_per_salvo=6,display_rounds=6,shot_interval_s=0.5,salvo_interval_s=60,dispersion_min_m=175,dispersion_max_m=350)
        add('illum','照明/压制弹',mortar,arme_code=3,ap_rung=None,physical=0,suppression=400,ground_max_m=7700,ship_max_m=0,indirect=True,accuracy=None,moving_accuracy=None)
        add('tools','清障工具',85293,physical=0,suppression=0,arme_code=3,ap_rung=None,ground_max_m=25,ship_max_m=0,helo_max_m=0,air_max_m=0,accuracy=100,moving_accuracy=0,aim_s=1)
        add('fpv_he','FPV HE5（当前机制尺度）',85293,arme_code=3,ap_rung=None,physical=5,ground_max_m=750,helo_max_m=750,ship_max_m=0,accuracy=50,moving_accuracy=50,aim_s=0,attack_profile='collision',shots_per_salvo=1,display_rounds=1)
        add('fpv_heat','FPV HEAT10顶甲（当前机制尺度）',89986,arme_code=44,ap_rung=10,physical=1,ground_max_m=750,helo_max_m=750,ship_max_m=0,accuracy=50,moving_accuracy=50,attack_profile='top',aim_s=0,shots_per_salvo=1,display_rounds=1)
        add('loiter','巡飞反装甲载荷',89986,arme_code=58,ap_rung=24,physical=1,ground_max_m=3500,accuracy=65,moving_accuracy=65,attack_profile='top',guidance='EO_LINK',fire_and_forget=True)
        # 轻武器最后落值：复制原版类别尺度，不提高穿甲能力。
        rifle=self.template_ammo('M16',81730)
        add('US_rifle','M4/M27步枪组（原版尺度）',rifle,caliber='5.56mm',damage_type='SMALL_ARMS',arme_code=1,ap_rung=None,physical=1,ground_max_m=525,ship_max_m=0,helo_max_m=0,air_max_m=0)
        add('CHI_rifle','QBZ-191/95步枪组（原版尺度）',rifle,caliber='5.8mm',damage_type='SMALL_ARMS',arme_code=1,ap_rung=None,physical=1,ground_max_m=525,ship_max_m=0,helo_max_m=0,air_max_m=0)
        add('sniper','精确射手步枪（原版尺度）',rifle,caliber='7.62mm',damage_type='SMALL_ARMS',arme_code=1,ap_rung=None,physical=1,ground_max_m=1050,ship_max_m=0,helo_max_m=0,air_max_m=0,accuracy=95,moving_accuracy=0,shots_per_salvo=1,display_rounds=1,shot_interval_s=1,salvo_interval_s=4)

    def donor(self,u):
        c=u['class']; n=u['name']; country=u['country']; d=u['domain']
        if n=='M1A2':return 19391
        if n=='AH-64D':return 20316
        if n.startswith('F-16C'):return 20635
        mapping={'MBT':19391,'LT':19477,'IFV':19405,'APC':19353,'ATGM_VEH':19486,
          'FIRE_SUPPORT':19244,'SCOUT_VEH':19358,'UGV':19353,'SPG':19330,'MLRS':19399,
          'MORTAR':20189,'HEAVY_MISSILE_TEL':19399,'SAM_LR':19664,'SAM_MR':19461,
          'SHORAD':19319,'SPAAG':18635,'HEL_ATK':20316,'HEL_TRN':20533,'CSAR_HEL':20533,
          'HEL_MARITIME':20508,'FIGHTER':20635,'MULTIROLE':20635,'ATTACKER':20638,
          'BOMBER':20613,'UCAV':20638,'UAV_ISR':20613,'UAV_SMALL':20613,'FPV':20551,
          'LOITERING':20613,'AWACS':20613,'EW_AIR':20596,'ISR_AIR':20613,
          'SOF_TRANSPORT':20613,'MARITIME_PATROL':20613,'CRUISER':20268,
          'DESTROYER':20268,'FRIGATE':20275,'CORVETTE':20275,'USV':20275,'LANDING':20275,
          'COMMAND':19307,'SUPPLY':19075,'INFANTRY':20107,'INF_AT':20108,'INF_AA':19239,'INF_SUPPORT':18731,
          'EW_GROUND':19358,'FIREFIGHTER':20613}
        if c.startswith('INF') and country=='CHI':return {'INFANTRY':18880,'INF_AT':18894,'INF_AA':18888,'INF_SUPPORT':18892}[c]
        if c=='SUPPLY' and d=='heli':return 20360
        return mapping[c]

    def platform(self,u):
        c,n,d=u['class'],u['name'],u['domain']; donor=self.donor(u)
        f=self.retail.unit(donor); f['prototype']=u['prototype']
        if u['id']=='CHI_a9f3e16306':
            f['ground_vision_m']=7000
        f.update({'year':2030 if u['prototype'] else 2020,'training':'regular',
                  'size_class':'medium','speed_unit':'kt' if d=='sea' else 'km/h',
                  'command':c=='COMMAND' or c in ('CRUISER','DESTROYER','FRIGATE'),
                  'amphibious':any(x in n for x in ('ZBD-05','ZTD-05','AAV','ACV-','ZBL-09')),'hardpoint_capacity':None,
                  'agility':'N/A','turn_radius_m':None})
        exact=n in ('M1A2','AH-64D')
        if d=='ground':
            f.update(hp=10,armor_front=2,armor_sides=1,armor_rear=1,armor_top=1,speed=65,combat_speed=65,road_speed=150,fuel=500,endurance_s=600,autonomy_km=600,optics=80,air_optics=40,sea_optics=60,stealth=1,transport_capacity=0,supply_capacity=0)
            if c=='MBT':
                top=any(x in n for x in ('ZTZ-100','AbramsX','M1E3'))
                new=any(x in n for x in ('99B','99A','SEPv3'))
                front=25 if top else (24 if new else 22)
                f.update(armor_front=front,armor_sides=12 if top else 10,armor_rear=6,armor_top=4,road_speed=110,fuel=1500,optics=120)
            elif c=='LT':f.update(armor_front=8,armor_sides=4,armor_rear=2,armor_top=2,road_speed=110)
            elif c=='IFV':f.update(armor_front=7,armor_sides=4,armor_rear=2,armor_top=2,transport_capacity=8,road_speed=110 if not any(x in n for x in ('Stryker','ZBL')) else 150)
            elif c=='APC':f.update(armor_front=3,armor_sides=2,armor_rear=1,armor_top=1,transport_capacity=10)
            elif c in ('SHORAD','SPAAG'):f.update(armor_front=3,armor_sides=1,armor_rear=1,armor_top=1,air_optics=250)
            elif c.startswith('SAM'):f.update(armor_front=0,armor_sides=0,armor_rear=0,armor_top=0,air_optics=300 if c=='SAM_LR' else 250)
            elif c=='SCOUT_VEH':f.update(optics=220,stealth=2.5)
            elif c in ('SPG','MORTAR'):f.update(road_speed=110)
            elif c=='SUPPLY':f.update(armor_front=0,armor_sides=0,armor_rear=0,armor_top=0,supply_capacity=2400 if '重型' in n or 'HEMTT' in n else 1200)
            if c.startswith('INF') or (c=='COMMAND' and ('组' in n)):
                f.update(hp=10 if c=='INFANTRY' else 5,squad_size=10 if c=='INFANTRY' else 5,speed=20,combat_speed=20,road_speed=None,fuel=None,endurance_s=None,autonomy_km=None,armor_front=0,armor_sides=0,armor_rear=0,armor_top=0,stealth=2.5,optics=120,size_class='very_small')
                if c in ('INF_AT','INF_AA'):f.update(hp=2,squad_size=2,speed=15,combat_speed=15)
                if any(x in n for x in ('侦察','特战','海豹','贝雷','三角洲')):f.update(optics=220,stealth=3,training='elite')
            if 'VN20' in n:f.update(armor_front=20,armor_sides=10,armor_rear=6,armor_top=4)
            if 'FOB' in n:f.update(speed=0,combat_speed=0,road_speed=None,fuel=None,endurance_s=None,autonomy_km=None,supply_capacity=16000)
        elif d=='heli':
            f.update(hp=8,armor_front=1,armor_sides=1,armor_rear=0,armor_top=0,speed=280,combat_speed=280,road_speed=None,fuel=1000,endurance_s=480,autonomy_km=500,optics=120,air_optics=170,sea_optics=120,stealth=1,ecm=0,transport_capacity=12 if c!='HEL_ATK' else 0,hardpoint_capacity=8)
            if any(x in n for x in ('AH-6','MH-6','UH-72')):f.update(hp=6,armor_front=0,armor_sides=0,hardpoint_capacity=6,transport_capacity=6 if c!='HEL_ATK' else 0)
            if any(x in n for x in ('CH-47','MH-47','CH-53','Z-8L')):f.update(hp=10,transport_capacity=24)
            if any(x in n for x in ('V-22','CV-22')):f.update(speed=350,combat_speed=350,transport_capacity=20)
            if c=='HEL_MARITIME':f.update(sea_optics=220,transport_capacity=0)
        elif d=='air':
            sixth=any(x in n for x in ('J-36','J-XDS','F-47'))
            heavy=any(x in n for x in ('J-20','J-11','J-16','J-15','Su-35','F-22','F-15','F/A-18','EA-18'))
            medium=any(x in n for x in ('F-16','F-35','J-10','J-35'))
            hp,armor,kind=(12,3,'sixth') if sixth else (10,2,'heavy') if heavy else (8,1,'medium') if medium else (6,0,'light')
            if c in ('AWACS','EW_AIR','ISR_AIR','SOF_TRANSPORT','MARITIME_PATROL') and not heavy:hp,armor,kind=15,1,'large_support'
            if c=='BOMBER':hp,armor,kind=15,1,'bomber'
            if n=='AC-130J':hp,armor,kind=15,1,'large_support'
            if n=='A-10C':hp,armor,kind=10,2,'armored_attacker'
            if c in ('UCAV','UAV_ISR'):hp,armor,kind=8,0,'large_uav'
            if c in ('UAV_SMALL','LOITERING'):hp,armor,kind=1,0,'small_uav'
            if c=='FPV':hp,armor,kind=1,0,'fpv'
            f.update(hp=hp,**{f'armor_{side}':armor for side in ('front','sides','rear','top')},
                     speed=1000 if c in ('FIGHTER','MULTIROLE') else 750,combat_speed=1000 if c in ('FIGHTER','MULTIROLE') else 750,road_speed=None,
                     fuel=5000,endurance_s=180,autonomy_km=None,optics=40,air_optics=900 if sixth or c=='AWACS' else 450 if c in ('FIGHTER','MULTIROLE','EW_AIR') else 300,
                     sea_optics=80,stealth=3 if sixth or any(x in n for x in ('J-20','F-22')) else 2.5 if 'F-35' in n or 'J-35' in n else 1,
                     ecm=65 if sixth else 60 if 'J-20' in n or 'F-22' in n else 50 if 'F-35' in n or 'J-35' in n else 40,
                     hardpoint_capacity=10 if heavy or sixth else 8,aircraft_weight_class=kind,size_class='large' if heavy or sixth else 'medium')
            f.update(agility='Exceptional' if sixth else 'Very Good' if c in ('FIGHTER','MULTIROLE') else 'Good',turn_radius_m=250 if sixth else 350 if c in ('FIGHTER','MULTIROLE') else 800)
            if c=='AWACS':f.update(speed=750,combat_speed=750,ecm=20,endurance_s=300,hardpoint_capacity=0)
            if c in ('UAV_ISR','ISR_AIR','MARITIME_PATROL'):f.update(optics=220,sea_optics=220,endurance_s=300)
            if c=='UCAV':f.update(speed=450,combat_speed=450,endurance_s=300)
            if 'GJ-11' in n or n.startswith(('YFQ-','XQ-')):f.update(stealth=2.5,ecm=50)
            if 'F-15SE' in n:f.update(stealth=2,ecm=55)
            if c in ('UAV_SMALL','LOITERING','FPV'):f.update(speed=200,combat_speed=200,fuel=1,endurance_s=1800,optics=170,air_optics=170,stealth=2.5,ecm=0,size_class='very_small',hardpoint_capacity=1)
        else:
            f.update(hp=250 if c in ('CRUISER','DESTROYER') else 175 if c=='FRIGATE' else 50 if c=='CORVETTE' else 20,
                     armor_front=4,armor_sides=2,armor_rear=4,armor_top=0,speed=30,combat_speed=30,road_speed=None,fuel=None,endurance_s=None,autonomy_km=None,optics=120,air_optics=250,sea_optics=220,stealth=0.1,ecm=40,hardpoint_capacity=None)
        if exact:
            original=self.retail.unit(donor)
            for key in ('year','hp','armor_front','armor_sides','armor_rear','armor_top','speed','road_speed','combat_speed','fuel','endurance_s','optics','air_optics','sea_optics','stealth','ecm'):f[key]=original[key]
        if n.startswith('F-16C'):
            original=self.retail.unit(20635)
            for key in ('speed','combat_speed','fuel','endurance_s','air_optics','stealth','ecm'):f[key]=original[key]
            f['year']=original['year']
        if n=='Patriot PAC-2':
            original=self.retail.unit(19664)
            for key in ('hp','armor_front','armor_sides','armor_rear','armor_top','speed','road_speed','fuel','endurance_s','air_optics'):f[key]=original[key]
        return {'id':u['id'],'name':n,'country':u['country'],'branch':u['branch'],'class':c,'domain':d,
                'planning_roster':u['planning_roster'],'prototype':u['prototype'],'fields':f,'retail_unit_id':donor,
                'retail_name':self.retail.units[donor]['name_en'],'status':'initial_design',
                'notes':['所有新增数值为游戏初步方案，非现实性能或已完成实战平衡。',
                         '模板来源标记可追溯；并非所有继承项均已逐型校准。'],
                'abilities':[], 'loadouts':[]}

    def attach(self,p):
        c,n,k,d=p['class'],p['name'],p['country'],p['domain']; b=self.b
        def option(label,slots,magazines=None):
            load={'id':identifier('L',p['id']+label),'name':label,'slots':[],'magazines':{},'status':'initial_design'}
            for i,(weapon,rounds,pool) in enumerate(slots):
                key=b[weapon]; mag=pool or f'm{i}'
                if mag in load['magazines'] and load['magazines'][mag]!=rounds:raise ValueError('共享库存冲突')
                load['magazines'][mag]=rounds
                load['slots'].append({'id':f's{i}','weapon_id':key,'magazine':mag,'fire_on_move':self.weapons[key]['fields']['moving_accuracy'] not in (None,0),'hardpoint_cost':0 if weapon in ('air_gun','vulcan') else 1,'overrides':{}})
            p['loadouts'].append(load)
        def abil(key,**params):p['abilities'].append({'mechanism_id':key,'enabled':True,'overrides':params,'status':'draft_attachment'})
        if d=='ground':abil('smoke_land')
        elif d=='heli':abil('smoke_heli')
        elif d=='sea':abil('smoke_naval')
        if c=='EW_GROUND':option('电子对抗/自卫',[('coax',1000,None)]);abil('ground_ew')
        elif c=='FIREFIGHTER':option('灭火投放',[('fire_bomb',8,None)]);abil('firefighter')
        elif c=='MBT':
            gun='m256_ap' if n=='M1A2' or n in ('M1A1 SA','M1A2 SEPv2') else k+'_gun_top' if any(x in n for x in ('ZTZ-100','AbramsX','M1E3')) else k+'_gun_modern'
            option('主炮/高爆共享弹仓',[(gun,30 if n=='M1A2' else 40,'gun'),('m256_he' if n=='M1A2' else k+'_gun_he',30 if n=='M1A2' else 40,'gun'),('m2',900,'hmg'),('coax',4400,'coax')])
        elif c=='LT':option('突击炮', [('light_ap',38,'gun'),(k+'_gun_he',38,'gun'),('m2',600,None)])
        elif c=='IFV':
            option('步战武装',[('autocannon_ap',500,'cannon'),('autocannon_he',500,'cannon'),(k+'_atgm',4,None),('coax',2000,None)])
            if p['id']=='CHI_155fc60704':
                zbd04a_gun(p['loadouts'][0],b)
        elif c in ('APC','SCOUT_VEH','UGV'):option('自卫/支援',[('m2',600,None),('coax',2000,None)])
        elif c=='FIRE_SUPPORT':option('火力支援',[('autocannon_he',600,None),('agl',240,None)])
        elif c=='ATGM_VEH':option('反坦克',[(k+'_top_ground' if any(x in n for x in ('猛士','JLTV')) else k+'_atgm',8,None),('coax',1000,None)])
        elif c=='SAM_LR':option('远程防空',[('patriot' if n=='Patriot PAC-2' else 'sam_top',4 if n=='Patriot PAC-2' else 8 if 'PAC-3 MSE' not in n else 12,None)])
        elif c=='SAM_MR':option('中程防空',[('sam_mid',12,None)])
        elif c in ('SHORAD','SPAAG'):
            slots=[('sam_short',8,None)]
            if c=='SPAAG' or any(x in n for x in ('625','Stout','M-SHORAD','PGZ-04')):slots.append(('aa_gun',1200,None))
            option('伴随防空',slots)
        elif c=='SPG':option('榴弹炮',[('spg',48,None),('m2',600,None)])
        elif c=='MORTAR':
            option('迫击炮/照明弹',[('mortar',60,'mortar'),('illum',12,'illum'),('coax',1000,None)]);abil('illumination')
        elif c=='MLRS':
            if n=='NMESIS':option('岸基反舰',[('nsm',2,None)])
            else:
                option('火箭弹',[('mlrs',12 if '270' in n else 6,None)])
                if any(x in n for x in ('HIMARS','270','PHL-16')):option('战术弹道/精确打击',[('cruise',2,None)])
        elif c=='HEAVY_MISSILE_TEL':option('常规重型打击',[('hypersonic' if any(x in n for x in ('DF-17','CJ-1000','Dark Eagle')) else 'cruise',2 if 'Typhon' not in n else 4,None)])
        elif c.startswith('INF'):
            slots=[(k+'_rifle',2400,None)]
            if c=='INFANTRY':slots += [('coax',1000,None),('light_at',4,None)]
            if c=='INF_AT':slots += [('light_at' if 'AT4' in n or '轻型' in n else k+'_atgm' if 'TOW' in n or '重型' in n else k+'_top_ground',4,None)]
            if c=='INF_AA':slots += [('manpads',6,None)]
            if c=='INF_SUPPORT' and '工兵' not in n:slots += [('agl' if '榴弹' in n or 'Mk19' in n else 'm2' if '重机枪' in n or 'M2重' in n else 'sniper' if '精确' in n else 'coax',600,None)]
            if '工兵' in n:slots += [('tools',5000,None)];abil('engineer')
            if any(x in n for x in ('侦察','海豹','特战','FPV')):abil('fpv',carried=5,actor_role='operator')
            option('班组武装（轻武器沿用原版尺度）',slots)
        elif c=='COMMAND':option('指挥自卫',[(k+'_rifle' if '组' in n else 'coax',600,None)])
        elif c=='SUPPLY':option('补给/无武装',[])
        elif c=='HEL_ATK':
            if n=='AH-64D':slots=[('m230_ap',1200,'cannon'),('m230_he',1200,'cannon'),('hellfire',8,None)]
            elif any(x in n for x in ('AH-6','DAP')):slots=[('autocannon_he',1200,None),('rocket_air',38,None)]
            else:slots=[('m230_ap',1200,'cannon'),('m230_he',1200,'cannon'),(k+'_helo_atgm',8,None),('rocket_air',38,None)]
            option('反装甲/火力支援',slots)
            # 同一载机替代套装，不叠加使用；直升机ATGM保持3150m上限。
            if n!='AH-64D':option('反装甲专用',[(k+'_helo_atgm',16,None),('m230_he',600,None)])
        elif c in ('HEL_TRN','CSAR_HEL'):option('运输/搜救自卫',[('coax',2000,None)])
        elif c=='HEL_MARITIME':option('海上巡逻（反潜机制待定）',[('coax',1000,None),(k+'_asm',2,None)])
        elif c in ('FIGHTER','MULTIROLE') or c=='EW_AIR' and any(x in n for x in ('J-16','J-15','EA-18')):
            sixth=any(x in n for x in ('J-36','J-XDS','F-47'))
            gun=[] if any(x in n for x in ('J-20','J-36','J-XDS','EA-18')) else [('vulcan' if k=='US' else 'air_gun',564,None)]
            wvr='aim9m' if n.startswith('F-16C') else k+'_wvr'; bvr='aim120a' if n.startswith('F-16C') else k+'_six_bvr' if sixth else k+'_bvr'
            option('制空',gun+[(bvr,6 if sixth else 4,None),(wvr,2,None)])
            if c!='EW_AIR':
                option('直攻反坦克',gun+[(k+'_top_air',4,None),(wvr,2,None)])
                option('精确对地',gun+[('pgm',4,None),(wvr,2,None)])
            if c=='EW_AIR' or n.startswith('F-16C'):
                option('反辐射/电子战',gun+[('harm',2,None),(wvr,2,None)])
            if p['branch']=='NAV':option('反舰',gun+[(k+'_asm',2,None),(wvr,2,None)])
        elif c=='ATTACKER':
            if n=='AC-130J':option('特战炮艇',[('autocannon_he',3000,None),('light_ap',80,None),('spg',40,None)])
            else:option('对地支援',[('air_gun',1200,None),(k+'_top_air',4,None),('bomb',4,None)])
        elif c=='BOMBER':
            option('常规航弹',[('bomb',24,None)])
            option('防区外常规打击',[('cruise',8,None)])
        elif c=='UCAV':
            if n.startswith(('YFQ','XQ-')):option('协同制空',[(k+'_bvr',4,None)])
            else:
                option('察打直攻',[(k+'_top_air',4,None)])
                option('精确投弹',[('pgm',2,None)])
        elif c in ('AWACS','EW_AIR','ISR_AIR','UAV_ISR','UAV_SMALL','SOF_TRANSPORT','MARITIME_PATROL'):
            option('专用支援/侦察（不虚构攻击武器）',[])
        elif c=='FPV':
            option('软目标HE5',[('fpv_he',1,None)])
            option('硬目标HEAT10顶甲',[('fpv_heat',1,None)]);abil('fpv',actor_role='controlled_drone',can_launch=False)
        elif c=='LOITERING':option('巡飞反装甲',[('loiter',1,None)])
        elif d=='sea':
            if c=='LANDING':option('登陆/自卫',[('m2',1200,None)]);p['fields']['transport_capacity']=24
            elif c=='USV':option('无人艇支援',[('autocannon_he',1000,None)])
            elif any(s in n for s in ('Mark VI','Riverine')):option('巡逻艇近岸武装',[('autocannon_he',1200,None),('m2',1800,None)])
            else:
                slots=[('naval_gun',240,None),('asm_modern' if k=='CHI' else 'nsm' if 'LCS' in n else 'harpoon',8,None),('ciws',3000,None)]
                if c in ('DESTROYER','CRUISER','FRIGATE'):slots.append(('naval_sam',48 if c=='DESTROYER' else 24,None))
                option('综合防空/反舰',slots)
        else:raise ValueError((n,c,d))
        if c=='AWACS':abil('awacs')
        if c=='EW_AIR':abil('air_ew',strength=1.8 if p['branch']=='NAV' else 2)
        # 库存和挂点成本分开；一栏多枚导弹不等于每枚占一个新的固定挂点。
        for load in p['loadouts']:
            for slot in load['slots']:
                weapon=self.weapons[slot['weapon_id']]
                slot['hardpoint_cost']=0 if weapon['id'] in {b['air_gun'],b['vulcan']} else (min(load['magazines'][slot['magazine']],4) if d=='air' and c in ('FIGHTER','MULTIROLE','UCAV') else 0)
        return p

    def name_payloads(self,unit):
        """将共享的数值族绑定到具体平台武器名；全部仍是可追溯的初稿。"""
        country,n,c=unit['country'],unit.get('base_name',unit['name']),unit['class']; chinese=country=='CHI'
        inverse={v:k for k,v in self.b.items()}
        for load in unit['loadouts']:
            for slot in load['slots']:
                base=self.weapons[slot['weapon_id']]; key=inverse.get(base['id'],'')
                name=None
                if key.startswith(country+'_gun_'):
                    guns={'CHI':'ZPT-98 125mm','US':'M256A1 120mm','URSS':'2A46/2A82 125mm','EUR':'Rh120/L30/CN120 120mm','JKR':'K2/Type10 120mm','NK':'115/125mm坦克炮'}
                    name=guns[country]+(' AP' if key.endswith(('modern','top')) else ' HE')
                    if 'ZTZ-100' in n:name='ZTZ-100 105mm高压主炮（设计口径待核）'+(' AP' if key.endswith(('modern','top')) else ' HE')
                elif key in ('autocannon_ap','autocannon_he') and c=='IFV':
                    name=('ZBD/ZBL 30mm' if chinese else 'M242 25mm' if 'M2' in n or 'M3' in n else 'XM813 30mm')+(' AP' if key.endswith('_ap') else ' HE')
                    if country in ('URSS','EUR','JKR','NK'):
                        cannon={'URSS':'2A42/2A72 30mm','EUR':'MK30/CT40/Bushmaster任务炮','JKR':'K40/35mm任务炮','NK':'73/30mm任务炮'}[country]
                        name=n+' '+cannon+(' AP' if key.endswith('_ap') else ' HE')
                elif key in ('sam_top','sam_mid','sam_short','aa_gun','naval_sam','naval_gun','spg','mortar','mlrs'):
                    suffix={'sam_top':'远程拦截弹','sam_mid':'中程拦截弹','sam_short':'近程拦截弹','aa_gun':'高炮','naval_sam':'HHQ-9B/16方案' if chinese else 'SM-2/6方案','naval_gun':'舰炮','spg':'自行炮榴弹','mortar':'迫击炮榴弹','mlrs':'火箭弹'}[key]
                    if country not in ('CHI','US') and key=='naval_sam':suffix={'URSS':'舰载雷达防空弹','EUR':'Aster/CAMM/ESSM任务方案','JKR':'SM-2/K-SAAM任务方案','NK':'舰载防空任务方案'}[country]
                    name=n+' '+suffix
                elif key in ('CHI_atgm','US_atgm'):
                    name='HJ-10' if chinese and 'AFT-10' in n else 'HJ-9' if chinese else 'TOW-2A（直攻方案）'
                elif key=='CHI_helo_atgm':name='AKD-10改进弹（设计方案）'
                elif key=='US_helo_atgm':name='AGM-179 JAGM（直升机方案）'
                elif key=='CHI_asm':name='YJ-83K（空射反舰方案）'
                elif key=='asm_modern':name='YJ-18/YJ-83（舰载方案）'
                elif key=='hypersonic':name=n.split('重型发射车')[0]+' 常规打击弹'
                elif key=='cruise':name={'CHI':'CJ巡航弹','US':'Tomahawk/PrSM任务方案','URSS':'Kalibr/Kh-101任务方案','EUR':'Storm Shadow/Taurus任务方案','JKR':'Type12/Hyunmoo任务方案','NK':'Hwasal常规任务方案'}[country]+' / '+n
                elif key=='air_gun' and chinese:name='23/30mm固定翼机炮（设计口径待核）'
                elif key=='m2' and chinese:name='QJC-89/12.7mm机枪（原版尺度）'
                elif key=='coax' and chinese:name='7.62mm并列/通用机枪（原版尺度）'
                elif key=='manpads':name={'CHI':'HN-6/FN-6便携防空方案','US':'FIM-92 Stinger方案','URSS':'Igla-S/Verba方案','EUR':'Stinger/Mistral任务方案','JKR':'Type91/Chiron任务方案','NK':'HT-16PGJ/Igla方案'}[country]
                elif key=='harm':name={'CHI':'YJ-91/反辐射方案','US':'AGM-88 HARM/AARGM方案','URSS':'Kh-31P反辐射方案','EUR':'AGM-88/反辐射任务方案','JKR':'AGM-88任务方案','NK':'反辐射任务（备选适配）'}[country]
                if name:
                    f=copy.deepcopy(base['fields'])
                    if country=='NK' and key in ('sam_top','sam_mid','naval_sam'):f.update(physical=10,accuracy=55)
                    if country=='NK' and key in ('spg','mlrs'):f.update(dispersion_min_m=f['dispersion_min_m']*1.25,dispersion_max_m=f['dispersion_max_m']*1.25)
                    import re
                    caliber=re.search(r'(\d+(?:\.\d+)?)mm',name)
                    if caliber:f['caliber']=caliber.group(1)+'mm'
                    new=copy.deepcopy(base);new['name']=name;new['fields']=f;new['id']=identifier('W',name+json.dumps(f,sort_keys=True,ensure_ascii=False));new['status']='design_estimate'
                    new['notes']='按平台绑定的初步武器方案；数值族为原版锚定设计，具体制式/整合关系待逐项审订。'
                    self.weapons[new['id']]=new;slot['weapon_id']=new['id']
        return unit

    def build(self):
        self.weapon_bank()
        extend_bank(self)
        area_effects.register_bank(self)
        mechanism_list=mechanics();mi={m['id']:m for m in mechanism_list}
        units=[self.name_payloads(enrich(area_effects.attach_options(self.attach(tune_platform(self.platform(u))),self),self.weapons,mi,self.b)) for u in self.catalog['units']]
        return {'schema':1,'scope':COUNTRIES,'anchor_year':2030,'purchase_points_designed':False,
                'injection_authorized':False,'revision_note':'原版锚点+桌面公式交叉核对；初稿未进行实战验证',
                'units':units,'weapons':list(self.weapons.values()),'mechanisms':mechanism_list,
                'anchors':self.anchors,'formulas':{'damage_source':'references/retail.json#damage_matrix',
                 'retail_priority':True,'top_tank_front':25,'top_tank_hp':10,'top_ground_atgm_front_ap':30,
                 'top_ground_atgm_front_physical':1.5,'top_ground_atgm_top_physical':0.35,
                 'top_sam_he':14,'heavy_jet_hp':10,'heavy_jet_armor':2,
                 'medium_jet_hp':8,'medium_jet_armor':1,'light_jet_hp':6,'light_jet_armor':0,
                 'sixth_jet_hp':12,'sixth_jet_armor':3}}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--replace',action='store_true');parser.add_argument('--extend',action='store_true',help='保留已有编辑并补齐六国与新机制');parser.add_argument('--preserve-countries',nargs='+',choices=COUNTRIES,default=COUNTRIES);args=parser.parse_args()
    target=ROOT/'data/brainstorm.json'
    if target.exists() and not (args.replace or args.extend):raise SystemExit('草案已存在；编辑请用brainstorm。明确重建时加--replace。')
    previous=json.loads(target.read_text(encoding='utf-8')) if target.exists() and args.extend else None
    if previous:
        import time
        backup=ROOT/'.local/saves';backup.mkdir(parents=True,exist_ok=True)
        (backup/(str(time.time_ns())+'-before-six-nations.json')).write_bytes(target.read_bytes())
    designer=Designer();removed=prepare_catalog(designer.catalog)
    data=designer.build()
    if previous:
        old={u['id']:u for u in previous['units'] if u['country'] in args.preserve_countries};wi={w['id']:w for w in data['weapons']}
        old_weapon_ids={s['weapon_id'] for u in old.values() for l in u['loadouts'] for s in l['slots']}
        defaults={k:v for k,v in data['weapons'][0]['fields'].items() if k.startswith('datalink_')}
        for w in previous['weapons']:
            if w['id'] not in old_weapon_ids:continue
            w=copy.deepcopy(w);w['fields']={**defaults,**w['fields']};wi.setdefault(w['id'],w)
        mi={m['id']:m for m in data['mechanisms']}
        for m in previous['mechanisms']:
            if m['id'] in mi:mi[m['id']]['parameters'].update(m['parameters'])
        for u in data['units']:
            if u['id'] not in old:continue
            before=copy.deepcopy(old[u['id']]);u['fields'].update(before['fields'])
            if before.get('infantry_role'):
                # 改编班组已有完整套装。按旧名称合并会重复添加同 ID 的通用武装，
                # 还会把侦察 FPV 改回打击型、给蛙人补回已移除的 FPV。
                u.update(before)
                designer.retail.used_units.add(u['retail_unit_id'])
                continue
            new_loads=[l for l in u['loadouts'] if l['name'] not in {l['name'] for l in before['loadouts']}]
            u['loadouts']=before['loadouts']+new_loads
            u['abilities']=before['abilities']+[a for a in u['abilities'] if a['mechanism_id'] not in {a['mechanism_id'] for a in before['abilities']}]
            u['base_name']=before.get('base_name',before['name'].removesuffix(' ⌖'));enrich(u,wi,mi)
        data['weapons']=list(wi.values())
    area_effects.complete(data,designer.retail)
    for u in data['units']:
        if u['domain']=='ground' and not u['fields']['squad_size'] and u['fields']['transport_capacity']:
            u['transport_squads']=1
    by_id={u['id']:u for u in data['units']}
    for row in designer.catalog['units']:
        u=by_id[row['id']]
        row['branch']=u['branch'];row['display_name']=u['name'];row['mechanism_tags']=u['tags']
        if 'original_branch' in u:row['original_branch']=u['original_branch']
    (ROOT/'data/catalog_2030.json').write_text(json.dumps(designer.catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    selection=ROOT/'data/selection_2030.json'
    history=json.loads(selection.read_text(encoding='utf-8')) if selection.exists() else {'excluded':[]}
    history['excluded']+=removed
    selection.write_text(json.dumps(history,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'references').mkdir(exist_ok=True)
    (ROOT/'references/retail.json').write_text(json.dumps(designer.retail.snapshot(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    target.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('draft:',len(data['units']),'platforms',len(data['weapons']),'weapons',sum(len(p['loadouts']) for p in data['units']),'loadouts',len(data['mechanisms']),'mechanisms')

if __name__=='__main__':main()
