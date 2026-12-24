"""生成包含运行时和参考数据的可分发ZIP；排除本机状态。"""
import argparse
import hashlib
import shutil
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'.local/distribution/modern-data-brainstorm-windows-x64.zip'

def package():
    for name in ['runtime/python/python.exe','runtime/python/python313.zip','runtime/python/LICENSE.txt','references/retail.json','data/brainstorm_0542.json']:
        if not (ROOT/name).is_file():raise FileNotFoundError('分发缺少：'+name)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    files=[]
    for p in sorted(ROOT.rglob('*')):
        rel=p.relative_to(ROOT)
        if not p.is_file() or any(t in ('.local','__pycache__','.git') for t in rel.parts) or p.suffix=='.pyc' or p.name.endswith('.pending.json'):continue
        # Only include the active draft, client, runtime and user documentation.
        if rel.parts[0] not in ('runtime','brainstorm') and rel.as_posix() not in {
            'Brainstorm.cmd','使用说明.txt','references/retail.json','data/brainstorm_0542.json',
            'VALIDATION.json','PORTABLE_VALIDATION.json'}:
            continue
        files.append((p,rel))
    manifest={str(rel).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p,rel in files}
    with zipfile.ZipFile(OUTPUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,rel in files:z.write(p,str(Path('modern data')/rel))
        z.writestr('modern data/PACKAGE_MANIFEST.json',json.dumps({'platform':'Windows 10/11 x64','files':manifest},ensure_ascii=False,indent=2))
    return OUTPUT

def publish(archive):
    dest=ROOT.parent/'dist/Brainstorm0542.zip'
    dest.parent.mkdir(exist_ok=True)
    pending=dest.with_suffix('.zip.tmp')
    shutil.copyfile(archive,pending)
    digest=hashlib.sha256(pending.read_bytes()).hexdigest()
    pending.replace(dest)
    dest.with_suffix('.zip.sha256').write_bytes(f'{digest}  {dest.name}\n'.encode('ascii'))
    return dest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',action='store_true',help='同时生成项目 dist 下的带版本压缩包和校验文件')
    args=parser.parse_args()
    archive=package()
    print(publish(archive) if args.dist else archive)
