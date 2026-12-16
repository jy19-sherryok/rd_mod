"""范围弹药与任务配置：实际装备角色，游戏尺度范围。"""
import copy

def register_bank(d):
    def add(key,name,aid,**f):d.b[key]=d.w(name,aid,**f)
    no_fire=dict(fire_probability_pct=0,fire_radius_m=0,fire_duration_s=0,fire_tick_s=0,fire_damage_tick=0)
    add('fire_bomb','灭火载荷',91867,physical=1,suppression=1,blast_radius_m=131.25,effect_kind='firefighter',effect_radius_m=131.25,effect_duration_s=10)
    add('artillery_smoke','155/152mm筛烟弹（HC/RP任务方案）',81195,damage_type='HE',arme_code=3,ap_rung=None,
        physical=0,suppression=0,blast_radius_m=0,suppression_radius_m=0,pinned_radius_m=0,
        ground_min_m=350,ground_max_m=24500,ship_max_m=0,helo_max_m=0,air_max_m=0,
        indirect=True,effect_kind='smoke',effect_radius_m=122.5,effect_duration_s=70,smoke_radius_m=122.5,smoke_duration_s=70,
        shots_per_salvo=3,display_rounds=3,shot_interval_s=6,salvo_interval_s=18,**no_fire)
    add('canister','M1028 120mm榴霰弹',85293,damage_type='HE',arme_code=3,ap_rung=None,physical=2,
        ground_min_m=0,ground_max_m=525,ship_max_m=0,helo_max_m=0,air_max_m=0,caliber='120mm',
        blast_radius_m=35,suppression_radius_m=105,pinned_radius_m=70,effect_kind='canister',effect_radius_m=35,effect_duration_s=0,**no_fire)
    add('tank_airburst','DM11 120mm可编程空爆弹',85293,damage_type='HE',arme_code=3,ap_rung=None,physical=4,
        ground_max_m=2450,ship_max_m=2450,caliber='120mm',blast_radius_m=45,suppression_radius_m=140,pinned_radius_m=105,
        effect_kind='airburst',effect_radius_m=45,effect_duration_s=0,**no_fire)
    add('cannon_airburst','30/35mm可编程空爆弹',89965,damage_type='HE',arme_code=3,ap_rung=None,physical=1.25,
        ground_max_m=1750,helo_max_m=3150,air_max_m=2800,ship_max_m=0,blast_radius_m=14,suppression_radius_m=42,pinned_radius_m=35,
        effect_kind='airburst',effect_radius_m=14,effect_duration_s=0,**no_fire)
    add('flame','RPO-Z燃烧任务（原版Rys火焰尺度）',87524,effect_kind='incendiary')
    add('thermobaric','单兵温压火箭任务',87524,damage_type='HE',arme_code=3,ap_rung=None,physical=5,
        effect_kind='thermobaric',effect_radius_m=51.1,effect_duration_s=0,**no_fire)
    add('cluster_mlrs','反装甲集束火箭弹',84610,damage_type='HEAT',arme_code=40,ap_rung=6,physical=1,
        indirect=True,ground_min_m=3500,ground_max_m=28000,ship_max_m=0,helo_max_m=0,air_max_m=0,
        attack_profile='top',effect_kind='cluster',effect_radius_m=140,effect_duration_s=0,blast_radius_m=140,
        suppression_radius_m=280,pinned_radius_m=210,shots_per_salvo=6,display_rounds=6,**no_fire)
    add('cluster_bomb','反装甲集束航弹任务',84610,damage_type='HEAT',arme_code=40,ap_rung=6,physical=1,
        indirect=False,ground_min_m=0,ground_max_m=3500,ship_max_m=0,helo_max_m=0,air_max_m=0,
        attack_profile='top',effect_kind='cluster',effect_radius_m=140,effect_duration_s=0,blast_radius_m=140,
        shots_per_salvo=1,display_rounds=1,**no_fire)
    add('sensor_shell','BONUS/SMArt 155末敏任务',84610,damage_type='HEAT',arme_code=52,ap_rung=18,physical=1,
        indirect=True,ground_min_m=3500,ground_max_m=24500,ship_max_m=0,helo_max_m=0,air_max_m=0,
        attack_profile='top',effect_kind='sensor_fuzed',effect_radius_m=70,effect_duration_s=0,blast_radius_m=7,
        shots_per_salvo=1,display_rounds=1,**no_fire)

def attach_options(p,d):
    c,n=p['class'],p.get('base_name',p['name']);bank=d.b
    if c=='SPG':
        alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_screen';alt['name']='炮兵烟幕支援（独立备用套装）'
        main=alt['slots'][0];old=alt['magazines'][main['magazine']];amount=min(12,old//4)
        alt['magazines'][main['magazine']]=old-amount;alt['magazines']['smoke']=amount
        alt['slots'].append(dict(id='smoke',weapon_id=bank['artillery_smoke'],magazine='smoke',fire_on_move=False,hardpoint_cost=0,overrides={}))
        p['loadouts'].append(alt)
        if p['country']=='EUR' and any(x in n for x in ('PzH','Archer','CAESAR')):
            alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_sensor';alt['name']='末敏反装甲任务';alt['slots'][0]['weapon_id']=bank['sensor_shell'];p['loadouts'].append(alt)
    if c=='MLRS' and p['country']!='EUR' and any(x in n for x in ('M270','HIMARS','PHL-16','PHL-03','Tornado-S','Smerch','K239')):
        alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_cluster';alt['name']='反装甲集束火箭';alt['slots'][0]['weapon_id']=bank['cluster_mlrs'];p['loadouts'].append(alt)
    if c in ('MULTIROLE','ATTACKER','FIGHTER') and p['country'] in ('US','CHI','URSS','JKR') and any(x in n for x in ('F-16','KF-16','F-15E','F-15K','F/A-18','J-16','J-10','Su-34','Su-24','F-2A')):
        alt=copy.deepcopy(next((l for l in p['loadouts'] if l['name']=='精确对地'),p['loadouts'][0]));alt['id']+='_cluster';alt['name']='反装甲集束投放'
        candidate=next((s for s in alt['slots'] if d.weapons[s['weapon_id']]['fields']['damage_type']=='HE' and d.weapons[s['weapon_id']]['fields']['physical']>=10 and d.weapons[s['weapon_id']]['fields']['ground_max_m']>0),None)
        if candidate:candidate['weapon_id']=bank['cluster_bomb'];p['loadouts'].append(alt)
    choice=None
    if c=='MBT' and p['country']=='US' and n.startswith(('M1A','M1E3','AbramsX')):choice='canister'
    if c=='MBT' and p['country']=='EUR' and any(x in n for x in ('2A8','2A7','Challenger 3','Strv 123')):choice='tank_airburst'
    if choice:
        alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_'+choice;alt['name']='近距榴霰任务' if choice=='canister' else '可编程空爆任务'
        alt['slots'].append(dict(id=choice,weapon_id=bank[choice],magazine='gun',fire_on_move=True,hardpoint_cost=0,overrides={}))
        p['loadouts'].append(alt)
    if c in ('IFV','SPAAG','SHORAD') and any(x in n for x in ('Puma S1','Skyranger','PGZ-09','625E')):
        alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_airburst';alt['name']='可编程空爆/反无人机'
        for s in alt['slots']:
            f=d.weapons[s['weapon_id']]['fields']
            if f['damage_type']=='HE' and f['physical']<3:s['weapon_id']=bank['cannon_airburst']
        p['loadouts'].append(alt)
    if c=='INF_SUPPORT' and ('RPO' in n or '喷火器' in n):
        p['loadouts'][0]['slots'].append(dict(id='special_effect',weapon_id=bank['flame'] if '喷火器' in n else bank['thermobaric'],magazine='special_effect',fire_on_move=False,hardpoint_cost=0,overrides={}))
        p['loadouts'][0]['magazines']['special_effect']=4
        if 'RPO' in n:
            alt=copy.deepcopy(p['loadouts'][0]);alt['id']+='_incendiary';alt['name']='燃烧火箭任务'
            next(s for s in alt['slots'] if s['id']=='special_effect')['weapon_id']=bank['flame'];p['loadouts'].append(alt)
    return p

def complete(document,retail):
    for w in document['weapons']:
        f=w['fields'];original=retail.weapon(w['retail_ammo_id'])
        for k,v in original.items():f.setdefault(k,v)
        if w['status']=='retail_exact':continue
        name=w['name']
        if f['effect_kind'] in ('cluster','sensor_fuzed'):continue
        if '照明' in name:
            f.update(effect_kind='illumination',effect_radius_m=750,effect_duration_s=15,blast_radius_m=0,suppression_radius_m=750,pinned_radius_m=750,
                     smoke_radius_m=0,smoke_duration_s=0,fire_probability_pct=0,fire_radius_m=0,fire_duration_s=0)
        elif '灭火载荷' in name:f.update(effect_kind='firefighter',effect_radius_m=f['blast_radius_m'],effect_duration_s=10,fire_probability_pct=0)
        elif 'TOS-' in name and ('火箭' in name):f.update(effect_kind='thermobaric',blast_radius_m=105,suppression_radius_m=315,pinned_radius_m=245,effect_radius_m=105,effect_duration_s=0,fire_probability_pct=0,fire_radius_m=0,fire_duration_s=0)
        elif f['indirect'] and any(x in name for x in ('自行炮榴弹','自行榴弹炮')):f.update(blast_radius_m=105,suppression_radius_m=315,pinned_radius_m=245,effect_kind='blast',effect_radius_m=105)
        elif f['indirect'] and '迫击炮' in name:f.update(blast_radius_m=70,suppression_radius_m=210,pinned_radius_m=175,effect_kind='blast',effect_radius_m=70)
        elif f['indirect'] and ('火箭弹' in name):f.update(blast_radius_m=140,suppression_radius_m=350,pinned_radius_m=280,effect_kind='blast',effect_radius_m=140)
        elif '常规打击弹' in name or '高超音速' in name:f.update(blast_radius_m=245,suppression_radius_m=490,pinned_radius_m=420,effect_kind='blast',effect_radius_m=245)
        elif f['physical']==25 and f['damage_type']=='HE':f.update(blast_radius_m=210,suppression_radius_m=420,pinned_radius_m=350,effect_kind='blast',effect_radius_m=210)
        elif f['physical']==0 and f['effect_kind'] not in ('smoke','illumination'):f.update(blast_radius_m=0,effect_radius_m=0)
    wi={w['id']:w for w in document['weapons']}
    for u in document['units']:
        for l in u['loadouts']:
            for s in l['slots']:
                f={**wi[s['weapon_id']]['fields'],**s['overrides']}
                # 库存标签由最终有效载荷派生。
                label={'smoke':'烟幕弹','incendiary':'燃烧','thermobaric':'温压','canister':'榴霰','airburst':'空爆','cluster':'集束','sensor_fuzed':'末敏'}.get(f['effect_kind'])
                if label and label not in u['tags']:u['tags'].append(label)
