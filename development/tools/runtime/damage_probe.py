"""Read-only retail CLU damage audit. Never install, open a process or start a game."""
import hashlib,json,sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from fpv.build_data import ROOT
from reader import db,source

EXE=Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe')
EXE_SHA256='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
OUT=ROOT/'development/build/damage-research'
AMMO={85339:'M26 HE',85348:'M26 CLU',91334:'Mk 20 Rockeye II CLU',
      92012:'CBU-87 CLU',92584:'FAB 500 HE',88704:'Tank HE'}
RANGES={
    'damage-record':(0xcfa120,0xcfa30a),
    'matrix-lookup':(0xa9e380,0xa9e39b),
    'cluster-facing':(0xc842c0,0xc84313),
    'cluster-registration':(0xc2fccd,0xc2fce9),
    'ground-target-eligibility':(0xc2ade0,0xc2ae43),
    'damage-dispatch':(0xcf96d0,0xcf970a),
}

def body(link):
    i=link['ref']
    return db.read(i)['Default']['ref'] if db.cls(i)=='TModuleSelector' else i

def main():
    import capstone,pefile
    payload=EXE.read_bytes();exe_hash=hashlib.sha256(payload).hexdigest()
    assert exe_hash==EXE_SHA256,'Unsupported executable'
    matrix=db.read(112746);rows=dict(matrix['Values'])
    assert db.cls(112746)=='TGameplayArmeArmureContainer'
    assert len(rows)==65 and {len(v) for v in rows.values()}=={25,30}
    unit=db.read(18889);damage=db.read(body(dict(unit['Modules'])['Damage']))
    common=db.read(damage['CommonDamageDescriptor']['ref'])
    armor=db.read(common['BlindageProperties']['ref'])
    sides={k:db.read(v['ref'])['BaseBlindage'] for k,v in armor.items()
           if k.startswith('ArmorDescriptor')}
    assert set(sides.values())=={2}
    assert rows[40][2]==rows[42][2]==0 and rows[3][2]==1
    fields=[n for n,ci in db.p if db.c[ci]=='TAmmunition']
    samples=[]
    for i,name in AMMO.items():
        a=db.read(i)
        samples.append({'id':i,'label':name,'fields':a,
                        'infantry_column_2_multiplier':rows[a['Arme']][2]})
    pe=pefile.PE(data=payload);im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    # Reflection registers IsSubAmmunition as a bool at TAmmunition+F9.
    assert im[0xc2fccd-base:0xc2fcd9-base]==bytes.fromhex('68f90000006a00686c049b01')
    # Physical record reads the ammo's Arme and calls the global matrix lookup.
    assert im[0xcfa19c-base:0xcfa1a2-base]==bytes.fromhex('8b9be8000000')
    assert im[0xcfa2a9-base:0xcfa2ae-base]==bytes.fromhex('e8d240daff')
    OUT.mkdir(parents=True,exist_ok=True)
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
    evidence={}
    for name,(start,end) in RANGES.items():
        text='\n'.join(f'{i.address:08x} {i.mnemonic:9} {i.op_str}'
                       for i in md.disasm(im[start-base:end-base],start))+'\n'
        path=OUT/(name+'.asm');path.write_text(text);evidence[name]=[hex(start),hex(end)]
    report={'read_only':True,'ndf_source':str(source),
            'ndf_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'exe_sha256':exe_hash,'matrix':112746,'row_count':len(rows),
            'row_lengths':{k:len(v) for k,v in rows.items()},
            'infantry_sample':{'unit':18889,'armor':sides},
            'ammo_fields':fields,'ammo_samples':samples,
            'selected_matrix_rows':{k:rows[k] for k in (0,1,2,3,4,5,26,35,40,42,44)},
            'disassembly_ranges':evidence,'installed':False,'combat_tested':False}
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({'out':str(OUT),'ammo_samples':len(samples),
                      'infantry_armor':2,'CLU_Arme40_multiplier':rows[40][2],
                      'HE_Arme3_multiplier':rows[3][2],'installed':False}))

if __name__=='__main__':main()
