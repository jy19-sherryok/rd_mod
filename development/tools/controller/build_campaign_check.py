"""Build the standalone RD0563 campaign diagnostic. No retail bytes are shipped."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[1] / 'build'
OUT = BUILD / 'campaign-check-563'
GAME = Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
PIN = {
    'RD0562': '2f9b4220d858adf97d05033af1b8adeeb9dbef1ceac250e706db862f9e55d8fd',
    'RD0563': '701f7468c9b0f76a87bcc98e02490588dd2ec0c3ef67e059d825a935663bb7cb',
}


def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_release(tag):
    pack = BUILD / 'friend-package' / tag
    index = pack / 'files.sha256.json'
    if sha(index) != PIN[tag]:
        raise ValueError(tag)
    files = json.loads(index.read_bytes())
    files['files.sha256.json'] = PIN[tag]
    for name in ('release/manifest.xml', 'release/bundle.xml'):
        if sha(pack / name) != files[name]:
            raise ValueError(name)
    bundle, manifest = (ET.parse(pack / 'release' / f'{name}.xml').getroot()
                        for name in ('bundle', 'manifest'))
    return files, bundle, manifest


def reference():
    files, bundle, manifest = read_release('RD0563')
    prev_files, prev_bundle, _ = read_release('RD0562')
    prev = {e.get('path'): e.get('sha256') for e in prev_bundle}
    targets = []
    def add(group, name, expected, alternate=None):
        if not expected or not re.fullmatch('[0-9a-f]{64}', expected):
            raise ValueError(name)
        entry = [group, name, expected]
        if alternate and alternate != expected:
            entry.append(alternate)
        targets.append(entry)
    add('exe', 'WarGame3.exe', bundle.get('executable'))
    for e in manifest:
        add('core', e.get('path'), e.get('modified'), e.get('original'))
    for e in bundle:
        name = e.get('path')
        add('mod', name, e.get('sha256'), prev.get(name))
    known = {i[1] for i in targets}
    bases = {e.get('base'): e.get('original') for e in bundle if e.get('base')}
    for name in sorted(bases.keys() - known):
        add('base', name, bases[name])
    known.update(bases)
    add('extra', 'steam_api.dll', sha(GAME / 'steam_api.dll'))
    # These supplemental checks only describe the reference installation.
    # Other depots/languages can differ, so keep them separate from release errors.
    layout = []
    for folder in ('Data/WarGame/PC', 'Maps/WarGame/PC'):
        for p in sorted((GAME / folder).rglob('*.dat')):
            name = p.relative_to(GAME).as_posix()
            if name in known:
                continue
            if not re.fullmatch(r'(?:Data|Maps)/WarGame/PC/(?:\d+/){0,2}[\w.-]+\.dat', name, re.ASCII):
                raise ValueError(name)
            if p.name.startswith(('NDF_Win.', 'Data.', 'DataMap.', 'CampDyn_')):
                add('extra', name, sha(p))
            else:
                layout.append([name, p.stat().st_size])
    if len(layout) < 300 or len(bundle) != 38 or len(files) != 65:
        raise ValueError('Unexpected reference layout')
    for name, digest in sorted(files.items()):
        add('package', name, digest, prev_files.get(name))
    return dict(build=manifest.get('build'), targets=targets, layout=layout)


def progress_check():
    """Independent opt-in download. The file checker never opens player profiles."""
    OUT.mkdir(parents=True, exist_ok=True)
    exe = OUT / 'Check-UB-Progress.exe'
    csc = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc), '/nologo', '/target:winexe', '/optimize+', '/codepage:65001',
                    '/utf8output', '/r:System.Windows.Forms.dll', '/out:' + str(exe),
                    str(HERE / 'CampaignProgress.cs')], check=True)
    archive = OUT / 'RD0563-ProgressCheck.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as z:
        z.write(exe, exe.name)
    with ZipFile(archive) as z:
        assert z.namelist() == [exe.name] and z.read(exe.name) == exe.read_bytes()
    print(archive, archive.stat().st_size, sha(archive))
    return exe


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ps = (HERE / 'CampaignCheck.ps1').read_text(encoding='utf-8-sig')
    data = json.dumps(reference(), ensure_ascii=False, separators=(',', ':'))
    assert ps.count('#REFERENCE#') == 1 and "'" not in data
    ps = ps.replace('#REFERENCE#', data)
    cmd = r'''@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "Check-RD0563.ps1" (
  echo Extract BOTH files from the ZIP before running this check.
  pause
  exit /b 1
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0Check-RD0563.ps1" "%~1"
set "ec=%errorlevel%"
if not "%ec%"=="0" echo Check did not finish. Extract the ZIP to a writable local folder and retry.
popd
pause
exit /b %ec%
'''
    archive = OUT / 'RD0563-CampaignCheck.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=9) as z:
        for ext, body, enc in [('ps1', ps, 'utf-8-sig'), ('cmd', cmd, 'ascii')]:
            p = OUT / ('Check-RD0563.' + ext)
            p.write_text(body, encoding=enc, newline='\r\n')
            z.write(p, arcname=p.name)
    with ZipFile(archive) as z:
        assert not z.testzip()
    print(archive, archive.stat().st_size, sha(archive))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--progress', action='store_true', help='Build only the optional profile check')
    if parser.parse_args().progress:
        progress_check()
    else:
        main()
