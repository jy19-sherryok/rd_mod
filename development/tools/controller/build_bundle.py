"""Create a Windows-only friend-test ZIP from a verified install and pinned staging files.

Ships patches against retail archives, never build tools or Windows system DLLs.
Does not install, start the game, or send the ZIP anywhere.
Retain every published version's identities in controller_compatibility.json
before preparing later releases, so deletion of old portable state stays safe.
"""
import argparse,csv,ctypes as ct,hashlib,json,mmap,os,shutil,struct,subprocess,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
WORK=ROOT/'development/build/friend-package'
# Defaults for the next local build. Never write into the published baseline.
VERSION='0.56.7-integrated-test'
PACKAGE=WORK/'RD0567'
BASE_PACKAGE=WORK/'RD0566'
BASE_VERSION='0.56.6-integrated-test'
UPGRADE_BASELINE=BASE_PACKAGE/'release/bundle.xml'
RELEASE=PACKAGE/'release'
PROFILE=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
CACHE=PROFILE.parent/'objects'
RUNTIME='0.55.6-cn-lift'
PLUGIN='mods/ztz85iia_model_probe/smoke_capture.wrgp.dll'
INSTALLED_MP_HASH='3b6057c81e5bfa70a5c52db88472f5030a9763fe302fec8dfba249c84358856d'
MP_HASH='9002807453b32e9152cbd8d6261931e0101ec058db580cbff07038ed4e929661'
MOD='mods/ztz85iia_model_probe/'
META=MOD+'weapon_targets.json'
STAGE=ROOT/'development/build/weapon-targets/small-arms'
# Only the exact ten files verified together in the post-RD0566 stage.
# Never glob the compiler output, local metadata paths or development headers.
OVERLAY={
    MOD+'131544/NDF_Win.dat': ('NDF_Win.dat','148acf26905a843dc69f0910a8e732b55b8d1e66c2a7f8600bde966a7024f752'),
    MOD+'130278/131544/ZZ_Win.dat': ('ZZ_Win.dat','6ffea57311b72691529afbc9f2d6532c9e0855b474c0cac222154b5818be260d'),
    MOD+'116084/130278/ZZ_1.dat': ('116084/130278/ZZ_1.dat','75f80bebaf492d9151604f392a08ed26a7812a101686ac75934d8d14ff92250a'),
    MOD+'130278/131544/ZZ_1.dat': ('130278/131544/ZZ_1.dat','1c799923bd3de0b054b6b21bf34ebd770247483946bfab243e469722b9e1d1fd'),
    MOD+'116084/130278/ZZ_4.dat': ('116084/130278/ZZ_4.dat','f4ba8319f195b3c113a7c4f48f57083ef869d31dd3e76278f9a16feb0ada230d'),
    'mods/unfinished_business/131547/ZZ_4.dat': ('campaign/131547/ZZ_4.dat','1c95f908ab98f932811e593ada6cbd5bd091d4764c5ec3fee5c73a4e3ca5f445'),
    'mods/unfinished_business/131547/NDF_Win.dat': ('campaign/131547/NDF_Win.dat','842dd4c27b1513b82d6a390a33347326399cc2b2dc943c84aa6a18987480f1f1'),
    'mods/unfinished_business/131547/ZZ_Win.dat': ('campaign/131547/ZZ_Win.dat','32f15f73497b7d817b41ac906962d984484a4bab569f27b32a8f4f2ab7d7b400'),
    PLUGIN: ('runtime/smoke_capture.wrgp.dll', MP_HASH),
    META: ('weapon_targets.json','75f4710a16e4c3f6b1a904c4acf8abb05224d9407070b9819e7a10981d2ed2b0'),
}

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify_plugin(path):
    code=path.read_bytes()
    assert all(token in code for token in (b'mp: MP045 wire=1',b'mp-geo:',b'mp-heat:',b'mp-cruise:',
        b'ship-movement: position bounds owner=',b'fpv: advanced orders expanded to 2x3',b'mp-hull:'))

def verify_deployment(state,profile):
    live=GAME/PLUGIN
    registered={Path(p):r['installed'] for p,r in state['files'].items()}
    checks={GAME/item.get('path'):item.get('sha256') for item in profile}
    assert registered[live]==checks[live]==INSTALLED_MP_HASH
    verify_plugin(live)
    for entries in (registered,checks):
        for path,expected in entries.items():
            assert digest(path)==expected,path

def upgrade_baseline():
    assert digest(UPGRADE_BASELINE)=='ef27d6887bc0fd6cc7a644a9e0651b21c257e115bad6462dfb79f3e76fc113c8'
    inventory=BASE_PACKAGE/'files.sha256.json'
    assert digest(inventory)=='c613fe4761f0a432a5846fb280b79b371e6e2109ab6da0f4651b8bce9cddfd86'
    records=json.loads(inventory.read_bytes())
    assert digest(BASE_PACKAGE/'Update-RD.ps1')==records['Update-RD.ps1']
    assert digest(UPGRADE_BASELINE)==records['release/bundle.xml']
    base=ET.parse(UPGRADE_BASELINE).getroot()
    assert base.get('version')==BASE_VERSION
    return base

def staged_sources():
    sources={}
    for rel,(name,expected) in OVERLAY.items():
        source=STAGE/name
        assert source.resolve().is_relative_to(STAGE.resolve()) and digest(source)==expected,rel
        sources[rel]=source
    verify_plugin(sources[PLUGIN])
    sources[META]=portable_metadata(sources[META])
    data=json.loads(sources[META].read_bytes())
    assert data['ndf_sha256']==OVERLAY[MOD+'131544/NDF_Win.dat'][1]
    assert {'small-arms','projectile-visuals','ship-armament','link-targets'}<=set(data['components'])
    for rel,record in data['c625']['resources'].items():
        assert record['sha256']==digest(sources.get(MOD+rel,GAME/MOD/rel)),rel
    return sources

def verify_runtime_upgrade(bundle,overrides):
    base=upgrade_baseline()
    assert base.get('executable')==bundle.get('executable')
    previous={e.get('path'):e.get('sha256') for e in base}
    current={e.get('path'):e.get('sha256') for e in bundle}
    assert previous.keys()==current.keys() and len(current)==len(bundle)
    assert current[PLUGIN]==MP_HASH
    assert overrides.keys()==OVERLAY.keys()
    for path,actual in current.items():
        expected=digest(overrides[path]) if path in overrides else previous[path]
        assert actual==expected,path
    registered=json.loads((ROOT/'development/mod/controller_compatibility.json').read_bytes())
    assert BASE_VERSION in registered['versions']
    assert set(previous.items())<={(e['path'],e['sha256']) for e in registered['files']}

def reuse_payload(destination, legacy_name):
    # Previous builds used full hashes in filenames. Only reuse verified data.
    for candidate in [BASE_PACKAGE/'release/payload'/destination.name,
                      *sorted(WORK.glob('RD*/release/payload/'+destination.name), reverse=True),
                      *sorted(WORK.glob('RD_Mod_*/release/payload/'+legacy_name))]:
        if not candidate.is_file():continue
        inventory=candidate.parents[2]/'files.sha256.json'
        if not inventory.is_file():continue
        expected=json.loads(inventory.read_text(encoding='utf8')).get(candidate.relative_to(candidate.parents[2]).as_posix())
        if expected and digest(candidate)==expected:
            if candidate!=destination:shutil.copy2(candidate,destination)
            return True
    return False


def short_payload(identity, names):
    # ZIP names are identifiers only. All XML and inventory hashes stay full length.
    name=hashlib.sha256(identity.encode('ascii')).hexdigest()[:16]+Path(identity).suffix
    if names.setdefault(name,identity)!=identity:
        raise ValueError(f'Conflicting short payload name: {name}')
    return RELEASE/'payload'/name

class DeltaInput(ct.Structure):
    _fields_=[('start',ct.c_void_p),('size',ct.c_size_t),('editable',ct.c_bool)]

def small_delta(source,target,out):
    dll=ct.WinDLL('msdelta',use_last_error=True);create=dll.CreateDeltaW
    create.argtypes=([ct.c_int64]*3+[ct.c_wchar_p]*4+
        [DeltaInput,ct.POINTER(ct.c_uint64),ct.c_uint32,ct.c_wchar_p])
    if not create(1,0,0,str(source),str(target),None,None,DeltaInput(),ct.byref(ct.c_uint64(0)),0,str(out)):
        raise ct.WinError(ct.get_last_error())

def copy_delta(source,target,out):
    # EDAT's appended members can shift old blocks. Copy matching original
    # blocks by offset instead of redistributing shifted retail textures.
    block=4096;index={}
    def ranges(data):
        # Anchor chunks to member starts as well as archive metadata. Toolkit
        # rebuilds can shift every member by a non-4096-byte header expansion.
        assert data[:8]==b'edat\x02\0\0\0'
        start,size,base=struct.unpack_from('<III',data,25);spans=[]
        def walk(pos,end):
            while pos<end:
                head,span=struct.unpack_from('<II',data,pos);stop=pos+span if span else end
                assert pos<stop<=end
                if head:walk(pos+head,stop)
                else:
                    offset,length=struct.unpack_from('<QQ',data,pos+8);spans.append((base+offset,base+offset+length))
                pos=stop
        walk(start,start+size);result=[];cursor=0
        # Shared LOD textures have identical EDAT ranges. Each physical range
        # belongs to the reconstructed byte stream exactly once.
        for a,b in sorted(set(spans)):
            assert cursor<=a<=b<=len(data)
            if cursor<a:result.append((cursor,a))
            if data[a:a+8]==b'MESHPCPC':
                # Toolkit shifts the inner mesh/skeleton table as units are added.
                offsets={a,b}
                for pos,fmt in ((136,'<II8x'),(156,'<II8x'),(176,'<II')):
                    table,size,count,base,total=struct.unpack_from('<5I',data,a+pos)
                    if not count:continue
                    assert size==struct.calcsize(fmt)*count and table+size<=base and a+base+total<=b
                    for off,length in struct.iter_unpack(fmt,data[a+table:a+table+size]):
                        assert off+length<=total
                        offsets.add(a+base+off)
                ordered=sorted(offsets)
                result.extend(zip(ordered,ordered[1:]))
            elif a<b:result.append((a,b))
            cursor=b
        if cursor<len(data):result.append((cursor,len(data)))
        return result
    with source.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        for start,end in ranges(data):
            for offset in range(start,end,block):
                index.setdefault(hashlib.sha256(data[offset:min(offset+block,end)]).digest(),offset)
    records=[];literal=bytearray();copy_start=None;copy_size=0
    def flush_literal():
        if literal:records.append((1,bytes(literal)));literal.clear()
    def flush_copy():
        nonlocal copy_start,copy_size
        if copy_start is not None:records.append((0,(copy_start,copy_size)));copy_start=None;copy_size=0
    with target.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        for start,end in ranges(data):
            for pos in range(start,end,block):
                chunk=data[pos:min(pos+block,end)]
                offset=index.get(hashlib.sha256(chunk).digest())
                if offset is None:
                    flush_copy();literal.extend(chunk)
                    if len(literal)>=1024*1024:flush_literal()
                else:
                    flush_literal()
                    if copy_start is not None and offset==copy_start+copy_size:copy_size+=len(chunk)
                    else:flush_copy();copy_start=offset;copy_size=len(chunk)
    flush_copy();flush_literal()
    with out.open('wb') as f:
        f.write(b'RDCOPY2\0'+struct.pack('<QI',target.stat().st_size,len(records)))
        for kind,value in records:
            f.write(bytes([kind]))
            if kind==0:f.write(struct.pack('<QI',*value))
            else:f.write(struct.pack('<I',len(value)));f.write(value)
    # Reconstruct independently and compare the complete byte stream hash.
    check=hashlib.sha256()
    with source.open('rb') as old:
        for kind,value in records:
            if kind:check.update(value)
            else:
                offset,size=value;old.seek(offset)
                while size:
                    data=old.read(min(size,1024*1024));assert data;check.update(data);size-=len(data)
    assert check.hexdigest()==digest(target)

CAMPAIGN = "mods/unfinished_business/"
PC = "Data/WarGame/PC/"
CAMERA = "ub_camera.wrgp.dll"
SKIRMISH = {f"Maps/WarGame/PC/map_{key}.dat": "Maps/WarGame/PC/_3x2_Haenam_v11.dat"
            for key in ("afe1fd1f4ba26316776aed9f23e461ef", "b4c21d48063a9c76fa62befbdaa5f8e3",
                        "fb1ba68c73efe5545295b4929da09fe6", "0703a5620024297c2ca4ca1bdd0c1c38",
                        "9930078d977d5b6b787fbca96f05d145", "9dac4717556d2a47d2a18f320606ea38",
                        "b30794a5778b7ebd50a2dafc6895391f", "b973fd37dd614d389b90e032ac855b92")}
CAMPAIGN_BASES = {
    **SKIRMISH,
    "Maps/WarGame/PC/CampDyn_UB_v11.dat": "Maps/WarGame/PC/CampDyn_ClimbNarodnaia_v11.dat",
    "131547/DataMap.dat": PC+"48574/DataMap.dat",
    "Briefing/SC.dat": PC+"130278/131544/Data.dat",
    "131547/ZZ_Win.dat": PC+"49964/58710/ZZ_Win.dat",
    "131547/NDF_Win.dat": PC+"131544/NDF_Win.dat",
    "131547/ZZ_4.dat": PC+"116084/130278/ZZ_4.dat",
    **{"131547/"+name+".dat": PC+"130278/131544/Data.dat"
       for name in ("Data","ZZ_1","ZZ_2","ZZ_3a","ZZ_3b")},
}


def campaign_files():
    root=GAME/CAMPAIGN
    work=ROOT/"campaign/build/unfinished-business"
    record=json.loads((work/"installed.json").read_bytes())
    assert record==json.loads((work/"build.json").read_bytes())
    info=json.loads((root/"mod.json").read_bytes())
    assert set(info["packs"])==set(CAMPAIGN_BASES)
    assert set(record)=={"mod.json",CAMERA,*info["packs"]}
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==set(record)
    for path,sha in record.items():
        assert digest(root/path)==sha,path
    return {CAMPAIGN+k for k in record}


def portable_metadata(source):
    # Runtime settings and data hashes stay intact. Local developer paths do not ship.
    def prune(obj):
        return {k:v for k,v in obj.items() if k not in ("source_path","runtime_source_path")}
    data=json.loads(source.read_bytes(),object_hook=prune)
    assert data['version']==RUNTIME and all(data['components'].count(key)==1 for key in
          ('mp045','mp050','ew-balance','infantry-armor','infantry-fire'))
    data['multiplayer']={'wire':1,'step_audit':True,'plugin_sha256':MP_HASH}
    out=WORK/"portable-weapon_targets.json"
    out.write_text(json.dumps(data,indent=2),encoding="ascii",newline="\n")
    assert not any(s in out.read_bytes().lower() for s in [b"d:",b"c:",b"xnovo"])
    return out


def main():
    global VERSION,PACKAGE,RELEASE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',default=VERSION)
    parser.add_argument('--name',default=PACKAGE.name)
    args=parser.parse_args()
    assert args.name and Path(args.name).name==args.name and '/' not in args.name and '\\' not in args.name
    VERSION=args.version;PACKAGE=WORK/args.name;RELEASE=PACKAGE/'release'
    if PACKAGE.resolve()==BASE_PACKAGE.resolve() or VERSION==BASE_VERSION:
        parser.error('RD0566 is the published upgrade baseline. Use a new --name and --version.')
    upgrade_baseline()
    RELEASE.mkdir(parents=True,exist_ok=True);(RELEASE/'payload').mkdir(exist_ok=True)
    assert (GAME/'mods/load_order.txt').read_text().splitlines()==['ztz85iia_model_probe','unfinished_business'],'Expected the verified integration and campaign'
    state=json.loads((ROOT/'development/build/weapon-targets/deployment.json').read_text())
    assert state['status']=='installed'
    profile_digest=digest(PROFILE)
    profile=ET.parse(PROFILE).getroot()
    verify_deployment(state,profile)
    feature=json.loads((GAME/'mods/ztz85iia_model_probe/weapon_targets.json').read_text())
    report=json.loads((ROOT/'development/build/weapon-targets/report.json').read_text())
    assert profile.get('runtimeFeature')=='weapon-targets'
    assert feature['version']==report['version']==profile.get('runtimeVersion')
    # Verify the foundation and the final live overlay independently.
    assert digest(ROOT/'development/build/weapon-targets/NDF_Win.dat')==report['ndf_sha256']
    live_ndf=digest(GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat')
    assert live_ndf=='791ecf4d18fa4c85c9cb9dec9616b2678be19e0e7096f550603e033a0df8fa25'
    assert all(c['nation']=='NOR' for c in feature['strait']['cards'] if c['code'].startswith('TW'))
    live_loc=digest(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
    assert live_loc=='622131fb4fcd145a9a5141cc244d79ad90936e2acf79a57cda8071c4985e3fc1'
    legacy=ET.parse(ROOT/'release/manifest.xml').getroot()
    for entry in legacy:
        name=entry.get('patch');assert digest(ROOT/'release'/name)==entry.get('sha256')
        assert digest(GAME/entry.get('path'))==entry.get('modified')
        shutil.copy2(ROOT/'release'/name,RELEASE/name)
    changes=RELEASE/'changes.csv';shutil.copy2(ROOT/'release/changes.csv',changes)
    additions=json.loads((ROOT/'development/mod/friend_bundle_features.json').read_text(encoding='utf8'))
    with changes.open('a',newline='',encoding='utf8') as f:
        writer=csv.writer(f)
        for item in additions:writer.writerow(['bundle',item['name'],'','',item['before'],item['after']])
    legacy.set('version',VERSION);legacy.set('changes',digest(changes))
    ET.ElementTree(legacy).write(RELEASE/'manifest.xml',encoding='utf-8',xml_declaration=True)
    files={item.get('path') for item in profile if item.get('path')!='version_real.dll'}
    assert all(p=='version.dll' or p=='mods/load_order.txt' or p.startswith('mods/ztz85iia_model_probe/') for p in files)
    version=GAME/'mods/patcher_version.txt'
    if version.exists():files.add('mods/patcher_version.txt')
    mod=GAME/'mods/ztz85iia_model_probe'
    files.add('mods/ztz85iia_model_probe/mod.json')
    files.update('mods/ztz85iia_model_probe/'+p for p in json.loads((mod/'mod.json').read_text())['packs'])
    files.update(p.relative_to(GAME).as_posix() for p in mod.glob('*.dll'))
    assert {p.relative_to(GAME).as_posix() for p in mod.rglob('*') if p.is_file()}=={p for p in files if p.startswith('mods/ztz85iia_model_probe/')},'Unregistered installed mod contents'
    files.update(campaign_files())
    overrides=staged_sources()
    assert overrides.keys()<=files
    feature=json.loads(overrides[META].read_bytes())
    live_ndf=feature['ndf_sha256']
    live_loc=digest(overrides[MOD+'130278/131544/ZZ_Win.dat'])
    bundle=ET.Element('modelBundle',schema='1',version=VERSION,executable=digest(GAME/'WarGame3.exe'),
                      runtimeFeature=profile.get('runtimeFeature'),runtimeVersion=RUNTIME)
    baselines={e.get('path'):e.get('original') for e in legacy}
    published_bases={"Maps/WarGame/PC/_3x2_Haenam_v11.dat":
                     "561de937dee8549b8bc1194bbaeebdf2f7107ca08d99dd5e47184c942be146b9"}
    names={}
    for old in WORK.glob('RD*/release/bundle.xml'):
        if old==RELEASE/'bundle.xml':continue
        for entry in ET.parse(old).getroot():
            if entry.get('kind')=='delta':
                key=entry.get('base');value=entry.get('original')
                assert key not in published_bases or published_bases[key]==value,'Conflicting published retail baseline'
                published_bases[key]=value
    for rel in sorted(files):
        assert 'shoreline' not in rel.lower() and 'version_real' not in rel.lower()
        target=overrides.get(rel,GAME/rel);final=digest(target);base_rel=None;original=None
        if target.suffix=='.dat':
            base_rel=(CAMPAIGN_BASES[rel[len(CAMPAIGN):]] if rel.startswith(CAMPAIGN)
                      else PC+rel.split('mods/ztz85iia_model_probe/',1)[1])
            source=GAME/base_rel
            if base_rel in baselines:
                source=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/objects'/baselines[base_rel]
            assert source.is_file(),source
            original=digest(source)
            if base_rel in published_bases:assert original==published_bases[base_rel],'Retail baseline changed'
            legacy_name=final+'.delta'
            payload=short_payload(legacy_name,names)
            if not reuse_payload(payload,legacy_name):
                if max(source.stat().st_size,target.stat().st_size)<=32*1024*1024:small_delta(source,target,payload)
                else:copy_delta(source,target,payload)
            kind='delta'
        else:
            payload=short_payload(final+'.bin',names);shutil.copy2(target,payload);kind='copy'
        values={'path':rel,'sha256':final,'kind':kind,'payload':payload.relative_to(RELEASE).as_posix(),'payloadHash':digest(payload)}
        if base_rel:values.update(base=base_rel,original=original)
        ET.SubElement(bundle,'file',values)
        print(json.dumps({'path':rel,'payload_bytes':payload.stat().st_size,'kind':kind}),flush=True)
    verify_runtime_upgrade(bundle,overrides)
    ET.indent(bundle);ET.ElementTree(bundle).write(RELEASE/'bundle.xml',encoding='utf-8',xml_declaration=True)
    # Ship identities and reverse deltas, not original archives or old packages.
    # A fresh portable controller can undo our released root edits without the
    # previous package's controller-data, then remove only known mod resources.
    compatibility=json.loads((ROOT/'development/mod/controller_compatibility.json').read_text(encoding='utf8'))
    assert compatibility['schema']==1 and compatibility['build']==legacy.get('build')
    recovery=ET.Element('recovery',schema='1',build=legacy.get('build'),executable=bundle.get('executable'))
    original_entries={(e['path'],e['modified']):e for e in compatibility['originals']}
    original_entries.update({(e.get('path'),e.get('modified')):dict(e.attrib) for e in legacy})
    for (rel,modified),entry in sorted(original_entries.items()):
        source=CACHE/modified;target=CACHE/entry['original']
        if not source.exists():source=WORK/'historic'/modified
        assert digest(source)==modified and digest(target)==entry['original'],rel
        legacy_name=f'restore-{modified}-{entry["original"]}.delta'
        payload=short_payload(legacy_name,names)
        if not reuse_payload(payload,legacy_name):
            if max(source.stat().st_size,target.stat().st_size)<=32*1024*1024:small_delta(source,target,payload)
            else:copy_delta(source,target,payload)
        ET.SubElement(recovery,'original',path=rel,modified=modified,original=entry['original'],
                      payload=payload.relative_to(RELEASE).as_posix(),payloadHash=digest(payload))
    identities={(e['path'],e['sha256']) for e in compatibility['files']}
    identities.update((e.get('path'),e.get('sha256')) for e in bundle)
    for rel,hash_value in sorted(identities):ET.SubElement(recovery,'file',path=rel,sha256=hash_value)
    ET.indent(recovery);ET.ElementTree(recovery).write(RELEASE/'recovery.xml',encoding='utf-8',xml_declaration=True)
    legacy.set('recovery',digest(RELEASE/'recovery.xml'))
    ET.ElementTree(legacy).write(RELEASE/'manifest.xml',encoding='utf-8',xml_declaration=True)
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc),'/nologo','/optimize+','/target:winexe','/platform:x64','/utf8output','/codepage:65001',
        '/r:System.Windows.Forms.dll','/r:System.Drawing.dll',f'/out:{RELEASE/"RDController.exe"}',str(Path(__file__).with_name('Controller.cs'))],check=True)
    for source,name in [(ROOT/'development/docs/FRIEND_TEST_PACKAGE.md','README_安装与修改清单.md'),
                        (ROOT/'LICENSE','LICENSE_rd_mod.txt'),
                        (ROOT/'development/mod/assets/CREDITS.md','CREDITS.md'),
                        (ROOT/'development/build/wrg-patcher/LICENSE','LICENSE_WRG-Patcher.txt')]:
        shutil.copy2(source,PACKAGE/name)
    notice=ROOT/'development/build/wrg-patcher/NOTICE'
    if notice.is_file():shutil.copy2(notice,PACKAGE/'NOTICE_WRG-Patcher.txt')
    build_info={'package_version':VERSION,'runtime_feature':profile.get('runtimeFeature'),
        'runtime_version':RUNTIME,'components':feature['components'],'multiplayer':feature['multiplayer'],
        'ndf_sha256':live_ndf,'localisation_sha256':live_loc,
        'built_utc':datetime.now(timezone.utc).isoformat(),
        'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'upgrade_policy':'separate automatic uninstall and local enable; unknown remnants block',
        'campaign':'unfinished_business','skirmish_maps':['Taipei Core','Kinmen','Penghu',
            'Tamsui Estuary','Keelung Harbor','Tainan Harbor','Kaohsiung Harbor','Okinawa West'],
        'old_versions':[v for v in compatibility['versions'] if v!=VERSION],
        'gameplay_acceptance':'Private test. See included README for limits.'}
    (PACKAGE/'build-info.json').write_text(json.dumps(build_info,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (PACKAGE/'打开Mod控制器.cmd').write_text('@echo off\r\nstart "" "%~dp0release\\RDController.exe"\r\n',encoding='ascii',newline='')
    shutil.copy2(Path(__file__).with_name('Collect-Logs.ps1'),PACKAGE/'Collect-Logs.ps1')
    shutil.copy2(Path(__file__).with_name('Update-RD.ps1'),PACKAGE/'Update-RD.ps1')
    (PACKAGE/'收集联机日志.cmd').write_text('@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Collect-Logs.ps1" -MultiplayerOnly\r\nset "result=%errorlevel%"\r\npause\r\nexit /b %result%\r\n',encoding='ascii',newline='')
    # Explicit shipping inventory: never accidentally ZIP local diagnostics,
    # installation state, or stale payloads from an earlier rebuild.
    shipping={'打开Mod控制器.cmd','收集联机日志.cmd','Collect-Logs.ps1','Update-RD.ps1','README_安装与修改清单.md',
              'CREDITS.md','LICENSE_rd_mod.txt','LICENSE_WRG-Patcher.txt','release/RDController.exe','release/manifest.xml',
              'release/bundle.xml','release/changes.csv','release/recovery.xml','build-info.json'}
    if notice.is_file():shipping.add('NOTICE_WRG-Patcher.txt')
    shipping.update('release/'+e.get('patch') for e in legacy)
    shipping.update('release/'+e.get('payload') for e in bundle)
    shipping.update('release/'+e.get('payload') for e in recovery.findall('original'))
    longest=max((PACKAGE.name+'/'+p for p in shipping|{'files.sha256.json'}),key=len)
    if len(longest)>64:raise ValueError('ZIP member path exceeds 64 characters: '+longest)
    manifest={name:digest(PACKAGE/name) for name in sorted(shipping)}
    assert not any('shoreline' in p.lower() or p.lower().endswith(('version_real.dll','.fbx','.blend','.3ds')) for p in manifest)
    (PACKAGE/'files.sha256.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    out=ROOT/'dist'/f'{PACKAGE.name}.zip';out.parent.mkdir(exist_ok=True)
    temporary=out.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(shipping|{'files.sha256.json'}):z.write(PACKAGE/name,Path(PACKAGE.name)/name)
    assert digest(PROFILE)==profile_digest,'Installation registration changed during packaging'
    for entry in bundle:
        rel=entry.get('path')
        assert digest(overrides.get(rel,GAME/rel))==entry.get('sha256'),rel
    verify_deployment(state,profile)
    temporary.replace(out)
    out.with_suffix('.zip.sha256').write_text(digest(out)+'  '+out.name+'\n',encoding='ascii')
    if out.stat().st_size>=2**31:
        from release_parts import split
        split(out)
    from release_parts import write_index
    write_index(out,manifest)
    (WORK/'package.json').write_text(json.dumps({'zip':str(out),'sha256':digest(out),'bytes':out.stat().st_size,
        'package':str(PACKAGE),'version':VERSION,'runtime_version':RUNTIME,
        'runtime_files':len(files),'gameplay_ndf_sha256':live_ndf},indent=2))
    print('ZIP',out,'bytes',out.stat().st_size,flush=True)

if __name__=='__main__':main()
