import struct
from pathlib import Path
import pefile,capstone
d=Path(r'C:/Users/xnovo/AppData/Local/Temp/131544_Wargame Final_d3b.dmp').read_bytes()
n,rva=struct.unpack_from('<II',d,8)
s={t:(size,r) for t,size,r in struct.iter_unpack('<III',d[rva:rva+n*12])}
exc=s[6][1]; tid=struct.unpack_from('<I',d,exc)[0]
cr=struct.unpack_from('<II',d,exc+160)[1]
reg={k:struct.unpack_from('<I',d,cr+v)[0] for k,v in dict(edi=156,esi=160,ebx=164,edx=168,ecx=172,eax=176,ebp=180,eip=184,esp=196).items()}
print({k:hex(v) for k,v in reg.items()})
pe=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe'); image=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
def dis(addr,count=80):
 for i in md.disasm(image[addr-0x400000:addr-0x400000+count],addr): print(hex(i.address),i.mnemonic,i.op_str)
dis(reg['eip']-16,50)
r=s[3][1];count=struct.unpack_from('<I',d,r)[0]
for i in range(count):
 t,_,_,_,_,base,length,loc,_,_=struct.unpack_from('<IIIIQQIIII',d,r+4+i*48)
 if t!=tid:continue
 if not loc:
  mr=s[5][1]; mc=struct.unpack_from('<I',d,mr)[0]
  for j in range(mc):
   mb,ml,mo=struct.unpack_from('<QII',d,mr+4+j*16)
   if mb<=reg['esp']<mb+ml:
    base,length,loc=mb,ml,mo; break
 def u(a):return struct.unpack_from('<I',d,loc+a-base)[0]
 frame=reg['ebp']; print('frames')
 for _ in range(18):
  if not base<=frame<base+length-8:break
  ret=u(frame+4);print(hex(frame),hex(ret))
  if 0x400000<=ret<0x1800000:dis(ret-10,20)
  frame=u(frame)
 print('stack',hex(base),length,hex(loc),d[loc:loc+160].hex())
 print('stack candidates',[(hex(base+j),hex(struct.unpack_from('<I',d,loc+j)[0])) for j in range(max(reg['esp']-base,0),min(reg['esp']-base+320,length),4) if 0x400000<=struct.unpack_from('<I',d,loc+j)[0]<0x1800000])
 break
