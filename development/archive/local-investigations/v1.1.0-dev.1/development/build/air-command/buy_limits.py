exec(open('development/build/air-command/probe_native.py').read().split('for name,start,end')[0])
rows=list(cs.disasm(im[0x11d7000-base:0x11e5000-base],0x11d7000))
for i,x in enumerate(rows):
 if x.op_str.endswith((', 9',', -9',', 8',', 0xa')) or x.op_str=='9':
  if x.mnemonic not in ('mov','cmp','add','sub'):continue
  if '[ebp' in x.op_str or 'esp' in x.op_str:continue
  print('\n'.join(f'{t.address:x} {t.mnemonic} {t.op_str}' for t in rows[max(0,i-5):i+5]))
