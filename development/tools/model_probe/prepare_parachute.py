"""Blender 4.5. Prepare the user's Parachute.rar FBX as a removable cosmetic."""
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import bpy
import bmesh

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as scene
from model_sources import PARACHUTE

root=Path(__file__).resolve().parents[3]
scene.OUT=root/'development/build/modeling/toolkit-workspace/imports/wz8'
source=root/'development/build/airdrop-036/source'
with ZipFile(PARACHUTE) as archive:
    archive.extract('source/Parachute.rar',source.parent)
subprocess.run(['tar','-xf','Parachute.rar','parachute.fbx','paracaidas4.PNG'],cwd=source,check=True)
atlas=scene.OUT/'ZCHUTE_paint.png'
shutil.copyfile(source/'paracaidas4.PNG',atlas)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source/'parachute.fbx'))
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.01
obj,=sc.objects
mesh=obj.data
assert len(mesh.uv_layers)==1 and len(mesh.vertices)==90
mesh.transform(obj.matrix_world)
obj.matrix_world.identity()
bottom=min(v.co.z for v in mesh.vertices)
for v in mesh.vertices:
    v.co.z-=bottom
    v.co*=2.15
    v.co.z+=.7
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.materials.clear()
mat=bpy.data.materials.new('Parachute')
mat.use_nodes=True
image=bpy.data.images.load(str(atlas))
texture=mat.node_tree.nodes.new('ShaderNodeTexImage')
texture.image=image
mat.node_tree.links.new(texture.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
mesh.materials.append(mat)
obj.name=mesh.name='Chassis_geometry'
base=bpy.data.objects.new('Chassis',None)
sc.collection.objects.link(base)
obj.parent=base
# A rigid second weighted node keeps Toolkit's two-node skeleton.
hub=bpy.data.objects.new('Harness',None)
sc.collection.objects.link(hub)
hub.parent=base
hub.location=(0,0,.7)
bpy.ops.mesh.primitive_cube_add(size=.1)
part=bpy.context.object
part.name='Harness_geometry'
part.parent=hub
part.data.materials.append(mat)
scene.publish('ZCHUTE',mesh,obj,image,atlas)
