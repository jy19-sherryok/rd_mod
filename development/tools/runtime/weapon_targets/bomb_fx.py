"""One owning depiction per dropped bomb, including cluster dispensers."""
from collections import defaultdict
from weapon_targets.aps import APSEditor
from weapon_targets.artillery_fx import BASE, expose
from weapon_targets.shot_fx import mounts, paths
from weapon_targets.classification import Kind
from weapon_targets.c625 import appearance

TRAIL = BASE + ('RD_OwnedBombTrail',)
BLUE = BASE + ('RD_LinkBombBlue',)
RGB = [0.125, 0.5, 1.0]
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


def link_trail(packed, effects, report, tags):
    """Private blue variant of the retail bomb particle, attached to the live entity."""
    e, f = APSEditor(packed), APSEditor(effects)
    db, ref = e.db, e.ref
    key = KEY+'link/'
    def fxcopy(i, **changes):
        return ref(f.patch(f.clone(i,key+str(i)),**changes))
    # Retail interpolates the spawned colour back to white. Tint both ends.
    blue = fxcopy(1043,Value=RGB)
    local = fxcopy(1783,InitialValue=blue)
    initial = fxcopy(1794,InitFunction=local)
    colour = fxcopy(1888,EvolveFunction=fxcopy(1892,Param2=blue))
    fade = fxcopy(1883,Evolvers=[ref(1387),ref(1887),colour,ref(1889)])
    tail = fxcopy(1832,ParticleDescriptor=fxcopy(1857,Evolver=fade))
    trail = fxcopy(1806,Spawner=tail)
    motion = fxcopy(1802,Evolvers=[ref(96),trail,ref(1807),ref(1808)])
    head = fxcopy(1787,ParticleDescriptor=fxcopy(1792,Evolver=motion),
                  Initialisers=[ref(1371),ref(67),ref(1793),initial,ref(1795),ref(1373)])
    particle = fxcopy(1784,Spawner=head)
    root = fxcopy(1774,_ShortDatabaseName=BLUE[-1],LocalVariables=[ref(1782),local],
                  Actions=[particle,ref(177)])['ref']
    if root not in f.topo:
        f.topo.append(root)
    imp = len(paths(packed,'IMPR'))
    # Reuse the verified call parameters, without a duplicate mesh or sound.
    proxy = next(iter(report['bomb_fx']['groups'].values()))['proxy']
    template = appearance(db,dict(db.read(proxy)['Modules'])['ApparenceModel'])
    (_,event), = db.read(template)['Actions']
    caller = db.read(event['ref'])['ActionDescriptor']['ref']
    call = e.patch(e.clone(caller,key+'call'),Action={'import':imp})
    on = e.patch(e.clone(event['ref'],key+'on'),ActionDescriptor=ref(call))
    ids = [a['id'] for a in tags['ammo'] if a['kind']=='GUIDED_BOMB' and 'DATALINK' in a['tags']]
    owners = {}
    rows = {a['ammo']:a for a in report['ammunition']}
    ordinary = {a['missile'] for aid,a in rows.items() if aid not in ids}
    for aid in ids:
        mid = db.read(aid)['MissileDescriptor']['ref']
        if str(mid) in owners:
            continue
        modules = dict(db.read(mid)['Modules'])
        app = modules['ApparenceModel']['ref']
        carrier = db.read(app)['Depiction']['ref']
        visual = db.read(db.read(carrier)['DepictionTemplate']['ref'])
        # IL-102 has an empty Actions list. Use a populated action map as
        # encoding template and retain the owner's selector, operators and mesh.
        prefix = key+str(mid)+'/'+str(aid)+'/'
        fields = dict(visual,Actions=[[['fx_propulsion_on'],ref(on)]])
        tp = e.patch(e.clone(111808,prefix+'template'),**fields)
        dep = e.patch(e.clone(carrier,prefix+'carrier'),DepictionTemplate=ref(tp))
        modules['ApparenceModel'] = ref(e.patch(e.clone(app,prefix+'app'),Depiction=ref(dep)))
        if mid in ordinary:
            # The same retail projectile can be mounted with and without LINK.
            mid=e.clone(mid,prefix+'linked/'+str(aid))
            e.patch(aid,MissileDescriptor=ref(mid))
            rows[aid]['missile']=mid
        e.patch(mid,Modules=list(modules.items()))
        owners[str(mid)] = app
    report['bomb_fx']['blue'] = dict(effect=root,ammo=ids,owners=owners,rgb=RGB)
    packed, after = e.finish()
    return expose(packed,'IMPR',imp,BLUE), after, expose(f.finish()[0],'EXPR',root,BLUE)


def verify_blue(db, packed, fx, effects, data):
    root=paths(effects,'EXPR')[BLUE]
    assert root==data['effect'] and root in APSEditor(effects).topo
    imp=paths(packed,'IMPR')[BLUE]
    def get(i,key,n=None):
        v=fx.read(i)[key]
        return (v if n is None else v[n])['ref']
    spawn,wait=fx.read(root)['Actions']
    assert wait=={'ref':177} and fx.cls(spawn['ref'])=='TParticleSpawnerActionBomb'
    head=get(spawn['ref'],'Spawner')
    local=get(get(head,'Initialisers',3),'InitFunction')
    assert local==get(root,'LocalVariables',1)
    colour=get(local,'InitialValue')
    assert fx.read(colour)['Value']==data['rgb']==RGB
    tail=get(get(get(get(head,'ParticleDescriptor'),'Evolver'),'Evolvers',1),'Spawner')
    child=get(tail,'ParticleDescriptor')
    assert get(child,'ParticleRenderer')==1884 and get(child,'RenderInfo')==1384
    fade=get(get(get(child,'Evolver'),'Evolvers',2),'EvolveFunction')
    assert fx.read(fade)==dict(fx.read(1892),Param2={'ref':colour})
    assert {str(db.read(a)['MissileDescriptor']['ref']) for a in data['ammo']}==set(data['owners'])
    for mid,original in data['owners'].items():
        app=dict(db.read(int(mid))['Modules'])['ApparenceModel']
        art=db.read(appearance(db,app))
        (key,event),=art['Actions']
        assert key==['fx_propulsion_on']
        assert art==dict(db.read(appearance(db,{'ref':original})),Actions=art['Actions'])
        call=db.read(db.read(event['ref'])['ActionDescriptor']['ref'])
        assert call['Action']=={'import':imp}
        assert [k for k,_ in call['NamedParams']]==[
            fx.read(x['ref'])['_ShortDatabaseName'] for x in fx.read(root)['InputParameters']]


def verify(packed, db, effects, old, fx, report):
    data = report['bomb_fx']
    if 'blue' in data:
        verify_blue(db,packed,fx,effects,data['blue'])
        assert data['blue']['ammo']==[a['id'] for a in report['ammo_tags']['ammo'] if a['kind']=='GUIDED_BOMB' and 'DATALINK' in a['tags']]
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
        splits=report.get('link_fx',{}).get('splits',{})
        assert {i for i,r in index.items() if splits.get(str(i),r['missile'])==group['proxy']}==set(aids)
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
            assert modules==dict(source,ApparenceModel=modules['ApparenceModel'])
        if aid in data.get('blue',{}).get('ammo',[]):
            assert data['blue']['owners'][str(row['missile'])]==expected['ref']
        else:
            assert modules['ApparenceModel']==expected
        assert row['representation']=='missile'
        assert 'GuidedMissile' in modules and 'Damage' in modules
    return changed
