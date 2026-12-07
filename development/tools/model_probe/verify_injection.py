"""Read-only checks of the installed probe and its unit appearance graph."""
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
DEV = ROOT / 'development'
os.environ['WGRD_GAME_DIR'] = str(DEV / 'build/source-game')
sys.path[:0] = [str(DEV / 'tools/controller'), str(DEV / 'tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    audit = DEV / 'build/modeling/m1-injection'
    before = json.loads((audit / 'before.json').read_text(encoding='utf8'))
    installed = json.loads((audit / 'installed.json').read_text(encoding='utf8'))
    game = Path(installed['game'])
    assert digest(ROOT / 'release/RDController.exe') == installed['controller_sha256'], 'Controller changed'
    profile = ET.parse(installed['profile']).getroot()
    assert profile.tag == 'modelLoader' and profile.get('enabled') == 'true'
    assert Path(profile.get('game')).resolve() == game.resolve()
    objects = Path(installed['profile']).parent / 'objects'
    for item in profile.findall('file'):
        assert digest(objects / item.get('sha256')) == item.get('sha256'), 'Missing loader backup'
    for row in installed['installed']:
        assert digest(game / row['path']) == row['sha256'], row['path']
    for row in before['targets']:
        if row['exists']:
            assert digest(game / row['path']) == row['sha256'], row['path']
    pack = game / 'mods/ztz85iia_model_probe/131544/NDF_Win.dat'
    raw, parts = unpack_ndf(Edat(pack).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    db = DB({n: bytes(raw[o:o+s]) for n, (o, s) in parts.items()})
    matches = [(i, db.read(i)) for i in range(len(db.o))
               if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_Type_85_IIA_CHI']
    assert len(matches) == 1, 'Target unit identity changed'
    uid, unit = matches[0]
    appearance = next(v['ref'] for k, v in unit['Modules'] if k == 'ApparenceModel')
    seen, rows = set(), []

    def visit(value):
        if isinstance(value, dict):
            if set(value) == {'ref'} and value['ref'] not in seen:
                i = value['ref']; seen.add(i)
                row = db.read(i)
                if any(k in row for k in ('Mesh', 'FileName', 'ZAxisNode', 'YAxisNode')):
                    rows.append({'object': i, 'class': db.cls(i), 'fields': row})
                visit(row)
            else:
                for child in value.values():
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit({'ref': appearance})
    authored = [s for s in db.s if 'm1_rigid_probe' in s.lower() or 'type_85_iia_chi' in s.lower()]
    assert authored and rows, 'No authored model/appearance records'
    mesh_paths = [r['fields']['FileName'] for r in rows
                  if r['class'] == 'TResourceMultiMaterialMesh' and 'FileName' in r['fields']]
    assert len(mesh_paths) >= 3 and all('/ZZ_Type_85_IIA_CHI' in s for s in mesh_paths), 'Target still uses retail mesh'
    previous_paths = {r['path'] for r in before['inventory']}
    new_paths = sorted(p.relative_to(game).as_posix() for p in game.rglob('*')
                       if p.is_file() and p.relative_to(game).as_posix() not in previous_paths)
    result = dict(result='PASS', unit_id=uid, unit_name='ZTZ-85-IIA', price=unit.get('ProductionPrice'),
                  appearance_object=appearance, appearance_records=rows, authored_strings=authored,
                  verified_files=len(installed['installed']), base_archives_unchanged=True,
                  loader_backups_verified=True, controller_verified=True,
                  mesh_paths=mesh_paths, new_game_paths=new_paths, game_launched=False)
    (audit / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print('PASS: installed files, unchanged base archives, unique ZTZ-85-IIA appearance graph')
    print('unit:', uid, '; appearance:', appearance, '; new files:', len(new_paths))


if __name__ == '__main__':
    main()
