import pefile,capstone,re,json
from pathlib import Path
p=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe');im=p.get_memory_mapped_image();base=p.OPTIONAL_HEADER.ImageBase
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
found={}
for sec in p.sections:
 if not sec.Characteristics&0x20000000:continue
 lo=sec.VirtualAddress;hi=lo+sec.Misc_VirtualSize
 for m in re.finditer(b'[\x08\x09]',im[lo:hi]):
  end=lo+m.start()+1
  for delta in range(2,8):
   start=end-delta
   ins=next(cs.disasm(im[start:end],base+start,count=1),None)
   if not ins or ins.size!=delta or ins.mnemonic!='cmp' or not ins.op_str.endswith((', 8',', 9')):continue
   if '[ebp' in ins.op_str or '[esp' in ins.op_str:continue
   if not 0xa00000<=ins.address<=0x13f0000:continue
   context=im[max(0,start-220):end+100]
   near_airport=b'\x94\x01\x00\x00' in context
   found[ins.address]={'address':hex(ins.address),'operands':ins.op_str,'airport_cache_nearby':near_airport}
Path('development/build/air-command/cap-candidates.json').write_text(json.dumps(list(found.values()),indent=2))
print('COUNT',len(found))
for x in found.values():
 if x['airport_cache_nearby'] or 0x11c0000<=int(x['address'],16)<0x11f0000:print(x)
