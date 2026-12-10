import pefile,capstone
from pathlib import Path
p=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe');im=p.get_memory_mapped_image();base=p.OPTIONAL_HEADER.ImageBase
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
cs.skipdata=True
for name,start,end in [('airport-sim',0xcbf000,0xcc6100),('airport-ui',0x11c7500,0x11c9700)]:
 rows=[f'{x.address:08x} {x.mnemonic:8} {x.op_str}' for x in cs.disasm(im[start-base:end-base],start)]
 Path('development/build/air-command/'+name+'.asm').write_text('\n'.join(rows))
 print(name)
 for i,row in enumerate(rows):
  if any(row.endswith(', '+v) for v in ('9','0x12')) and any(s in row for s in ('cmp ','mov ','push ')):
   print('\n'.join(rows[max(0,i-5):i+7]))
