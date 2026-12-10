import sys,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/runtime/fpv'))
from build_data import Editor,Edat,MEMBER
p=Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/131544/NDF_Win.dat')
a=Edat(p)
for name in a.entries:
 if name!=MEMBER and '\\ui\\' not in name:continue
 d=Editor(a.get(name)).db
 found=[]
 for i in range(len(d.o)):
  cls=d.cls(i)
  if not re.search(r'Aeroport|Airport|Airfield|AirCommand|AirPanel|Aviation',cls,re.I):continue
  if cls in ('TAirplaneModuleDescriptor','TAeroportModuleDescriptor','TAttacheAeroportModuleDescriptor'):continue
  try:r=d.read(i)
  except ValueError:continue
  found.append((i,cls,r))
 if found:print(name,json.dumps(found,indent=2))
d=Editor(a.get(MEMBER)).db
print('AIR PROPERTIES',[(n,d.c[c]) for n,c in d.p if re.search(r'Plane|Aero|Air|Avion',n,re.I)])
for cls in d.c:
 if re.search(r'Aeroport|Airport|Airfield|AirCommand|AirPanel|Aviation',cls,re.I):
  ids=[i for i in range(len(d.o)) if d.cls(i)==cls];print(cls,'count',len(ids),'examples',[(i,d.read(i)) for i in ids[:2]])
