"""Generate local descriptor identity routing from the currently installed NDF."""
import json
import hashlib
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from air_command_probe import GAME, ROOT, MEMBER, Editor, Edat

ndf=Path(sys.argv[1]) if len(sys.argv)>1 else GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat'
db=Editor(Edat(ndf).get(MEMBER)).db
keys=[]
for oid in range(len(db.o)):
    if db.cls(oid)!='TUniteAuSolDescriptor':continue
    row=db.read(oid)
    if row.get('Factory') not in (7,12,14) or 'AttacheAeroport' not in dict(row.get('Modules',[])):continue
    keys.append((row['DescriptorId'],{7:0,12:1,14:2}[row['Factory']]))
assert len(keys)==len({guid for guid,_ in keys}) and any(bank==1 for _,bank in keys)
stage=ROOT/'development/build/air-command/runtime'
stage.mkdir(parents=True,exist_ok=True)
rows=['#pragma once','#include <array>','#include <cstdint>',
      'struct DescriptorKey { std::array<std::uint8_t,16> guid; unsigned bank; };',
      f'inline const std::array<DescriptorKey,{len(keys)}> descriptor_keys{{{{']
for guid,bank in keys:
    values=','.join(f'0x{x:02x}' for x in bytes.fromhex(guid))
    rows.append(f'    DescriptorKey{{{{{values}}},{bank}}},')
rows.append('}};')
(stage/'banks.h').write_text('\n'.join(rows)+'\n',encoding='utf8')
counts={name:sum(bank==i for _,bank in keys) for i,name in enumerate(('air','naval','special'))}
print(json.dumps(counts))
# Bind routing to the exact source archive. Build.cmd seals the DLL hash after link.
(stage/'routing.json').write_text(json.dumps({'ndf_sha256':hashlib.sha256(ndf.read_bytes()).hexdigest(),
    **counts},indent=2),encoding='utf8')
