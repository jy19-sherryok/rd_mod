"""Stage compiled quadcopter resources without replacing current gameplay."""
import json
from pathlib import Path
from refinement_io import ROOT, ACTIVE, Edat, MEMBER, database, digest

BUILD=ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
OUT=ROOT/'development/build/fpv/visuals'
OUT.mkdir(parents=True,exist_ok=True)
db=database(Edat(BUILD/'131544/NDF_Win.dat').get(MEMBER))
unit=next(db.read(i) for i in range(len(db.o)) if db.cls(i)=='TUniteAuSolDescriptor'
          and db.read(i).get('ClassNameForDebug')=='Unit_XJU9_FPV_Visual_CHI')
appearance=db.read(dict(unit['Modules'])['ApparenceModel']['ref'])
depiction=db.read(db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref'])
models={db.read(v['ref'])['SelectorId']:db.read(db.read(v['ref'])['MeshDescriptor']['ref'])['FileName']
        for v in depiction['DepictionAlternatives']}
print('MODELS',models,flush=True)
manifest={'model_resource':models['high'],'rotation_speed':1200.0,
          'source':'https://www.innerscene.com/tools/library/3d-parts/fpv-quadcopter-5-in-freestyle-assembled-8b538f52',
          'license':'CC0-1.0','real_quad_dimensions_m':[.373604,.395948,.13111],
          'display_scale':2.5,'display_quad_dimensions_m':[.93401,.98987,.327775],
          'payload':'authored simplified visual 60mm mortar round, fixed in body'}
assetdir=ROOT/'development/mod/assets/fpv'
assetdir.mkdir(parents=True,exist_ok=True)
(assetdir/'visuals.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')

resources={}
for rel in json.loads((BUILD/'mod.json').read_text())['packs']:
    if 'NDF_Win' in rel or 'ZZ_Win' in rel: continue
    old,new=Edat(ACTIVE/rel),Edat(BUILD/rel)
    assert set(old.entries)<=set(new.entries),(rel,'existing archive member removed')
    changes={name:new.get(name) for name in new.entries if name not in old.entries or old.get(name)!=new.get(name)}
    if not changes: continue
    output=OUT/rel
    output.parent.mkdir(parents=True,exist_ok=True)
    # The newly compiled archive supplies the index for new texture directories.
    # Preserve all old member bytes except the explicit compiled visual changes.
    new.write(output,{name:old.get(name) for name in old.entries if name not in changes})
    back=Edat(output)
    assert all(back.get(n)==(changes[n] if n in changes else old.get(n)) for n in new.entries)
    resources[rel]={'source':str(output),'sha256':digest(output),
                    'input_sha256':digest(ACTIVE/rel),'changed_members':list(changes)}
    print('RESOURCE',rel,list(changes),flush=True)
(OUT/'resources.json').write_text(json.dumps(resources,indent=2),encoding='utf8')
print('STAGED',flush=True)
