import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/runtime/fpv'))
from build_data import Editor,Edat,ROOT,dictionary
game=Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
ui=Editor(Edat(game/'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(r'pc\ndf\patchable\ui\components.ndfbin')).db
for i in (90,92,327,391):
 print('OBJECT',i,ui.cls(i),json.dumps(ui.read(i)))
for path in (game/'Data/WarGame/PC/116084/130278/ZZ_Win.dat',game/'Data/WarGame/PC/48574/ZZ_Win.dat'):
 arc=Edat(path)
 for n in arc.entries:
  if '\\dev\\' not in n or not n.endswith('.dic'):continue
  for t,txt in dictionary(arc.get(n)).items():
   s=txt.decode('utf-16le',errors='replace')
   if s in ('BLUFOR','REDFOR','NATO','PACT','WARSAW PACT') or s.startswith(('#NATO ','#PACT ')):
    alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz';v=int.from_bytes(t,'little');k=''
    while v:
     v,c=divmod(v,64);k=('?' if not c else alphabet[c-1])+k
    print('LOCALISATION',path.name,n,t.hex(),k,ascii(s))
