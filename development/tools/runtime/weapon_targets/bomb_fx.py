"""One owning depiction per dropped bomb, including cluster dispensers."""
from collections import defaultdict
from weapon_targets.aps import APSEditor
from weapon_targets.artillery_fx import BASE, expose
from weapon_targets.shot_fx import mounts, paths
from weapon_targets.classification import Kind
from weapon_targets.c625 import appearance

TRAIL = BASE + ('RD_OwnedBombTrail',)
KEY = 'weapon-targets/owned-bomb/'
LINK = 133466
# Use the actual retail bomb resources. The legacy dynamic mesh table has
# no Mk83 entry and the Aerea action references an index beyond that table.
FILES = dict(Rockeye='Mk_20_Rockeye_II', Snakeye='Mk_82_Snakeye', Mk77='Mk_77',
             Mk82='Mk_82', Mk83='Mk_83', Mk84='Mk_84', FAB500='FAB_500', FAB1000='FAB_1000')


def classify(db, packed, effects, rows):
    imports = {v:k for k,v in paths(packed, 'IMPR').items()}
    exports = paths(effects, 'EXPR')
    index = {r['ammo']:r for r in rows}
    all_ammo = {i for i in range(len(db.o)) if db.cls(i) == 'TAmmunition'}
    calls = defaultdict(set)
    for _, aid, imp in mounts(db, all_ammo):
        calls[aid].add(imports[imp])
    groups = defaultdict(set)
    for aid, row in index.items():
        if row['kind'] == Kind.GUIDED_BOMB:
            # The IL-102 inherited its donor's cosmetic FAB-500 action.
            assert calls[aid] == ({BASE + ('FX_Tir_Rocket_FAB500',)} if aid == LINK else set())
        if row['kind'] != Kind.BOMB or not calls[aid]:
            continue
        path, = calls[aid]
        assert path[-1].startswith('FX_Tir_Rocket_') and row['representation']=='native-shot-proxy'
        groups[path].add(aid)
    # Never silence a launcher that also serves an unrelated weapon.
    assert {a for a, paths_ in calls.items() if paths_.intersection(groups)} == set.union(*groups.values()) | {LINK}
    assert len(groups)==17 and sum(map(len, groups.values()))==71
    for path, aids in sorted(groups.items()):
        name = path[-1].removeprefix('FX_Tir_Rocket_')
        file = FILES.get(name, name) + '.Ase2NdfBin'
        yield name, exports[path], sorted(aids), 'GameData:/Assets/3D/Units/Ammo/Bombes/'+file


def build(packed, gamefx, result):
    e, f = APSEditor(packed), APSEditor(gamefx)
    db, ref = e.db, e.ref
    # The body is a real depiction. Only trail, wait and flight audio are
    # attached. Never emit the detached dynamic mesh (1785) a second time.
    trail = f.clone(1774, KEY+'trail')
    f.patch(trail, _ShortDatabaseName=TRAIL[-1], Actions=[ref(1784),ref(177),ref(1786)])
    if trail not in f.topo:
        f.topo.append(trail)
    imp = len(paths(packed, 'IMPR'))
    call = e.clone(112715, KEY+'call')
    e.patch(call, Action={'import':imp}, NamedParams=[
        ['parPower',ref(106709)], ['parShotOnGround',ref(103335)],
        ['parFlyDuration',ref(114018)], ['parSpeedMagnitude',ref(109755)],
        ['parMissile',ref(106674)], ['par_MeshIndex',ref(160)]])
    event = e.clone(111941, KEY+'event')
    e.patch(event, ActionDescriptor=ref(call))
    meshes = {db.read(i)['FileName']:i for i in range(len(db.o))
              if db.cls(i)=='TResourceMultiMaterialMesh'}
    common = result['proxies']['6']
    index = {r['ammo']:r for r in result['ammunition']}
    groups = {}
    for name, root, aids, file in classify(db, packed, gamefx, result['ammunition']):
        # Preserve the TBombHappening, hardpoint selection and release sound.
        assert f.db.read(root)['Actions']==[ref(root+1)]
        assert f.db.cls(root+2)=='TActionDescriptorFireAndForget'
        assert f.db.read(root+6)['Action']==ref(1774)
        f.patch(root, Actions=[])
        key = KEY+name+'/'
        dep = e.clone(112168, key+'mesh')
        e.patch(dep, MeshDescriptor=ref(meshes[file]))
        tp = e.clone(111735, key+'template')
        e.patch(tp, DepictionAlternatives=[ref(dep)], Actions=[[['fx_propulsion_on'],ref(event)]])
        carrier = e.clone(109418, key+'carrier')
        e.patch(carrier, DepictionTemplate=ref(tp))
        app = e.clone(106264, key+'app')
        e.patch(app, Depiction=ref(carrier), PickableObject=False)
        proxy = e.clone(common, key+'entity')
        assert proxy in e.topo
        e.patch(proxy, Modules=db.read(common)['Modules']+[['ApparenceModel',ref(app)]],
                ClassNameForDebug='Projectile_RD_WT_BOMB_'+name,
                _ShortDatabaseName='Descriptor_Projectile_RD_WT_BOMB_'+name)
        for aid in aids:
            assert index[aid]['missile']==common
            index[aid]['missile']=proxy
        groups[name]=dict(root=root, proxy=proxy, ammunition=aids)
    result['bomb_fx']=dict(trail=trail, groups=groups)
    packed, after = e.finish()
    return expose(packed,'IMPR',imp,TRAIL), after, expose(f.finish()[0],'EXPR',trail,TRAIL)


def verify(packed, db, effects, old, fx, report):
    data = report['bomb_fx']
    trail = paths(effects,'EXPR')[TRAIL]
    assert trail==data['trail'] and trail in APSEditor(effects).topo
    assert fx.read(trail)==dict(old.read(1774), _ShortDatabaseName=TRAIL[-1],
                                Actions=[{'ref':1784},{'ref':177},{'ref':1786}])
    imp = paths(packed,'IMPR')[TRAIL]
    index = {r['ammo']:r for r in report['ammunition']}
    common = dict(db.read(report['proxies']['6'])['Modules'])
    changed = set()
    for name, root, aids, file in classify(db, packed, effects, report['ammunition']):
        assert fx.read(root)==dict(old.read(root),Actions=[])
        changed.add(root)
        group = data['groups'][name]
        assert group['ammunition']==aids and group['root']==root
        assert {i for i,r in index.items() if r['missile']==group['proxy']}==set(aids)
        modules = dict(db.read(group['proxy'])['Modules'])
        app = modules.pop('ApparenceModel')
        assert modules==common and not db.read(app['ref'])['PickableObject']
        tp = db.read(appearance(db,app))
        dep, = tp['DepictionAlternatives']
        assert db.read(db.read(dep['ref'])['MeshDescriptor']['ref'])['FileName']==file
        (key, event), = tp['Actions']
        action = db.read(db.read(event['ref'])['ActionDescriptor']['ref'])
        assert key==['fx_propulsion_on'] and action['Action']=={'import':imp}
        assert [k for k,_ in action['NamedParams']]==[
            fx.read(x['ref'])['_ShortDatabaseName'] for x in fx.read(trail)['InputParameters']]
    for aid, row in index.items():
        if row['kind']!=Kind.GUIDED_BOMB:
            continue
        modules = dict(db.read(row['missile'])['Modules'])
        donor = dict(db.read(row['native_missile'])['Modules'])
        expected = donor['ApparenceModel']
        if db.read(row['missile']).get('ClassNameForDebug')=='Projectile_RD_GJ11_LGB':
            assert aid!=LINK and row['native_missile']==index[LINK]['native_missile']
            assert {'ammo':aid,'bomb':True} in report['china']['link_air']
            expected = dict(db.read(index[91867]['missile'])['Modules'])['ApparenceModel']
            source = dict(db.read(index[LINK]['missile'])['Modules'])
            assert modules==dict(source,ApparenceModel=expected)
        assert row['representation']=='missile' and modules['ApparenceModel']==expected
        assert 'GuidedMissile' in modules and 'Damage' in modules
    return changed
