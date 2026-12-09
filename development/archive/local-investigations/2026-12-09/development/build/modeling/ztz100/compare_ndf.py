"""Compare the deployed data-mod NDF with the freshly built candidate NDF."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')


def read_db(path):
    raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


deployed = read_db(GAME / 'mods/ztz85iia_model_probe/131544/NDF_Win.dat')
candidate = read_db(ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat')

for oid in (54393, 54394, 54395, 42405, 20067, 121517):
    a = deployed.read(oid)
    b = candidate.read(oid)
    print('===', oid, deployed.cls(oid), 'same' if a == b else 'DIFFERENT')
    if a != b:
        keys = set(a) | set(b)
        for key in keys:
            if a.get(key) != b.get(key):
                print('  ', key, '| deployed:', str(a.get(key))[:160])
                print('  ', ' ' * len(key), '| candidate:', str(b.get(key))[:160])
