import sys
from pathlib import Path
sys.path[:0]=['development/tools/controller']
from formats import Edat
a=Edat(Path('development/build/modeling/ztq15/deploy/commoninterface-original.ppk'))
names=sorted(n for n in a.entries if 'unitsicons' in n and 'otan' in n and '\\z' in n.replace('unitsicons',''))
for n in names[-15:]: print(n)
