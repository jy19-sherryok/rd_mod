"""Stage Toolkit resources and an exact-hash, reversible AWACS deployment."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Edat,ROOT
from fpv.deploy import ACTIVE,GAME

STAGE=ROOT/'development/build/awacs'
BUILD=ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    candidates={};sources={}
    def add(target,candidate):
        candidates[target.relative_to(GAME).as_posix()]={'source':str(candidate),'sha256':digest(candidate)}
        if target.exists():sources[str(target)]=digest(target)
    add(ACTIVE/'131544/NDF_Win.dat',STAGE/'data/NDF_Win.dat')
    add(ACTIVE/'130278/131544/ZZ_Win.dat',STAGE/'data/ZZ_Win.dat')
    add(ACTIVE/'smoke_capture.wrgp.dll',STAGE/'runtime/smoke_capture.wrgp.dll')
    air=ROOT/'development/build/air-command/runtime/air_command.wrgp.dll'
    routing=json.loads((air.parent/'build.json').read_text())
    assert routing['ndf_sha256']==digest(STAGE/'data/NDF_Win.dat') and routing['dll_sha256']==digest(air)
    add(ACTIVE/'air_command.wrgp.dll',air)
    resources={}
    for rel in json.loads((BUILD/'mod.json').read_text())['packs']:
        if 'NDF_Win' in rel or 'ZZ_Win' in rel:continue
        old,new=Edat(ACTIVE/rel),Edat(BUILD/rel)
        assert set(old.entries)<=set(new.entries),(rel,'removed members')
        changed={n:new.get(n) for n in new.entries if n not in old.entries or old.get(n)!=new.get(n)}
        if not changed:continue
        allowed={r'pc\mesh\pack\gfxdescriptor'+'\\'+n for n in ('mesh_all.spk','skeleton_all.spk','skeleton_us.spk','skeleton_common.spk','skeleton_ger.spk')}
        allowed.add(r'pc\textureproxy\pack\gfxdescriptor\mesh_all.ppk')
        assert all(n not in old.entries or n in allowed for n in changed),(rel,'unrelated existing resource changed')
        out=STAGE/'resources'/rel;out.parent.mkdir(parents=True,exist_ok=True)
        new.write(out,{n:old.get(n) for n in old.entries if n not in changed})
        back=Edat(out)
        assert all(back.get(n)==(changed[n] if n in changed else old.get(n)) for n in new.entries)
        resources[rel]=sorted(changed);add(ACTIVE/rel,out)
    metadata=json.loads((ACTIVE/'mod.json').read_text());metadata['packs']=list(dict.fromkeys(metadata['packs']+list(resources)))
    out=STAGE/'mod.json';out.write_text(json.dumps(metadata,indent=2),encoding='utf8');add(ACTIVE/'mod.json',out)
    (STAGE/'candidate.json').write_text(json.dumps({'source':sources,'candidates':candidates,'resources':resources},indent=2),encoding='utf8')
    print('Staged',len(candidates),'files; preserves other archive members and original unit graphs')
if __name__=='__main__':main()
