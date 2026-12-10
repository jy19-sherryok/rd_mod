"""Read-only local wreckage, collision and pathfinding research.

Writes disassembly and descriptor evidence under ignored development/build/.
Never modifies game files or process memory and never launches the game.
"""
import argparse,hashlib,json,re,struct,sys
from pathlib import Path
import capstone,pefile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exe',type=Path,default=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\WarGame3.exe'))
    p.add_argument('--ndf',type=Path,default=Path('development/build/datalink/NDF_Win.dat'))
    p.add_argument('--function',action='append',default=[],help='VA:byte_count (hex accepted)')
    p.add_argument('--refs',action='append',default=[],type=lambda x:int(x,0))
    a=p.parse_args();stage=Path('development/build/wreckage-research');stage.mkdir(parents=True,exist_ok=True)
    payload=a.exe.read_bytes();pe=pefile.PE(data=payload);im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
    report={'exe_sha256':hashlib.sha256(payload).hexdigest(),'functions':{},'references':{},'strings':[]}
    for spec in a.function:
        addr,size=(int(x,0) for x in spec.split(':'));assert 0<size<=65536
        instructions=list(md.disasm(im[addr-base:addr-base+size],addr))
        lines=[f'{i.address:08x} {i.bytes.hex():24s} {i.mnemonic:8s} {i.op_str}' for i in instructions]
        (stage/f'{addr:08x}.asm').write_text('\n'.join(lines)+'\n')
        report['functions'][hex(addr)]={'bytes':size,'calls':[(hex(i.address),i.op_str) for i in instructions if i.mnemonic=='call']}
    for match in re.finditer(rb'[\x20-\x7e]{5,250}',im):
        s=match.group().decode('ascii')
        if re.search(r'cadavr|wreck|obstacle|repuls|pouss|pathfind|collisionworld',s,re.I):
            report['strings'].append({'address':hex(base+match.start()),'text':s})
    for addr in a.refs:
        absolute=[hex(base+m.start()) for m in re.finditer(re.escape(struct.pack('<I',addr)),im)]
        relative=[]
        for section in pe.sections:
            if not section.Characteristics&0x20000000:continue
            start=section.VirtualAddress;data=im[start:start+section.Misc_VirtualSize]
            for m in re.finditer(rb'[\xe8\xe9]',data):
                at=m.start()
                if at+5<=len(data) and base+start+at+5+struct.unpack_from('<i',data,at+1)[0]==addr:relative.append(hex(base+start+at))
        report['references'][hex(addr)]={'absolute':absolute,'relative_candidates_verify_boundaries':relative}
    if a.ndf.exists():
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from airborne_ew.build_data import AircraftEditor
        from fpv.build_data import Edat,MEMBER
        d=AircraftEditor(Edat(a.ndf).get(MEMBER)).db;rows={}
        for i in range(len(d.o)):
            if d.cls(i)=='TModernWarfareCadavreModuleDescriptor':rows[str(i)]=d.read(i)
        units={}
        for i in (20028,18891):
            row=d.read(i);mods={}
            for key,r in row['Modules']:
                if key not in ('Cadavre','MouvementHandler','Position','GroupeCombat'):continue
                n=r['ref'];v=d.read(n)
                if d.cls(n)=='TModuleSelector' and 'Default' in v:n=v['Default']['ref'];v=d.read(n)
                mods[key]={'id':n,'class':d.cls(n),'data':v}
            units[str(i)]=mods
        report['cadavre_descriptors']=rows;report['sample_units']=units
        report['descriptor_properties']={cls:[name for name,cid in d.p if d.c[cid]==cls]
            for cls in ('TMouvementHandlerLandVehicleDescriptor','TModernWarfareCadavreModuleDescriptor')}
    path=stage/'report.json'
    if path.exists():
        previous=json.loads(path.read_text())
        if previous.get('exe_sha256')==report['exe_sha256']:
            for k in ('functions','references'):report[k]={**previous.get(k,{}),**report[k]}
    path.write_text(json.dumps(report,indent=2));print(path)
    print(json.dumps({'functions':{hex(int(s.split(':')[0],0)):report['functions'][hex(int(s.split(':')[0],0))] for s in a.function},
                      'references':{hex(x):report['references'][hex(x)] for x in a.refs}},indent=2))

if __name__=='__main__':main()
