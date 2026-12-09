"""Merge the data mod's localisation into the freshly built localisation pack."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, dictionary, extend_dictionary

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
CANDIDATE = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/130278/131544/ZZ_Win.dat'
BEFORE = ROOT / 'development/build/modeling/ztz100/deploy/before/130278/131544/ZZ_Win.dat'
STAGE = ROOT / 'development/build/modeling/ztz100/deploy'

base = Edat(CANDIDATE)
previous = Edat(BEFORE)
changes = {}
for name in base.entries:
    if not name.endswith(r'\localisation\unites.dic'):
        continue
    old = dictionary(previous.get(name)) if name in previous.entries else {}
    new = dictionary(base.get(name))
    replacements = {token: value for token, value in new.items() if token in old and old[token] != value}
    additions = {token: value for token, value in new.items() if token not in old}
    back = {token: value for token, value in old.items() if token not in new}
    if back or replacements:
        changes[name] = dict(replacements=len(replacements), additions=len(additions), previous_only=len(back))
print(json.dumps(changes, indent=1)[:2000])

if '--install' not in sys.argv:
    raise SystemExit(0)
