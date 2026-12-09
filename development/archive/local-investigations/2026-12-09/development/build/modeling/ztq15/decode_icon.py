import io, struct, zlib, sys
from pathlib import Path
sys.path[:0]=['development/tools/controller','development/tools/audit']
from formats import Edat
inner=Edat(Path('development/build/modeling/ztq15/deploy/inner-installed.ppk'))
entry=r'pc\texture\assets\2d\interface\common\unitsicons\otan\zz_xju9_ztq15_chi.tgv'
raw=inner.get(entry)
print('len',len(raw), raw[:4])
width,height,iw,ih,mips,fmt_len=struct.unpack_from('<IIIIHH',raw,8)
print(width,height,iw,ih,mips,raw[28:28+fmt_len])
payload=raw[56:56+struct.unpack_from('<I',raw,52)[0]]
pixels=zlib.decompress(payload[8:])
print('pixels',len(pixels))
header=bytearray(128); header[:4]=b'DDS '
struct.pack_into('<7I',header,4,124,0x81007,height,width,len(pixels),0,0)
struct.pack_into('<II4s',header,76,32,4,b'DXT1')
struct.pack_into('<I',header,108,0x1000)
from PIL import Image
img=Image.open(io.BytesIO(bytes(header)+pixels))
img.save('development/build/modeling/ztq15/deploy/installed-icon.png')
print('saved', img.size)

