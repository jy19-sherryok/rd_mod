"""Round-trip models in an isolated Toolkit workspace mod before reloading production WSD."""
from strait_mesh import *
from weapon_targets.strait import UNIFORMS
import flight_import as importer, batch46_import as bridge,shutil,time,subprocess
from toolkit_client import Client
source=importer.mod
mod=source.parent/'strait_work'
def stage():
    bridge.KEYS=names(SIZES)+['BU'+s+x for s in UNIFORMS for x in 'AB']
    bridge.stage('fa52c0de')
def wait():
    c=Client()
    for _ in range(600):
        s=c.call('gui_status')['structuredContent']
        if not any(s.get(i) for i in ('busy','workspace_opening','model_loading','queued_operations','model_import_pending')):return
        time.sleep(1)
    raise RuntimeError("Toolkit busy")
def select(name):
    wait()
    bridge.gui("mod_select",name=name);time.sleep(1.2);wait()
    assert Client().call("gui_context")["structuredContent"]["active_mod"]==name
def paths(p,k):
    return [p/f'source/units/XJU9_{k}_CHI.unit.wsd',p/f'assets/meshes/xju9_{k.lower()}_chi.fbx']
def run(keys):
    wait()
    mod.mkdir(exist_ok=True)
    info=json.loads((source/'wrd_mod.json').read_bytes())
    (mod/'wrd_mod.json').write_text(json.dumps(dict(info,name=mod.name,description='Local FBX staging')))
    shutil.copyfile(source/'.overlay_captured',mod/'.overlay_captured')
    for k in keys:
        for a,b in zip(paths(source,k),paths(mod,k)):
            b.parent.mkdir(parents=True,exist_ok=True)
            if not b.exists():shutil.copy2(a,b)
    bridge.gui("mods_refresh");time.sleep(1);wait()
    if Client().call("gui_context")["structuredContent"]["active_mod"]==mod.name:
        bridge.gui("workspace_open");time.sleep(1.7);wait()
    select(mod.name)
    importer.mod=mod
    importer.run(keys)
    for k in keys:
        for a,b in zip(paths(mod,k),paths(source,k)):shutil.copy2(a,b)
        subprocess.run([sys.executable,Path(__file__).with_name("strip_pilots.py"),paths(source,k)[0]],check=True)
if __name__=='__main__':
    if sys.argv[1]=='stage':stage()
    elif sys.argv[1]=='repack':
        select(source.name)
        bridge.gui("mod_repack",name=source.name)
        time.sleep(2);wait()
    elif sys.argv[1]=='inf':
        for key in ['BU'+s+x for s in UNIFORMS for x in 'AB']:
            w,f=paths(source,key)
            assert b'WrdMaterialSpec' in f.read_bytes() and (ART/(key+'_paint.png')).read_bytes() in f.read_bytes()
            subprocess.run([sys.executable,Path(__file__).with_name("strip_pilots.py"),w],check=True)
    else:run(names(sys.argv[1:]))
