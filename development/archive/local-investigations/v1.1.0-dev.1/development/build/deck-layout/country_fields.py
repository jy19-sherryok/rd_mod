import sys,json,struct,pefile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/runtime/fpv'))
from build_data import Editor,Edat,MEMBER
p=Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/131544/NDF_Win.dat')
e=Editor(Edat(p).get(MEMBER));d=e.db
for i in (121517,):
 r=d.read(i)
 if i==122358:r={k:(str(v)[:200] if 'Ids' in k else v) for k,v in r.items()}
 if i==121517:
  from collections import Counter
  print(Counter(tuple(sorted(d.read(v['ref']))) for v in r['ValidCombinations']))
  print([d.read(v['ref']) for v in r['ValidCombinations'] if any(x in str(d.read(v['ref'])) for x in ('URSS','NLGR'))][:35])
  continue
 print(i,d.cls(i),json.dumps(r))
 if i in (18758,18761,19545):
  for n,v in r['Modules']:
   if n not in ('CompanyUnit','TypeUnit'):continue
   s=d.read(v['ref']);b=d.read(s['Default']['ref']);print(n,v,s,b)
   if n=='CompanyUnit':print('COMPANY',d.read(b['CompanyDescriptor']['ref']))
pe=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe');im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
for off in range(0x1db0ee0,0x1db0fc0,4):
 v=struct.unpack_from('<I',im,off-base)[0]
 if base<=v<base+len(im):s=im[v-base:v-base+100].split(b'\0')[0];print(hex(off),hex(v),repr(s))
