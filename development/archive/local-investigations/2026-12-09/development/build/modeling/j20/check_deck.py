import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw,parts=unpack_ndf(Edat(GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
hits=[]
for i in range(len(db.o)):
    try:
        row=db.read(i)
    except Exception:
        continue
    s=str(row.get('ClassNameForDebug',''))
    if 'Avia2' in s and 'Deck' in s:
        hits.append((i,s,row))
print('deck objects:', [(i,s) for i,s,_ in hits][:10])
for i,s,row in hits[:2]:
    text=str(row)
    print(s, 'contains 126388:', '126388' in text, '| keys', list(row)[:10])
