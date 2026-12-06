from reader import *
def files(path):
 with open(path,'rb') as f:
  h=f.read(64)
  if len(h)<64 or h[:4]!=b'edat':return []
  idx,size,data=struct.unpack_from('<3I',h,25);f.seek(idx);b=f.read(size)
  def walk(a,end,parent):
   while a<end:
    head,span=struct.unpack_from('<II',b,a);stop=a+span if span else end
    if head:
     name=b[a+8:a+head].split(b'\0')[0].decode('latin1');yield from walk(a+head,stop,parent+name)
    else:
     off,sz=struct.unpack_from('<QQ',b,a+8);name=b[a+40:stop].split(b'\0')[0].decode('latin1');yield parent+name,data+off,sz
    a=stop
  return list(walk(0,len(b),''))
if __name__=='__main__':
 p=source.parent.parent/'130278/131544/ZZ_Win.dat'
 for name,off,sz in files(p):
  if 'us' in name or 'uk' in name or 'dev' in name:
   with open(p,'rb') as f:f.seek(off);print(name,sz,f.read(64))
 print([str(p.relative_to(base_dir)) for p in base_dir.rglob('NDF_Win.dat') if '131544' in str(p)])
