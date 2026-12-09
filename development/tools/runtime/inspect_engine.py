"""Read-only PE/RTTI/disassembly inspection of the local game executable."""
import argparse
import json
from pathlib import Path
import re
import struct

import capstone
import pefile


def number(value):
    return int(value, 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, default=Path(
        r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\WarGame3.exe'))
    parser.add_argument('--rtti')
    parser.add_argument('--disasm', type=number)
    parser.add_argument('--bytes', type=number, default=512)
    parser.add_argument('--refs', type=number)
    parser.add_argument('--vtable', type=number)
    parser.add_argument('--slots', type=int, default=16)
    args = parser.parse_args()
    pe = pefile.PE(str(args.exe))
    image = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase

    def refs(address):
        pattern = struct.pack('<I', address)
        return [base + m.start() for m in re.finditer(re.escape(pattern), image)]

    if args.rtti:
        rows = []
        for match in re.finditer(rb'\.\?A[UV][^\x00]{1,250}\x00', image):
            name = match.group()[:-1].decode('ascii', errors='replace')
            if re.search(args.rtti, name, re.I):
                td = base + match.start() - 8
                vtables = []
                for ref in refs(td):
                    col = ref - 12
                    if col < base:
                        continue
                    fields = struct.unpack_from('<5I', image, col - base)
                    if fields[0] == 0 and fields[3] == td:
                        vtables.extend(hex(r + 4) for r in refs(col))
                rows.append(dict(name=name, type=hex(td), vtables=vtables))
        print(json.dumps(rows, indent=2))
    if args.refs is not None:
        print('absolute refs', [hex(r) for r in refs(args.refs)])
        direct = []
        for section in pe.sections:
            if not section.Characteristics & 0x20000000:
                continue
            start = section.VirtualAddress
            data = image[start:start + section.Misc_VirtualSize]
            for match in re.finditer(rb'[\xe8\xe9]', data):
                offset = match.start()
                if offset + 5 <= len(data):
                    target = base + start + offset + 5 + struct.unpack_from('<i', data, offset + 1)[0]
                    if target == args.refs:
                        direct.append(hex(base + start + offset))
        print('candidate relative refs (verify instruction boundaries)', direct)
    if args.vtable is not None:
        print([(i, hex(struct.unpack_from('<I', image, args.vtable - base + i * 4)[0]))
               for i in range(args.slots)])
    if args.disasm is not None:
        dis = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        for ins in dis.disasm(image[args.disasm - base:args.disasm - base + args.bytes], args.disasm):
            print(f'{ins.address:08x} {ins.bytes.hex():24s} {ins.mnemonic:8s} {ins.op_str}')


if __name__ == '__main__':
    main()
