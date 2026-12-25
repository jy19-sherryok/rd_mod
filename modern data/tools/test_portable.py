"""真实ZIP解压后，使用随包Python和CMD启动；不依赖项目或系统Python。"""
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import urllib.request
import zipfile
from package_brainstorm import ROOT,package

def request(url,path,body=None,token=None):
    payload=None if body is None else json.dumps(body,ensure_ascii=False).encode('utf-8')
    headers={'Content-Type':'application/json','Origin':url}
    if token:headers['X-Brainstorm-Token']=token
    with urllib.request.urlopen(urllib.request.Request(url+path,data=payload,headers=headers),timeout=20) as response:return json.load(response)

def main():
    archive=package();original=hashlib.sha256((ROOT/'data/brainstorm_0550.json').read_bytes()).hexdigest()
    test_root=ROOT/'.local/portable-tests';test_root.mkdir(parents=True,exist_ok=True)
    result={}
    with tempfile.TemporaryDirectory(prefix='解压 含空格 ',dir=test_root) as temp:
        destination=Path(temp)
        assert ROOT in destination.resolve().parents
        with zipfile.ZipFile(archive) as z:z.extractall(destination)
        folder=destination/'modern data'
        assert sorted(p.name for p in (folder/'data').iterdir())==['brainstorm_0550.json']
        assert not (folder/'tools').exists()
        assert not (folder.parent/'development').exists() and not (folder/'.local').exists()
        manifest=json.loads((folder/'PACKAGE_MANIFEST.json').read_text(encoding='utf-8'))
        for relative,digest in manifest['files'].items():assert hashlib.sha256((folder/relative).read_bytes()).hexdigest()==digest
        env=os.environ.copy();env.update(PATH=str(Path(os.environ['SystemRoot'])/'System32'),PYTHONHOME='X:/missing-python',PYTHONPATH='X:/missing-python')
        interpreter=folder/'runtime/python/python.exe'
        assert subprocess.check_output([str(interpreter),'-c','import sys; print(sys.flags.isolated)'],env=env,text=True).strip()=='1'
        # 占用首选端口，确认新副本换端口而非打开另一个目录。
        blocker=socket.socket();blocker.bind(('127.0.0.1',0));blocker.listen();preferred=blocker.getsockname()[1]
        if preferred>65500:raise RuntimeError('临时端口过高，请重跑测试')
        state=None
        try:
            command=[os.environ['COMSPEC'],'/d','/c','Brainstorm.cmd','--no-browser','--port',str(preferred)]
            with ThreadPoolExecutor(max_workers=2) as pool:
                launches=list(pool.map(lambda _:subprocess.run(command,cwd=folder,env=env,capture_output=True,timeout=25),range(2)))
            assert all(run.returncode==0 for run in launches),[(run.stdout,run.stderr) for run in launches]
            assert launches[0].stdout==launches[1].stdout
            state=json.loads((folder/'.local/server.json').read_text(encoding='utf-8'));assert state['port']!=preferred
            url=f"http://127.0.0.1:{state['port']}"
            health=request(url,'/api/health');assert health['instance']==state['instance']
            boot=request(url,'/api/bootstrap');assert boot['report']['valid'] and len(boot['document']['units'])==1227
            assert boot['document']['sync']['version']=='0.55.0-ground'
            cards=[l for u in boot['document']['units'] for l in u['loadouts'] if l.get('unit')]
            assert len(cards)==574 and sum(bool(l['protection']) for l in cards)==30
            assert request(url,'/api/validate',{'document':boot['document']},boot['token'])['valid']
            refreshed=request(url,'/api/refresh-reference',{'document':boot['document']},boot['token'])
            assert refreshed['reference_mode']=='bundled' and len(refreshed['mechanisms'])==14
            modified=copy.deepcopy(boot['document']);modified['units'][0]['fields']['fuel']+=1
            assert health['spawn_altitude'] and any(s['key']=='spawn_altitude_m' for s in boot['schema']['unit'])
            aircraft=next(u for u in modified['units'] if u['id']=='CHI_036285714f')
            cruise=aircraft['fields']['altitude_m']
            aircraft['fields']['spawn_altitude_m']=1100
            saved=request(url,'/api/save',{'document':modified,'revision':boot['revision']},boot['token'])
            assert saved['report']['valid']
            for expected in (1100,0,None):
                refreshed=request(url,'/api/bootstrap')
                plane=next(u for u in refreshed['document']['units'] if u['id']==aircraft['id'])
                assert plane['fields']['spawn_altitude_m']==expected and plane['fields']['altitude_m']==cruise
                if expected is not None:
                    plane['fields']['spawn_altitude_m']=0 if expected else None
                    request(url,'/api/save',{'document':refreshed['document'],'revision':refreshed['revision']},refreshed['token'])
            assert json.loads((folder/'data/brainstorm_0550.json').read_text(encoding='utf-8'))['units'][0]['fields']['fuel']==modified['units'][0]['fields']['fuel']
            again=subprocess.run(command,cwd=folder,env=env,capture_output=True,timeout=10)
            assert again.returncode==0 and json.loads((folder/'.local/server.json').read_text())['pid']==state['pid']
            previous=state['pid']
            restart=subprocess.run(command+['--restart'],cwd=folder,env=env,capture_output=True,timeout=25)
            assert restart.returncode==0,(restart.stdout,restart.stderr)
            state=json.loads((folder/'.local/server.json').read_text())
            assert state['pid']!=previous and state['port']!=preferred
            fresh=request(restart.stdout.decode().strip(),'/api/health')
            assert fresh['pid']==state['pid'] and fresh['instance']==state['instance']
            result={'passed':True,'platform':'Windows x64','runtime':'bundled CPython 3.13.16','system_python_in_path':False,'project_or_game_required':False,
                    'checks':['ZIP manifest','Chinese and space path','bundled CMD launch','concurrent launch','occupied port fallback','folder identity','1227 units bootstrap','574 game cards','30 protection profiles','validation','offline reference refresh','save to extracted copy','silent reuse','service restart'],
                    'archive_manifest_verified':True}
        finally:
            blocker.close()
            receipt=folder/'.local/server.json'
            if receipt.is_file():
                state=json.loads(receipt.read_text(encoding='utf-8'))
            if state:
                # PID来自刚启动的临时副本，并在终止前再次核验所在目录身份。
                expected=hashlib.sha256(str(folder.resolve()).casefold().encode('utf-8')).hexdigest()[:20]
                assert state['instance']==expected
                active=request(f"http://127.0.0.1:{state['port']}",'/api/health')
                assert active['instance']==expected and active['pid']==state['pid']
                subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(state['pid']),'/F'],capture_output=True,check=True)
    assert hashlib.sha256((ROOT/'data/brainstorm_0550.json').read_bytes()).hexdigest()==original
    (ROOT/'PORTABLE_VALIDATION.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('PASS: ZIP解压、无系统Python启动、中文/空格目录、端口冲突、离线参考、编辑保存、重复启动；原草案未改。')

if __name__=='__main__':main()
