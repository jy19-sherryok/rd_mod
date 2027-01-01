"""Assemble the closed 3MF airframe in Chassis coordinates, excluding print supports."""
from pathlib import Path
import sys
import hashlib
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
SOURCE = CHI / "GJ-11.3mf"
OUT = ROOT/'development/build/gj11'
OUT.mkdir(exist_ok=True, parents=True)
SCALE = .158


def assembled():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()=='c416a72f4c308066b4574bed00f5215f5705ec7a9524007323a46b579c54c72b'
    with ZipFile(SOURCE) as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
        assembly=root.find(".//{*}object[@id='59']/{*}components")
        transforms={int(p.get('objectid')):np.fromstring(p.get('transform'),sep=' ').reshape(4,3)
                    for p in assembly}
        # 48 is a print helper. 49-53 close the underside, 54-55 join the wings.
        parts=z.read('3D/Objects/object_23.model').split(b'<object id="')[1:]
    for block in parts:
        key=int(block.split(b'"',1)[0])
        if key not in range(49,59):
            continue
        v=np.array(re.findall(rb'<vertex x="(.*?)" y="(.*?)" z="(.*?)"',block),dtype=float)
        tri=np.array(re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',block),dtype=int)
        t=transforms[key]
        v=v@t[:3]+t[3]
        v=v[:,[2,0,1]]*[SCALE,-SCALE,-SCALE]
        assert np.isfinite(v).all() and tri.min()>=0 and tri.max()<len(v)
        mesh=bpy.data.meshes.new('Part'+str(key))
        mesh.from_pydata(v.tolist(),[],tri.tolist())
        if mesh.validate(verbose=False):
            print('REPAIRED',key,len(tri)-len(mesh.polygons),'invalid faces',flush=True)
        mesh.update()
        bm=bmesh.new()
        bm.from_mesh(mesh)
        print('PART', key,len(tri),'open',sum(not e.is_manifold for e in bm.edges),
              'volume',round(bm.calc_volume(signed=True),4),flush=True)
        bm.free()
        obj=bpy.data.objects.new(mesh.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        yield obj


def repair(body):
    # Plug the stand socket before extracting a single exterior shell.
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.40,depth=1.26,location=(.48,0,-.52))
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    bpy.ops.object.join()
    body.data.remesh_voxel_size=.024
    body.data.use_remesh_preserve_volume=True
    bpy.ops.object.voxel_remesh()
    # Keep only the connected outer skin. The printable shell contains
    # enclosed gaps and alignment sockets between the components.
    bm=bmesh.new()
    bm.from_mesh(body.data)
    todo=[max(bm.verts,key=lambda v:v.co.x)]
    while todo:
        v=todo.pop()
        if v.tag:
            continue
        v.tag=True
        todo.extend(e.other_vert(v) for e in v.link_edges if not e.other_vert(v).tag)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.tag],context='VERTS')
    bm.to_mesh(body.data)
    bm.free()
    for kind,value in [('SMOOTH',5),('DECIMATE',18000)]:
        mod=body.modifiers.new(kind,kind)
        if kind=='SMOOTH':
            mod.factor=.65
            mod.iterations=value
        else:
            mod.ratio=value/sum(len(p.vertices)-2 for p in body.data.polygons)
            mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bm=bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    print('SKIN',len(bm.faces),'bad edges',sum(not e.is_manifold for e in bm.edges),
          'volume',bm.calc_volume(signed=True),'size',body.dimensions[:],flush=True)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>145 and body.dimensions.y>23
    for face in bm.faces:
        face.smooth=True
    for edge in bm.edges:
        edge.smooth=edge.calc_face_angle()<.55
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()


def preview(prefix):
    sc=bpy.context.scene
    cam=bpy.data.cameras.new('Preview')
    obj=bpy.data.objects.new('Camera',cam)
    sc.collection.objects.link(obj)
    sc.camera=obj
    cam.type='ORTHO'
    sc.render.engine='BLENDER_WORKBENCH'
    shade=sc.display.shading
    shade.color_type='MATERIAL'
    shade.studio_light='paint.sl'
    shade.show_cavity=True
    shade.cavity_type='BOTH'
    sc.world=bpy.data.worlds.new('Paper')
    sc.world.color=(.48,.54,.58)
    shade.background_type='WORLD'
    sc.render.resolution_percentage=100
    for label,pos,width,height,size in [('front',(25,-31,21),960,630,31),
                                      ('side',(0,-40,0),960,280,25),
                                      ('top',(0,0,40),720,660,28),
                                      ('bottom',(0,0,-40),720,660,28)]:
        if label in ('top','bottom'):
            obj.location=pos
            obj.rotation_euler=(0,0,-1.57079633) if label=='top' else (3.14159265,0,1.57079633)
        else:
            obj.location=pos
            obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
        cam.ortho_scale=size
        sc.render.resolution_x,sc.render.resolution_y=width,height
        sc.render.filepath=str(OUT/(prefix+'-'+label+'.png'))
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(obj,do_unlink=True)


if __name__=='__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts=list(assembled())
    assert len(parts)==10
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active=parts[-3]
    bpy.ops.object.join()
    body=bpy.context.object
    body.name='GJ11'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'assembly.blend'))
    repair(body)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'shell.blend'))
    preview('shell')
