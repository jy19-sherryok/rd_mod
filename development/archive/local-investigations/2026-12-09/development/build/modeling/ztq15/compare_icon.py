import os, sys, hashlib
from pathlib import Path
root=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(root/'development/build/source-game')
sys.path[:0]=['development/tools/controller','development/tools/audit']
from formats import Edat
from PIL import Image
from scenario import portrait
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
outer=Edat(GAME/'mods/ztz85iia_model_probe/116084/130278/ZZ_4.dat')
inner_path=root/'development/build/modeling/ztq15/deploy/inner-now.ppk'
inner_path.write_bytes(outer.get(r'pc\texture\pack\commoninterface.ppk'))
inner=Edat(inner_path)
entry=r'pc\texture\assets\2d\interface\common\unitsicons\otan\zz_xju9_ztq15_chi.tgv'
installed=inner.get(entry)
page=Image.open(root/'development/build/modeling/ztq15/page-clean.png').convert('RGB')
crop=page.crop((700,430,1320,850)).resize((656,336), Image.Resampling.LANCZOS)
crop.save(root/'development/build/modeling/ztq15/deploy/card-check.png')
template=inner.get(r'pc\texture\assets\2d\interface\common\unitsicons\otan\zippo.tgv')
tgv=portrait(template, root/'development/build/modeling/ztq15/deploy/card-check.png', root/'development/build/modeling/ztq15/deploy/check-preview.png')
print('installed', len(installed), hashlib.sha256(installed).hexdigest()[:12])
print('fresh    ', len(tgv), hashlib.sha256(tgv).hexdigest()[:12])
print('same', installed==tgv)
