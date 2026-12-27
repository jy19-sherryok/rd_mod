"""Static game metadata. Never infer the outcome of an individual shot."""
from collections import Counter, defaultdict
import re
from weapon_targets.classification import Kind
from weapon_targets.gun_classes import family, TAGS, AUTOCANNON


SEMIACTIVE_RADAR = 'b7999ab7d9010000'
RADAR = 'b7999a1c00000000'
SALH = '92b5740000000000'


def missile_accuracy(a, kind):
    # ADATS uses SALH even though its AA target class is non-radar.
    caliber = a.get('Caliber')
    if caliber == SALH:
        return 'SALH'
    # Some AA missiles requiring illumination have only the generic Radar token.
    if caliber == SEMIACTIVE_RADAR or (
            caliber == RADAR and kind in (Kind.RADAR_AA, Kind.RADAR_AAM, Kind.IR_AA)
            and not a.get('IsFireAndForget')):
        return 'SARH'
    if kind == Kind.IR_AA:
        return 'ECM_EXEMPT_IR'
    return 'ECM_SENSITIVE'


def registry(spec):
    if spec['schema'] != 1:
        raise ValueError('Unknown ammunition tag schema')
    bits = {}
    for group in spec['groups'].values():
        for name, bit in group.items():
            if (not re.fullmatch('[A-Z][A-Z0-9_]*', name) or name in bits or
                    type(bit) is not int or not 0 <= bit < 64 or bit in bits.values()):
                raise ValueError(f'Invalid or duplicate tag/bit {name}={bit}')
            bits[name] = bit
    return bits


def damage(a):
    # Match editor/arsenal.py. Missing Arme is not evidence of a specific family.
    code = a.get('Arme')
    if a.get('PhysicalDamages') == 0:
        return 'NO_DIRECT_DAMAGE'
    if code is not None and 5 <= code <= 64:
        return 'KE' if code <= 34 else 'HEAT'
    return {0:'SMALL_ARMS', 1:'HMG', 3:'HE'}.get(code, 'UNSPECIFIED')


def describe(a, kind, extras):
    tags = set(extras)
    if 'INVENTORY' in tags:
        return tags | {'NO_DIRECT_DAMAGE'}
    if kind == Kind.CRUISE:
        # Native guided cruise missiles retain ECM, managed proxies do not.
        if a.get('ProjectileType')==5:
            tags.add(missile_accuracy(a,kind))
        return tags | {'CRUISE', 'MISSILE', damage(a)}
    if kind == Kind.LOITERING:
        return tags | {'LOITERING', 'AUTO_ACQUIRE', 'OWN_VISION', damage(a)}
    if 'FPV_PAYLOAD' not in tags:
        form = {0:'DIRECT', 1:'SHELL', 2:'GRENADE', 4:'BOMB', 5:'MISSILE'}.get(a.get('ProjectileType',0))
        if kind == Kind.GUIDED_BOMB:
            form = 'BOMB'
        if a.get('TypeArme') in ('e8ac9b56c95d0000', '295d975ec5010000'):
            if form == 'DIRECT':
                tags.add('DIRECT')
            form = 'ROCKET'
        if form:
            tags.add(form)
    if 'EFFECT_ONLY' in tags:
        return tags | {'NO_DIRECT_DAMAGE'}
    if a.get('IsSubAmmunition'):
        tags.add('CLUSTER')
    if a.get('SmokeDescriptor'):
        tags.add('SMOKE')
    if a.get('FireDescriptor') and a.get('FireTriggeringProbability',0) > 0 and 'FIREFIGHTING' not in tags:
        tags.add('FIRE_EFFECT')
    if 'PhysicalDamages' not in a and (a.get('SmokeDescriptor') or a.get('FireDescriptor')):
        tags.update(('EFFECT_ONLY','NO_DIRECT_DAMAGE'))
    else:
        tags.add(damage(a))
    return tags


def common_tags(payloads, damage_tags):
    # A generic shell proxy can represent hundreds of different rounds.
    # Never promote a single variant's flags to the entire shared entity.
    shared = set.intersection(*payloads)
    if len({frozenset(tags & damage_tags) for tags in payloads}) > 1:
        shared.add('VARIABLE_PAYLOAD')
    return shared


def catalog(db, report, spec):
    bits = registry(spec)
    families = set(spec['groups']['damage'])
    bindings = {}
    for b in spec['bindings']:
        guid = b['guid']
        if guid in bindings or not re.fullmatch('[0-9a-f]{32}', guid) or not set(b['tags']) <= bits.keys():
            raise ValueError(f'Invalid binding {b}')
        bindings[guid] = b
    by_id = {r['ammo']:r for r in report['ammunition']}
    additions = defaultdict(set)
    for aid, _, top in report.get('air055', {}).get('atgm', []):
        if top is not None:
            additions[aid].add('TOP_ATTACK')
            additions[top].update(('TOP_ATTACK', 'TOP_VARIANT'))
    if 'full_salvo' in report:
        for link in report['full_salvo']['links']:
            additions[link['ammo']].update(('DATALINK','OWN_VISION','AUTO_ACQUIRE'))
    for mechanism in (report['missile'],report['missile']['hj8']):
        for key in ('ammo','top_ammo'):
            additions[mechanism[key]].update(('TOP_ATTACK','TGS'))
        additions[mechanism['top_ammo']].add('TOP_VARIANT')
    for key in ('gun','aa'):
        additions[report['c625'][key]].add('DATALINK')
    for aid in report.get('china',{}).get('link_guns',[]):
        additions[aid].add('DATALINK')
    for aid in report.get('china',{}).get('link_indirect',[]):
        additions[aid].add('DATALINK')
    for profile in report.get('china',{}).get('link_air',[]):
        additions[profile['ammo']].update(('DATALINK','OWN_VISION','AUTO_ACQUIRE'))
    for card in report.get('china',{}).get('cards',[]):
        if card.get('mesh') in ('GJ11AT','GJ11LB'):
            mount, = card['equipment']
            additions[mount['ammo']].add('TGS')
            if card['mesh']=='GJ11LB':
                # LGB uses the 500 kg display caliber instead of its donor SALH token.
                additions[mount['ammo']].add('SALH')
    ground=report.get('china',{})
    for c in report.get('strait',{}).get('cards',[]):
        for x in c['equipment']:
            if x['source']==133437:
                additions[x['ammo']].update(('ILLUMINATION','EFFECT_ONLY'))
    for aid in ground.get('pcl',{}).get('flash',[]):
        additions[aid].update(('ILLUMINATION','EFFECT_ONLY'))
    for aid in ground.get('pcl',{}).get('link',[]):
        additions[aid].add('OWN_VISION')
    if 'scv_reveal' in ground:
        additions[ground['scv_reveal']['ammo']].update(('ILLUMINATION','EFFECT_ONLY'))
    if 'ground055' in report:
        aft=report['ground055']['aft']
        additions[aft['primary']].add('TOP_ATTACK')
        additions[aft['top']].update(('TOP_ATTACK','TOP_VARIANT'))
    if 'hj10' in ground:
        additions[ground['hj10']['primary']].add('TOP_ATTACK')
        additions[ground['hj10']['top']].update(('TOP_ATTACK','TOP_VARIANT'))
        for key in ('he','heat'):
            additions[ground['drone'][key]].add('FPV_PAYLOAD')
    aps = report['aps']['ammo']
    additions[aps].update(('APS','PROTECTED'))
    reserve = report.get('china',{}).get('evac_reserve')
    if reserve:
        additions[reserve['ammo']].add('INVENTORY')
    fixed = set(report['fixed_wing'])
    ammo, targets = [], []
    roles={x['ammo']:x['role'] for x in report.get('interceptors',[])}
    attached = defaultdict(list)
    seen = set()

    def entry(i, kind, tags):
        guid = db.read(i)['DescriptorId']
        if guid in seen or not re.fullmatch('[0-9a-f]{32}',guid):
            raise ValueError(f'Bad or duplicate GUID {guid}')
        seen.add(guid)
        if not tags <= bits.keys() or {'TARGETABLE','PROTECTED'} <= tags:
            raise ValueError(f'Invalid tags on {i}: {tags}')
        return dict(id=i, guid=guid, kind=Kind(kind).name, tags=sorted(tags,key=bits.get))

    for i in range(len(db.o)):
        if db.cls(i) != 'TAmmunition':
            continue
        a = db.read(i)
        record = by_id.get(i)
        kind = Kind(record['kind']) if record else Kind.OTHER
        binding = bindings.pop(a['DescriptorId'],None)
        extra = additions.pop(i,set())
        if binding:
            extra.update(binding['tags'])
        tags = describe(a,kind,extra)
        if record and record['missile']==report['proxies'].get('naval_shell'):
            tags.discard('DIRECT')
            tags.add('SHELL')
        gun = family(a)
        if gun:
            tags.add(TAGS[gun])
        role=roles.get(i)
        if role=='LIGHT_MG':
            tags.add('FPV_ONLY')
        # DEF takes precedence in the interception matrix, so distinguish
        # shipboard AA autocannons from large naval guns here. HJ-10's top
        # variant carries MISSILE even though it has no separate target row.
        if 'MISSILE' in tags and kind!=Kind.CRUISE and i!=report.get('full_salvo',{}).get('command'):
            tags.add(missile_accuracy(a,kind))
        elif kind==Kind.GUIDED_BOMB and (a.get('Caliber')==SALH or 'SALH' in tags):
            tags.add('SALH')
        elif kind in (Kind.GUIDED_BOMB,Kind.LOITERING) or role=='RADAR_GUN':
            tags.add('ECM_SENSITIVE')
        elif role=='IR_GUN':
            tags.add('ECM_EXEMPT_IR')
        elif role=='SHIP_DEF' and gun==AUTOCANNON:
            if a.get('Guidance')==1:
                tags.add('ECM_SENSITIVE')
            elif a.get('PorteeMaximaleHA',0)>0:
                tags.add('ECM_EXEMPT_IR')
        if len(tags & families) != 1:
            raise ValueError(f'Expected one damage family on {i}')
        if record:
            mid = record['missile']
            if i != aps:
                tags.add('TARGETABLE')
            if mid in fixed:
                tags.add('FIXED_WING_AAM')
            if record['representation']=='native-shot-proxy':
                tags.add('PROXY')
            attached[mid].append((kind,tags))
        row = entry(i,kind,tags)
        if record:
            row['entity'] = mid
        if binding:
            row['name'] = binding['name']
        ammo.append(row)
    if bindings or additions:
        raise ValueError(f'Unresolved ammunition tags {list(bindings)} {list(additions)}')
    if 'chi46' in report:
        # The native loitering launcher selects a private mesh after ammunition lookup.
        # The spawned body must still have the same interception and payload profile.
        attached[report['chi46']['ch901']]=attached[report['loitering']['entity']]
    for mid, sources in attached.items():
        kinds = {k for k,_ in sources}
        if len(kinds) != 1:
            raise ValueError(f'Conflicting categories on {mid}')
        tags = common_tags([t for _,t in sources],families)
        targets.append(entry(mid,kinds.pop(),tags))
    for uid in report['fpv_units']:
        payload='NO_DIRECT_DAMAGE' if uid==report.get('china',{}).get('recon',{}).get('unit') else 'VARIABLE_PAYLOAD'
        targets.append(entry(uid,Kind.OTHER,{'FPV','PLAYER_CONTROL','TARGETABLE',payload}))
    return dict(schema=spec['schema'],groups=spec['groups'],
                counts=dict(Counter(t for row in ammo for t in row['tags'])),
                ammo=ammo,targets=targets)


def header(index):
    bits = registry(index)
    lines = ['enum class Tag : std::uint64_t {']
    lines += [f'T_{key}=1ULL<<{bit},' for key,bit in bits.items()]
    lines += ['};','struct Target {Guid guid;unsigned kind;std::uint64_t tags;};',
              'struct Ammo {Guid guid;unsigned kind;std::uint64_t tags;Guid projectile;};']
    entities = {r['id']:r['guid'] for r in index['targets']}

    def guid(s):
        return '{{'+','.join(map(str,bytes.fromhex(s)))+'}}'

    for key,typ in [('ammo','Ammo'),('targets','Target')]:
        rows = sorted(index[key],key=lambda row:row['guid'])
        lines.append(f'inline constexpr std::array<{typ},{len(rows)}> {key}{{{{')
        for row in rows:
            mask = sum(1 << bits[t] for t in row['tags'])
            tail = ''
            if key=='ammo':
                tail = ',' + (guid(entities[row['entity']]) if 'entity' in row else '{}')
            lines.append(f'{typ}{{{guid(row["guid"])},{Kind[row["kind"]].value},0x{mask:x}ULL{tail}}},')
        lines.append('}};')
    return lines
