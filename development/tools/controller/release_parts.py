"""Publish byte-for-byte ZIP volumes and a Windows first-install helper."""
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path


def write_index(archive: Path, manifest):
    """Locate deflated members in the ordinary first-install ZIP, across any part boundaries."""
    tag=archive.stem
    files=[]
    hashes=dict(manifest)
    with zipfile.ZipFile(archive) as z, archive.open('rb') as raw:
        hashes['files.sha256.json']=hashlib.sha256(z.read(tag+'/files.sha256.json')).hexdigest()
        for item in z.infolist():
            name=item.filename.removeprefix(tag+'/')
            assert tag+'/'+name==item.filename and item.compress_type==zipfile.ZIP_DEFLATED
            raw.seek(item.header_offset)
            header=raw.read(30)
            assert header[:4]==b'PK\x03\x04'
            offset=raw.tell()+sum(struct.unpack_from('<HH',header,26))
            files.append(dict(name=name,offset=offset,packed=item.compress_size,
                              length=item.file_size,sha256=hashes.pop(name)))
    assert not hashes
    index=dict(schema=1,tag=tag,bytes=archive.stat().st_size,files=files)
    archive.with_suffix('.zip.index.json').write_text(json.dumps(index,ensure_ascii=False),encoding='utf8')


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
