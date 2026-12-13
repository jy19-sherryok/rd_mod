"""Native tir event and export lookup shared by build, verification and audit."""
import struct
from awacs.build_data import body
from fpv.build_data import unpack_ndf
from reader import names
from weapon_targets.c625 import appearance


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
