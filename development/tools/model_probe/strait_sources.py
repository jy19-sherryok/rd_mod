"""Local US/TW intake. Read only geometry, materials and images. No user archive is modified."""
from pathlib import Path
import hashlib, json, subprocess, zipfile, io, re
from model_sources import US

ROOT=Path(__file__).resolve().parents[3]
SRC=US
OUT=ROOT/'development/build/ustw'
WS=ROOT/'development/build/modeling/toolkit-workspace'
ART=WS/'imports/wz8'
FILES={
 'MAR':'soldier/marine.zip','HEAVY':'soldier/us-heavy.zip','LIGHT':'soldier/us-light.zip','SOF':'soldier/swat*',
 'V22':'bell-*','P8':'boeing-737*','B52':'boeing-b*','KC135':'boeing-k*','C17':'c-17*','F22':'f-22*','F35':'f-35*',
 'G550':'G550*','E2D':'grumman*','JLTV':'jltv*','LCAC':'lcac-*','C130':'lockheed*','HIM':'m142*','MQ1':'mq-1*',
 'MQ9':'mq-9*','B2':'northrop*','MTVR':'oshkosh*','B1':'rockwell*','RQ4':'rq4*','SCAN':'Scan*','SB':'switch*',
 'THAAD':'terminal*','DDG':'11-low*','LCS':'uss-indep*','ZUM':'uss-zum*','SAN':'USS+San*','CG':'USS+Ticon*',
 'WASP':'USS_Wasp*','AMERICA':'uss-america*','FFG':'constellation*','ORION':'orion*',
 'SPZ':'spz-*','ACV300':'acv-300*','RAAC':'centurion*','LKA':'LKA*'}
SUFFIX=set('.stl .obj .fbx .dae .mtl .max .gltf .bin .glb .igs .blend .3ds .3mf .dds .tga .jpg .bmp .jpeg .png .zip .7z .rar'.split())

def intake(key):
    path,=SRC.glob(FILES[key])
    dest=OUT/'raw'/key
    dest.mkdir(parents=True,exist_ok=True)
    def write(name,raw,depth=0):
        name=Path(name).name
        ext=Path(name).suffix.lower()
        if ext not in SUFFIX or not re.fullmatch(r'[^:<>|"?*\\/\x00]+',name) or name.startswith('._'):
            return
        assert depth<6
        if ext=='.zip':
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for i in z.infolist():
                    if not i.is_dir() and Path(i.filename).suffix.lower() in SUFFIX:
                        assert i.file_size<2**30
                        write(i.filename,z.read(i),depth+1)
            return
        out=dest/name
        assert out.resolve().parent==dest.resolve() and not out.is_reserved()
        if ext in {'.rar','.7z'}:
            out.write_bytes(raw)
            for item in subprocess.check_output(['tar','-tf',out]).decode().splitlines():
                if not item.startswith('-') and Path(item).suffix.lower() in SUFFIX:
                    write(item,subprocess.check_output(['tar','-xOf',out,item]),depth+1)
            return
        if ext=='.mtl':
            raw=re.sub(rb'(?im)^(map_Kd\s+).+[/\\]',rb'\1',raw)
        if out.exists() and out.read_bytes()!=raw:
            out=dest/(hashlib.sha256(raw).hexdigest()[:8]+'_'+name)
        out.write_bytes(raw)
    data=path.read_bytes()
    write(path.name,data)
    files=sorted(p.name for p in dest.iterdir())
    return dict(path=path.relative_to(SRC).as_posix(),sha256=hashlib.sha256(data).hexdigest(),assets=files)

if __name__=='__main__':
    manifest={}
    for k in FILES:
        manifest[k]=intake(k)
        print(k,len(manifest[k]['assets']),flush=True)
    (OUT/'sources.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
