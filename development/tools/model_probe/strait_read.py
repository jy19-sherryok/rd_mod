"""Run in Blender background with --disable-autoexec. Extract per-corner source UVs."""
import bpy, sys, traceback, json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from strait_sources import OUT,WS
PRE={'TWHEAVY':'us_marines_us_marines','TWLIGHT':'atgm_dragon_scouts','NAS':'nasams_nasams'}

def read(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw=OUT/'raw'/key
    save=OUT/'in'/key
    save.mkdir(parents=True,exist_ok=True)
    files=[next((WS/'meshes_fbx').glob('*.'+PRE[key]+'.fbx'))] if key in PRE else [
        p for p in sorted(raw.glob('*')) if p.suffix.lower() in ['.stl','.obj','.blend','.fbx','.glb','.gltf'] and not (key=='RQ4' and p.suffix=='.fbx')]
    assert files,key
    for p in files:
        fn=str(p)
        match p.suffix.lower():
            case '.fbx':bpy.ops.import_scene.fbx(filepath=fn,use_image_search=False,use_anim=False)
            case '.glb'|'.gltf':bpy.ops.import_scene.gltf(filepath=fn)
            case '.blend':bpy.ops.wm.open_mainfile(filepath=fn,load_ui=False,use_scripts=False)
            case '.obj':bpy.ops.wm.obj_import(filepath=fn)
            case '.stl':bpy.ops.wm.stl_import(filepath=fn)
    bpy.context.view_layer.update()
    imgs={}
    for i,img in enumerate(bpy.data.images):
        if img.packed_file:
            data=bytes(img.packed_file.data)
            if data[:4]==b'\x89PNG':ext='.png'
            elif data[:2]==b'\xff\xd8':ext='.jpg'
            else:ext=Path(img.filepath).suffix.lower() or '.bin'
            loc=save/f'image{i}{ext}';loc.write_bytes(data)
            imgs[img.name]=loc.name
    mats={}
    geo=[];tex=[];obj=[];mat=[];labels=[];meta=[]
    deps=bpy.context.evaluated_depsgraph_get()
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH':continue
        o=ob.evaluated_get(deps)
        b=o.to_mesh()
        if not b.polygons:continue
        b.calc_loop_triangles()
        count=len(b.loop_triangles)
        v=np.empty((len(b.vertices),3),'f');b.vertices.foreach_get('co',v.ravel())
        mat4=np.array(o.matrix_world)
        v=(v@mat4[:3,:3].T+mat4[:3,3]).astype('f')
        ids=np.empty((count,3),'i');b.loop_triangles.foreach_get('vertices',ids.ravel())
        f=v[ids]
        if b.uv_layers.active:
            uv=np.empty((len(b.loops),2),'f')
            b.uv_layers.active.data.foreach_get('uv',uv.ravel())
            b.loop_triangles.foreach_get('loops',ids.ravel())
            t=uv[ids]
        else:t=np.zeros((count,3,2),'f')
        if np.linalg.det(mat4[:3,:3])<0:f=f[:,::-1];t=t[:,::-1]
        mids=[]
        for m in list(b.materials) or [None]:
            label=m.name if m else '_'
            if label not in mats:
                matches=[]
                if m and m.node_tree:
                    for node in m.node_tree.nodes:
                        if node.type=='TEX_IMAGE' and node.image:
                            im=node.image
                            matches.append([im.name,Path(im.filepath.replace('\\','/')).name,imgs.get(im.name),[l.to_socket.name for l in node.outputs[0].links]])
                mats[label]=len(mats)
                meta.append([label,matches, list(m.diffuse_color[:3]) if m else []])
            mids.append(mats[label])
        ii=np.empty(count,'i');b.loop_triangles.foreach_get('material_index',ii)
        geo.append(f);tex.append(t);mat.append(np.take(mids,ii,mode='clip'))
        obj.append(np.full(count,len(labels),'i'))
        labels.append([ob.name,count,np.round(v.min(0),5).tolist(),np.round(v.max(0),5).tolist(),ob.hide_render,ob.hide_get(),[v.name for v in ob.vertex_groups]])
        if key in ('TWHEAVY','TWLIGHT') and len(o.vertex_groups):
            weights=np.zeros((len(v),len(o.vertex_groups)),'f')
            for pt in b.vertices:
                for g in pt.groups:weights[pt.index,g.group]=g.weight
            idx=np.empty((count,3),'i');b.loop_triangles.foreach_get('vertices',idx.ravel())
            np.savez(save/('skin%d.npz'%(len(labels)-1)),weights=weights,faces=idx,verts=v)
        o.to_mesh_clear()
    g=np.concatenate(geo);t=np.concatenate(tex)
    np.savez(save/'data.npz',v=g,t=t,obj=np.concatenate(obj),mat=np.concatenate(mat))
    (save/'meta.json').write_text(json.dumps(dict(mats=meta,objects=labels),ensure_ascii=False),encoding='utf8')
    print('READ',key,len(g),len(labels),len(mats),np.ptp(g,(0,1)),flush=True)

if __name__=='__main__':
    for key in sys.argv[sys.argv.index('--')+1:]:
        try:read(key)
        except Exception:
            print('FAIL',key,flush=True);traceback.print_exc()
