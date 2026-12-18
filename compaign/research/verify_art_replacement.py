"""Offline campaign artwork probe. Never installs, launches, or edits the game."""
from pathlib import Path
import hashlib
import io
import json
import os
import struct
import sys
import zlib

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "compaign/build/campaign-map-research"
SOURCE = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\Maps\WarGame\PC\CampDyn_2nd_Korean_War_v11.dat')
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat
from scenario import encode_bc1


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tgv_info(data):
    width, height, iw, ih, count, n = struct.unpack_from('<IIIIHH', data, 8)
    table = (28 + n + 16 + 3) // 4 * 4
    offsets = struct.unpack_from('<' + str(count) + 'I', data, table)
    sizes = struct.unpack_from('<' + str(count) + 'I', data, table + count * 4)
    raws = []
    for offset, size in zip(offsets, sizes):
        blob = data[offset:offset + size]
        assert blob[:4] == b'ZIPO'
        raw = zlib.decompressobj().decompress(blob[8:])
        assert len(raw) == struct.unpack_from('<I', blob, 4)[0]
        raws.append(raw)
    return width, height, iw, ih, count, n, table, raws


def decode_bc1(raw, width, height):
    header = bytearray(128)
    header[:4] = b'DDS '
    struct.pack_into('<7I', header, 4, 124, 0x81007, height, width, len(raw), 0, 0)
    struct.pack_into('<II4s', header, 76, 32, 4, b'DXT1')
    struct.pack_into('<I', header, 108, 0x1000)
    return Image.open(io.BytesIO(header + raw)).convert('RGB')


def encode_tgv(original, bitmap):
    width, height, iw, ih, count, n, table, previous = tgv_info(original)
    assert original[28:28 + n].startswith(b'DXT1')
    assert bitmap.size == (width, height)
    head = bytearray(original[:table])
    head[28 + n:28 + n + 16] = hashlib.md5(bitmap.tobytes()).digest()
    output = head + bytes(count * 8)
    offsets, sizes = [], []
    for index in range(count):
        divisor = 2 ** (count - 1 - index)
        w, h = max(1, width // divisor), max(1, height // divisor)
        resized = bitmap.resize((w, h), Image.Resampling.LANCZOS)
        raw = encode_bc1(resized)
        assert len(raw) == len(previous[index])
        compressed = b'ZIPO' + struct.pack('<I', len(raw)) + zlib.compress(raw, 9)
        offsets.append(len(output))
        sizes.append(len(compressed))
        output.extend(compressed)
        output.extend(bytes(-len(output) % 4))
    struct.pack_into('<' + str(count) + 'I', output, table, *offsets)
    struct.pack_into('<' + str(count) + 'I', output, table + 4 * count, *sizes)
    check = tgv_info(output)
    assert check[:7] == (width, height, iw, ih, count, n, table)
    return bytes(output)


def entries(table):
    start = struct.unpack_from('<I', table, 36)[0]
    count = struct.unpack_from('<I', table, 40)[0] // 8
    return start, [struct.unpack_from('<II', table, start + index * 8) for index in range(count)]


def root_data(table, chunk):
    _, items = entries(table)
    offset, size = items[0]
    # In this retail campaign the root is a bare TGV at the end of the stream.
    assert chunk[offset:offset + 4] != b'FAT0'
    assert all(a + b <= offset for a, b in items[1:])
    return offset, size, chunk[offset:offset + size]


def main():
    source = Edat(SOURCE)
    before = digest(source.data)
    image = Image.open(OUT / 'CampDyn_2nd_Korean_War_v11/highdef-tile-0.png').convert('RGB')
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 470, 116), fill=(255, 0, 255))
    draw.text((56, 65), 'OFFLINE BITMAP IMPORT TEST', fill='black', stroke_width=1)
    image.save(OUT / 'diagnostic-input.png')
    changes, results = {}, []
    for level in ('highdef', 'lowdef'):
        table_key = f'output\\{level}.tmst_pc'
        chunk_key = f'output\\{level}.tmst_chunk_pc'
        table, chunk = bytearray(source.get(table_key)), source.get(chunk_key)
        offset, size, original = root_data(table, chunk)
        replacement = encode_tgv(original, image)
        updated = chunk[:offset] + replacement + chunk[offset + size:]
        start, items = entries(table)
        struct.pack_into('<II', table, start, offset, len(replacement))
        struct.pack_into('<I', table, 32, len(updated))
        for index, (a, b) in enumerate(items[1:], 1):
            assert chunk[a:a + b] == updated[a:a + b]
        changes[table_key] = bytes(table)
        changes[chunk_key] = updated
        check = tgv_info(replacement)
        decoded = decode_bc1(check[-1][-1], check[0], check[1])
        decoded.save(OUT / f'diagnostic-{level}-readback.png')
        pixel = decoded.getpixel((100, 50))
        assert pixel[0] > 240 and pixel[1] < 15 and pixel[2] > 240
        results.append({'level': level, 'texture_entries': len(items), 'changed_entries': [0],
                        'mip_count': check[4], 'format': original[28:28 + check[5]].decode(),
                        'diagnostic_pixel': pixel})
        print('Verified texture', level, flush=True)
    candidate = OUT / 'candidate-art-only' / SOURCE.name
    candidate.parent.mkdir(exist_ok=True)
    source.write(candidate, changes)
    checked = Edat(candidate)
    assert checked.entries.keys() == source.entries.keys()
    for key in source.entries:
        value = checked.get(key)
        assert value == changes.get(key, source.get(key))
        pos = checked.entries[key][0]
        assert checked.data[pos + 24:pos + 40] == hashlib.md5(value).digest()
    assert before == digest(SOURCE.read_bytes()), 'Source game archive was changed'
    report = {'source': str(SOURCE), 'source_sha256': before, 'source_unchanged': True,
              'candidate': str(candidate), 'candidate_sha256': digest(checked.data),
              'member_count': len(checked.entries), 'changed_members': list(changes),
              'all_other_members_byte_identical': True, 'all_member_md5_valid': True,
              'textures': results, 'installed': False, 'launched_game': False,
              'scope': 'Only root color-texture entries changed. Not a complete new geography.'}
    (OUT / 'replacement-readback.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
