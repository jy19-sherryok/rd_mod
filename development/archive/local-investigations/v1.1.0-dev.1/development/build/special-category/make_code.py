import base64,sys
sys.path.insert(0,'development/tools/runtime/special_category')
from deck_code import decode
def make(records):
 fields=[(1,2),(4,5),(13,5),(7,3),(3,2),(0,4),(1,5)]
 for exp,unit,transport in records:
  fields.extend([(exp,3),(unit,11)])
  if transport is not None:fields.append((transport,11))
 bits=''.join(format(value,f'0{width}b') for value,width in fields)
 bits+='0'*(-len(bits)%8)
 code='@'+base64.b64encode(int(bits,2).to_bytes(len(bits)//8,'big')).decode().rstrip('=')
 print(code,decode(code))
make([(2,986,256),(1,119,None),(1,987,None)])
