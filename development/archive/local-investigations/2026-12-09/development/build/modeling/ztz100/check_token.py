import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf, dictionary
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
def read_db(p):
    raw,parts=unpack_ndf(Edat(p).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    from reader import DB
    return DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
before=read_db(ROOT/'development/build/modeling/ztz100/deploy/before/131544/NDF_Win.dat')
cand=read_db(ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat')
for name,db in (('before',before),('candidate',cand)):
    u=db.read(20067)
    print(name, 'token', u['NameInMenuToken'], 'Alias', u['AliasName'], 'Price', u['ProductionPrice'][0])
loc=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
token=bytes.fromhex('8f4f216fe94f480a')
vals=set()
for n in loc.entries:
    if n.endswith(r'\localisation\unites.dic'):
        d=dictionary(loc.get(n))
        if token in d: vals.add(d[token].decode('utf-16-le'))
print('8f4f token labels:', vals)
