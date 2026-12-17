"""Blender 4.5 static 071 hull and independently hinged stern gate."""
import sys
from pathlib import Path
import bpy,bmesh,numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as scene
scene.OUT=Path(__file__).resolve().parents[3]/'development/build/modeling/toolkit-workspace/imports/wz8'
scale=337.2578125*1.3/210.
hinge=(-101.2*scale,0,.36*scale)
for key in ('LPD071','GATE071'):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 sc=bpy.context.scene
 sc.unit_settings.system='METRIC'
 sc.unit_settings.scale_length=.01
 a=np.load(scene.OUT/(key+'.npy'))
 pos=(a[:,:,:3]+[.1,0,0])*scale
 if key=='GATE071':pos-=hinge
 mesh=bpy.data.meshes.new('Chassis_geometry')
 mesh.from_pydata(pos.reshape(-1,3).tolist(),[],np.arange(3*len(a)).reshape(-1,3).tolist())
 uv=mesh.uv_layers.new()
 uv.data.foreach_set('uv',a[:,:,3:].astype('f').ravel())
 bm=bmesh.new()
 bm.from_mesh(mesh)
 bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.004)
 bmesh.ops.dissolve_degenerate(bm,edges=bm.edges[:],dist=.00001)
 bm.to_mesh(mesh)
 bm.free()
 mesh.update()
 base=bpy.data.objects.new('Chassis',None)
 sc.collection.objects.link(base)
 obj=bpy.data.objects.new(mesh.name,mesh)
 sc.collection.objects.link(obj)
 obj.parent=base
 bpy.context.view_layer.objects.active=obj
 obj.select_set(True)
 if key=='LPD071':
  dec=obj.modifiers.new('LOD','DECIMATE')
  dec.ratio=min(1,15100/len(mesh.polygons))
  dec.use_collapse_triangulate=True
  bpy.ops.object.modifier_apply(modifier=dec.name)
  mesh=obj.data
 mat=bpy.data.materials.new(key)
 mat.use_nodes=True
 atlas=scene.OUT/(key+'_paint.png')
 image=bpy.data.images.load(str(atlas))
 tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
 tex.image=image
 mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
 mesh.materials.append(mat)
 sockets=[('SternGate',hinge),('HeliSpot',(-78*scale,0,11.26*scale))] if key=='LPD071' else [('Hinge',(0,0,0))]
 for name,point in sockets:
  node=bpy.data.objects.new(name,None)
  sc.collection.objects.link(node)
  node.parent=base
  node.location=point
  bpy.ops.mesh.primitive_cube_add(size=.02)
  part=bpy.context.object
  part.name=name+'_geometry'
  part.parent=node
  part.data.materials.append(mat)
 print('OUTPUT',key,len(mesh.vertices),hinge,sockets)
 scene.publish(key,mesh,obj,image,atlas)
if '--preview' in sys.argv:
 bpy.ops.wm.open_mainfile(filepath=str(scene.OUT/'LPD071.blend'))
 sc=bpy.context.scene
 cam=bpy.data.cameras.new('Preview')
 obj=bpy.data.objects.new('Preview',cam)
 sc.collection.objects.link(obj)
 sc.camera=obj
 cam.type='ORTHO'
 sc.render.engine='BLENDER_WORKBENCH'
 sc.display.shading.color_type='TEXTURE'
 sc.display.shading.studio_light='paint.sl'
 sc.display.shading.show_cavity=True
 sc.display.shading.cavity_type='BOTH'
 sc.render.resolution_percentage=100
 for name,xyz,look,w,h,s in [('ship',(340,-560,240),(0,0,18),1120,450,452),('stern',(-470,-87,51),(-205,0,11),680,420,119)]:
  obj.location=xyz
  obj.rotation_euler=(Vector(look)-obj.location).to_track_quat('-Z','Y').to_euler()
  cam.ortho_scale=s
  sc.render.resolution_x=w
  sc.render.resolution_y=h
  sc.render.filepath=str(scene.OUT/('071-'+name+'.png'))
  bpy.ops.render.render(write_still=True)
