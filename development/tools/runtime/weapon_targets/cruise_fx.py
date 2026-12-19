"""A private power-five variant of the retail missile propulsion action."""
import math
import struct
from weapon_targets.aps import APSEditor
from weapon_targets.artillery_fx import BASE, expose
from weapon_targets.c625 import appearance
from weapon_targets.shot_fx import paths

ANCHOR = 'Fx_Reacteur_02'
PATH = BASE + ('RD_AKD20_PropulsionOn',)
KEY = 'weapon-targets/akd20/fx/'
# World-space particles travel apart as the aircraft moves. At 52000 units/s,
# 80 ms leaves roughly 4160 units of history behind the hot core.
WIDTH, LIFE, RATE = 1.8, .08, 120
RACK = [(657.848, -590.454, -493.929), (657.848, 590.454, -493.929),
        (95.655, -1409.394, -525.670), (95.655, 1409.394, -525.670),
        (-396.970, -2159.637, -489.364), (-396.970, 2159.637, -489.364)]


def align(spk, verify=False):
    """Check the bomber rails and move only the unused second exhaust locator."""
    table, size, count, base = struct.unpack_from('<4I', spk, 176)
    assert size == 8*count and spk[:8] == b'MESHPCPC'
    out = bytearray(spk)

    def entries(pos, end, prefix=b''):
        while pos < end:
            skip, length = struct.unpack_from('<II', spk, pos)
            stop = pos+length if length else end
            assert pos < stop <= end
            if skip:
                name = spk[pos+8:pos+skip].split(b'\0')[0]
                yield from entries(pos+skip, stop, prefix+name)
            else:
                idx, = struct.unpack_from('<H', spk, pos+38)
                yield prefix+spk[pos+40:stop].split(b'\0')[0], idx
            pos = stop

    found = set()
    for path, idx in entries(220, 220+struct.unpack_from('<I', spk, 56)[0]):
        name = path.split(b'\\')[-1]
        if not name.startswith((b'zz_xju9_xyj83_chi', b'zz_xju9_fh6k_chi')):
            continue
        found.add(name)
        assert idx < count
        offset, length = struct.unpack_from('<II', spk, table+8*idx)
        p = base+offset
        _, n, mat, parents, order, start = struct.unpack_from('<6I', spk, p)
        sizes = struct.unpack_from(f'<{n}H', spk, p+36)
        assert start+sum(sizes) <= length and parents-mat == n*144
        labels = [spk[p+start+sum(sizes[:i]):p+start+sum(sizes[:i+1])] for i in range(n)]
        indices = dict(zip(labels, struct.unpack_from(f'<{n}i', spk, p+order)))
        if b'fh6k' in name:
            for j, expected in enumerate(RACK, 1):
                pos = p+mat+(2*n+indices[f'aa_1_{j}'.encode()])*48
                assert math.dist(struct.unpack_from('<12f', spk, pos)[3::4], expected) < .01
            continue
        i = indices[ANCHOR.lower().encode()]
        assert 0 < i < n
        for bank, sign in enumerate((-1, 1, 1)):
            pos = p+mat+(bank*n+i)*48
            target = (-5.14/2*217.3985*sign, 0., 0.)
            old = (-217.3985*sign, 0., 132.613*sign)
            assert math.dist(struct.unpack_from('<12f', spk, pos)[3::4], target if verify else old) < .01
            for axis, value in enumerate(target):
                struct.pack_into('<f', out, pos+12+axis*16, value)
    assert len(found) == 6
    return bytes(out)


def template(db, report):
    return appearance(db, dict(db.read(report['cruise']['entity'])['Modules'])['ApparenceModel'])


def build(packed, effects, report):
    e, f = APSEditor(packed), APSEditor(effects)
    art = template(e.db, report)
    actions = e.db.read(art)['Actions']
    imp = len(paths(packed, 'IMPR'))

    def copy(editor, i, suffix='', **changes):
        return editor.ref(editor.patch(editor.clone(i, KEY+str(i)+suffix), **changes))

    # Only the spray source tracks the motor. Sample position and the local
    # X axis once at birth instead of rotating the entire history every frame.
    assert f.db.read(3273) == dict(InitFunction={'import':18},Field={'import':19})
    assert f.db.read(1799) == dict(InitFunction={'import':44},Field={'import':40})
    init = f.db.read(5820)['Initialisers']
    assert init == [f.ref(1425), f.ref(5838)]
    evolve = f.db.read(5853)['Evolvers']
    assert evolve[0] == f.ref(96) and evolve[-2:] == [f.ref(1449),f.ref(5859)]
    scale = copy(f, 126, 'scale', Value=WIDTH)
    enlarged = copy(f, 1460, Param0=f.ref(1460), Param1=scale)
    cache = {1435: copy(f, 1435, InitFunction=copy(f, 126, Value=300.*WIDTH)),
             1445: copy(f, 1445, EvolveFunction=enlarged),
             5821: copy(f, 5821, Value=LIFE)}

    def flame(v):
        if isinstance(v, list):
            return [flame(x) for x in v]
        if not isinstance(v, dict) or 'ref' not in v:
            return v
        i = v['ref']
        if i not in cache:
            changes = {k: new for k, x in f.db.read(i).items() if (new := flame(x)) != x}
            if i == 5820:
                changes['Initialisers'] += [f.ref(3273), f.ref(1799)]
            if i == 5853:
                changes['Evolvers'] = [x for x in changes['Evolvers'] if x not in (f.ref(96), f.ref(1449))]
            if i == 5808:
                # 2050 is also the retail stretch multiplier. Do not replace
                # every reference to it when changing the emission rate.
                changes['Frequency'] = copy(f, 2050, Value=RATE)
            cache[i] = copy(f, i, **changes) if changes else v
        return cache[i]

    parts = f.db.read(5675)['Actions']
    assert parts[2] == f.ref(5698)
    parts[2] = flame(parts[2])
    branches = f.db.read(5667)['Actions']
    assert branches[-1] == f.ref(5675)
    branches[-1] = copy(f, 5675, Actions=parts)
    selector = copy(f, 5667, Actions=branches)
    root = copy(f, 5661, _ShortDatabaseName=PATH[-1], Actions=[selector])['ref']
    if root not in f.topo:
        f.topo.append(root)
    for j, event in enumerate(('fx_propulsion_on', 'fx_propulsion_off')):
        key, old = actions[j]
        assert key == [event]
        launch = e.db.read(old['ref'])['ActionDescriptor']['ref']
        call = e.db.read(launch)['EffetToLaunch']
        assert e.db.read(call['ref'])['Action'] == {'import': 188+j}
        if j == 0:
            call = copy(e, call['ref'], Action={'import': imp})
        link = copy(e, launch, SousMobile=ANCHOR, EffetToLaunch=call)
        actions[j][1] = copy(e, old['ref'], ActionDescriptor=link)
    e.patch(art, Actions=actions)
    packed, after = e.finish()
    return expose(packed, 'IMPR', imp, PATH), after, expose(f.finish()[0], 'EXPR', root, PATH)


def verify(db, packed, fx, effects, report):
    def read(ref):
        return fx.read(ref['ref'])
    actions = db.read(template(db, report))['Actions']
    for j, dest in enumerate((paths(packed, 'IMPR')[PATH], 189)):
        launch = db.read(db.read(actions[j][1]['ref'])['ActionDescriptor']['ref'])
        call = db.read(launch['EffetToLaunch']['ref'])
        assert launch['SousMobile'] == ANCHOR and call['Action'] == {'import': dest}
        assert db.read(dict(call['NamedParams'])['parPower']['ref'])['Value'] == 5.
    root = paths(effects, 'EXPR')[PATH]
    selector = read(fx.read(root)['Actions'][0])
    parts = read(selector['Actions'][-1])['Actions']
    stock = fx.read(5675)['Actions']
    assert parts[:2]+parts[3:] == stock[:2]+stock[3:]
    flame = read(read(parts[2])['Spawner'])
    spray = read(read(read(flame['ParticleDescriptor'])['Evolver'])['Evolvers'][1])
    emitter = read(spray['Spawner'])
    assert read(spray['Frequency'])['Value'] == RATE
    assert spray['MaxSpawnedParticleLifetime'] == emitter['ParticleLifetime']
    assert math.isclose(read(emitter['ParticleLifetime'])['Value'], LIFE, abs_tol=.001)
    init = read(read(emitter['Initialisers'][1])['Initialisers'][0])
    assert read(init['InitFunction'])['Value'] == WIDTH*300.
    assert emitter['Initialisers'][-2:] == [{'ref':3273}, {'ref':1799}]
    evolvers = read(read(emitter['ParticleDescriptor'])['Evolver'])['Evolvers']
    assert evolvers[1:] == [{'ref':i} for i in (5857,5870,1448,5859)]
    size = read(evolvers[0])
    mul = read(size['EvolveFunction'])
    assert mul['Param0'] == {'ref': 1460} and math.isclose(read(mul['Param1'])['Value'], WIDTH, abs_tol=.001)
    print('PASS AKD-20 world-space flame, position and direction sampled once, size x1.8')
