"""六国2030筛选、数值族和机制挂接。"""
import copy
import hashlib
import json
import re

COUNTRIES=['CHI','US','URSS','EUR','JKR','NK']
NAMES=dict(zip(COUNTRIES,['中国','美国','俄罗斯','欧洲','日韩','朝鲜']))
RECON_ICON='⌖'
EXCLUDE={
 'URSS':['T-62M','T-55M','T-62MV（储备）','BTR-70','BTR-50（储备）','Mi-2','Ka-50','Mi-24P','Mi-24V','Mi-24VM','Mi-8MT','Mi-8MTV-2','BM-21-1','S-300PS','S-300V','Buk-M1','Tunguska','Shilka','Shturm-S','Konkurs BRDM-2','Sovremenniy','Tarantul'],
 'EUR':['Leopard 2A5（储备）','Leclerc S2（储备）','Ariete C1（过渡）','AMX-10RC（储备）','VAB（储备）','BMR-600（储备）','VAB Mephisto（储备）','AS90（储备）','Gepard（储备）','A129 Mangusta（过渡）','F/A-18C（芬兰储备）','Fuchs KWS-RMB电子战车'],
 'JKR':['Type 74（储备）','M48A5K（储备）','Type 75（储备）','AH-1S（储备）','AH-1S（韩国储备）','500MD TOW（储备）','I-Hawk（储备）','Abukuma（储备）'],
 'NK':['Type 62（储备）','BRDM-1（储备）','Mi-4（储备）','MiG-19/J-6（储备）','Q-5（状态/数量待核）','H-5/Il-28（退役/状态待核）'],
}

def prepare_catalog(catalog):
    removed=[]; kept=[]
    for u in catalog['units']:
        if u['name'] in EXCLUDE.get(u['country'],[]):
            removed.append(dict(country=u['country'],name=u['name'],reason='主动反无人机任务改用CG20+ sUAS' if u['name']=='Fuchs KWS-RMB电子战车' else '老旧、稀少或重复谱系，减少制作量'));continue
        # 专用侦察机与电子战机不是对地攻击挂载变体。
        if u['name']=='Su-24MR':u['class']='ISR_AIR'
        if u['name']=='Iskander-M':u['class']='HEAVY_MISSILE_TEL'
        if 'Tornado ECR' in u['name']:u['class']='EW_AIR'
        naval={'Ka-27','Ka-29','MiG-29K','Wildcat AH1','Merlin HC4','MUH-1 Marineon','F-35B（日本）'}
        if u['name'] in naval or u.get('naval_aviation'):
            u['branch']='NAV';u['naval_aviation']=True
        # 不把俄方在研载具等同于中美游戏性PPT例外。
        if u['country']=='URSS' and any(x in u['name'] for x in ('T-14','T-15','Kurganets','S-70','S-500')):
            u['planning_roster']=False;u['selection']='条件备选';u['reality_status']='2030有限成军候选'
        kept.append(u)
    catalog['units']=kept
    # 合并同一合并国家内仅运营方或生产/翻修来源不同的同型卡。
    merges=[('URSS',['BTR-82A','BTR-82AM'],'BTR-82A/AM'),
            ('EUR',['Archer（英国）','Archer（瑞典）'],'Archer（英瑞合并）'),
            ('EUR',['PzH 2000','意大利PzH 2000'],'PzH 2000（欧洲）'),
            ('EUR',['NASAMS（挪威）','NASAMS（芬兰）'],'NASAMS（北欧）'),
            ('JKR',['F-35A（日本）','F-35A（韩国）'],'F-35A（日韩）'),
            ('JKR',['RQ-4（日本）','RQ-4（韩国）'],'RQ-4（日韩）'),
            ('JKR',['Patriot PAC-3 MSE（日本）','Patriot PAC-3 MSE（韩国）'],'Patriot PAC-3 MSE（日韩）')]
    for country,aliases,name in merges:
        rows=[u for u in kept if u['country']==country and u['name'] in aliases]
        if len(rows)<2:continue
        head=rows[0];head['name']=name;head['aliases']=list(dict.fromkeys(head.get('aliases',[])+aliases));head['airframe_notes']='同型运营方合并，库存与可用量统一管理'
        for u in rows[1:]:
            kept.remove(u);removed.append(dict(country=country,name=u['name'],reason='同型合并为'+name))
    def add(country,name,cls,domain='ground',branch='SPECIAL',origin=None,source=None,conditional=False,role=False):
        if any(u['country']==country and u['name']==name for u in kept):return
        u=copy.deepcopy(next(u for u in kept if u['country']==country))
        u.update(id=country+'_'+hashlib.sha256(name.encode()).hexdigest()[:10],country=country,name=name,
                 **{'class':cls},domain=domain,branch=branch,origin=origin or NAMES[country],
                 planning_roster=not conditional,prototype=False,tags=[],selection='条件备选' if conditional else '主选候选',
                 reality_status='角色适配' if role else '2030候选',role_card=role,source='six_nations_revision',
                 source_refs=[source] if source else [],aliases=[],role_options=[],airframe_notes='',
                 naval_aviation=branch=='NAV',service='海军' if branch=='NAV' else '陆基',uav_group='')
        u['evidence']='编制与载荷按游戏角色设计' if role else '2030候选，数值按原版锚定'
        kept.append(u)
    for c,name in [('CHI','电子对抗车辆（型号待定）'),('US','TLS-BCT电子战车'),('URSS','Krasukha-4'),('EUR','Fuchs CG20+ sUAS电子战车'),('JKR','NEWS电子战系统车辆（日本）'),('NK','电子干扰车辆（型号待定）')]:add(c,name,'EW_GROUND',conditional=c=='NK')
    for c,name in [('CHI','AG600灭火任务型'),('US','C-130 MAFFS灭火任务型'),('URSS','Be-200灭火任务型'),('EUR','DHC-515灭火任务型（欧洲）'),('JKR','US-2灭火任务适配'),('NK','An-2灭火任务适配')]:add(c,name,'FIREFIGHTER','air',conditional=c=='NK',role=True)
    for c in COUNTRIES:add(c,NAMES[c]+'打击FPV操作组','INF_SUPPORT',role=True)
    for c,name,src in [
        ('URSS','A-50U',None),('EUR','E-7A Wedgetail（英国）','https://www.raf.mod.uk/aircraft/wedgetail/'),
        ('EUR','GlobalEye（瑞典）','https://www.saab.com/products/globaleye'),
        ('JKR','E-767（日本）','https://www.mod.go.jp/asdf/awcw/second/third/index8.html'),
        ('JKR','E-737 Peace Eye（韩国）',None),
        ('NK','Il-76预警改装机（能力待核）','https://www.iiss.org/online-analysis/military-balance/2024/09/north-korea-a-new-eye-in-the-sky/')]:add(c,name,'AWACS','air',source=src,conditional=c=='NK')
    for c,name,cls,branch in [('URSS','Il-22PP','EW_AIR','SPECIAL'),('EUR','Rafale F4电子战任务','EW_AIR','SPECIAL'),('JKR','EC-2电子战机（2030候选）','EW_AIR','SPECIAL'),('JKR','E-2D（日本）','AWACS','NAV')]:
        if name=='Rafale F4电子战任务':continue  # 同机体机载自卫系统不单独造卡。
        add(c,name,cls,'air',branch,conditional='EC-2' in name)
    for c,name,cls,branch in [('URSS','Orlan-10','UAV_SMALL','AIR'),('URSS','ZALA 421-16','UAV_SMALL','AIR'),('EUR','RQ-20 Puma（欧洲）','UAV_SMALL','AIR'),('JKR','RQ-11 Raven任务组（韩国）','UAV_SMALL','AIR'),('NK','小型固定翼侦察无人机（型号待定）','UAV_SMALL','AIR')]:add(c,name,cls,'air',branch,role=True)
    for c in ['URSS','EUR','JKR','NK']:
        add(c,NAMES[c]+'无线电FPV无人机','FPV','air','VHC',role=True)
        add(c,NAMES[c]+'巡飞反装甲弹','LOITERING','air','VHC',role=True)
    # 海军航空与SPECIAL交集：EW归特种，舰载预警保持海军。
    for u in kept:
        special=u['class'] in ('EW_GROUND','EW_AIR','FIREFIGHTER') or (u['class']=='AWACS' and u['branch']!='NAV') or ('工兵' in u['name']) or is_special_infantry(u)
        if special:u.setdefault('original_branch',u['branch']);u['branch']='SPECIAL'
        if u['name']=='Fuchs KWS-RMB电子战车':
            # KWS-RMB以雷达侦收为主；本轮主动反无人机角色改用CG20+。
            u['planning_roster']=False;u['selection']='侦收任务备选'
        sources={
          'Fuchs CG20+ sUAS电子战车':'https://www.bundeswehr.de/de/ausruestung-technik-bundeswehr/landsysteme-bundeswehr/transportpanzer-fuchs-cg20-suas',
          'NEWS电子战系统车辆（日本）':'https://www.mod.go.jp/j/press/wp/wp2026/html/n310204000.html',
          'EC-2电子战机（2030候选）':'https://www.mod.go.jp/j/press/wp/wp2026/html/ns004000.html',
          'GlobalEye（瑞典）':'https://www.saab.com/newsroom/stories/2024/october/globaleye-from-vision-to-operation'}
        if u['name'] in sources:u['source_refs']=[sources[u['name']]]
    catalog['purpose']='six_nation_platform_and_payload_design'
    return removed

def is_special_infantry(u):
    return u['class'].startswith('INF') and any(t in u.get('base_name',u['name']) for t in ('特战','特种','海豹','贝雷','三角洲','GRU','Spetsnaz','特殊作战','特殊任务','空降特战','渗透','狙击','游骑兵','FPV','轻步兵侦察'))

def extend_bank(designer):
    d=designer;b=d.b
    labels={
      'URSS':('125mm 2A46/2A82','Kornet/Khrizantema','Lancet车载攻顶任务','Kh-38直攻反坦克方案','Vikhr/Ataka','R-73M','R-77-1','Kh-35','AK-12/AK-74'),
      'EUR':('120mm Rh120/L30/CN120','MILAN/Spike LR','Javelin/Akeron MP攻顶方案','Brimstone直攻反坦克方案','PARS 3/Hellfire','IRIS-T/MICA IR','Meteor/MICA EM','Exocet/RBS15','HK416/L85/FAMAS'),
      'JKR':('120mm K2/Type10','Type 87/TOW','Type 01/Raybolt攻顶方案','AGM-65/Brimstone直攻方案','AGM-114','AAM-5/AIM-9X','AAM-4B/AIM-120','Type 17/SSM-700K','Type20/K2C1'),
      'NK':('115/125mm坦克炮','Bulsae-2/3','Bulsae-4攻顶方案','Kh-25直攻方案','9M114/反坦克弹','R-60/R-73','R-27R','Kumsong-3','Type88/Type58')}
    for c,v in labels.items():
        for key in ['gun_modern','gun_top','gun_he','atgm','top_ground','top_air','helo_atgm','wvr','bvr','six_bvr','asm','rifle']:
            src='US_'+key
            if src not in b:src='CHI_'+key
            f=copy.deepcopy(d.weapons[b[src]]['fields'])
            label=v[0]+' '+('HE' if key=='gun_he' else 'AP') if key.startswith('gun_') else v[{'atgm':1,'top_ground':2,'top_air':3,'helo_atgm':4,'wvr':5,'bvr':6,'six_bvr':6,'asm':7,'rifle':8}[key]]
            if key=='rifle':f['caliber']='5.45/7.62mm' if c in ('URSS','NK') else '5.56mm'
            if c=='NK':
                if key.startswith('gun_') and key!='gun_he':f.update(arme_code=27,ap_rung=23,ground_max_m=2275,ship_max_m=2275,accuracy=55,moving_accuracy=35)
                if key in ('top_ground','top_air'):f.update(arme_code=60,ap_rung=26,physical=1,top_physical=0.35,accuracy=60)
                if key=='atgm':f.update(arme_code=58,ap_rung=24,accuracy=55)
                if key=='bvr' or key=='six_bvr':f.update(physical=8,air_max_m=6300,accuracy=55,fire_and_forget=False,guidance='SARH')
                if key=='wvr':f.update(physical=6,air_max_m=3500,accuracy=55)
            b[c+'_'+key]=d.w(label,d.weapons[b[src]]['retail_ammo_id'],**f)
    # 源码可按弹药配置ballistic；各载荷独立登记上限。
    for key,mode in [('pgm','guided_bomb'),('cruise','cruise_missile')]:
        source=d.weapons[b[key]];f=copy.deepcopy(source['fields']);f.update(datalink_enabled=True,datalink_mode=mode,datalink_ballistic=key=='pgm')
        b[key+'_link']=d.w(source['name']+' / 双向数据链',source['retail_ammo_id'],**f)
    for c in COUNTRIES:
        source=d.weapons[b[c+'_top_air']];f=copy.deepcopy(source['fields']);f.update(datalink_enabled=True,datalink_mode='missile',datalink_ballistic=False)
        b[c+'_atgm_link']=d.w(source['name']+' / 双向数据链',source['retail_ammo_id'],**f)
        source=d.weapons[b[c+'_top_ground']];f=copy.deepcopy(source['fields']);f.update(datalink_enabled=True,datalink_mode='missile',datalink_ballistic=False)
        b[c+'_ground_link']=d.w(source['name']+' / 双向数据链',source['retail_ammo_id'],**f)
    source=d.weapons[b['bomb']];f=copy.deepcopy(source['fields']);f.update(physical=1,suppression=1)
    b['fire_bomb']=d.w('灭火载荷',source['retail_ammo_id'],**f)

def tune_platform(p):
    c,n,k=p['class'],p['name'],p['country'];f=p['fields']
    p['base_name']=n
    if k in ('URSS','EUR','JKR','NK'):
        if c=='MBT':
            modern=any(s in n for s in ('T-90M','T-80BVM','T-72B3','T-14','2A8','2A7','Challenger 3','Leclerc XLR','Strv 123','K2','Type 10','Chonma-2'))
            f['armor_front']=24 if modern and k in ('URSS','EUR') else 23 if modern and k=='JKR' else 20 if modern else 19 if k!='NK' else 15
            f['optics']=120 if modern else 80;f['armor_sides']=10 if modern else 7
            if k=='NK':f.update(speed=55,combat_speed=55,road_speed=90,armor_sides=8 if modern else 5,armor_top=3)
        if p['domain']=='air':
            heavy=any(s in n for s in ('Su-27','Su-30','Su-34','Su-35','Su-57','MiG-31','F-15','F/A-18','EF-18','Typhoon','Rafale','Tornado','F-2A'))
            medium=any(s in n for s in ('MiG-29','F-16','KF-16','F-35','KF-21'))
            if c in ('FIGHTER','MULTIROLE'):
                hp,armor,kind=(10,2,'heavy') if heavy else (8,1,'medium') if medium else (6,0,'light')
                f.update(hp=hp,aircraft_weight_class=kind,**{'armor_'+s:armor for s in ('front','sides','rear','top')})
                f['ecm']=50 if 'Su-57' in n or 'F-35' in n else 40 if modern_air(n) else 30 if k!='NK' else 15
                if 'Su-57' in n:f['stealth']=2.5
            if 'Su-25' in n:f.update(hp=10,aircraft_weight_class='armored_attacker',armor_front=2,armor_sides=2,armor_rear=2,armor_top=2)
        if k=='NK':
            for key in ['available_rookie','available_trained','available_hardened','available_veteran','available_elite']:
                f[key]=max(1,round(f[key]*1.25)) if f[key] else 0
        elif k=='JKR':
            for key in ['available_rookie','available_trained','available_hardened','available_veteran','available_elite']:
                f[key]=max(1,round(f[key]*.75)) if f[key] else 0
    if c=='EW_GROUND':f.update(optics=170,air_optics=170,armor_front=1,armor_sides=1,armor_rear=1,armor_top=1,speed=60,combat_speed=60)
    if c=='FIREFIGHTER':f.update(hp=15,aircraft_weight_class='large_support',armor_front=1,armor_sides=1,armor_rear=1,armor_top=1,speed=500,combat_speed=500,ecm=0,air_optics=150,optics=80,hardpoint_capacity=0)
    if c=='FPV' and k=='NK':f.update(hp=5,armor_front=1,armor_sides=1,armor_rear=1,armor_top=1)
    if p['domain']=='heli' and ('OH-1' in n or '侦察' in n):f.update(optics=220,stealth=2.5)
    if is_special_infantry(p):f.update(optics=220,stealth=3,training='elite')
    p['notes']=[]
    return p

def modern_air(n):return any(x in n for x in ('SM','BM','Typhoon','Rafale','Gripen E','KF-21','F-15K','F-15J改'))

def enrich(p,weapons,mechanisms,bank=None):
    """用于新数据与迁移数据；数值编辑保留，派生分类和标签重算。"""
    p.setdefault('base_name',p['name'].removesuffix(' '+RECON_ICON));n=p['base_name'];c=p['class'];f=p['fields']
    def ability(key,**params):
        if not any(a['mechanism_id']==key for a in p['abilities']):p['abilities'].append(dict(mechanism_id=key,enabled=True,overrides=params,status='draft_attachment'))
    infantry=c.startswith('INF')
    # 原实现全部陆地单位（含步兵/LOG）均有8次；无人机按航空域处理。
    if p['domain']=='ground':ability('smoke_land')
    if p['domain']=='air' or c in ('FPV','LOITERING'):
        p['abilities']=[a for a in p['abilities'] if not a['mechanism_id'].startswith('smoke_')]
    if c=='EW_GROUND':ability('ground_ew')
    if c=='FIREFIGHTER':ability('firefighter')
    if c=='INF_SUPPORT' and 'FPV' in n:ability('fpv',carried=5,actor_role='operator')
    fpv_operator=infantry and any(a['mechanism_id']=='fpv' and a['enabled'] and a['overrides'].get('actor_role')=='operator' for a in p['abilities'])
    if c in ('EW_GROUND','EW_AIR','FIREFIGHTER') or (c=='AWACS' and p['branch']!='NAV') or '工兵' in n or is_special_infantry(p) or fpv_operator:
        p.setdefault('original_branch',p['branch']);p['branch']='SPECIAL'
    if bank:
        # 互斥的新机制套装保留原任务，不增加同一时刻的携载量。
        for load in list(p['loadouts']):
            mapping={bank['pgm']:bank['pgm_link'],bank['cruise']:bank['cruise_link'],bank[p['country']+'_top_air']:bank[p['country']+'_atgm_link'],bank[p['country']+'_top_ground']:bank[p['country']+'_ground_link']}
            if any(s['weapon_id'] in mapping for s in load['slots']) and not any(x['name']==load['name']+' / 数据链' for x in p['loadouts']):
                alt=copy.deepcopy(load);alt['name']+=' / 数据链';alt['id']=load['id']+'_link'
                for s in alt['slots']:s['weapon_id']=mapping.get(s['weapon_id'],s['weapon_id'])
                p['loadouts'].append(alt)
    tags=[];smoke=0
    for a in p['abilities']:
        if not a['enabled']:continue
        key=a['mechanism_id'];params={**mechanisms[key]['parameters'],**a['overrides']}
        if key.startswith('smoke_'):smoke=params['capacity'];tags.append('主动烟雾 ×'+format(smoke,'g'))
        elif key in ('air_ew','ground_ew'):tags.append('电子战')
        elif key=='awacs':tags.append('预警')
        elif key=='fpv':tags.append('打击FPV' if infantry else 'FPV')
        elif key=='illumination':tags.append('闪光照明')
        elif key=='engineer':tags.append('工兵')
        elif key=='firefighter':tags.append('灭火')
    for load in p['loadouts']:
        for s in load['slots']:
            wf={**weapons[s['weapon_id']]['fields'],**s.get('overrides',{})}
            if wf['datalink_enabled']:tags.append('双向数据链')
            if 'top' in wf['attack_profile']:tags.append('攻顶')
    modes=sorted({{**weapons[s['weapon_id']]['fields'],**s.get('overrides',{})}['datalink_mode'] for l in p['loadouts'] for s in l['slots'] if {**weapons[s['weapon_id']]['fields'],**s.get('overrides',{})}['datalink_enabled']})
    if modes:ability('datalink',payload_modes=modes)
    if any({**weapons[s['weapon_id']]['fields'],**s.get('overrides',{})}['attack_profile']=='conditional_top' for l in p['loadouts'] for s in l['slots']):ability('top_attack')
    p['tags']=list(dict.fromkeys(tags));p['active_smoke_count']=smoke
    p['recon']=f['optics']>=170;p['name']=n+(' '+RECON_ICON if p['recon'] else '')
    return p
