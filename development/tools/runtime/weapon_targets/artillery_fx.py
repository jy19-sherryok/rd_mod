"""Own the HE tracer on a shot proxy. Preserve native muzzle events and impact rules."""
from collections import defaultdict
import struct

from fpv.build_data import unpack_ndf, pack_ndf, replace_sections
from reader import names
from weapon_targets.aps import APSEditor
from weapon_targets.shot_fx import mounts, paths

BASE = ('$', 'GFX', 'Everything')
LAUNCH = BASE + ('FX_Tir_Artillerie',)
TRACER = BASE + ('RD_ArtilleryTracer',)
KEY = 'weapon-targets/owned-artillery/'


def expose(packed, section, oid, path=TRACER):
    """Add one named import/export while retaining all existing path and object IDs."""
    original = paths(packed, section)
    assert path[:-1] in (BASE,("$","VFX_Bank")) and path not in original
    raw, sections = unpack_ndf(packed)
    def part(name):
        start, size = sections[name]
        return bytes(raw[start:start+size])
    tokens, tree = names(part('TRAN')), part(section)
    def read(offset):
        token, value, count = struct.unpack_from('<III', tree, offset)
        offsets = struct.unpack_from(f'<{count}I', tree, offset+12)
        return token, value, [read(offset+12+x) for x in offsets]
    def encode(node):
        token, value, children = node
        offsets, data = [], bytearray()
        for child in children:
            offsets.append(4*len(children)+len(data))
            data.extend(encode(child))
        return struct.pack(f'<III{len(children)}I', token, value, len(children), *offsets) + data
    root = parent = read(0)
    assert tokens[root[0]] == BASE[0]
    for name in path[1:-1]:
        parent = next(x for x in parent[2] if tokens[x[0]] == name)
    parent[2].append((len(tokens), oid, []))
    name = path[-1].encode('ascii')
    updated = pack_ndf(replace_sections(raw, sections, {
        section: encode(root), 'TRAN': part('TRAN') + struct.pack('<I', len(name)) + name}))
    assert paths(updated, section) == {**original, path: oid}
    return updated


def bindings(db, packed):
    imports = paths(packed, 'IMPR')
    calls = defaultdict(set)
    ammo = {i for i in range(len(db.o)) if db.cls(i) == 'TAmmunition'}
    for uid, aid, imp in mounts(db, ammo):
        calls[aid].add(imp)
    launches={imports[LAUNCH]}
    blue=BASE+('RD_Link_'+LAUNCH[-1],)
    if blue in imports:
        launches.add(imports[blue])
    artillery = {aid for aid, ids in calls.items() if ids & launches}
    # A shared ammunition descriptor cannot select two different proxy visuals.
    assert 85029 in artillery
    for aid in artillery:
        assert len(calls[aid])==1 and db.read(aid)['TirIndirect']
    return artillery


def build(packed, gamefx, result):
    e, f = APSEditor(packed), APSEditor(gamefx)
    d, ref = e.db, e.ref
    selected = bindings(d, packed)
    assert len(selected) == 129
    launch = paths(gamefx, 'EXPR')[LAUNCH]
    assert launch == 7136 and f.db.read(launch)['Actions'] == [ref(7078), ref(7079)]
    # Leave shared 7078 (including ordinary direct HE), 7083 and 7085 untouched.
    f.patch(launch, Actions=[ref(7079)])
    # Reuse the HE mobile-bound particle and trail evolver. No second interpolator,
    # detached shot, or indefinitely looping flight sound on the proxy.
    effect = f.clone(7085, KEY+'tracer')
    f.patch(effect, _ShortDatabaseName=TRACER[-1], Actions=[ref(7087), ref(177)])
    if effect not in f.topo:
        f.topo.append(effect)
    gamefx = expose(f.finish()[0], 'EXPR', effect)
    imports = paths(packed, 'IMPR')
    imp = max(imports.values()) + 1
    assert imp == len(imports)
    # Mobile lifetime belongs to the depiction, as on retail missile propulsion.
    # The long particle timeout only caps its lifespan. No detached destination.
    call = e.clone(112715, KEY+'call')
    e.patch(call, Action={'import': imp}, NamedParams=[
        ['parPower', ref(106372)], ['parShotOnGround', ref(103335)],
        ['parFlyDuration', ref(114018)], ['parSpeedMagnitude', ref(108460)]])
    event = e.clone(111941, KEY+'event')
    e.patch(event, ActionDescriptor=ref(call))
    blank = e.clone(100742, KEY+'no-mesh')
    e.patch(blank, SelectorId='high')
    template = e.clone(111735, KEY+'template')
    e.patch(template, DepictionAlternatives=[ref(blank)],
            Actions=[[['fx_propulsion_on'], ref(event)]])
    carrier = e.clone(109418, KEY+'carrier')
    e.patch(carrier, DepictionTemplate=ref(template))
    app = e.clone(106264, KEY+'appearance')
    e.patch(app, Depiction=ref(carrier), PickableObject=False)
    common = result['proxies']['5']
    proxy = e.clone(common, KEY+'proxy')
    assert proxy in e.topo
    e.patch(proxy, Modules=d.read(common)['Modules']+[['ApparenceModel', ref(app)]],
            ClassNameForDebug='Projectile_RD_WT_ARTILLERY',
            _ShortDatabaseName='Descriptor_Projectile_RD_WT_ARTILLERY')
    for row in result['ammunition']:
        if row['ammo'] in selected:
            assert row['missile'] == common and row['representation'] == 'native-shot-proxy'
            row['missile'] = proxy
    result['proxies']['artillery'] = proxy
    result['artillery_fx'] = dict(proxy=proxy, ammunition=sorted(selected), effect=effect)
    packed, db = e.finish()
    return expose(packed, 'IMPR', imp), db, gamefx


def verify(packed, original, gamefx, report):
    db, old, fx = (APSEditor(data).db for data in (packed, original, gamefx))
    proxy = report['proxies']['artillery']
    selected = bindings(db, packed)
    baseline = set(report['artillery_fx']['ammunition'])
    assert len(baseline) == 129 and 85029 in baseline
    copies = {item['ammo'] for roster in ('china', 'strait')
              for card in report.get(roster, {}).get('cards', [])
              for item in card.get('equipment', []) if item['source'] in baseline}
    # AKD-20 has a private Fire Pos cursor but no borrowed mortar tracer.
    if 'cruise' in report:
        managed = report['cruise']['ammo']
        assert managed in copies and managed not in selected
        copies.remove(managed)
        from weapon_targets import cruise_fx
        cruise_fx.verify(db,packed,fx,gamefx,report)
    assert selected == baseline | copies
    splits=report.get('link_fx',{}).get('splits',{})
    assert selected == {r['ammo'] for r in report['ammunition']
                        if splits.get(str(r['ammo']),r['missile']) == proxy}
    changes = {7136}
    if 'bomb_fx' in report:
        from weapon_targets import bomb_fx
        changes.update(bomb_fx.verify(packed, db, gamefx, old, fx, report))
    if 'atgm_fx' in report:
        from weapon_targets import link_atgm_fx
        link_atgm_fx.verify(db,packed,fx,gamefx,report)
    assert {i for i in range(len(old.o)) if old.o[i] != fx.o[i]} == changes
    assert fx.read(7136) == dict(old.read(7136), Actions=[{'ref': 7079}])
    mods = dict(db.read(proxy)['Modules'])
    app = db.read(mods.pop('ApparenceModel')['ref'])
    assert mods == dict(db.read(report['proxies']['5'])['Modules']) and not app['PickableObject']
    tp = db.read(db.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
    assert all('MeshDescriptor' not in db.read(x['ref']) for x in tp['DepictionAlternatives'])
    (name, event), = tp['Actions']
    assert name == ['fx_propulsion_on']
    action = db.read(db.read(event['ref'])['ActionDescriptor']['ref'])
    assert action['Action'] == {'import': paths(packed, 'IMPR')[TRACER]}
    root = paths(gamefx, 'EXPR')[TRACER]
    assert root == report['artillery_fx']['effect'] and root in APSEditor(gamefx).topo
    assert fx.read(root) == dict(old.read(7085), _ShortDatabaseName=TRACER[-1],
                                 Actions=[{'ref': 7087}, {'ref': 177}])
    assert [k for k, _ in action['NamedParams']] == [
        fx.read(a['ref'])['_ShortDatabaseName'] for a in fx.read(root)['InputParameters']]
