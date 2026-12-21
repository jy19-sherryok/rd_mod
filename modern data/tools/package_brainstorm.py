"""生成包含运行时和参考数据的可分发ZIP；排除本机状态。"""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'.local/distribution/modern-data-brainstorm-windows-x64.zip'

def package():
    for name in ['runtime/python/python.exe','runtime/python/python313.zip','runtime/python/LICENSE.txt','references/retail.json','data/brainstorm_2030.json']:
        if not (ROOT/name).is_file():raise FileNotFoundError('分发缺少：'+name)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    files=[]
    for p in sorted(ROOT.rglob('*')):
        rel=p.relative_to(ROOT)
        if not p.is_file() or any(t in ('.local','__pycache__','.git') for t in rel.parts) or p.suffix=='.pyc' or p.name.endswith('.pending.json'):continue
        files.append((p,rel))
    manifest={str(rel).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p,rel in files}
    with zipfile.ZipFile(OUTPUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,rel in files:z.write(p,str(Path('modern data')/rel))
        z.writestr('modern data/PACKAGE_MANIFEST.json',json.dumps({'platform':'Windows 10/11 x64','files':manifest},ensure_ascii=False,indent=2))
    return OUTPUT

if __name__=='__main__':print(package())
