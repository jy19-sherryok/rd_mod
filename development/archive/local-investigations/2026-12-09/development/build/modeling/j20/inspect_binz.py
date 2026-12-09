import zlib, gzip, io
from pathlib import Path
data = Path('development/build/modeling/j20/source/file.binz').read_bytes()
print('len', len(data), 'head', data[:32].hex())
for off in (0,4,8,12,16,24,32,40):
    for wbits in (15,-15,31,47):
        try:
            d = zlib.decompress(data[off:], wbits)
            print('zlib ok at', off, 'wbits', wbits, 'len', len(d), 'head', d[:60])
            break
        except Exception:
            pass
print('contains osgjs', b'osgjs' in data, 'contains {', data.find(b'{'))
print('ascii run:', data[:200])
