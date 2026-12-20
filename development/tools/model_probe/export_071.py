"""Blender 4.5 articulated 071 hull and independently hinged stern gate."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as scene
scene.OUT=Path(__file__).resolve().parents[3]/'development/build/modeling/toolkit-workspace/imports/wz8'
from batch46_export import build
build("LPD071")
build("GATE071")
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
