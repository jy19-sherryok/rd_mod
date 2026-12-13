"""Trace native shot effects in the local build. No deployment or game launch."""
import json
from collections import defaultdict
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
from weapon_targets.build_data import ACTIVE, STAGE, APSEditor, Edat, MEMBER, body, digest
from weapon_targets.c625 import appearance
from fpv.build_data import unpack_ndf
from loitering.build_data import FX_MEMBER
from reader import names, source


def paths(packed, key):
    """Match imports to exports by full NDF path, not numeric object ID."""
    raw, sections = unpack_ndf(packed)
    def section(name):
        start, size = sections[name]
        return raw[start:start + size]
    tokens = names(bytes(section('TRAN')))
    tree = section(key)

    def visit(offset=0, prefix=()):
        token, oid, count = struct.unpack_from('<III', tree, offset)
        path = prefix + (tokens[token],)
        if oid != 0xffffffff:
            yield path, oid
        for delta in struct.unpack_from(f'<{count}I', tree, offset + 12):
            yield from visit(offset + 12 + delta, path)
    return dict(visit())


def effect_calls(db, event):
    item = db.read(event)
    for child in item.get('SubHappenings', []):
        yield from effect_calls(db, child['ref'])
    if 'ActionDescriptor' in item:
        action = db.read(item['ActionDescriptor']['ref'])
        if 'EffetToLaunch' in action:
            action = db.read(action['EffetToLaunch']['ref'])
        if 'import' in action.get('Action', {}):
            yield action['Action']['import']


def mounts(db, ammo):
    # Only top-level tir actions. Child depictions and other events are out of scope.
    for uid in range(len(db.o)):
        if db.cls(uid) != 'TUniteAuSolDescriptor':
            continue
        modules = dict(db.read(uid)['Modules'])
        if not {'WeaponManager', 'ApparenceModel'} <= modules.keys():
            continue
        manager = db.read(body(db, modules['WeaponManager']))
        art = db.read(appearance(db, modules['ApparenceModel']))
        for turret in manager.get('TurretDescriptorList', []):
            for weapon in db.read(turret['ref']).get('MountedWeaponDescriptorList', []):
                mount = db.read(weapon['ref'])
                aid = mount.get('Ammunition', {}).get('ref')
                if aid not in ammo:
                    continue
                for event, action in art.get('Actions', []):
                    if event[:2] == [mount.get('EffectTag'), 'tir']:
                        for imp in effect_calls(db, action['ref']):
                            yield uid, aid, imp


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
    print('gamefx matches baseline:', effects == Edat(source).get(FX_MEMBER))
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
            for chain in branches(fx, root):
                i = chain[-1]
                if fx.cls(i) in ('TParticleEvolver_TrailSpawner', 'TParticleRendererTrail_NewSystem',
                                'TParticleSpawner', 'TProjectileInterpolatorActionDescriptor') or (
                        fx.read(i).get('_ShortDatabaseName') in ('FlyingTime', 'parFlyDuration')):
                    print(chain, fx.cls(i), fx.read(i))


if __name__ == '__main__':
    main()
