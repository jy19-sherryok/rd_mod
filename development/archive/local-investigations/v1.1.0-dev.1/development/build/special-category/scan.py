from pathlib import Path
import pefile,capstone,re,json
p=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe');d=p.get_memory_mapped_image();b=0x400000
dis=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
dis.skipdata=True
out=[]
for lo,hi in [(0xbc0000,0xc10000),(0x1320000,0x1360000)]:
 ins=list(dis.disasm(d[lo-b:hi-b],lo))
 for i,x in enumerate(ins):
  if ' + 0xa8]' in x.op_str:
   out.append('\n'.join(f'{a.address:08x} {a.mnemonic} {a.op_str}' for a in ins[max(0,i-2):i+8]))
Path(__file__).with_name('scan.txt').write_text('\n\n'.join(out))
print('\n\n'.join(out))
