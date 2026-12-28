"""Publish byte-for-byte ZIP volumes and a Windows first-install helper."""
import hashlib
import re
from pathlib import Path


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
