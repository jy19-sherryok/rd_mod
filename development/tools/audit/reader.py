import struct,zlib,re,hashlib,json,sys
from pathlib import Path
from collections import Counter
from functools import lru_cache
from paths import GAME
base_dir=GAME
source=base_dir/'Data/WarGame/PC/131544/NDF_Win.dat'
archive=source.read_bytes()
if hashlib.sha256(archive).hexdigest() != '172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b':
 raise ValueError(f"Game archive differs from the 131544 baseline: {source}")
def unpack(name):
 i=archive.index(name.encode()+b'\0')
 off,size=struct.unpack_from('<QQ',archive,i-32)
 p=struct.unpack_from('<I',archive,33)[0]+off
 d=archive[p:p+40]+zlib.decompressobj().decompress(archive[p+44:p+size])
 assert len(d)==struct.unpack_from('<Q',d,32)[0]
 toc=struct.unpack_from('<Q',d,16)[0]; assert d[toc:toc+4]==b'TOC0'
 return {k.rstrip(b'\0').decode():d[o:o+s] for k,o,s in struct.iter_unpack('<8sQQ',d[toc+8:])}
def names(raw,properties=False):
 result=[];p=0
 while p<len(raw):
  n=struct.unpack_from('<I',raw,p)[0]; p+=4
  s=raw[p:p+n].decode('latin1');p+=n
  if properties:s=(s,struct.unpack_from('<I',raw,p)[0]);p+=4
  result.append(s)
 assert p==len(raw);return result
class DB:
 def __init__(self,sec):
  self.c=names(sec['CLAS']);self.s=names(sec['STRG']);self.p=names(sec['PROP'],True)
  count=struct.unpack_from('<I',sec['CHNK'],4)[0]
  raw=sec['OBJE']
  self.o=raw.split(b'\xab'*4)
  last=self.o.pop()
  # Keep the fast path for stock archives. A GUID may end in AB immediately
  # before the terminator, shifting the following class ID by one byte.
  if last or len(self.o)!=count or b'\xab'*5 in raw:
   controller=str(Path(__file__).resolve().parents[1]/'controller')
   if controller not in sys.path:sys.path.insert(0,controller)
   from ndf_objects import scan_objects, ambiguous_split
   if last or len(self.o)!=count or ambiguous_split(self.o,len(self.c),len(self.p)):
    self.o,_=scan_objects(raw,count,len(self.c),len(self.p))
 def cls(self,i):return self.c[struct.unpack_from('<I',self.o[i])[0]]
 @lru_cache(None)
 def read(self,i):
  return self.decode(i)
 def decode(self,i,spans=None):
  raw=self.o[i]; pos=4; result={}; cls=self.cls(i)
  def readf(f):
   nonlocal pos
   v=struct.unpack_from('<'+f,raw,pos);pos+=struct.calcsize('<'+f);return v[0] if len(v)==1 else list(v)
  def val():
   t=readf('I')
   fm={0:'?',1:'B',2:'i',3:'I',4:'Q',5:'f',6:'d',11:'3f',12:'4f',13:'4B',14:'3i',24:'h',25:'H',26:'16s',29:'8s',33:'2f'}
   if t in fm:
    v=readf(fm[t]);return v.hex() if isinstance(v,bytes) else v
   if t in (7,28):return self.s[readf('I')]
   if t==8:return readf(str(readf('I'))+'s').decode('utf-16-le')
   if t==9:
    m=readf('I')
    if m==0xbbbbbbbb:
     obj,cl=readf('2I');assert self.cls(obj)==self.c[cl],(obj,cl);return {'ref':obj}
    if m==0xaaaaaaaa:return {'import':readf('I')}
    raise ValueError(hex(m))
   if t in (17,18):
    n=readf('I');return [val() if t==17 else [val(),val()] for _ in range(n)]
   if t==34:return [val(),val()]
   raise ValueError(('type',hex(t),cls,i,pos,raw[pos-8:pos+20].hex()))
  while pos<len(raw):
   k=readf('I');prop,owner=self.p[k];assert self.c[owner]==cls,(k,cls,prop,self.c[owner])
   start=pos
   result[prop]=val()
   if spans is not None:spans[prop]=(start,pos)
  assert pos==len(raw);return result
db=DB(unpack('everything.ndfbin'))
unitids=[i for i in range(len(db.o)) if db.cls(i) in ('TUniteAuSolDescriptor','TUniteDescriptor')]
if __name__=='__main__':
 for i in unitids:row=db.read(i)
 for i in [unitids[0],unitids[-1]]:
  row=db.read(i);print(i,row)
  for k,v in row['Modules']:
   if k in ('MouvementHandler','Fuel','Transporter','ApparenceModel','Supply','WeaponManager') or 'Mouv' in k or 'Fuel' in k:print(k,db.cls(v['ref']),db.read(v['ref']))
 print(len(unitids))
