"""Publish byte-for-byte ZIP volumes and a Windows first-install helper."""
import hashlib
import json
import re
import zipfile
from pathlib import Path


def incremental(base: Path, package: Path, folder: Path):
    """Distribute only changed members. Never include a local controller state."""
    for name in (base.name,package.name):
        if not re.fullmatch(r'RD[0-9]{3,10}',name):
            raise ValueError(name)
    def inventory(root):
        return json.loads((root/'files.sha256.json').read_bytes())
    old,new=inventory(base),inventory(package)
    changed={p for p,h in new.items() if old.get(p)!=h}
    name=base.name+'-to-'+package.name
    target=folder/(name+'.zip')
    inner=folder/(name+'.patch.tmp')
    with zipfile.ZipFile(inner,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(changed|{'files.sha256.json'}):
            source=(package/p).resolve()
            if not source.is_relative_to(package.resolve()):
                raise ValueError(p)
            z.write(source,package.name+'/'+p)
    def sha(path):
        with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    helper=package/'Update-RD.ps1'
    script=('@echo off\nsetlocal\nset "PSModulePath="\npushd "%~dp0" || exit /b 1\n'
            'powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File ".\\Update-RD.ps1" '
            f'-Offline {base.name} -Target {package.name} -PatchHash {sha(inner)} '
            f'-BaseHash {sha(base/"files.sha256.json")}\n'
            'if errorlevel 1 pause\npopd\n')
    with zipfile.ZipFile(target.with_suffix('.zip.tmp'),'w') as z:
        z.writestr('Install-Update.cmd',script.replace('\n','\r\n'))
        z.write(helper,helper.name)
        z.write(inner,'update.patch')
    inner.unlink()
    target.with_suffix('.zip.tmp').replace(target)
    print(name,len(changed),'changed,',len(new)-len(changed),'reused,',target.stat().st_size,'bytes')
    return target


def split(archive: Path, size=300*1024**2):
    tag=archive.stem
    if not re.fullmatch(r'RD[0-9]{3,10}',tag):
        raise ValueError(tag)
    count=(archive.stat().st_size+size-1)//size
    assert 1<count<=999
    combined=hashlib.sha256()
    with archive.open('rb') as stream:
        for i in range(1,count+1):
            part=archive.with_suffix(f'.zip.{i:03d}')
            with part.open('wb') as output:
                left=size
                while left and (block:=stream.read(min(left,1024**2))):
                    output.write(block)
                    left-=len(block)
            with part.open('rb') as check:
                while block:=check.read(1024**2):
                    combined.update(block)
    expected=archive.with_suffix('.zip.sha256').read_text('ascii').split()[0]
    assert combined.hexdigest()==expected
    # No app launch or overwrite. The player can also open .001 with 7-Zip.
    script=r"""@echo off
setlocal
set "PSModulePath="
pushd "%~dp0" || exit /b 1
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop';$target='TAG.zip';if(Test-Path -LiteralPath 'TAG'){throw 'TAG already exists. Use an empty folder.'};if(!(Test-Path -LiteralPath $target)){ $temp=$target+[guid]::NewGuid().ToString('N')+'.tmp';$s=[IO.File]::Open($temp,'CreateNew','Write');try{foreach($n in 1..COUNT){$file='TAG.zip.{0:000}' -f $n;Write-Host $file;$p=[IO.File]::OpenRead($file);try{$p.CopyTo($s)}finally{$p.Dispose()}}}finally{$s.Dispose()};if((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash -ne 'DIGEST'){throw 'SHA256 mismatch'};[IO.File]::Move($temp,$target)};if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne 'DIGEST'){throw 'SHA256 mismatch'};Write-Host 'Verified. Extracting...';Add-Type -AssemblyName System.IO.Compression.FileSystem;[IO.Compression.ZipFile]::ExtractToDirectory([IO.Path]::GetFullPath($target),[Environment]::CurrentDirectory);Write-Host 'Ready. Open the TAG folder.'"
if errorlevel 1 (
    echo Failed. Check all volumes and available disk space.
    popd
    pause
    exit /b 1
)
popd
pause
"""
    archive.with_name(tag+'-Install.cmd').write_text(
        script.replace('TAG',tag).replace('DIGEST',expected).replace('COUNT',str(count)),encoding='ascii',newline='\r\n')
