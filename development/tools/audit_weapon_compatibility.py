"""Read-only compatibility evidence for the installed weapon/FPV layer.

Writes a local report only. Historical deployment status alone is not evidence
that a feature is present: reconcile file transitions, current data and hooks.
"""
import argparse
from collections import defaultdict,deque
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'development/tools/runtime'))
from fpv.build_data import Edat,MEMBER,Editor
from awacs.build_data import body
from weapon_targets.classification import classify_in_db,Kind

LAYERS=('fpv','missile','deck-layout','country-probe','air-command','special-category',
        'awacs','electronic-warfare','airborne-ew','firefighter','illumination','datalink',
        'engineer','equipment-polish','datalink-revision','fpv-variants','weapon-targets')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'development/build/weapon-targets/diagnostics/compatibility.json')
    args=parser.parse_args();stage=ROOT/'development/build/weapon-targets';build=stage.parent
    config=json.loads((ROOT/'development/mod/weapon_targets.json').read_text())
    report=json.loads((stage/'report.json').read_text())
    cache={}
    def sha(p):
        p=Path(p)
        if p not in cache:cache[p]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        return cache[p]
    def load(n):
        p=build/n/'report.json'
        return json.loads((p if p.exists() else p.parent/'data/report.json').read_text())
    records={n:json.loads((build/n/'deployment.json').read_text()) for n in LAYERS if (build/n/'deployment.json').exists()}
    edges=defaultdict(lambda:defaultdict(list))
    for n,r in records.items():
        for p,f in r.get('files',{}).items():
            edges[p][f.get('original')].append((f.get('installed'),n))
    def lineage(p,start,end):
        todo=deque([(start,[])]);seen=set()
        while todo:
            value,path=todo.popleft()
            if value==end:return path
            if value in seen:continue
            seen.add(value)
            todo.extend((v,path+[n]) for v,n in edges[p][value] if v is not None)
        return None
    ledger=[]
    for n,r in records.items():
        checks=[]
        for p,f in r.get('files',{}).items():
            actual=sha(p);path=lineage(p,f.get('installed'),actual)
            checks.append(dict(path=p,exact=actual==f.get('installed'),successor_layers=path,
                               backup_ok=sha(f['backup'])==f.get('original') if f.get('backup') else None))
        ledger.append(dict(layer=n,recorded_status=r.get('status'),files=checks))
    profile=ET.parse(ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml').getroot()
    game=Path(profile.get('game'));active=game/'mods/ztz85iia_model_probe'
    registered=[dict(path=e.get('path'),matches=sha(game/e.get('path'))==e.get('sha256')) for e in profile if e.get('path')]
    d=Editor(Edat(active/'131544/NDF_Win.dat').get(MEMBER)).db
    old=Editor(Edat(stage/'source-NDF_Win.dat').get(MEMBER)).db
    guids={d.read(i)['DescriptorId']:i for i in range(len(d.o)) if d.cls(i) in ('TUniteDescriptor','TUniteAuSolDescriptor','TAmmunition')}
    modified=[i for i in range(len(old.o)) if old.o[i]!=d.o[i]]
    mods=[i for i in modified if d.cls(i) in ('TUniteDescriptor','TUniteAuSolDescriptor')]
    header_names=('awacs_data.h','air_ew_data.h','firefighter_data.h','illumination_data.h',
                  'datalink_data.h','engineer_data.h','fpv_variants_data.h')
    headers={n:sha(stage/n)==sha(build/'fpv-variants'/n) for n in header_names}
    roles={old.read(i).get('TypeUnitValue',0) for i in range(len(old.o)) if old.cls(i)=='TTypeUnitModuleDescriptor'}
    assert roles,'No original unit roles found; cannot audit role collisions'
    features=[]
    for n,ids in [('models',[126387,126643,126813,20061,20066,20067]),('awacs',[127538]),
                  ('electronic-warfare',[128043]),('airborne-ew',[128060,128077]),('firefighter',[133418]),
                  ('illumination',[20189]),('datalink',[133452]),('engineer',[133474,133489,133493,133497]),
                  ('fpv-operators',[18889,127509,20111,19563])]:
        features.append(dict(feature=n,units=[dict(object=i,name=d.read(i).get('ClassNameForDebug'),
                            byte_identical_to_input=old.o[i]==d.o[i]) for i in ids]))
    selected={r['ammo']:r for r in report['ammunition']}
    specials=[]
    for aid in [133427,133437,133438,133466,133484]:
        a=d.read(aid);row=selected.get(aid)
        specials.append(dict(ammo=aid,kind=Kind(row['kind']).name if row else 'OTHER',
                             representation=row['representation'] if row else None,
                             fields_changed=[k for k in old.read(aid).keys()|a.keys() if old.read(aid).get(k)!=a.get(k)]))
    link=load('datalink-revision');target=selected[link['ammunition']]['missile']
    bm=dict(old.read(link['projectile'])['Modules']);am=dict(d.read(target)['Modules'])
    link_modules={k:am.get(k)==v for k,v in bm.items() if k not in ('TypeUnit','Flags','Position','Damage')}
    missile=load('missile')
    # Decode GUIDs directly from the historical candidate for both HJ profiles.
    legacy=Editor(Edat(build/'missile/data/NDF_Win.dat').get(MEMBER)).db
    legacy_ids=[missile['ammo'],missile['missile'],missile['top_ammo']]
    legacy_ids += [missile['hj8'][k] for k in ('ammo','missile','top_ammo')]
    missing=[legacy.read(i)['DescriptorId'] for i in legacy_ids if legacy.read(i)['DescriptorId'] not in guids]
    batch=(ROOT/'development/tools/runtime/smoke_self/build-capture.cmd').read_text()
    flags=batch.split('if /i "%~1"=="weapon-targets" (',1)[1].split('\n)',1)[0]
    symbols=sorted(set(re.findall(r'/D(RD_\w+)',flags)))
    reclassification=[aid for aid,r in selected.items() if int(classify_in_db(d,d.read(aid)))!=r['kind']]
    # Preprocessing selects the actual compiled branches. The probe is created
    # separately in diagnostics, never loaded or installed by this auditor.
    pre=stage/'diagnostics/compatibility/current.i';patches=[]
    def patches_from(text,owner):
        text=text.rsplit('int install()',1)[1]
        for m in re.finditer(r'\b(pointer|word|call)\(\s*(0x[\da-f]+)\s*,\s*(0x[\da-f]+|\d+)\s*,',text,re.I):
            kind,site,original=m.groups();s=int(site,16);v=int(original,0)
            b=b'\xe8'+struct.pack('<i',v-s-5) if kind=='call' else struct.pack('<I',v)
            patches.append((owner,s,b))
        for m in re.finditer(r'for\s*\([^:]*\bsite\s*:\s*\{([^}]+)\}\)\s*call\(site,\s*(0x[\da-f]+)',text,re.I):
            for site in re.findall(r'0x[\da-f]+',m[1],re.I):
                s=int(site,16);patches.append((owner,s,b'\xe8'+struct.pack('<i',int(m[2],16)-s-5)))
    if pre.exists():
        patches_from(pre.read_text(), 'shared')
        patches.append(('shared',0x1359d1f,bytes.fromhex('e8ac449aff')))
        for s in (0xb50eb5,0xb543fe,0xb544dd,0xb545bd):patches.append(('shared',s,b'\xe8'+struct.pack('<i',0xb53e90-s-5)))
        for n in ('air_command','special_category'):patches_from((ROOT/f'development/tools/runtime/{n}/runtime.cpp').read_text(),n)
        patches.append(('air_command',0xcc638c,bytes.fromhex('837b2009')))
    overlaps=[];pe_mismatch=[]
    if patches:
        import pefile
        pe=pefile.PE(str(game/'WarGame3.exe'));image=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
        for index,(owner,site,b) in enumerate(patches):
            if image[site-base:site-base+len(b)]!=b:pe_mismatch.append(hex(site))
            for other,loc,b2 in patches[:index]:
                if max(site,loc)<min(site+len(b),loc+len(b2)):overlaps.append([owner,hex(site),other,hex(loc)])
    result=dict(schema=1,read_only=True,runtime_version=profile.get('runtimeVersion'),aps_range_m=config['ztz99a_aps']['range_m'],
        current_ndf_matches_report=sha(active/'131544/NDF_Win.dat')==report['ndf_sha256'],loader_checks=registered,
        deployment_lineage=ledger,inherited_headers_identical=headers,
        input_matches_fpv_variants=sha(stage/'source-NDF_Win.dat')==load('fpv-variants')['ndf_sha256'],
        modified_input_objects=modified,modified_unit_descriptors=mods,features=features,
        existing_roles_overlapping_new=sorted(roles&set(range(38,49))),special_ammunition=specials,
        datalink_projectile=target,datalink_preserved_modules=link_modules,
        build_symbols=symbols,legacy_top_attack_missing_guids=missing,
        current_data_reclassification_changes=len(reclassification),
        patch_audit=dict(available=pre.exists(),sites=len(patches),overlaps=overlaps,retail_mismatches=pe_mismatch,
                         limits='Own three plugins only; signed third-party extension verified by historical startup evidence, not source audit'),
        limits=['Not a combat, multiplayer or replay test','Historical installed status is not proof of inclusion',
                'Current classification is intentionally not reapplied in place; rebuild requires the lower input',
                'Standalone old DLLs/NDF archives cannot be overlaid without regenerating the combined data and identities'])
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('deployment_lineage','modified_input_objects','loader_checks','features')},ensure_ascii=False,indent=2))
    print('loader_matches',sum(r['matches'] for r in registered),'/',len(registered))
    print('output',args.out)


if __name__=='__main__':main()
