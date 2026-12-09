import sys
from pathlib import Path
sys.path[:0]=['development/tools/controller','development/tools/audit']
from formats import Edat
inner=Edat(Path('development/build/modeling/ztq15/deploy/commoninterface-original.ppk'))
names=[n for n in inner.entries if 'unitsicons' in n.lower() and ('ztz' in n.lower() or 't90' in n.lower())]
for n in names: print(n)
print('--- otan last')
otan=sorted(n for n in inner.entries if 'unitsicons' in n.lower() and '\\otan\\' in n)
print(otan[-5:])
