"""Normalize current WARNO exports for the Toolkit's older source reader.

Preserves the official baked source. Only the separate compatibility import is
rewritten. Empty KDTs omit their zero triangle count in newer WARNO builds.
"""
from pathlib import Path
import struct
import subprocess
import sys

from edat_create import create
from ndf_source import unpack

ROOT = Path(__file__).resolve().parents[3]
from scenario_io import Ndf


def legacy_heightfield(data):
    """Keep all baked samples. Encode compressed R16_LIN or L16 as raw L16."""
    version, flags, width, height, actual_w, actual_h = struct.unpack_from('<6I', data)
    mips, name_len = struct.unpack_from('<HH', data, 24)
    assert (version, flags, mips) == (3, 2, 1)
    assert data[28:28+name_len+1] in (b'R16_LIN\0', b'L16\0')
    table = 28 + name_len + 1 + 16
    offset, size = struct.unpack_from('<II', data, table)
    assert data[offset:offset+4] == b'ZSTD' and offset+size <= len(data)
    raw_size = struct.unpack_from('<I', data, offset+4)[0]
    sys.path.insert(0, str(ROOT/'development/build/shoreline-lab/python-deps'))
    import zstandard
    pixels = zstandard.ZstdDecompressor().decompress(data[offset+8:offset+size])
    assert len(pixels) == raw_size == width*height*2
    assert min(value[0] for value in struct.iter_unpack('<H',pixels))==0, 'Source sea floor must start at zero to align terrain, water and scenery'
    header = struct.pack('<6IHH', version, 0, width, height, actual_w, actual_h, 1, 3)
    header += b'L16\0' + data[table-16:table] + struct.pack('<II', 56, len(pixels))
    assert len(header) == 56
    result = header + pixels
    assert result[56:] == pixels
    return result


def explicit_empty_count(data):
    n = Ndf(unpack(data))
    assert n.classes == ['TStreamedMeshKdTree'] and len(n.objects) == 1
    fields, _ = n.read(0)
    assert set(fields) == {'RTVersion', 'BoundingBoxMin', 'BoundingBoxMax'}
    assert all(a > b for a, b in zip(fields['BoundingBoxMin'], fields['BoundingBoxMax']))
    sections = {name: n.data[pos:pos+size] for name, (pos, size) in n.sections.items()}
    name = b'TriangleCount'
    prop = len(n.properties)
    sections['PROP'] += struct.pack('<I', len(name)) + name + struct.pack('<I', 0)
    sections['OBJE'] = n.objects[0] + struct.pack('<III', prop, 3, 0) + b'\xab'*4
    result = bytearray(n.data[:40])
    toc = []
    for name, section in sections.items():
        toc.append((name, len(result), len(section)))
        result.extend(section)
    struct.pack_into('<Q', result, 16, len(result))
    result.extend(b'TOC0' + struct.pack('<I', len(toc)))
    for name, pos, size in toc:
        result.extend(struct.pack('<8sQQ', name.encode(), pos, size))
    struct.pack_into('<Q', result, 32, len(result))
    result = bytes(result)
    check, _ = Ndf(result).read(0)
    assert check.pop('TriangleCount') == 0 and check == fields
    return result


def main():
    body = ROOT/'development/build/shoreline-lab/body-unpacked'
    source=ROOT/'development/build/modeling/toolkit-workspace/imports/shoreline_lab/compat/ShorelineLab.dat'
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
    subprocess.run(['D:/SteamLibrary/steamapps/common/WARNO/Tools/DataPacker.exe','unpack',str(source),'-outputdir',str(body)],
                   check=True,stdout=subprocess.DEVNULL,startupinfo=startup)
    files = {p.relative_to(body).as_posix(): p.read_bytes() for p in body.rglob('*') if p.is_file()}
    key = 'Output/OcclusionInfo_ObjectsOnly.Kdt'
    files[key] = explicit_empty_count(files[key])
    key = 'Output/HeightFieldWithDisplacement.tgv'
    files[key] = legacy_heightfield(files[key])
    target = ROOT/'development/build/modeling/toolkit-workspace/imports/shoreline_lab/compat/ShorelineLab.dat'
    seed = Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Maps/WarGame/PC/_2x2_Showroom_v2_v11.dat')
    create(target, files, seed, flat=True)
    print(f'Normalized empty occlusion count; verified {len(files)} body entries')


if __name__ == '__main__':
    main()
