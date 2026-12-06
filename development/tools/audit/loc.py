from edat import *
root=source.parent.parent
def loc():
 paths={}
 for p in sorted(root.rglob('ZZ_Win.dat'),key=lambda x:tuple(int(v) for v in x.relative_to(root).parts if v.isdecimal())):
  for n,off,sz in files(p):
   if n.startswith('pc\\localisation\\us\\') and n.endswith('.dic'):paths[n]=(p,off,sz)
 lookup={}
 for n,(p,off,sz) in paths.items():
  with p.open('rb') as f:f.seek(off);d=f.read(sz)
  if d[:4]!=b'TRAD':continue
  for i in range(struct.unpack_from('<I',d,4)[0]):
   token,at,size=struct.unpack_from('<8sII',d,8+i*16);txt=d[at:at+size*2].decode('utf-16-le',errors='replace')
   if txt:lookup[token.hex()]=txt
 return lookup
if __name__=='__main__':
 l=loc();print(len(l));print([(i,l.get(db.read(i).get('NameInMenuToken'))) for i in [18633,18876,20275,20279,20527]])
 allc=Counter(db.cls(i) for i in range(len(db.o)))
 for t in ['TAmmunition','TMountedWeaponDescriptor','TModernWarfareHitRollRule','TModernWarfareCommonDamageDescriptor','TArmorDescriptor','TBlindageProperties','TModuleSelector']:
  for i in range(len(db.o)):
   if db.cls(i)==t:db.read(i)
  print(t,allc[t])
 print([row for row in files(source) if 'gdconstanteoriginal' in row[0]])
