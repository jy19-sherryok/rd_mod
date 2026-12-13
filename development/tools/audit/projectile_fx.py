"""Trace native shot effects in the local build. No deployment or game launch."""
import json
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
from weapon_targets.build_data import ACTIVE, STAGE, APSEditor, Edat, MEMBER, digest
from weapon_targets.shot_fx import mounts, paths
from weapon_targets.artillery_fx import TRACER, verify
from loitering.build_data import FX_MEMBER
from reader import source


def branches(fx, root, chain=()):
    """Follow launch, particle and lifetime links only, avoiding cyclic references."""
    if root in chain:
        return
    node = fx.read(root)
    chain += (root,)
    yield chain
    for key in ('Actions', 'EffetToLaunch', 'Action', 'Spawner', 'ParticleDescriptor',
                'Evolver', 'Evolvers', 'ParticleRenderer', 'ParticleLifetime',
                'InitialValue', 'DurationInSec'):
        links = node.get(key, [])
        for link in links if isinstance(links, list) else [links]:
            if isinstance(link, dict) and 'ref' in link:
                yield from branches(fx, link['ref'], chain)


def main():
    report = json.loads((STAGE / 'report.json').read_bytes())
    candidate = STAGE / 'NDF_Win.dat'
    if digest(candidate) != report['ndf_sha256']:
        raise ValueError('Build and report disagree')
    installed = ACTIVE / '131544/NDF_Win.dat'
    archive = Edat(candidate)
    data, effects = archive.get(MEMBER), archive.get(FX_MEMBER)
    print(report['version'], 'installed NDF matches:', installed.exists() and
          digest(installed) == report['ndf_sha256'])
    original = Edat(source).get(FX_MEMBER)
    print('gamefx matches baseline:', effects == original)
    db, fx = APSEditor(data).db, APSEditor(effects).db
    imports = {i: path for path, i in paths(data, 'IMPR').items()}
    exports = paths(effects, 'EXPR')
    proxies = {row['ammo']: row['missile'] for row in report['ammunition']
               if row['representation'] == 'native-shot-proxy'}
    matches = defaultdict(set)
    for uid, aid, imp in mounts(db, proxies):
        if imports[imp] in exports:
            matches[imports[imp]].add((uid, aid))
    for path, pairs in sorted(matches.items()):
        root = exports[path]
        flights = [c for c in branches(fx, root)
                   if fx.cls(c[-1]) == 'TProjectileInterpolatorActionDescriptor'
                   and any(fx.cls(i) == 'TActionDescriptorFireAndForget' for i in c)]
        print(path[-1], 'units', len({u for u, a in pairs}), 'ammo', len({a for u, a in pairs}),
              'detached flight', flights)
        if path[-1] == 'FX_Tir_Artillerie':
            for pid in sorted({proxies[a] for u, a in pairs}):
                print('proxy', pid, list(dict(db.read(pid)['Modules'])))
            if 'artillery_fx' in report:
                verify(data, original, effects, report)
                assert not flights
                root = exports[TRACER]
                aids = {a for _, a in pairs}
                mortars = {a for a in aids if db.read(a)['TypeArme'] == 'b799dff405000000'}
                # M106 A1, MTLB 82 mm and Vasilek smoke. The loitering round
                # already owns a separate visual. Never give it a second trail.
                assert {84950, 84951, 85889, 85890, 85912} <= mortars
                assert report['loitering']['ammo'] not in aids
                assert len(mortars) == 44
                print('PASS: attached tracer', root, 'including mortar ammo', len(mortars))
                classes = {fx.cls(chain[-1]) for chain in branches(fx, root)}
                assert 'TParticleEvolver_TrailSpawner' in classes
                assert not {'TActionDescriptorFireAndForget', 'TProjectileInterpolatorActionDescriptor'} & classes
            for chain in branches(fx, root):
                i = chain[-1]
                if fx.cls(i) in ('TParticleEvolver_TrailSpawner', 'TParticleRendererTrail_NewSystem',
                                'TParticleSpawner', 'TProjectileInterpolatorActionDescriptor') or (
                        fx.read(i).get('_ShortDatabaseName') in ('FlyingTime', 'parFlyDuration')):
                    print(chain, fx.cls(i), fx.read(i))


if __name__ == '__main__':
    main()
