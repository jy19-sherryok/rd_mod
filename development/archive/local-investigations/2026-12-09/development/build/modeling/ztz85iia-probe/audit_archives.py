import json
import os
from pathlib import Path
import sys

dev = Path.cwd() / 'development'
os.environ['WGRD_GAME_DIR'] = str(dev / 'build/source-game')
sys.path[:0] = [str(dev / 'tools/controller'), str(dev / 'tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

game = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
mod = game / 'mods/ztz85iia_model_probe'
roots = [game / 'Data/WarGame/PC', mod]
archives = ['131544/NDF_Win.dat', '130278/131544/ZZ_1.dat']
result = {}
for root in roots:
    for archive in archives:
        pack = Edat(root / archive)
        rows = {}
        if archive.endswith('NDF_Win.dat'):
            raw, parts = unpack_ndf(pack.get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
            db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})
            unit = db.read(20066)
            assert unit['ClassNameForDebug'] == 'Unit_Type_85_IIA_CHI'
            modules = dict(unit['Modules'])
            appearance = db.read(modules['ApparenceModel']['ref'])
            depiction = db.read(appearance['Depiction']['ref'])
            template = db.read(depiction['DepictionTemplate']['ref'])
            for key in ['Operators', 'DepictionAlternatives']:
                rows[key] = []
                for ref in template[key]:
                    id_ = ref['ref']
                    fields = db.read(id_)
                    if key == 'DepictionAlternatives':
                        fields['MeshFile'] = db.read(fields['MeshDescriptor']['ref'])['FileName']
                    rows[key].append(dict(id=id_, type=db.cls(id_), fields=fields))
            rows['WeaponManager'] = modules.get('WeaponManager')
            selector = db.read(rows['WeaponManager']['ref'])
            manager = db.read(selector['Default']['ref'])
            rows['Turrets'] = [db.read(ref['ref']) for ref in manager['TurretDescriptorList']]
            rows['ChassisDescriptor'] = db.read(81244)
            rows['Actions'] = []
            for trigger, ref in template['Actions']:
                seen = set()
                fire_nodes = set()

                def scan(value):
                    if isinstance(value, str) and 'tourelle' in value.casefold():
                        fire_nodes.add(value)
                    elif isinstance(value, list):
                        for child in value:
                            scan(child)
                    elif isinstance(value, dict):
                        if set(value) == {'ref'}:
                            obj = value['ref']
                            if obj not in seen:
                                seen.add(obj)
                                scan(db.read(obj))
                        else:
                            for child in value.values():
                                scan(child)

                scan(ref)
                if fire_nodes:
                    rows['Actions'].append((trigger, sorted(fire_nodes)))
            for id_ in [58991, 59082, 58993, 59334, 59083, 59042, 58997, 59043]:
                rows.setdefault('baseline_operator_objects', []).append(dict(id=id_, type=db.cls(id_), fields=db.read(id_)))
        else:
            for name, (_, _, size) in pack.entries.items():
                lower = name.lower()
                if lower.endswith('skeleton_all.spk'):
                    data = pack.get(name)
                    rows['skeleton_all.spk'] = {token: data.lower().count(token.encode('ascii')) for token in [
                        'zz_type_85_iia_chi', 'axe_canon_01_geometry', 'trackslot_00',
                    ]}
                if ('zz_type_85_iia_chi' in lower or 'type_85_iim' in lower or 'm1_abrams_m1_abrams' in lower) and 'assets' in lower:
                    data = pack.get(name)
                    rows[name] = dict(size=size, header=data[:28].hex())
                    if lower.endswith('.ase2ndfbin'):
                        destination = sys.argv[1] and Path(sys.argv[1]).parent / ('installed-' + Path(name).name)
                        destination.write_bytes(data)
        result[f'{root.name}/{archive}'] = rows
Path(sys.argv[1]).write_text(json.dumps(result, indent=2), encoding='utf-8')
