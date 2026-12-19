"""Package only the two project plugins and local switching tools."""
import argparse
import hashlib
from pathlib import Path
import zipfile


BASE = 'F99D050DEFAB426020E9EE9E429606A78AFB04AECAC3ACD78F6769CF080451CE'
GAME = '5EAA6D6168C9570FF9789BFFB3B2CC16FD908BE61263B12FCC1E8B2F09EFC75D'
HERE = Path(__file__).resolve().parent


def package(old, plugin, output):
    original, build = old.read_bytes(), plugin.read_bytes()
    if hashlib.sha256(original).hexdigest().upper() != BASE:
        raise ValueError('Need unmodified 0.44.0 rollback plugin')
    digest = hashlib.sha256(build).hexdigest().upper()
    if b'mp: MP045 wire=1' not in build:
        raise ValueError('Expected MP045 test build')
    script = (HERE / 'switch.ps1').read_text(encoding='ascii')
    script = script.replace('@BASE@', BASE).replace('@BUILD@', digest).replace('@GAME@', GAME)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('MP045/old.bin', original)
        z.writestr('MP045/new.bin', build)
        z.writestr('MP045/switch.ps1', script.replace('\n', '\r\n'))
        for mode in ('install', 'restore', 'collect'):
            cmd = ('@echo off\r\nsetlocal\r\n'
                   'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0switch.ps1" '
                   f'-Mode {mode} -Game "%~1"\r\nset "result=%errorlevel%"\r\npause\r\nexit /b %result%\r\n')
            z.writestr(f'MP045/{mode}.cmd', cmd)
        readme = (HERE / 'instructions.txt').read_text(encoding='utf-8')
        z.writestr('MP045/README.txt', readme.replace('@BUILD@', digest).replace('\n', '\r\n').encode('utf-8-sig'))
    with zipfile.ZipFile(output) as z:
        if z.testzip() or z.read('MP045/new.bin') != build or z.read('MP045/old.bin') != original:
            raise ValueError('Failed readback')
    print(output, output.stat().st_size, 'bytes, max entry path', max(map(len, z.namelist())))
    print('DLL', digest)
    print('ZIP', hashlib.sha256(output.read_bytes()).hexdigest().upper())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('old', 'plugin', 'output'):
        parser.add_argument(key, type=Path)
    package(**vars(parser.parse_args()))
