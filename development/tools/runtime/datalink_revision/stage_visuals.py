"""Stage private x5 FPV resources, preserving existing outer archive members."""
import json,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datalink_revision.build_data import STAGE,CONFIG
from fpv.build_data import ROOT,Edat,MEMBER
from fpv.deploy import ACTIVE
from airborne_ew.build_data import AircraftEditor,digest
from awacs.build_data import body
def main():
    state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore datalink-revision before staging visuals'
    build=ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
    d=AircraftEditor(Edat(build/'131544/NDF_Win.dat').get(MEMBER)).db
    unit=next(d.read(i) for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor' and d.read(i).get('ClassNameForDebug')=='Unit_XJU9_FPV_Link_Bomb_CHI')
    app=d.read(body(d,dict(unit['Modules'])['ApparenceModel']));tp=d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
    model=d.read(d.read(tp['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName'];c=json.loads(CONFIG.read_text());assert model==c['model_resource'],model
    STAGE.mkdir(parents=True,exist_ok=True);resources={}
    for rel in json.loads((build/'mod.json').read_text())['packs']:
        if 'NDF_Win' in rel or 'ZZ_Win' in rel:continue
        old,new=Edat(ACTIVE/rel),Edat(build/rel);assert set(old.entries)<=set(new.entries)
        # Toolkit may recompress donor combined textures. Keep every existing
        # texture/proxy byte-identical; this copy reuses the original FPV skin.
        changed={n:new.get(n) for n in new.entries if n not in old.entries or (n.endswith('.spk') and new.get(n)!=old.get(n))}
        if not changed:continue
        # Only compiled geometry/skeleton containers may replace prior members.
        assert all(n.endswith('.spk') or n not in old.entries for n in changed),list(changed)
        dest=STAGE/'visuals'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        new.write(dest,{n:old.get(n) for n in old.entries if n not in changed})
        check=Edat(dest);assert all(check.get(n)==old.get(n) for n in old.entries if n not in changed)
        resources[rel]={'candidate':str(dest),'source_sha256':digest(ACTIVE/rel),'sha256':digest(dest),'changed_members':list(changed)}
    evidence=ROOT/'development/build/modeling/toolkit-workspace/imports/fpv/datalink-x5.scale.json'
    scale=json.loads(evidence.read_text());assert all(abs(b/a-scale['baked_fbx_factor'])<.01 for a,b in zip(scale['before'],scale['after']))
    mesh=Edat(STAGE/'visuals/130278/131544/ZZ_1.dat').get(r'pc\mesh\pack\gfxdescriptor\mesh_all.spk')
    def bounds(name):
        at=mesh.index(name.encode());return struct.unpack_from('<6f',mesh,at-33)
    a=bounds('zz_xju9_fpv_visual_chi.ase2ndfbin');b=bounds('zz_xju9_fpv_link_bomb_chi.ase2ndfbin')
    ratios=[(b[i+3]-b[i])/(a[i+3]-a[i]) for i in range(3)]
    assert all(abs(x-5)<.005 for x in ratios),('Compiled mesh was not x5',a,b,ratios)
    scale['compiled_source_bounds']=a;scale['compiled_bomb_bounds']=b;scale['compiled_dimension_ratios']=ratios
    r={'model_resource':model,'scale':5,'scale_evidence':scale,'resources':resources}
    (STAGE/'visuals.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
