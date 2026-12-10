exec(open('development/build/air-command/probe_data.py').read().split('for name in a.entries:')[0])
from collections import Counter
d=Editor(a.get(MEMBER)).db
counts=Counter(d.cls(i) for i in range(len(d.o)))
def has9(v):
 if type(v)==int:return v==9
 if isinstance(v,list):return any(has9(e) for e in v)
 if isinstance(v,dict):return any(has9(e) for k,e in v.items() if k not in ('ref','token','guid'))
 return False
for i in range(len(d.o)):
 cls=d.cls(i)
 if counts[cls]>30:continue
 try:r=d.read(i)
 except (ValueError,IndexError,AssertionError):continue
 if has9(r):print(i,cls,repr(r)[:2500])
