"""Create an EDAT v2 archive from loose game assets, with exact readback checks."""
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'controller'))
from formats import Edat


def create(path, files, template, *, flat=False):
    seed = Edat(template)
    tree = {}
    offsets = {}
    payload = bytearray()
    for name, data in sorted(files.items()):
        parts = [name] if flat else name.replace('/', '\\').split('\\')
        branch = tree
        for part in parts[:-1]:
            branch = branch.setdefault(part+'\\', {})
        branch[parts[-1]] = (name, data)
        offsets[name] = len(payload)
        payload.extend(data)
        payload.extend(bytes(-len(payload) % seed.align))

    def encode(branch):
        result = bytearray()
        children = sorted(branch.items())
        for i, (name, child) in enumerate(children):
            label = name.encode('latin1') + b'\0'
            label += bytes(-len(label) % 2)
            if isinstance(child, dict):
                subtree = encode(child)
                record = bytearray(struct.pack('<II', 8+len(label), 0) + label + subtree)
            else:
                full, data = child
                record = bytearray(struct.pack('<IIQQ16s', 0, 0, offsets[full], len(data), hashlib.md5(data).digest()) + label)
            if i < len(children)-1:
                struct.pack_into('<I', record, 4, len(record))
            result.extend(record)
        return result

    # Retail dictionaries contain a mandatory empty root node.
    index = struct.pack('<II2s', 10, 0, b'\0\0') + encode(tree)
    header = bytearray(seed.data[:seed.index])
    start = seed.index + len(index)
    start += -start % seed.align
    struct.pack_into('<IIII', header, 25, seed.index, len(index), start, len(payload))
    header[49:65] = hashlib.md5(index).digest()
    path.write_bytes(header + index + bytes(start-seed.index-len(index)) + payload)
    actual = Edat(path)
    assert set(actual.entries) == {k if flat else k.replace('/', '\\') for k in files}
    for name, data in files.items():
        assert actual.get(name if flat else name.replace('/', '\\')) == data


if __name__ == '__main__':
    import subprocess
    from ndf_source import unpack
    source=Path('development/build/modeling/toolkit-workspace/imports/shoreline_lab/ShorelineLab')
    root=Path('development/build/shoreline-lab/definition-unpacked')
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
    subprocess.run(['D:/SteamLibrary/steamapps/common/WARNO/Tools/DataPacker.exe','unpack',
                    str((source/'ShorelineLab_Definition.dat').resolve()),'-outputdir',str(root.resolve())],
                   check=True,stdout=subprocess.DEVNULL,startupinfo=startup)
    files={}
    for p in root.rglob('*.txn'):
        raw=unpack(p.read_bytes())
        # Match the shipped WARNO map export layout (the editor's live .txn
        # layout puts the map name and transaction category in reverse order).
        files[f'ndf/maps/{p.stem.lower()}/shorelinelab.ndfbin']=bytes(raw)
    target=Path('development/build/modeling/toolkit-workspace/imports/shoreline_lab/compat')
    target.mkdir(exist_ok=True)
    import shutil
    for p in source.glob('*.dat'):
        if p.name!='ShorelineLab_Definition.dat':
            shutil.copy2(p,target/p.name)
    create(target/'ShorelineLab_Definition.dat', files,
           Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Maps/WarGame/PC/_2x2_Showroom_v2_v11.dat'),flat=True)
    print('Created and byte-verified', list(files))
