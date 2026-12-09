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

for oid in (29442, 42404, 54393, 58991, 59082, 58993, 59334, 59083, 59042, 58997, 59043, 34410, 42405, 29446):
    print('---', oid, db.cls(oid))
    print(db.read(oid))
