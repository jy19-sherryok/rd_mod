"""Unit catalogue, project overlays and isolated NDF edit planning.

The UI and the compiler share this field registry and graph traversal. Nothing
in this module writes to a retail installation.
"""
from __future__ import annotations
import copy
import csv
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import sys
from datetime import datetime, timezone

DEV = Path(__file__).resolve().parents[2]
DB_PATH = DEV / 'baseline/131544/RedDragon_131544.sqlite'
EDIT_PATH = DEV / 'mod/editor_changes.json'
CATEGORIES = dict(LOG='后勤', INF='步兵', SUP='支援', TNK='坦克', REC='侦察', VHC='车辆', HEL='直升机', PLN='飞机', NAV='海军')
COUNTRIES = dict(CHI='中国', US='美国', URSS='苏联', UK='英国', FR='法国', RFA='西德', RDA='东德', CAN='加拿大', ANZ='澳大利亚 / 新西兰', JAP='日本', ROK='韩国', NK='朝鲜', POL='波兰', TCH='捷克斯洛伐克', YUG='南斯拉夫', FIN='芬兰', SWE='瑞典', NOR='挪威', DAN='丹麦', HOL='荷兰', ISR='以色列', SA='南非', ITA='意大利')
RED = {'CHI', 'URSS', 'RDA', 'NK', 'POL', 'TCH', 'YUG', 'FIN'}
LEVELS = ['新兵', '受训', '熟练', '老练', '精英']


class EditError(ValueError):
    pass


def ref(value):
    return value.get('ref') if isinstance(value, dict) else None


def replace_ref(value, old, new):
    if isinstance(value, dict):
        return {'ref': new} if value == {'ref': old} else {k: replace_ref(v, old, new) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_ref(v, old, new) for v in value]
    return value


class Graph:
    def __init__(self, read, cls):
        self.read_source, self.class_source = read, cls
        self.edited, self.classes = {}, {}
        parent = getattr(read, '__self__', None)
        self.origins = dict(parent.origins) if isinstance(parent, Graph) else {}

    def origin(self, oid):
        return self.origins.get(oid, oid)

    def read(self, oid):
        return self.edited[oid] if oid in self.edited else self.read_source(oid)

    def cls(self, oid):
        return self.classes[oid] if oid in self.classes else self.class_source(oid)

    def put(self, oid, value):
        self.edited[oid] = copy.deepcopy(value)

    def base(self, oid):
        if oid is not None and self.cls(oid) == 'TModuleSelector':
            return ref(self.read(oid).get('Default'))
        return oid

    def module(self, uid, name):
        return self.base(ref(dict(self.read(uid).get('Modules', [])).get(name)))

    def locate(self, uid, spec):
        oid = uid if not spec.get('module') else self.module(uid, spec['module'])
        for step in spec.get('path', []):
            if oid is None:
                return None
            oid = ref(self.read(oid).get(step))
        return oid


def field(key, label, group, prop, *, module=None, path=(), unit='', minimum=0, maximum=10000, step=1, integer=False, index=None, mode=None, help=''):
    return dict(key=key, label=label, group=group, prop=prop, module=module, path=list(path), unit=unit, min=minimum, max=maximum, step=step, integer=integer, index=index, mode=mode, help=help)


FIELDS = [
    field('name', '单位名称', 'identity', 'NameInMenuToken', mode='name'),
    field('price', '购买价格', 'identity', 'ProductionPrice', index=0, unit='分', integer=True, maximum=9999, help='修改军械库购买价格；其他上下文价格保持配方配置。'),
    field('year', '服役年份', 'identity', 'ProductionYear', integer=True, maximum=2200),
    field('packs', '可用卡数', 'availability', 'MaxPacks', integer=True, maximum=99),
    field('production_time', '部署时间', 'availability', 'ProductionTime', unit='s', integer=True, maximum=3600),
    field('hp', '生命值', 'protection', 'MaxDamages', module='Damage', unit='HP', integer=True, minimum=1, maximum=10000),
    field('ecm', '电子对抗', 'protection', 'HitRollECMModifier', mode='ecm', unit='%', maximum=100),
    field('speed', '越野 / 基础速度', 'mobility', 'Maxspeed', module='MouvementHandler', mode='speed', unit='km/h', step=0.1, maximum=5000),
    field('road_speed', '公路速度', 'mobility', 'SpeedBonusOnRoad', module='MouvementHandler', mode='road', unit='km/h', step=0.1, maximum=5000),
    field('combat_speed', '战斗速度', 'mobility', 'VitesseCombat', mode='speed', unit='km/h', step=0.1, maximum=5000, help='需要同时修改基础速度时，请一并编辑两个速度字段。'),
    field('fuel', '燃料容量', 'mobility', 'FuelCapacity', module='Fuel', unit='L', step=1, maximum=100000),
    field('optics', '地面光学侦察', 'sensors', 'OpticalStrength', module='ScannerConfiguration', maximum=1000, help='原始光学强度。常见档位：40、80、120、170、220。'),
    field('air_optics', '空中光学侦察', 'sensors', 'OpticalStrengthAltitude', module='ScannerConfiguration', maximum=1000),
    field('stealth', '隐蔽系数', 'sensors', 'UnitStealthBonus', module='Visibility', step=0.05, maximum=10, help='原始隐蔽系数；数值越高，通常越难被发现。'),
]
for side, label in [('Front', '正面'), ('Sides', '侧面'), ('Rear', '后部'), ('Top', '顶部')]:
    FIELDS.append(field('armor_' + side.lower(), label + '装甲', 'armor', 'ArmorDescriptor' + side,
                        module='Damage', path=('CommonDamageDescriptor', 'BlindageProperties'), mode='armor', integer=True, maximum=30))
for i, label in enumerate(LEVELS):
    FIELDS.append(field('available_' + str(i), label, 'availability', 'MaxDeployableAmount', index=i, integer=True, maximum=999, unit='辆 / 架 / 队'))
BY_KEY = {s['key']: s for s in FIELDS}
from arsenal import WEAPON_FIELDS



def speed_factor(graph, uid):
    kind = graph.read(uid).get('UnitMovingType')
    return 520 * 1.852 if kind == 9 else 78 if kind == 1 else 52


def raw_field(graph, uid, spec):
    oid = graph.locate(uid, spec)
    if oid is None:
        return None
    value = graph.read(oid).get(spec['prop'])
    if value is None and spec['prop'] == 'Maxspeed':
        value = graph.read(oid).get('MaxSpeed')
    if spec['index'] is not None:
        return value[spec['index']] if isinstance(value, list) and len(value) > spec['index'] else None
    return value


def value_field(graph, uid, spec, names):
    if spec['mode'] == 'name':
        return names.get(uid, '')
    value = raw_field(graph, uid, spec)
    if value is None:
        return None
    mode = spec['mode']
    if mode == 'armor':
        value = graph.read(ref(value)).get('BaseBlindage')
        return max(0, value - 4) if value is not None and 4 <= value <= 34 else None
    if mode == 'speed':
        value /= speed_factor(graph, uid)
    elif mode == 'road':
        speed = raw_field(graph, uid, BY_KEY['speed'])
        value = speed / speed_factor(graph, uid) * (1 + value) if speed is not None else None
    elif mode == 'ecm':
        value *= -100
    return round(value, 5) if isinstance(value, float) else value


def empty_document():
    return {'schema': 1, 'baseline': '131544', 'units': {}, 'loadouts': {}, 'library': {'weapons': {}, 'ammo': {}}}


def read_document(path=EDIT_PATH):
    data = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else empty_document()
    if data.get('schema') != 1 or data.get('baseline') != '131544' or not isinstance(data.get('units'), dict):
        raise EditError('编辑配方格式或游戏基线不匹配。')
    data.setdefault('loadouts', {})
    data.setdefault('library', {'weapons': {}, 'ammo': {}})
    if not isinstance(data['loadouts'], dict):
        raise EditError('武器配置格式错误。')
    return data


class Catalogue:
    def __init__(self):
        con = sqlite3.connect(f'file:{DB_PATH.as_posix()}?mode=ro', uri=True)
        con.row_factory = sqlite3.Row
        self.units = {r['unit_id']: dict(r) for r in con.execute('select * from units where factory_raw is not null')}
        self.objects = {r['object_id']: (r['class_name'], json.loads(r['properties'])) for r in con.execute('select * from raw_objects')}
        self.ammo = {r['ammo_id']: dict(r) for r in con.execute('select * from ammo')}
        self.mounts = {f"{r['unit_id']}:{r['turret_index']}:{r['mount_index']}": dict(r) for r in con.execute('select * from mounts') if r['unit_id'] in self.units}
        con.close()
        self.tokens = {}
        for aid, a in self.ammo.items():
            for prop, name in [('Name', 'name_en'), ('TypeArme', 'weapon_type_en'), ('Caliber', 'caliber_en')]:
                token = self.objects.get(aid, ('', {}))[1].get(prop)
                if token and a.get(name):
                    self.tokens[token] = a[name]
        self.armor = {v[1]['BaseBlindage']: oid for oid, v in self.objects.items() if v[0] == 'TArmorDescriptor' and 'BaseBlindage' in v[1]}

    def graph(self):
        return Graph(lambda i: self.object(i)[1], lambda i: self.object(i)[0])

    def object(self, oid):
        if oid not in self.objects:
            # The audit SQLite deliberately contains a subset. Resolve missing
            # action/appearance records from the verified, unmodified mirror.
            os.environ['WGRD_GAME_DIR'] = str(DEV / 'build/source-game')
            if str(DEV / 'tools/audit') not in sys.path:
                sys.path.insert(0, str(DEV / 'tools/audit'))
            from reader import db
            self.objects[oid] = db.cls(oid), db.read(oid)
        return self.objects[oid]

    def project(self):
        graph = self.graph()
        names = {i: row['name_en'] or row['alias'] or row['debug'] for i, row in self.units.items()}
        modified = set()
        with (DEV / 'mod/unit_changes.csv').open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                uid = int(row['unit_id'])
                modified.add(uid)
                if row['field'] == 'NameInMenuToken':
                    names[uid] = row['after'].replace('{name}', names.get(uid, ''))
                    continue
                obj = copy.deepcopy(graph.read(uid))
                prop = row['field']
                if row['index'] != '':
                    idx = int(row['index'])
                    obj[prop][idx] = type(obj[prop][idx])(row['after'])
                else:
                    obj[prop] = type(obj[prop])(row['after'])
                graph.put(uid, obj)
        recipe = json.loads((DEV / 'mod/combat_changes.json').read_text(encoding='utf-8'))
        for clone in recipe.get('clones', []):
            graph.put(clone['key'], graph.read(clone['source']))
            graph.classes[clone['key']] = graph.cls(clone['source'])
            graph.origins[clone['key']] = graph.origin(clone['source'])
        for patch in recipe.get('objects', []):
            oid = patch['object']
            obj = copy.deepcopy(graph.read(oid))
            obj.update({k: copy.deepcopy(v['after']) for k, v in patch['fields'].items()})
            graph.put(oid, obj)
            modified.add(patch['unit_id'])
        for patch in recipe.get('action_refs', []):
            oid, prop = patch['object'], patch['field']
            obj = copy.deepcopy(graph.read(oid))
            obj[prop] = replace_ref(obj[prop], patch['before'], patch['after'])
            graph.put(oid, obj)
            modified.add(patch['unit_id'])
        tokens = dict(self.tokens)
        tokens.update({x['token']: x['text'] for x in recipe.get('localisation', [])})
        return graph, names, modified, tokens, recipe

    def values(self, graph, uid, names):
        return {s['key']: value_field(graph, uid, s, names) for s in FIELDS}

    def validate(self, uid, values, graph, names):
        if uid not in self.units or not isinstance(values, dict):
            raise EditError('未知单位或编辑内容格式错误。')
        supported = self.values(graph, uid, names)
        result = {}
        for key, value in values.items():
            spec = BY_KEY.get(key)
            if not spec or supported.get(key) is None:
                raise EditError('该单位不支持此字段：' + key)
            if key == 'name':
                if not isinstance(value, str) or not value.strip() or len(value) > 120 or any(ord(c) < 32 for c in value):
                    raise EditError('名称应为 1–120 个可见字符。')
                value = value.strip()
            else:
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise EditError(spec['label'] + '必须是有限数值。')
                if not spec['min'] <= value <= spec['max'] or spec['integer'] and int(value) != value:
                    raise EditError(f"{spec['label']}范围为 {spec['min']}–{spec['max']}" + ('，需填整数。' if spec['integer'] else '。'))
                if spec['mode'] == 'armor' and value + 4 not in self.armor:
                    raise EditError('原版不存在对应的装甲等级：' + str(value))
                value = int(value) if spec['integer'] else round(value, 5)
            if value != supported[key]:
                result[key] = value
        speed = result.get('speed', supported.get('speed'))
        road = result.get('road_speed', supported.get('road_speed'))
        if 'road_speed' in result and (not speed or road < speed):
            raise EditError('公路速度必须不小于基础速度，基础速度需大于零。')
        return result

    def validate_loadout(self, uid, loadout, graph, library=None):
        from arsenal import validate_fields, WEAPON_FIELDS, AMMO_FIELDS
        library = library or {'weapons': {}, 'ammo': {}}
        if not isinstance(loadout, dict) or set(loadout) - {'add', 'remove', 'edit'}:
            raise EditError('武器配置格式错误。')
        add, remove = loadout.get('add', []), loadout.get('remove', [])
        if not isinstance(add, list) or not isinstance(remove, list) or len(add) > 29:
            raise EditError('武器配置数量或格式错误。')
        manager = graph.module(uid, 'WeaponManager')
        if manager is None:
            if add or remove or loadout.get('edit'):
                raise EditError('该单位没有武器管理器。')
            return {'add': [], 'remove': []}
        turrets = graph.read(manager).get('TurretDescriptorList', [])
        valid = {f'{ti}:{mi}' for ti, t in enumerate(turrets) for mi, _ in enumerate(graph.read(ref(t)).get('MountedWeaponDescriptorList', []))}
        if any(not isinstance(k, str) or k not in valid for k in remove) or len(set(remove)) != len(remove):
            raise EditError('待移除的武器挂载不存在或重复。')
        ids, result = set(), []
        for item in add:
            if not isinstance(item, dict) or set(item) != {'id', 'source', 'turret', 'stock'}:
                raise EditError('新增武器格式错误。')
            key = item['id']
            if not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{12}', key) or key in ids:
                raise EditError('新增武器标识无效或重复。')
            if item['source'] not in self.mounts and item['source'] not in {'custom:' + k for k in library['weapons']}:
                raise EditError('原版武器来源不存在。')
            ti, stock = item['turret'], item['stock']
            if type(ti) is not int or not 0 <= ti < len(turrets) or type(stock) is not int or not 1 <= stock <= 999:
                raise EditError('请选择已有挂点，并输入 1–999 组弹药。')
            ids.add(key)
            result.append(dict(item))
        edits = loadout.get('edit', {})
        if not isinstance(edits, dict):
            raise EditError('武器编辑格式错误。')
        existing = (valid - set(remove)) | {'added:' + x['id'] for x in result}
        checked = {}
        for key, edit in edits.items():
            if key not in existing or not isinstance(edit, dict) or set(edit) - {'weapon', 'ammo', 'ammo_source'}:
                raise EditError('武器编辑引用了不存在的挂载。')
            entry = dict(weapon=validate_fields(edit.get('weapon', {}), WEAPON_FIELDS),
                         ammo=validate_fields(edit.get('ammo', {}), AMMO_FIELDS))
            if edit.get('ammo_source'):
                source = edit['ammo_source']
                if source not in {'retail:' + str(k) for k in self.ammo} | {'custom:' + k for k in library['ammo']}:
                    raise EditError('弹药来源不存在。')
                entry['ammo_source'] = source
            checked[key] = entry
        output = {'add': result, 'remove': remove}
        if checked:
            output['edit'] = checked
        return output

    def donors(self):
        from arsenal import classify, values
        result = []
        graph = self.graph()
        for key, mount in self.mounts.items():
            u, a = self.units[mount['unit_id']], self.ammo[mount['ammo_id']]
            result.append(dict(key=key, name=a['name_en'] or '未命名武器', source_unit=u['name_en'], source_id=u['unit_id'],
                country=u['country'], category=u['category'], turret=mount['turret_index'], mount=mount['mount_index'],
                ammo_id=a['ammo_id'], ground=a['ground_max_m'] or a['ship_max_m'], accuracy=a['accuracy_pct'], rate=(round(60*a['display_rounds']/a['period_s'], 2) if a.get('period_s') and a.get('display_rounds') else None),
                aim=a['aim_s'], caliber=a['caliber_en'], rounds=a['display_rounds']))
            result[-1].update(classify(graph, a['ammo_id'], u['category'], self.tokens))
            result[-1].update({k: v for k, v in values(graph, a['ammo_id']).items() if k not in ('ground',)})
            result[-1]['custom'] = False
        return result

    def weapons(self, graph, uid, tokens):
        manager = graph.module(uid, 'WeaponManager')
        if manager is None:
            return []
        weapons = []
        w = graph.read(manager)
        for ti, turret in enumerate(w.get('TurretDescriptorList', [])):
            tid = ref(turret)
            for mi, mounted in enumerate(graph.read(tid).get('MountedWeaponDescriptorList', [])):
                mid = ref(mounted)
                mount = graph.read(mid)
                aid = ref(mount.get('Ammunition'))
                if aid is None:
                    continue
                a = graph.read(aid)
                hitid = ref(a.get('HitRollRule'))
                hit = graph.read(hitid) if hitid is not None else {}
                n, dt, delay = a.get('NbTirParSalves'), a.get('TempsEntreDeuxTirs'), a.get('TempsEntreDeuxSalves')
                count = a.get('AffichageMunitionParSalve')
                period = (n - 1) * dt + delay if all(v is not None for v in (n, dt, delay)) else 0
                slot = mount.get('SalvoStockIndex', 0)
                stock = w.get('Salves', [])
                rounds = stock[slot] * count if isinstance(slot, int) and 0 <= slot < len(stock) and count is not None else None
                arme = a.get('Arme', 0)
                weapons.append(dict(key=f'{ti}:{mi}', turret=ti, mount=mi, turret_id=tid, mount_id=mid, ammo_id=aid,
                    name=tokens.get(a.get('Name'), '未命名武器'), caliber=tokens.get(a.get('Caliber'), ''),
                    type=tokens.get(a.get('TypeArme'), ''), group=mount.get('SalvoStockIndex_ForInterface', slot),
                    rounds=rounds, smoke=ref(a.get('SmokeDescriptor')) is not None,
                    ground=round((a.get('PorteeMaximale') or a.get('PorteeMaximaleBateaux')) * 7 / 520, 2) if (a.get('PorteeMaximale') or a.get('PorteeMaximaleBateaux')) else None,
                    minimum=round((a.get('PorteeMinimale') or a.get('PorteeMinimaleBateaux', 0)) * 7 / 520, 2) or None,
                    helo=round(a['PorteeMaximaleTBA'] * 7 / 520, 2) if a.get('PorteeMaximaleTBA') else None,
                    air=round(a['PorteeMaximaleHA'] * 7 / 520, 2) if a.get('PorteeMaximaleHA') else None,
                    accuracy=round(hit['HitProbability'] * 100, 2) if 'HitProbability' in hit else None,
                    stabilizer=round(hit['HitProbabilityWhileMoving'] * 100, 2) if 'HitProbabilityWhileMoving' in hit else None,
                    ap=(arme - 4 if arme <= 34 else arme - 34) * a.get('PhysicalDamages', 1) if 5 <= arme <= 64 else None,
                    he=a.get('PhysicalDamages'), suppression=a.get('SuppressDamages'), aim=a.get('TempsDeVisee'),
                    rate=round(60 * count / period, 2) if count and period > 0 else None,
                    shot_interval=dt, salvo_interval=delay,
                    attachment=graph.read(tid).get('Tag', graph.read(tid).get('TurretName', ''))))
                from arsenal import values, classify
                weapons[-1].update(values(graph, aid))
                weapons[-1].update(classify(graph, aid, self.units[uid]['category'], tokens))
                weapons[-1]['ammo_values'] = values(graph, aid)
        return weapons


def revision(path=EDIT_PATH):
    """Covers upstream recipes too; prevents saving over external edits."""
    h = hashlib.sha256()
    for p in [DEV / 'mod/unit_changes.csv', DEV / 'mod/combat_changes.json', Path(path)]:
        h.update(p.read_bytes() if p.exists() else b'')
    return h.hexdigest()


def save_document(document, path=EDIT_PATH):
    path = Path(path)
    if path.exists():
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backups = DEV / 'logs/editor/saves'
        backups.mkdir(parents=True, exist_ok=True)
        (backups / (stamp + '.json')).write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.json.tmp')
    with tmp.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(document, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def merge_unit_rows(rows, document, baseline):
    """Unit-local fields go through the existing name/localisation writer."""
    merged = {(int(r['unit_id']), r['field'], r['index']): dict(r) for r in rows}
    for uid_text, edits in document['units'].items():
        uid = int(uid_text)
        for key, value in edits.items():
            s = BY_KEY[key]
            if s['module'] or key == 'combat_speed':
                continue
            idx = '' if s['index'] is None else str(s['index'])
            before = baseline.read(uid)[s['prop']]
            before = before[s['index']] if idx != '' else before
            after = value * -0.01 if s['mode'] == 'ecm' else value
            merged[(uid, s['prop'], idx)] = dict(unit_id=str(uid), field=s['prop'], index=idx, before=str(before), after=str(after))
    return list(merged.values())


class Planner:
    """Copy each edited module path before mutating it (including selectors).

    Build against the already-applied combat recipe, so pre-existing cloned
    movement/scanner/smoke data survives. New aliases never escape the recipe.
    """
    def __init__(self, db, original=None):
        self.db = db
        self.original = original or db
        self.g = Graph(db.read, db.cls)
        self.recipe = {'clones': [], 'objects': []}
        self.changes, self.cache, self.unit = {}, {}, None

    def clone(self, source, path):
        key = (self.unit, path)
        if key in self.cache:
            return self.cache[key]
        alias = f'rd_editor/{self.unit}/{path}/v1'
        self.cache[key] = alias
        self.recipe['clones'].append(dict(source=source, key=alias, unit_id=self.unit))
        self.g.put(alias, self.g.read(source))
        self.g.classes[alias] = self.g.cls(source)
        self.g.origins[alias] = self.g.origin(source)
        return alias

    def set(self, oid, prop, value):
        original = self.g.read(oid)
        item = self.changes.setdefault(oid, dict(unit_id=self.unit, object=oid, fields={}))
        before = item['fields'].get(prop, {}).get('before', copy.deepcopy(original.get(prop)))
        item['fields'][prop] = dict(before=before, after=copy.deepcopy(value))
        self.g.put(oid, {**original, prop: value})

    def module_targets(self, uid, name):
        source = ref(dict(self.g.read(uid)['Modules'])[name])
        cache = (uid, 'module/' + name)
        if cache in self.cache:
            return self.cache[cache]
        top = self.clone(source, name)
        modules = [[k, {'ref': top} if k == name else copy.deepcopy(v)] for k, v in self.g.read(uid)['Modules']]
        self.set(uid, 'Modules', modules)
        if self.g.cls(source) == 'TModuleSelector':
            targets = []
            selector = self.g.read(top)
            default = ref(selector.get('Default'))
            if default is not None:
                child = self.clone(default, name + '/default')
                self.set(top, 'Default', {'ref': child})
                targets.append(child)
            selection = copy.deepcopy(selector.get('Selection', []))
            for i, v in enumerate(selection):
                sid = ref(v)
                condition = self.g.read(sid)
                # Filters have no descriptor and deliberately remain unchanged.
                target = ref(condition.get('Descriptor'))
                if target is None:
                    continue
                sc = self.clone(sid, f'{name}/selection/{i}')
                dc = self.clone(target, f'{name}/selection/{i}/descriptor')
                self.set(sc, 'Descriptor', {'ref': dc})
                selection[i] = {'ref': sc}
                targets.append(dc)
            if selection != selector.get('Selection', []):
                self.set(top, 'Selection', selection)
        else:
            targets = [top]
        self.cache[cache] = targets
        return targets

    def targets(self, uid, spec):
        targets = self.module_targets(uid, spec['module']) if spec['module'] else [uid]
        prefix = spec['module'] or 'unit'
        for prop in spec['path']:
            next_targets = []
            for i, oid in enumerate(targets):
                source = ref(self.g.read(oid).get(prop))
                if source is None:
                    raise EditError('模块变体缺少字段：' + prop)
                child = self.clone(source, prefix + '/' + str(i) + '/' + prop)
                self.set(oid, prop, {'ref': child})
                next_targets.append(child)
            targets = next_targets
            prefix += '/' + prop
        return targets

    def apply(self, document, armor):
        for uid_text, edits in document['units'].items():
            uid = self.unit = int(uid_text)
            # Stable order: road bonus uses the final base speed.
            for spec in FIELDS:
                key = spec['key']
                if key not in edits or (not spec['module'] and key != 'combat_speed'):
                    continue
                value = edits[key]
                for oid in self.targets(uid, spec):
                    prop = spec['prop']
                    if prop not in self.g.read(oid) and prop == 'Maxspeed':
                        prop = 'MaxSpeed'
                    if prop not in self.g.read(oid):
                        raise EditError(f'模块变体不支持 {key}；请在高级编辑功能中处理。')
                    raw = value
                    if spec['mode'] == 'speed':
                        raw = value * speed_factor(self.g, uid)
                    elif spec['mode'] == 'road':
                        speed = edits.get('speed', value_field(self.g, uid, BY_KEY['speed'], {}))
                        if not speed or value < speed:
                            raise EditError('公路速度必须不小于基础速度。')
                        raw = value / speed - 1
                    elif spec['mode'] == 'armor':
                        raw = {'ref': armor[int(value) + 4]}
                    self.set(oid, prop, raw)
                    if key == 'hp' and self.g.read(uid).get('UnitMovingType') != 9 and 'MaxHPForHUD' in self.g.read(oid):
                        self.set(oid, 'MaxHPForHUD', int(value))
        self.loadouts(document)
        self.recipe['objects'] = list(self.changes.values())
        return self.recipe

    def original_clone(self, source, path):
        oid = self.clone(source, path)
        baseline = self.original.read(source)
        for prop, value in baseline.items():
            # Keep the new GUID generated by scenario.edit_objects.
            if prop != 'DescriptorId' and self.g.read(oid).get(prop) != value:
                self.set(oid, prop, copy.deepcopy(value))
        return oid

    def loadouts(self, document):
        from arsenal import materialize, edit_mount, token
        library = document.get('library', {'weapons': {}, 'ammo': {}})
        for uid_text, loadout in document.get('loadouts', {}).items():
            uid = self.unit = int(uid_text)
            removed = set(loadout.get('remove', []))
            for vi, manager in enumerate(self.module_targets(uid, 'WeaponManager')):
                original_turrets = self.g.read(manager)['TurretDescriptorList']
                turret_refs = copy.deepcopy(original_turrets)
                stock = list(self.g.read(manager)['Salves'])
                for ti, turret_ref in enumerate(original_turrets):
                    additions = [x for x in loadout.get('add', []) if x['turret'] == ti]
                    edits = loadout.get('edit', {})
                    if not additions and not any(x.startswith(str(ti) + ':') for x in removed) and not any(x.startswith(str(ti) + ':') or x in {'added:' + a['id'] for a in additions} for x in edits):
                        continue
                    source_turret = ref(turret_ref)
                    turret = self.clone(source_turret, f'weapons/{vi}/turret/{ti}')
                    turret_refs[ti] = {'ref': turret}
                    original_mounts = self.g.read(source_turret)['MountedWeaponDescriptorList']
                    mounts = []
                    for mi, m in enumerate(original_mounts):
                        key = f'{ti}:{mi}'
                        if key in removed:
                            continue
                        if key in edits:
                            prefix = f'weapons/{vi}/edit/{ti}/{mi}'
                            mid = self.clone(ref(m), prefix + '/mount')
                            edit_mount(self, mid, edits[key], library, prefix)
                            mounts.append({'ref': mid})
                        else:
                            mounts.append(copy.deepcopy(m))
                    # Reuse the target turret's emitter tag so the copy has a
                    # local muzzle binding; the ammunition remains the donor's.
                    target_fx = self.g.read(ref(original_mounts[0])).get('EffectTag') if original_mounts else None
                    for item in additions:
                        prefix = f'weapons/{vi}/add/{item["id"]}'
                        if item['source'].startswith('custom:'):
                            key = item['source'].split(':', 1)[1]
                            mount = materialize(self, library['weapons'][key]['bundle'], prefix + '/saved')
                            ammo = ref(self.g.read(mount)['Ammunition'])
                            self.set(ammo, 'Name', token('weapons', key))
                        else:
                            mount = self.copy_original_weapon(item['source'], prefix)
                        if 'added:' + item['id'] in edits:
                            edit_mount(self, mount, edits['added:' + item['id']], library, prefix + '/edit')
                        try:
                            slot = next(i for i, n in enumerate(stock) if n < 0)
                        except StopIteration:
                            if len(stock) >= 29:
                                raise EditError('该单位的 29 个弹药库存槽已用完。')
                            slot = len(stock)
                            stock.extend([-1] * (29 - len(stock)))
                        stock[slot] = item['stock']
                        for prop in ['SalvoStockIndex', 'SalvoStockIndex_ForInterface']:
                            self.set(mount, prop, slot)
                        if target_fx is not None and 'EffectTag' in self.g.read(mount):
                            self.set(mount, 'EffectTag', target_fx)
                        mounts.append({'ref': mount})
                    self.set(turret, 'MountedWeaponDescriptorList', mounts)
                self.set(manager, 'TurretDescriptorList', turret_refs)
                self.set(manager, 'Salves', stock)

    def copy_original_weapon(self, source, prefix):
        su, st, sm = map(int, source.split(':'))
        source_manager = self.original.module(su, 'WeaponManager') if isinstance(self.original, Graph) else None
        if source_manager is None:
            u = self.original.read(su)
            source_manager = ref(dict(u['Modules'])['WeaponManager'])
            if self.original.cls(source_manager) == 'TModuleSelector':
                source_manager = ref(self.original.read(source_manager)['Default'])
        dt = ref(self.original.read(source_manager)['TurretDescriptorList'][st])
        dm = ref(self.original.read(dt)['MountedWeaponDescriptorList'][sm])
        da = ref(self.original.read(dm)['Ammunition'])
        mount = self.original_clone(dm, prefix + '/mount')
        ammo = self.original_clone(da, prefix + '/ammo')
        hit = ref(self.original.read(da).get('HitRollRule'))
        if hit is not None:
            hit_clone = self.original_clone(hit, prefix + '/hit')
            self.set(ammo, 'HitRollRule', {'ref': hit_clone})
        self.set(mount, 'Ammunition', {'ref': ammo})
        return mount


def preview_document(catalogue, graph, names, document):
    names = dict(names)
    for uid_text, edits in document['units'].items():
        uid = int(uid_text)
        for key, value in edits.items():
            s = BY_KEY[key]
            if s['module'] or key == 'combat_speed':
                continue
            if key == 'name':
                names[uid] = value
                continue
            obj = copy.deepcopy(graph.read(uid))
            raw = value * -0.01 if s['mode'] == 'ecm' else value
            if s['index'] is not None:
                obj[s['prop']][s['index']] = raw
            else:
                obj[s['prop']] = raw
            graph.put(uid, obj)
    plan = Planner(graph, catalogue.graph())
    plan.apply(document, catalogue.armor)
    return plan.g, names


def apply_binary_editor(member, document, log):
    """Called after the existing combat recipe by build_release.py."""
    if not document['units'] and not document.get('loadouts'):
        return member
    from formats import unpack_ndf
    from reader import DB
    from scenario import edit_objects
    raw, sections = unpack_ndf(member)
    db = DB({n: bytes(raw[o:o+s]) for n, (o, s) in sections.items()})
    armour = {db.read(i)['BaseBlindage']: i for i in range(len(db.o)) if db.cls(i) == 'TArmorDescriptor' and 'BaseBlindage' in db.read(i)}
    from reader import db as original_db
    recipe = Planner(db, original_db).apply(document, armour)
    return edit_objects(member, recipe, log) if recipe['objects'] else member
