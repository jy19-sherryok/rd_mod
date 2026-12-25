import copy
import json
import math
from pathlib import Path
from schema import UNIT_FIELDS, WEAPON_FIELDS, UNIT_BY_KEY, WEAPON_BY_KEY, FPV_BY_KEY

ROOT=Path(__file__).resolve().parents[1]
COUNTRIES=['CHI','US','TW','URSS','EUR','JKR','NK']
DATA=ROOT/'data/brainstorm_0553.json'
REFERENCE=ROOT/'references/retail.json'


def encode_document(doc):
    """Keep arrays diffable by record and consistent across generator and editor saves."""
    encode=lambda o: json.dumps(o,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    rows=[]
    for k,v in doc.items():
        value='[\n    '+',\n    '.join(map(encode,v))+'\n  ]' if k in ('units','weapons','mechanisms') else encode(v)
        rows.append('  '+encode(k)+': '+value)
    return ('{\n'+',\n'.join(rows)+'\n}\n').encode('utf8')


def effective_weapon(slot,weapons):
    w=copy.deepcopy(weapons[slot['weapon_id']]);w['fields'].update(slot.get('overrides',{}));w['name']=slot.get('display_name') or w['name'];return w


def validate_fields(fields,registry,partial=False):
    errors=[]
    if not isinstance(fields,dict):return ['字段必须为对象']
    if set(fields)-set(registry)-{'aircraft_weight_class','speed_unit'}:errors.append('包含未注册字段')
    missing=set(registry)-set(fields)-{'spawn_altitude_m','ew_role'}
    if not partial and missing:errors.append('缺少注册字段：'+','.join(sorted(missing)))
    for key,value in fields.items():
        if value is None:
            if registry is WEAPON_BY_KEY and key in {'shots_per_salvo','shot_interval_s','salvo_interval_s'}:
                errors.append(registry[key]['label']+'不能为空')
            continue  # 其他字段的 N/A 明确区别于零。
        spec=registry.get(key)
        if not spec:continue
        if spec['kind']=='boolean':
            if type(value) is not bool:errors.append(key+'应为布尔值')
        elif spec['kind']=='select':
            if value not in spec['choices']:errors.append(key+'不在选项内')
        elif spec['kind']=='text':
            if not isinstance(value,str) or len(value)>500:errors.append(key+'文本无效')
        elif type(value) not in (int,float) or not math.isfinite(value) or not spec['min']<=value<=spec['max']:
            errors.append(key+'数值越界')
        elif key in {'year','packs','transport_capacity','squad_size','hardpoint_capacity','shots_per_salvo','display_rounds','simultaneous','arme_code','ap_rung'} or key.startswith('available_'):
            if type(value) not in (int,float) or not float(value).is_integer():errors.append(key+'必须为整数')
    return errors


def valid_name(value):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=500


def ground_squads(unit):
    """Positive seating denotes a transport. Squad size never consumes extra slots."""
    seats=unit['fields'].get('transport_capacity')
    return int(unit['domain']=='ground' and not unit['fields'].get('squad_size')
               and type(seats) in (int,float) and seats>0)


def can_embark(vehicle,squad,occupied=0):
    return (occupied==0 and ground_squads(vehicle)==1 and squad['domain']=='ground'
            and (squad['fields'].get('squad_size') or 0)>0)


def validate_fpv(params,overrides):
    if not isinstance(params,dict) or not isinstance(overrides,dict):
        return ['FPV 参数必须为对象']
    values={**params,**overrides}
    if 'variant' in overrides and overrides['variant'] not in ('recon','strike'):
        return ['未知的 FPV 任务']
    if overrides.get('variant')=='recon' and any(values.get(k) for k in ('he','heat_ap','accuracy_pct')):
        return ['侦察 FPV 不能携带打击伤害或命中率']
    base=params.get('strike_variant',{})
    local=overrides.get('strike_variant',{})
    if not isinstance(base,dict) or not isinstance(local,dict):return ['打击型参数必须为对象']
    for key,target in [('health','strike_hp'),('speed_kmh','strike_speed_kmh'),('optical_strength','optics')]:
        if target=='optics' and overrides.get('variant')=='recon':continue
        if key in local or key in base:values[target]=local.get(key,base.get(key))
    errors=[]
    for key,spec in FPV_BY_KEY.items():
        if key not in values:continue
        value=values[key]
        if value is None or validate_fields({key:value},FPV_BY_KEY,True):
            errors.append(spec['label']+'无效')
        elif spec.get('step')==1 and not float(value).is_integer():
            errors.append(spec['label']+'必须为整数')
    if not errors and values.get('airborne_per_operator',0)>values.get('carried',math.inf):
        errors.append('同时在空上限不能超过携带数量')
    return errors


def evaluate(document,reference=None):
    reference=reference or json.loads(REFERENCE.read_text(encoding='utf-8'))
    matrix=reference['damage_matrix']; errors=[]; warnings=[];checks=[]
    def error(message):errors.append(message)
    def check(label,passed,detail):checks.append({'name':label,'passed':passed,'detail':detail})
    def finite_tree(value,depth=0):
        if depth>40:return False
        if isinstance(value,float):return math.isfinite(value)
        if isinstance(value,dict):return all(isinstance(k,str) and finite_tree(v,depth+1) for k,v in value.items())
        if isinstance(value,list):return all(finite_tree(v,depth+1) for v in value)
        return value is None or type(value) in (str,int,bool)
    if not isinstance(document,dict) or not finite_tree(document):
        return {'valid':False,'errors':['草案包含非有限数值或过深结构'],'warnings':[],'checks':[]}
    if document.get('schema')!=1 or document.get('scope')!=COUNTRIES or document.get('injection_authorized') is not False or document.get('purchase_points_designed') is not False:
        error('草案范围或隔离标记错误')
    units=document.get('units',[]);weapons=document.get('weapons',[]);mechanisms=document.get('mechanisms',[])
    if not all(isinstance(v,list) for v in (units,weapons,mechanisms)):return {'valid':False,'errors':['目录结构错误'],'warnings':[],'checks':[]}
    if not units or len(units)>2000 or len(weapons)>10000:error('目录大小无效')
    wi={w['id']:w for w in weapons};mi={m['id']:m for m in mechanisms}
    if len(wi)!=len(weapons) or len(mi)!=len(mechanisms) or len({u['id'] for u in units})!=len(units):error('重复ID')
    def damage(f,armor,top=False):
        physical=f.get('top_physical') if top and f.get('top_physical') is not None else f['physical']
        return matrix.get(f"{int(f['arme_code'])}:{int(armor)}",0)*physical
    defaults=mi.get('fpv',{}).get('parameters',{})
    limits={'awacs':{'strength_pct':100},'air_ew':{'strength_pct':100},
            'ground_ew':{'radius_m':100000,'local_multiplier':10},
            'infantry_armor':{'level':1,'shield_small_arms':1,'shield_hmg':1},
            'spectrum':{'vision_exponent':4,'defence_share':1,'sead_share':1,'accuracy_cap_pct':100,
                        'full_salvo_range':10,'modern_sead_half_angle_deg':180}}
    def validate_mechanic(key,values):
        for name,limit in limits.get(key,{}).items():
            v=values.get(name)
            if type(v) not in (int,float) or not 0<=v<=limit:error(f'{key} · {name} 须在 0 到 {limit} 之间')
    for key in limits:
        if key in mi and document.get('sync'):validate_mechanic(key,mi[key]['parameters'])
    for issue in validate_fpv(defaults,{}):error('FPV 默认值 · '+issue)
    for w in weapons:
        if not valid_name(w.get('name')):
            error('武器库名称不能为空或超过 500 字符')
            continue
        for issue in validate_fields(w.get('fields'),WEAPON_BY_KEY):error(w.get('name','武器')+': '+issue)
        f=w.get('fields',{})
        for target in ['ground','helo','air','ship']:
            if f.get(target+'_max_m') and (f[target+'_max_m']<f[target+'_min_m']):error(w['name']+'最小射程大于最大射程')
        if f.get('damage_type') in ('KE','HEAT') and f.get('ap_rung') is not None:
            offset=4 if f['damage_type']=='KE' else 34
            if f['arme_code']!=f['ap_rung']+offset:error(w['name']+'Arme与AP等级不一致')
    effective=[]
    roster={u['id']:u for u in units}
    codes=[u.get('campaign',{}).get('code') for u in units if 'campaign' in u]
    if any(not valid_name(code) for code in codes) or len(set(codes))!=len(codes):error('战役单位编号为空或重复')
    def note(entry):
        text=entry.get('comment','')
        if not isinstance(text,str) or len(text)>4000:
            error('备注应为不超过 4000 字的文本')
    for u in units:
        note(u)
        if u.get('country') not in COUNTRIES:error('未知国家')
        f=u.get('fields',{})
        for issue in validate_fields(f,UNIT_BY_KEY):error(u['name']+': '+issue)
        if u.get('transport_squads',ground_squads(u))!=ground_squads(u):
            error(u['name']+'地面运兵容量应按整班计算')
        for tid in u.get('recommended_transports',[]):
            vehicle=roster.get(tid)
            if not vehicle or vehicle['country']!=u['country'] or not can_embark(vehicle,u):
                error(u['name']+'的推荐搭配需要同国地面运兵载具')
        if u.get('domain')=='air':
            exceptional=any(s in u['name'] for s in ('J-36','J-XDS','F-47')) or u['class']=='AWACS'
            if not exceptional and (f.get('air_optics') or 0)>450:error(u['name']+'基础对空侦察超过草案上限 450')
            if u['name'].startswith(('J-36','J-XDS','F-47','J-20','F-22')) and f.get('stealth')!=3:
                if u.get('status')=='live_partial':warnings.append(u['name']+'实装隐蔽与原草案目标 3 有差异')
                else:error(u['name']+'隐蔽应锚定Exceptional=3')
        if not u.get('loadouts'):error(u['name']+'没有显式挂载套装（无武装也需空套装）')
        for load in u.get('loadouts',[]):
            for issue in validate_fields(load.get('variant_fields',{}),UNIT_BY_KEY,True):error(u['name']+'载荷差异 '+issue)
            pools=load.get('magazines',{})
            if any(type(v) is not int or v<0 or v>100000 for v in pools.values()):error(u['name']+'库存必须为非负整数')
            if len({s['id'] for s in load['slots']})!=len(load['slots']):error(u['name']+'套装内挂载ID重复')
            for slot in load.get('slots',[]):
                note(slot)
                if slot.get('weapon_id') not in wi:error(u['name']+'引用未知武器');continue
                if slot.get('display_name') not in (None,'') and not valid_name(slot['display_name']):
                    error(u['name']+'挂载名称无效')
                if slot.get('magazine') not in pools:error(u['name']+'引用未知弹仓')
                for issue in validate_fields(slot.get('overrides',{}),WEAPON_BY_KEY,True):error(u['name']+'挂载覆盖: '+issue)
                ef=effective_weapon(slot,wi)['fields']
                effective.append({'id':slot['weapon_id'],'fields':ef,'owner':u['name'],'live':u.get('status')=='live_partial'})
                for target in ['ground','helo','air','ship']:
                    if ef[target+'_max_m'] and ef[target+'_min_m']>ef[target+'_max_m']:error(u['name']+'挂载覆盖后射程倒置')
            budget=f.get('hardpoint_capacity')
            if budget is not None and sum(s.get('hardpoint_cost',0) for s in load['slots'])>budget:error(u['name']+'挂点预算超限')
        for ability in u.get('abilities',[]):
            if ability.get('mechanism_id') not in mi:error(u['name']+'引用未知新机制')
            elif document.get('sync'):
                key=ability['mechanism_id']
                validate_mechanic(key,{**mi[key]['parameters'],**ability.get('overrides',{})})
            if ability.get('mechanism_id')=='fpv':
                for issue in validate_fpv(defaults,ability.get('overrides',{})):error(u['name']+' · '+issue)
    # 与UI使用同一原版矩阵；不以社区分段公式覆盖高AP的原生特殊格。
    heat_top=[w for w in effective if w['fields']['attack_profile']=='conditional_top' and w['fields']['ap_rung']==30]
    # The calibration set must survive library renames.
    direct_ids={'W_2fc69410a689','W_a966caec7140','W_422b5762776f','W_1af21e4e0a9c',
                'W_ebdd7f96da36','W_031a5d25ed33','W_bcbc95ad445a','W_a2ed99c5b0b0'}
    direct_top=[w for w in effective if w['id'] in direct_ids]
    for group,label in [(heat_top,'顶级地对地攻顶弹：正甲'),(direct_top,'顶级固定翼非攻顶弹：正甲')]:
        # 原草案的两发目标只约束未实装的设计。另列实装值，不调高回读数据。
        values=sorted({round(damage(w['fields'],25),6) for w in group if not w['live']})
        observed=sorted({round(damage(w['fields'],25),6) for w in group if w['live']})
        if any(not 5<=v<10 for v in observed):warnings.append(label+'实装快照按原版矩阵估算偏离两发设计目标')
        passed=bool(values) and all(5<=v<10 for v in values)
        check(label,passed,{'damage':values,'live_reference_damage':observed,'target_hp':10,'front_armor':25,'hits':[math.ceil(10/v) if v>0 else None for v in values]})
    top_values=sorted({round(damage(w['fields'],4,True),6) for w in heat_top})
    check('攻顶私有弹药独立约束',bool(top_values) and all(5<=v<10 for v in top_values),{'top_damage':top_values,'top_armor':4,'note':'通过已有私有top-ammo结构设计物理倍率；未注入验证'})
    # Check the actual ammunition rows used in this build, never draft-only anchors.
    tiers={'top':[],'advanced':[],'standard':[],'medium':[]}
    conventional=[];thaad=[];sead=[]
    for u in units:
        for load in u['loadouts']:
            if not load.get('unit'):continue
            for slot in load['slots']:
                f=effective_weapon(slot,wi)['fields']
                tier=slot.get('sam_tier')
                if tier in tiers:
                    tiers[tier].append(f['physical'])
                    (thaad if u.get('campaign',{}).get('code')=='US192' else conventional).append(f['air_max_m'])
                if slot.get('sead_tier')=='top':sead.append(f['ground_max_m'])
    for tier,desc in [('top','顶级重防'),('advanced','先进重防'),('standard','普通重防'),('medium','现代中程防空')]:
        aa=max(tiers[tier] or [0])
        outcomes=[]
        for label,hp,armor in [('重型',13,1),('中型',12,1),('轻型',10,0),('六代',15,2),('轰炸机',15,2)]:
            d=matrix['3:'+str(armor)]*aa
            outcomes.append({'类别':label,'血量':hp,'装甲':armor,'单发伤害':round(d,5),'命中数':math.ceil(hp/d-1e-8) if d else None})
        check(desc+'单发伤害上限',aa>0 and outcomes[0 if tier=='top' else 1]['命中数']>=2,outcomes)
    check('顶级 SEAD 基础射程',bool(sead and conventional and thaad) and
          max(conventional)<min(sead)<=max(sead)<min(thaad),
          {'常规防空上限':max(conventional or [0]),'顶级反辐射':sead,'萨德':thaad})
    profiles={'light':(10,0),'medium':(12,1),'heavy':(13,1),'sixth':(15,2),'bomber':(15,2)}
    deviations=[]
    for u in units:
        f=u['fields']
        kind=f.get('aircraft_weight_class')
        if u.get('status')!='live_partial' or kind not in profiles:continue
        hp,armor=profiles[kind]
        if f['hp']!=hp or any(f['armor_'+s]!=armor for s in ('front','sides','rear','top')):
            deviations.append(u['name'])
    check('实装固定翼血量与四面护甲分档',not deviations,{'差异':deviations})
    helo_ranges=[];aa_ranges=[]
    for u in units:
        for load in u['loadouts']:
            for slot in load['slots']:
                f=effective_weapon(slot,wi)['fields']
                if u['class']=='HEL_ATK' and f['damage_type']=='HEAT':helo_ranges.append(f['ground_max_m'])
                if u['class'] in ('SHORAD','SPAAG') and f['physical']>=5:aa_ranges.append(f['helo_max_m'])
    max_helo=max(helo_ranges or [0]);min_aa=min(aa_ranges or [0])
    check('伴随防空对直升机射程优势',max_helo>0 and min_aa/max_helo>=1.4,{'minimum_companion_sam_helo_range':min_aa,'maximum_helo_atgm_ground_range':max_helo,'ratio':round(min_aa/max_helo,3) if max_helo else None})
    small=[w for w in effective if w['fields']['damage_type'] in ('HMG','SMALL_ARMS') or w['fields']['arme_code']==1]
    check('轻武器对2甲及以上无有效直伤',bool(small) and all(damage(w['fields'],2)==0 for w in small),{'armor1_max_damage':max([damage(w['fields'],1) for w in small] or [0]),'armor2_damage':0})
    check('七方均有名录和挂载编辑入口',set(u['country'] for u in units)==set(COUNTRIES) and all(u.get('loadouts') for u in units),{c:sum(u['country']==c for u in units) for c in COUNTRIES})
    check('侦察图标与Very Good阈值同步',all(u['name'].endswith(' ⌖')==((u['fields']['optics'] or 0)>=170) for u in units),{'threshold':170,'marked':sum(u['name'].endswith(' ⌖') for u in units)})
    special=[];smoke=[]
    for u in units:
        ids={a['mechanism_id'] for a in u['abilities'] if a['enabled']}
        operator=u['class'].startswith('INF') and any(a['enabled'] and a['mechanism_id']=='fpv' and a['overrides'].get('actor_role')=='operator' for a in u['abilities'])
        required=u['class'] in ('EW_GROUND','EW_AIR','FIREFIGHTER') or u['class']=='AWACS' and (u.get('original_branch') or u['branch'])!='NAV' or '工兵' in u['name'] or operator
        if required:
            target='VHC' if u['class']=='EW_GROUND' else 'REC' if operator else 'INF' if '工兵' in u['name'] else 'SUP'
            special.append(u['branch']==target or (operator and u.get('infantry_role')=='侦察' and u['branch']=='INF'))
        quantity=sum(({**mi[a['mechanism_id']]['parameters'],**a['overrides']}.get('capacity',0)) for a in u['abilities'] if a['enabled'] and a['mechanism_id'].startswith('smoke_'))
        smoke.append(u.get('active_smoke_count')==quantity and (not quantity or '主动烟雾 ×'+format(quantity,'g') in u.get('tags',[])))
    check('原特种单位按用途分栏',all(special) and all(u['branch']!='SPECIAL' for u in units),{'required_units':len(special)})
    check('主动烟雾数量和标签同步',all(smoke),{'equipped':sum(bool(u.get('active_smoke_count')) for u in units)})
    links=[w['fields'] for w in effective if w['fields']['datalink_enabled']]
    modes={f['datalink_mode'] for f in links}
    check('双向数据链覆盖炸弹/导弹/巡航弹',{'guided_bomb','missile','cruise_missile'}<=modes and all(f['datalink_ballistic']==(f['datalink_mode']=='guided_bomb') for f in links),{'modes':sorted(modes),'mounted_options':len(links)})
    area_keys=['blast_radius_m','suppression_radius_m','pinned_radius_m','effect_radius_m','effect_duration_s','smoke_radius_m','smoke_duration_s','fire_radius_m','fire_duration_s']
    check('范围弹药半径与持续字段完整',all(all(isinstance(w['fields'].get(k),(int,float)) and w['fields'][k]>=0 for k in area_keys) for w in weapons),{'fields':area_keys,'weapons':len(weapons)})
    mortar_smoke=[u['name'] for u in units if u['class']=='MORTAR' and any(effective_weapon(s,wi)['fields']['effect_kind']=='smoke' for l in u['loadouts'] for s in l['slots'])]
    check('迫击炮不配置烟幕弹',not mortar_smoke,{'violations':mortar_smoke})
    for item in checks:
        if not item['passed']:warnings.append(item['name']+'未满足设计约束')
    warnings += ['待精校：逐型挂载、航程换算，以及训练/士气/溅射对实战结果的影响。']
    return {'valid':not errors,'errors':errors,'warnings':warnings,'checks':checks,
            'counts':{'units':len(units),'weapons':len(weapons),'loadouts':sum(len(u['loadouts']) for u in units),'mechanisms':len(mechanisms)}}


def load_document():
    doc=json.loads(DATA.read_text(encoding='utf-8'))
    # Fill only missing keys in older drafts. Both zero and null can be intentional.
    units=json.loads(REFERENCE.read_text(encoding='utf-8'))['units']
    for u in doc['units']:
        if ground_squads(u):u.setdefault('transport_squads',1)
        donor=units.get(str(u['retail_unit_id']),{}).get('fields',{})
        for key in ('ground_vision_m','air_vision_m','sea_vision_m'):
            value=7000 if u['id']=='CHI_a9f3e16306' and key=='ground_vision_m' else donor.get(key)
            u['fields'].setdefault(key,value)
    return doc
