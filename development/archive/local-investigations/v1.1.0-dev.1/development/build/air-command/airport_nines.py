exec(open('development/build/air-command/probe_native.py').read().split('for name,start,end')[0])
rows=list(cs.disasm(im[0xcb0000-base:0xcc7000-base],0xcb0000))
for i,x in enumerate(rows):
 if x.op_str.endswith((', 9',', 8',', -9')) or x.op_str=='9':
  if x.mnemonic not in ('mov','cmp','push','add','sub'):continue
  print('\n'.join(f'{t.address:x} {t.mnemonic} {t.op_str}' for t in rows[max(0,i-5):i+7]))
