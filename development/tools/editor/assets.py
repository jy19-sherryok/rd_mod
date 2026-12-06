"""Prepare original unit card portraits from the verified local baseline."""
import io
import json
import os
from pathlib import Path
import struct
import sys
import zlib
from PIL import Image

DEV = Path(__file__).resolve().parents[2]
OUT = DEV / 'build/editor/assets'


def main():
    os.environ['WGRD_GAME_DIR'] = str(DEV / 'build/source-game')
    sys.path[:0] = [str(DEV / 'tools/audit'), str(DEV / 'tools/controller')]
    from reader import db, unitids
    from formats import Edat
    source = DEV / 'build/controller/commoninterface-original.ppk'
    if not source.exists():
        outer = Edat(DEV / 'build/source-game/Data/WarGame/PC/116084/130278/ZZ_4.dat')
        source = DEV / 'build/editor/commoninterface-original.ppk'
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(outer.get(r'pc\texture\pack\commoninterface.ppk'))
    edat = Edat(source)
    OUT.mkdir(parents=True, exist_ok=True)
    done, missing = 0, []
    for uid in unitids:
        unit = db.read(uid)
        if 'Factory' not in unit:
            continue
        try:
            tex = db.read(unit['TextureForInterface']['ref'])
            name = tex.get('FileName', tex.get('Texture'))
            key = name.replace('GameData:/', 'pc/texture/').replace('/', '\\').lower()
            key = str(Path(key).with_suffix('.tgv'))
            raw = edat.get(key)
            width, height = struct.unpack_from('<II', raw, 8)
            n = struct.unpack_from('<H', raw, 26)[0]
            fmt = raw[28:28+n]
            if fmt != b'DXT1':
                raise ValueError('Texture format ' + repr(fmt))
            off, size = struct.unpack_from('<II', raw, 48)
            chunk = raw[off:off+size]
            pixels = zlib.decompressobj().decompress(chunk[8:]) if chunk[:4] == b'ZIPO' else chunk
            header = bytearray(128)
            header[:4] = b'DDS '
            struct.pack_into('<7I', header, 4, 124, 0x81007, height, width, len(pixels), 0, 0)
            struct.pack_into('<II4s', header, 76, 32, 4, b'DXT1')
            struct.pack_into('<I', header, 108, 0x1000)
            Image.open(io.BytesIO(bytes(header) + pixels)).convert('RGB').save(OUT / f'{uid}.webp', quality=85)
            done += 1
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            missing.append([uid, str(e)])
    (OUT.parent / 'portraits-report.json').write_text(json.dumps({'decoded': done, 'missing': missing}, indent=2), encoding='utf-8')
    print(f'{done} portraits, {len(missing)} not in active portrait pack')


if __name__ == '__main__':
    main()
