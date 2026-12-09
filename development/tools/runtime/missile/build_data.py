"""Build a private WZ-550/HJ-9 candidate on the current combined mod; never install."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import importlib.util
import struct

_fpv_path = Path(__file__).resolve().parents[1] / 'fpv/build_data.py'
_spec = importlib.util.spec_from_file_location('_rd_fpv_builder', _fpv_path)
fpv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fpv)

ROOT = fpv.ROOT
PREFIX = 'rd_mod/missile/hj9/v1/'
WZ550, AMMO, MISSILE, MOVEMENT = 20194, 89267, 99929, 103769
ACTIVE = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def recipe(e):
    d = e.db
    assert d.read(WZ550)['AliasName'] == 'WZ-550'
    assert d.read(AMMO)['MissileDescriptor'] == {'ref': MISSILE}
    assert d.read(MISSILE)['ClassNameForDebug'] == 'Missile_HJ9_salvex4'
    assert not any(d.read(i).get('ClassNameForDebug') == 'Missile_RD_HJ9_TopAttack'
                   for i in range(len(d.o)) if 'Unite' in d.cls(i)), 'Already patched input'
    # Editor's GUID generation follows its module-level prefix. Supply our own
    # subclass rather than changing FPV globals or sharing a mutable namespace.
    ammo = e.clone(AMMO, 'ammo')
    missile = e.clone(MISSILE, 'missile')
    movement = e.clone(MOVEMENT, 'movement')
    modules = dict(d.read(MISSILE)['Modules'])
    modules['MouvementHandler'] = e.ref(movement)
    e.patch(missile, Modules=list(modules.items()), ClassNameForDebug='Missile_RD_HJ9_TopAttack',
            _ShortDatabaseName='Descriptor_Missile_RD_HJ9_TopAttack')
    e.patch(ammo, MissileDescriptor=e.ref(missile), IsFireAndForget=True)
    selector = dict(d.read(WZ550)['Modules'])['WeaponManager']['ref']
    selector_new = e.clone(selector, 'weapon-selector')
    wm = d.read(selector)['Default']['ref']
    wm_new = e.clone(wm, 'weapon-manager')
    turrets = []
    mount_count = 0
    for ti, turret_ref in enumerate(d.read(wm)['TurretDescriptorList']):
        turret = turret_ref['ref']
        mounts = d.read(turret)['MountedWeaponDescriptorList']
        if any(d.read(m['ref'])['Ammunition']['ref'] == AMMO for m in mounts):
            new_turret = e.clone(turret, f'turret/{ti}')
            new_mounts = []
            for mi, m in enumerate(mounts):
                mid = m['ref']
                if d.read(mid)['Ammunition']['ref'] == AMMO:
                    mid = e.clone(mid, f'mount/{ti}/{mi}')
                    e.patch(mid, Ammunition=e.ref(ammo)); mount_count += 1
                new_mounts.append(e.ref(mid))
            e.patch(new_turret, MountedWeaponDescriptorList=new_mounts)
            turrets.append(e.ref(new_turret))
        else:
            turrets.append(turret_ref)
    assert mount_count == 1
    e.patch(wm_new, TurretDescriptorList=turrets)
    e.patch(selector_new, Default=e.ref(wm_new))
    unit_modules = dict(d.read(WZ550)['Modules'])
    unit_modules['WeaponManager'] = e.ref(selector_new)
    e.patch(WZ550, Modules=list(unit_modules.items()))
    # Same warhead, persistent provenance for delayed damage after full climb.
    # Only the runtime contact adapter may substitute this descriptor.
    top_ammo = e.clone(AMMO, 'top-ammo')
    e.patch(top_ammo, MissileDescriptor=e.ref(missile), IsFireAndForget=True)
    if top_ammo not in e.topo:
        e.topo.append(top_ammo)
    return {'unit': WZ550, 'ammo': ammo, 'missile': missile, 'movement': movement,
            'top_ammo': top_ammo,
            'weapon_selector': selector_new, 'weapon_manager': wm_new,
            'direct_launch_range_m': 500, 'climb_immediately': True,
            'climb_seconds': 1, 'height_agl_m': 250,
            'dive_range_m': 300, 'terminal_multiplier': 1.2,
            'terminal_preempts_climb': True, 'top_armor_after_full_climb': True}


class Editor(fpv.Editor):
    def clone(self, source, key):
        # The base clone namespaces aliases and GUIDs with FPV's prefix.
        # Clone using its full key, then replace both identity and alias here.
        oid = super().clone(source, 'missile-hj9/' + key)
        old_key = fpv.PREFIX + 'missile-hj9/' + key
        del self.aliases[old_key]
        self.aliases[PREFIX + key] = oid
        if 'DescriptorId' in self.db.read(source):
            guid = hashlib.sha256((PREFIX + key).encode()).digest()[:16]
            assert not any(struct.pack('<I', 26)+guid in obj for obj in self.objects)
            self.patch(oid, DescriptorId=guid.hex())
        return oid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ndf', type=Path, default=ACTIVE/'131544/NDF_Win.dat')
    parser.add_argument('--out', type=Path, default=ROOT/'development/build/missile/data')
    parser.add_argument('--runtime-source', type=Path, default=ACTIVE/'smoke_capture.wrgp.dll',
                        help='Expected input runtime, including a pre-HJ-9 checkpoint when preparing an upgrade')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = fpv.Edat(args.ndf)
    editor = Editor(source.get(fpv.MEMBER))
    report = recipe(editor)
    packed, after = editor.finish()
    output = args.out/'NDF_Win.dat'
    source.write(output, {fpv.MEMBER: packed})
    readback = fpv.Edat(output)
    assert readback.get(fpv.MEMBER) == packed
    assert all(source.get(n) == readback.get(n) for n in source.entries if n != fpv.MEMBER)
    report.update(source_path=str(args.ndf.resolve()), source_sha256=digest(args.ndf),
                  ndf_sha256=digest(output), aliases=editor.aliases,
                  original_objects=len(editor.db.o), added_objects=len(after.o)-len(editor.db.o),
                  modified_original_objects=[WZ550], status='offline-candidate-not-installed')
    runtime_source = args.runtime_source
    report['runtime_source_path'] = str(runtime_source)
    report['runtime_source_sha256'] = digest(runtime_source)
    for key in ('ammo', 'missile', 'top_ammo'):
        report[key+'_guid'] = after.read(report[key])['DescriptorId']
    (args.out/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    header = '#pragma once\n#include <array>\n#include <cstdint>\nnamespace rd::missile::data {\n'
    for key in ('ammo', 'missile', 'top_ammo'):
        header += 'inline constexpr std::array<std::uint8_t,16> '+key+'_guid{' + ','.join(
            str(v) for v in bytes.fromhex(report[key+'_guid'])) + '};\n'
    header += '}\n'
    (args.out/'missile_data.h').write_text(header, encoding='ascii')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
