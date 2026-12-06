"""Weapon/ammunition fields, isolated snapshots and a reusable project library."""
import copy
import hashlib
import math
import re


def ref(value):
    return value.get('ref') if isinstance(value, dict) else None


def fail(message):
    from model import EditError
    raise EditError(message)


def spec(key, label, prop, *, target='ammo', factor=1, unit='', minimum=0,
         maximum=100000000, step=0.1, integer=False, scale=100, help='', kind='number', choices=None):
    return dict(key=key, label=label, prop=prop, target=target, factor=factor,
                unit=unit, min=minimum, max=maximum, step=step, integer=integer,
                scale=scale, orange=key in ('ap', 'he', 'stabilizer', 'aim'), editable=True, help=help,
                kind=kind, choices=choices)


DISTANCE = 7 / 520
WEAPON_FIELDS = [
    spec('land_range', '对地射程', 'PorteeMaximale', factor=DISTANCE, unit='m', scale=6000),
    spec('ship_range', '对舰射程', 'PorteeMaximaleBateaux', factor=DISTANCE, unit='m', scale=12000),
    spec('minimum', '最小对地射程', 'PorteeMinimale', factor=DISTANCE, unit='m', scale=6000),
    spec('helo', '对直升机射程', 'PorteeMaximaleTBA', factor=DISTANCE, unit='m', scale=6000),
    spec('air', '对飞机射程', 'PorteeMaximaleHA', factor=DISTANCE, unit='m', scale=10000),
    spec('accuracy', '命中率', 'HitProbability', target='hit', factor=100, unit='%', maximum=100),
    spec('stabilizer', '移动命中率', 'HitProbabilityWhileMoving', target='hit', factor=100, unit='%', maximum=100),
    spec('ap', '穿甲威力', 'Arme', maximum=3000, help='保留原弹种动能 / 破甲编码；显示值包含基础物理伤害。'),
    spec('he', '基础物理 / 高爆威力', 'PhysicalDamages', maximum=10000, scale=15),
    spec('suppression', '压制', 'SuppressDamages', scale=400),
    spec('shot_interval', '射击间隔', 'TempsEntreDeuxTirs', unit='s', minimum=0.001, step=0.01, scale=15),
    spec('salvo_interval', '齐射间隔', 'TempsEntreDeuxSalves', unit='s', minimum=0.001, step=0.01, scale=240),
    spec('aim', '瞄准时间', 'TempsDeVisee', unit='s', maximum=3600, step=0.01, scale=15),
    spec('salvo_shots', '每轮射击次数', 'NbTirParSalves', minimum=1, maximum=1000, integer=True, step=1),
    spec('display_rounds', '每组显示弹数', 'AffichageMunitionParSalve', minimum=1, maximum=10000, integer=True, step=1),
    spec('rate', '循环射速', '', unit='发/分', minimum=0.001, maximum=100000,
         help='同比缩放射击、齐射间隔，保留当前齐射结构。'),
]
AMMO_FIELDS = [
    spec('damage_type', '伤害类型', 'Arme', kind='select', choices=[['KE','动能穿甲 AP'],['HEAT','HEAT 破甲'],['HE','高爆 HE'],['HMG','重机枪伤害']]),
    spec('penetration', '穿甲等级', 'Arme', minimum=1, maximum=30, integer=True, step=1,
         help='动能 / HEAT 的 1–30 级编码，实际显示 AP = 等级 × 基础物理伤害。'),
    spec('target_ground', '允许攻击地面', 'PorteeMaximale', kind='checkbox'),
    spec('target_ship', '允许攻击舰船', 'PorteeMaximaleBateaux', kind='checkbox'),
    spec('target_helo', '允许攻击直升机', 'PorteeMaximaleTBA', kind='checkbox'),
    spec('target_air', '允许攻击飞机', 'PorteeMaximaleHA', kind='checkbox'),
    spec('initial_speed', '发射初速', 'FX_vitesse_de_depart', unit='引擎值',
         help='游戏原始速度值；普通弹丸与独立制导导弹使用的运动机制不同。'),
    spec('max_speed', '导弹最高速度', 'Maxspeed', target='motion', unit='引擎值'),
    spec('acceleration', '导弹加速度', 'MaxAcceleration', target='motion', unit='引擎值'),
    spec('turn_time', '导弹掉头时间', 'TempsDemiTour', target='motion', unit='s', minimum=0.001, step=0.01),
    spec('friction', '弹丸阻力', 'FX_frottement', maximum=100, step=0.001),
    spec('blast_radius', '物理爆炸半径', 'RadiusSplashPhysicalDamages', factor=DISTANCE, unit='m'),
    spec('suppress_radius', '压制半径', 'RadiusSplashSuppressDamages', factor=DISTANCE, unit='m'),
    spec('pinned_radius', 'Pinned 半径', 'RayonPinned', factor=DISTANCE, unit='m'),
    spec('dispersion_min', '最小射程散布', 'DispersionAtMinRange', factor=DISTANCE, unit='m'),
    spec('dispersion_max', '最大射程散布', 'DispersionAtMaxRange', factor=DISTANCE, unit='m'),
    spec('projectiles', '同时发射弹体数', 'NbrProjectilesSimultanes', minimum=1, maximum=1000, integer=True, step=1),
    spec('supply_cost', '补给消耗', 'SupplyCost', maximum=10000000, integer=True, step=1),
]
AMMO_FIELDS += [dict(s) for s in WEAPON_FIELDS if s['key'] in ('land_range', 'ship_range', 'helo', 'air')]
BY_FIELD = {s['key']: s for s in WEAPON_FIELDS + AMMO_FIELDS}


def target_object(graph, aid, target):
    if target == 'ammo':
        return aid
    if target == 'hit':
        return ref(graph.read(aid).get('HitRollRule'))
    missile = ref(graph.read(aid).get('MissileDescriptor'))
    return graph.module(missile, 'MouvementHandler') if missile is not None else None


def values(graph, aid):
    a = graph.read(aid)
    result = {}
    for s in WEAPON_FIELDS + AMMO_FIELDS:
        oid = target_object(graph, aid, s['target'])
        raw = graph.read(oid).get(s['prop']) if oid is not None else None
        result[s['key']] = (bool(raw and raw > 0) if s['kind'] == 'checkbox' else
                            round(raw * s['factor'], 6) if isinstance(raw, (float, int)) else None)
    arme, damage = a.get('Arme', 0), a.get('PhysicalDamages', 1)
    result['ap'] = (arme - (4 if arme <= 34 else 34)) * damage if 5 <= arme <= 64 else None
    result['damage_type'] = 'KE' if 5 <= arme <= 34 else 'HEAT' if 35 <= arme <= 64 else 'HE' if arme == 3 else 'HMG' if arme == 1 else 'OTHER'
    result['penetration'] = arme - (4 if arme <= 34 else 34) if 5 <= arme <= 64 else None
    n, dt, delay, count = (a.get(k) for k in ('NbTirParSalves', 'TempsEntreDeuxTirs', 'TempsEntreDeuxSalves', 'AffichageMunitionParSalve'))
    period = (n - 1) * dt + delay if all(x is not None for x in (n, dt, delay)) else 0
    result['rate'] = round(60 * count / period, 5) if count and period > 0 else None
    result['ground'] = result['land_range'] or result['ship_range']
    return result


def validate_fields(data, allowed):
    if not isinstance(data, dict) or set(data) - {s['key'] for s in allowed}:
        fail('武器 / 弹药字段无效。')
    for key, value in data.items():
        s = BY_FIELD[key]
        if s['kind'] == 'select':
            if value not in [x[0] for x in s['choices']]:
                fail('未知伤害类型。')
            continue
        if s['kind'] == 'checkbox':
            if type(value) is not bool:
                fail('目标开关必须为布尔值。')
            continue
        if type(value) not in (float, int) or not math.isfinite(value) or not s['min'] <= value <= s['max'] or (s['integer'] and not float(value).is_integer()):
            fail(s['label'] + '超出允许范围。')
    return copy.deepcopy(data)


def classify(graph, aid, carrier_category, tokens):
    a = graph.read(aid)
    v = values(graph, aid)
    kind = tokens.get(a.get('TypeArme'), '')
    missile = ref(a.get('MissileDescriptor')) is not None
    airborne = carrier_category in ('HEL', 'PLN')
    if ref(a.get('SmokeDescriptor')) is not None:
        big, small, target = '烟幕', '烟幕弹', '遮蔽'
    elif missile:
        big = '导弹'
        if a.get('PorteeMaximaleHA') and not a.get('PorteeMaximale'):
            small, target = ('空空导弹' if airborne else '舰空导弹' if carrier_category == 'NAV' else '地空导弹'), '飞机 / 直升机'
        elif 'ASM' in kind.upper() or (a.get('PorteeMaximaleBateaux', 0) > a.get('PorteeMaximale', 0) and not a.get('PorteeMaximaleTBA')):
            small, target = ('空射反舰导弹' if airborne else '舰载反舰导弹' if carrier_category == 'NAV' else '岸基反舰导弹'), '舰船'
        elif v['ap'] is not None:
            small, target = ('空射反坦克导弹' if airborne else '反坦克导弹'), '装甲'
        else:
            small, target = ('空射对地导弹' if airborne else '对地导弹'), '地面'
    elif a.get('IsSubAmmunition') or a.get('Arme', 0) >= 35 and 'MLRS' in kind.upper():
        big, small, target = '火箭 / 战术弹药', '集束 / 子弹药', '装甲 / 地面'
    elif 'BOMB' in kind.upper():
        big, small, target = '炸弹', '航空炸弹', '地面'
    elif 'MLRS' in kind.upper() or 'ROCKET' in kind.upper():
        big, small, target = '火箭弹', '航空火箭弹' if airborne else '多管火箭弹', '地面'
    elif a.get('TirIndirect'):
        big, small, target = '火炮', '迫击炮' if 'MORTAR' in kind.upper() else '间接火炮', '地面'
    elif any(x in kind.upper() for x in ('MMG', 'HMG', 'LMG', 'MG ')):
        big, small, target = '机枪', '机枪', '步兵 / 轻型目标'
    else:
        big, small, target = '火炮 / 直射武器', '坦克炮' if carrier_category == 'TNK' else kind or '直射武器', '装甲' if v['ap'] is not None else '地面'
    damage = f"{'HEAT' if v['damage_type']=='HEAT' else 'AP'} {v['ap']:g}" if v['ap'] is not None else f"HE {v['he']:g}" if v['he'] is not None else '—'
    precision = f"{v['accuracy']:g}%" if v['accuracy'] is not None else f"散布 {v['dispersion_min']:g}–{v['dispersion_max']:g} m" if v['dispersion_min'] is not None and v['dispersion_max'] is not None else '未提供直接命中率'
    targets = [label for key,label in [('target_ground','地面'),('target_ship','舰船'),('target_helo','直升机'),('target_air','飞机')] if v[key]]
    return dict(weapon_class=big, weapon_subclass=small, primary_target=target, primary_damage=damage, precision=precision, targets=targets)


# Only these independently editable subgraphs are copied; models/textures stay
# shared. String aliases from existing Mod recipes are also captured as nodes.
BRANCHES = {'Ammunition', 'HitRollRule', 'MissileDescriptor', 'SmokeDescriptor', 'FireDescriptor', 'Default', 'Selection', 'Descriptor'}


def snapshot(graph, oid):
    nodes, seen = [], {}
    def capture(current):
        if current in seen:
            return {'node': seen[current]}
        index = len(nodes)
        seen[current] = index
        source = graph.origin(current) if hasattr(graph, 'origin') else current
        if type(source) is not int:
            fail('无法解析原始对象来源。')
        node = dict(source=source, fields={})
        nodes.append(node)
        def convert(v, branch=False):
            rid = ref(v)
            if rid is not None and (branch or isinstance(rid, str)):
                return capture(rid)
            if isinstance(v, list):
                return [convert(x, branch) for x in v]
            return copy.deepcopy(v)
        for key, value in graph.read(current).items():
            if key == 'DescriptorId':
                continue
            if key == 'Modules':
                node['fields'][key] = [[k, convert(v, k in ('MouvementHandler', 'GuidedMissile'))] for k, v in value]
            else:
                node['fields'][key] = convert(value, key in BRANCHES)
        return {'node': index}
    capture(oid)
    return dict(nodes=nodes)


def validate_bundle(bundle, catalogue, expected):
    if not isinstance(bundle, dict) or set(bundle) != {'nodes'} or not isinstance(bundle['nodes'], list) or not 1 <= len(bundle['nodes']) <= 64:
        fail('自定义对象快照无效。')
    nodes = bundle['nodes']
    for node in nodes:
        if not isinstance(node, dict) or set(node) != {'source', 'fields'} or type(node['source']) is not int or node['source'] < 0 or not isinstance(node['fields'], dict):
            fail('对象来源或字段格式错误。')
        catalogue.object(node['source'])
        def scan(v):
            if isinstance(v, dict):
                if 'node' in v:
                    if set(v) != {'node'} or type(v['node']) is not int or not 0 <= v['node'] < len(nodes):
                        fail('自定义对象引用无效。')
                else:
                    for x in v.values(): scan(x)
            elif isinstance(v, list):
                for x in v: scan(x)
            elif isinstance(v, float) and not math.isfinite(v):
                fail('自定义对象含无效数值。')
        scan(node['fields'])
    cls = catalogue.object(nodes[0]['source'])[0]
    if expected == 'ammo' and cls != 'TAmmunition' or expected == 'weapon' and 'MountedWeapon' not in cls:
        fail('武器 / 弹药快照类型不匹配。')


def materialize(plan, bundle, prefix, original=True):
    clone = plan.original_clone if original else plan.clone
    aliases = [clone(n['source'], f'{prefix}/node/{i}') for i, n in enumerate(bundle['nodes'])]
    def resolve(v):
        if isinstance(v, dict):
            return {'ref': aliases[v['node']]} if 'node' in v else {k: resolve(x) for k, x in v.items()}
        return [resolve(x) for x in v] if isinstance(v, list) else v
    for oid, node in zip(aliases, bundle['nodes']):
        for key, value in node['fields'].items():
            value = resolve(value)
            if plan.g.read(oid).get(key) != value:
                plan.set(oid, key, value)
    return aliases[0]


def token(kind, key):
    return hashlib.sha256(f'rd_editor/library/{kind}/{key}'.encode()).digest()[:8].hex()


def library_labels(document):
    return [dict(token=token(kind, key), text=item['name'], unit_id=item['summary']['source_id'])
            for kind, entries in document.get('library', {}).items() for key, item in entries.items()]


def validate_library(document, catalogue):
    library = document.setdefault('library', {'weapons': {}, 'ammo': {}})
    if not isinstance(library, dict) or set(library) != {'weapons', 'ammo'}:
        fail('武器 / 弹药库格式错误。')
    for kind, entries in library.items():
        if not isinstance(entries, dict) or len(entries) > 2000:
            fail('武器 / 弹药库超出容量或格式无效。')
        for key, item in entries.items():
            if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{12}', key) or not isinstance(item, dict):
                fail('自定义资源标识无效。')
            if not isinstance(item.get('name'), str) or not 1 <= len(item['name'].strip()) <= 120:
                fail('请输入 1–120 字的资源名称。')
            validate_bundle(item.get('bundle'), catalogue, 'ammo' if kind == 'ammo' else 'weapon')
    return library


def apply_fields(plan, aid, changes):
    changes = dict(changes)
    if 'damage_type' in changes or 'penetration' in changes:
        current = values(plan.g, aid)
        kind = changes.pop('damage_type', current['damage_type'])
        rung = changes.pop('penetration', current['penetration'] or 1)
        if kind not in ('KE', 'HEAT', 'HE', 'HMG'):
            fail('请选择支持的伤害类型。')
        plan.set(aid, 'Arme', int(rung + (4 if kind == 'KE' else 34)) if kind in ('KE','HEAT') else 3 if kind == 'HE' else 1)
    seen = set()
    for s in WEAPON_FIELDS + AMMO_FIELDS:
        key = s['key']
        if key not in changes or key in seen or s['kind'] != 'number':
            continue
        seen.add(key)
        oid = target_object(plan.g, aid, s['target'])
        available = values(plan.g, aid)
        # Missing optional ammo properties can be added using class templates;
        # absent hit/motion mechanisms cannot be invented by a number edit.
        if oid is None or key in ('ap', 'rate') and available[key] is None:
            fail('该弹种不支持编辑：' + s['label'])
        value = changes[key]
        if key == 'rate':
            ratio = available['rate'] / value
            for prop in ('TempsEntreDeuxTirs', 'TempsEntreDeuxSalves'):
                plan.set(aid, prop, plan.g.read(aid)[prop] * ratio)
        elif key == 'ap':
            a = plan.g.read(aid)
            damage = a.get('PhysicalDamages', 1)
            if damage <= 0 or not 0 <= value / damage <= 30:
                fail('穿甲值超出该弹种编码范围；请调整基础物理伤害或更换弹种。')
            base = 4 if a['Arme'] <= 34 else 34
            raw = value / damage + base
            if not float(raw).is_integer() or raw == base:
                fail('穿甲编码需为 1–30 的整数等级乘以基础物理伤害。')
            plan.set(aid, 'Arme', int(raw))
        else:
            if s['target'] == 'hit' and s['prop'] not in plan.g.read(oid):
                fail('该命中机制没有此概率字段；间接火力请编辑散布。')
            raw = value / s['factor']
            plan.set(oid, s['prop'], int(raw) if s['integer'] else raw)
    for s in AMMO_FIELDS:
        if s['kind'] == 'checkbox' and s['key'] in changes:
            if changes[s['key']]:
                if plan.g.read(aid).get(s['prop'], 0) <= 0:
                    fail('启用新目标前，请填写该目标大于零的射程。')
            else:
                plan.set(aid, s['prop'], 0.0)
    a = plan.g.read(aid)
    for suffix in ('', 'Bateaux', 'TBA', 'HA'):
        maximum, minimum = a.get('PorteeMaximale'+suffix,0), a.get('PorteeMinimale'+suffix,0)
        if maximum > 0 and minimum > maximum:
            fail('最大射程不能小于对应最小射程。')


def isolated_ammo(plan, aid, prefix):
    return materialize(plan, snapshot(plan.g, aid), prefix, original=False)


def bind_ammo(plan, source, library, prefix):
    if source.startswith('custom:'):
        key = source.split(':', 1)[1]
        item = library['ammo'][key]
        aid = materialize(plan, item['bundle'], prefix)
        plan.set(aid, 'Name', token('ammo', key))
        return aid
    aid = int(source.split(':', 1)[1])
    return materialize(plan, snapshot(plan.original, aid), prefix)


def edit_mount(plan, mid, edit, library, prefix):
    aid = bind_ammo(plan, edit['ammo_source'], library, prefix + '/ammo') if edit.get('ammo_source') else isolated_ammo(plan, ref(plan.g.read(mid)['Ammunition']), prefix + '/ammo')
    plan.set(mid, 'Ammunition', {'ref': aid})
    # Physical damage changes first, then AP encodes using the final multiplier.
    fields = {**edit.get('weapon', {}), **edit.get('ammo', {})}
    if 'he' in fields:
        plan.set(aid, 'PhysicalDamages', fields.pop('he'))
    apply_fields(plan, aid, fields)
