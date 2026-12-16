"""准备压缩分发所需的官方Windows x64嵌入式Python。接收方不运行本脚本。"""
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
URL='https://www.python.org/ftp/python/3.13.16/python-3.13.16-embed-amd64.zip'
SHA256='97dae5274cc54867065e8d5a3226e48c35017ed332a0fdb0e27d5b5821961297'

def main():
    cache=ROOT/'.local/downloads';cache.mkdir(parents=True,exist_ok=True)
    archive=cache/'python-3.13.16-embed-amd64.zip'
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:
        with urllib.request.urlopen(URL,timeout=60) as response:content=response.read()
        if hashlib.sha256(content).hexdigest()!=SHA256:raise ValueError('官方Python压缩包SHA256不符')
        archive.write_bytes(content)
    runtime=ROOT/'runtime/python';runtime.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            target=(runtime/member.filename).resolve()
            if runtime.resolve() not in target.parents:raise ValueError('压缩包路径越界')
        z.extractall(runtime)
    (runtime/'python313._pth').write_text('python313.zip\n.\n../../brainstorm\n../../tools\n',encoding='utf-8')
    (ROOT/'runtime/SOURCE.json').write_text(json.dumps({'name':'CPython embedded Windows x64','version':'3.13.16','url':URL,'sha256':SHA256,'release':'https://www.python.org/downloads/release/python-31316/'},indent=2)+'\n',encoding='utf-8')
    print('Prepared bundled CPython 3.13.16 x64; SHA256 verified.')

if __name__=='__main__':main()
