"""Build the standalone, offline reset utility from RD0558 reverse patches only."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT/'development/build/clean558'
PKG = ROOT/'development/build/friend-package/RD0558/release'
OUT = WORK/'RD0558-Clean'
BC = 'f091ffccab4d03993e660bace277659a79dee0972f54d7f1f4bd46d680966241'


def digest(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    archive = WORK/'bc.nupkg'
    if not archive.exists():
        urllib.request.urlretrieve('https://api.nuget.org/v3-flatcontainer/bouncycastle.cryptography/'
                                   '2.7.0/bouncycastle.cryptography.2.7.0.nupkg',archive)
    assert digest(archive)==BC
    lib = OUT/'BouncyCastle.Cryptography.dll'
    with zipfile.ZipFile(archive) as z:
        lib.write_bytes(z.read('lib/net461/'+lib.name))
        (OUT/'LICENSE.BouncyCastle.md').write_bytes(z.read('LICENSE.md'))
    assert digest(PKG/'recovery.xml')=='58dbfd8e65db28f6059e93954cffdb1eb64aa25b5a7b50d2575b67f392341eb3'
    assert digest(PKG/'bundle.xml')=='c40535fafa3bb0a5dfee2ef301881af96ab0a46b38f147928457d24176afaad9'
    recovery = ET.parse(PKG/'recovery.xml').getroot()
    catalog = ET.Element('retail',executable=recovery.get('executable'))
    ship = [lib.name,'LICENSE.BouncyCastle.md','retail.xml','RD-Clean.exe','README.txt']
    for entry in recovery.findall('original'):
        catalog.append(entry)
        name=entry.get('payload')
        assert digest(PKG/name)==entry.get('payloadHash')
        (OUT/name).parent.mkdir(exist_ok=True)
        shutil.copyfile(PKG/name,OUT/name)
        ship.append(name)
    bases={(e.get('base'),e.get('original')) for e in ET.parse(PKG/'bundle.xml').getroot() if e.get('base')}
    for name,h in sorted(bases):
        ET.SubElement(catalog,'base',path=name,sha256=h)
    ET.ElementTree(catalog).write(OUT/'retail.xml',encoding='utf-8',xml_declaration=True)
    src = WORK/'Catalog.cs'
    src.write_text('internal static class Catalog {internal const string Hash="'+digest(OUT/'retail.xml')+'";}')
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    command=[str(csc),'/nologo','/optimize+','/platform:x64','/utf8output','/codepage:65001',
             '/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/r:'+str(lib)]
    sources=[str(src),str(HERE/'RetailProfile.cs'),str(HERE/'RetailReset.cs'),str(HERE/'Controller.cs')]
    subprocess.run(command+['/target:winexe','/main:ResetWindow','/out:'+str(OUT/'RD-Clean.exe')]+sources,check=True)
    (OUT/'README.txt').write_text((HERE/'RetailReset.md').read_text('utf8'),encoding='utf-8-sig')
    target=ROOT/'dist'/(OUT.name+'.zip')
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(set(ship)):
            z.write(OUT/name,OUT.name+'/'+name)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(ship))
        assert not any(p.endswith(('.esav','.wargameprofile','.dat')) for p in z.namelist())
    print(target,target.stat().st_size,digest(target))
    if (HERE/'tests/RetailRegression.cs').exists():
        subprocess.run(command+['/target:exe','/main:RetailRegression','/out:'+str(OUT/'Regression.exe'),
                                str(HERE/'tests/RetailRegression.cs')]+sources,check=True)


if __name__=='__main__':
    main()
