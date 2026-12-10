exec(open('development/build/air-command/probe_native.py').read().split('for name,start,end')[0])
import re
for m in re.finditer(b'\xe4\x01\x00\x00',im):
 addr=base+m.start()
 if not 0xa00000<addr<0x1400000:continue
 start=m.start()-2
 ins=next(cs.disasm(im[start:start+6],base+start,count=1),None)
 if not ins or ins.size!=6 or ins.mnemonic!='mov':continue
 rows=list(cs.disasm(im[m.start()+4:m.start()+4+600],addr+4))
 relevant=[x for x in rows if x.mnemonic=='cmp' and x.op_str.endswith((', 9',', 8'))]
 print(hex(ins.address),[(hex(x.address),x.op_str) for x in relevant])
 if relevant:
  print('\n'.join(f'{x.address:x} {x.mnemonic} {x.op_str}' for x in rows))
