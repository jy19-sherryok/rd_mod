"""Round-trip models in an isolated Toolkit workspace mod before reloading production WSD."""
from strait_mesh import *
from weapon_targets.strait import UNIFORMS
import flight_import as importer, batch46_import as bridge,shutil,time,subprocess
from toolkit_client import Client
source=importer.mod
mod=source.parent/'strait_work'
def stage():
    extra=[*NAVY,*ARMOR,*AIR,*PODS]
    bridge.KEYS=names(k for k in SIZES if k not in extra)+['BU'+s+x for s in UNIFORMS for x in 'AB']
    bridge.stage('fa52c0de')
    transport=['FMTV','PLS']
    bridge.KEYS=names(k for k in extra if k not in transport)
    bridge.stage('fa53c0de')
    bridge.KEYS=names(transport)
    bridge.stage('fa53ccde')
def wait():
    c=Client()
    for _ in range(600):
        s=c.call('gui_status')['structuredContent']
        if 'error' in s:
            if s['error'].get('data',{}).get('kind')=='deadline':
                time.sleep(2)
                continue
            raise RuntimeError(s['error'])
        if not any(s.get(i) for i in ('busy','workspace_opening','model_loading','queued_operations','model_import_pending')):return
        time.sleep(1)
    raise RuntimeError("Toolkit busy")
def confirm_repack():
    from fpv.deploy import GAME
    client=Client()
    status=client.call('gui_status')['structuredContent']
    pending=status.get('confirmation')
    if not pending or not pending.get('kind'):return
    def local(path):
        return Path(path.removeprefix('\\\\?\\')).resolve()
    if (pending['kind'],pending['operation'],pending['mod'])!=('cleanup','repack','wz8_chi') or [local(x) for x in pending['roots']]!=[(source/'.dist').resolve()] or local(pending['replaced_root'])!=(GAME/'mods/wz8_chi').resolve():
        raise RuntimeError(pending)
    result=client.call('gui_confirmation_respond',dict(kind='cleanup',accept=True,expected_revision=status['context_revision']))
    if result.get('isError'):raise RuntimeError(result)
    time.sleep(3)
def select(name):
    wait()
    if Client().call("gui_context")["structuredContent"].get("active_mod")!=name:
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
        time.sleep(2);confirm_repack();wait()
    elif sys.argv[1]=='inf':
        for key in ['BU'+s+x for s in UNIFORMS for x in 'AB']:
            w,f=paths(source,key)
            assert b'WrdMaterialSpec' in f.read_bytes() and (ART/(key+'_paint.png')).read_bytes() in f.read_bytes()
            subprocess.run([sys.executable,Path(__file__).with_name("strip_pilots.py"),w],check=True)
    else:run(names(sys.argv[1:]))
