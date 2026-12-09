import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw, parts = unpack_ndf(Edat(GAME / 'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})

seen = set()


def walk(value, depth=0):
    if depth > 5:
        return
    if isinstance(value, dict):
        if set(value) == {'ref'}:
            oid = value['ref']
            if oid in seen:
                return
            seen.add(oid)
            row = db.read(oid)
            hits = {k: v for k, v in row.items() if isinstance(v, str) and ('Fx_' in v or 'Sous' in k)}
            if hits:
                print('  ' * depth, oid, db.cls(oid), hits)
            walk(row, depth + 1)
        else:
            for v in value.values():
                walk(v, depth)
    elif isinstance(value, list):
        for v in value:
            walk(v, depth)


for oid in (61743, 61744, 61780):
    print('===', oid)
    walk({'ref': oid})
