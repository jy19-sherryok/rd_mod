import os, sys
from pathlib import Path
root=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(root/'development/build/source-game')
sys.path[:0]=['development/tools/controller','development/tools/audit']
from formats import Edat
from scenario import portrait
inner=Edat(Path('development/build/modeling/ztq15/deploy/commoninterface-original.ppk'))
template=r'pc\texture\assets\2d\interface\common\unitsicons\otan\zippo.tgv'
full=r'pc\texture\assets\2d\interface\common\unitsicons\otan\zz_xju9_ztq15_chi.tgv'
tgv=portrait(inner.get(template), Path('development/build/modeling/ztq15/deploy/ztq15-card.png'), Path('development/build/modeling/ztq15/deploy/preview.png'))
path=Path('development/build/modeling/ztq15/deploy/inner-test.ppk')
path.write_bytes(Path('development/build/modeling/ztq15/deploy/commoninterface-original.ppk').read_bytes())
a=Edat(path)
try:
    a.add_sibling(path, template, full, tgv)
    check=Edat(path)
    print('OK', len(check.get(full)), full in check.entries)
except Exception as e:
    print('ERR', e)

