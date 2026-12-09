import bpy
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
p=Path('development/build/modeling/toolkit-workspace/mods/ztz99a_chi/assets/meshes/xju9_ztq15_chi.fbx').resolve()
bpy.ops.import_scene.fbx(filepath=str(p))
for m in bpy.data.materials:
 if m.use_nodes:
  nodes=[n for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
  if nodes:m.node_tree.nodes.active=nodes[0]
pts=[o.matrix_world@v.co for o in bpy.data.objects if o.type=='MESH' for v in o.data.vertices]
lo=Vector([min(p[i] for p in pts) for i in range(3)]);hi=Vector([max(p[i] for p in pts) for i in range(3)]);center=(lo+hi)/2;span=max(hi-lo)
s=bpy.context.scene;s.render.engine='BLENDER_WORKBENCH';s.display.shading.light='STUDIO';s.display.shading.color_type='TEXTURE';s.display.shading.show_shadows=True;s.display.shading.show_cavity=True;s.display.shading.background_type='WORLD';s.world=bpy.data.worlds.new('World');s.world.color=(.12,.12,.12)
s.render.resolution_x=1100;s.render.resolution_y=750;s.render.resolution_percentage=100
cam=bpy.data.objects.new('InspectionCamera',bpy.data.cameras.new('InspectionCamera'));bpy.context.collection.objects.link(cam);cam.location=center+Vector((1.2,-1.7,.95)).normalized()*span*3;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=span*1.15;s.camera=cam;s.render.filepath=str(Path('development/build/modeling/refinement/ztq-atlas-preview.png').resolve());bpy.ops.render.render(write_still=True)
