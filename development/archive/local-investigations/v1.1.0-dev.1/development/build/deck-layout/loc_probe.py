exec(open('development/build/deck-layout/country_fields.py').read().split('for i in (')[0])
from build_data import dictionary
alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz'
def decode(t):
 v=int.from_bytes(t,'little');s=''
 while v:
  v,c=divmod(v,64)
  if not c:return '?'+s
  s=alphabet[c-1]+s
 return s
loc=Edat(Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Data/WarGame/PC/116084/130278/ZZ_Win.dat'))
for n in loc.entries:
 if not n.endswith('.dic') or '\\dev\\' not in n:continue
 for t,txt in dictionary(loc.get(n)).items():
  k=decode(t)
  if any(s in k for s in ('URSS','NLGR')):print(n,t.hex(),k,ascii(txt.decode('utf-16le')))
for i in range(len(d.o)):
 if d.cls(i)=='TUniteAuSolDescriptor':
  r=d.read(i)
  if r.get('MotherCountry')=='URSS' and r.get('Factory')==9:
   print('TANK',i,r.get('AliasName'));break
