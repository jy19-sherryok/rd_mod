"""Render the assembled models with separate stores for a read-only workshop preview."""
from pathlib import Path
import bpy
from mathutils import Vector

WORK=Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports'
OUT=WORK.parents[1]/'type100'


def render(key):
    drone=key=='ZFPV100'
    path=WORK/'wz8/ZFPV100.blend' if drone else WORK/'chi-ground'/key/'cargo.blend'
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new('Slate')
    scene.world.color=(.032,.043,.058)
    if key=='Z100FS':
        # Exercise the actual hierarchy without saving a rotated source.
        objects=bpy.data.objects
        station=objects['Tourelle_02']
        fixed=[objects['Canon_01_geometry']]+[objects[f'AA_1_{n}'] for n in range(1,5)]
        rotating=[objects['Tourelle_02_geometry'],objects['Canon_02_geometry'],objects['Fx_Tourelle2_Tir_01']]
        assert station.parent==objects['Tourelle_01'] and 'AA_1_5' not in objects
        start={o:o.matrix_world.copy() for o in fixed+rotating}
        station.rotation_euler.z+=1.57
        bpy.context.view_layer.update()
        assert all(o.matrix_world==start[o] for o in fixed)
        assert all(o.matrix_world!=start[o] for o in rotating)
        station.rotation_euler.z-=1.57
        bpy.context.view_layer.update()
        with bpy.data.libraries.load(str(WORK/'wz8/ZHJ10.blend'),link=False) as (src,dst):
            dst.meshes=src.meshes
        model=max(dst.meshes,key=lambda m:len(m.polygons))
        for index in range(1,5):
            obj=bpy.data.objects.new('Store'+str(index),model)
            scene.collection.objects.link(obj)
            obj.parent=bpy.data.objects['AA_1_'+str(index)]
    camera=bpy.data.cameras.new('Preview')
    view=bpy.data.objects.new('View',camera)
    scene.collection.objects.link(view)
    scene.camera=view
    camera.type='ORTHO'
    camera.ortho_scale=3.25 if drone else 23.8
    view.location=(21,-38,16) if not drone else (3,-4,3)
    target=Vector((0,0,0) if drone else ((1.4,0,3.7) if key=='Z100' else (0,0,3.9)))
    view.rotation_euler=(target-view.location).to_track_quat('-Z','Y').to_euler()
    scene.render.engine='BLENDER_WORKBENCH'
    scene.display.shading.color_type='TEXTURE'
    scene.display.shading.studio_light='paint.sl'
    scene.display.shading.show_cavity=True
    scene.display.shading.cavity_type='BOTH'
    scene.display.shading.background_type='WORLD'
    scene.render.resolution_x,scene.render.resolution_y=1440,900
    scene.render.resolution_percentage=100
    scene.render.filepath=str(OUT/(key+'-preview.png'))
    bpy.ops.render.render(write_still=True)
    if not drone:
        scene.render.resolution_x,scene.render.resolution_y=960,560
        for angle,pos in [('side',(0,-40,4)),('rear',(-30,26,22)),('front',(36,0,5)),('top',(0,0,45))]:
            camera.ortho_scale={'front':17,'rear':27}.get(angle,25.7)
            view.location=pos
            view.rotation_euler=(target-view.location).to_track_quat('-Z','Y').to_euler()
            if angle=='top':
                view.location=(target.x,0,45)
                view.rotation_euler=(0,0,0)
            scene.render.filepath=str(OUT/(key+'-'+angle+'.png'))
            bpy.ops.render.render(write_still=True)


for k in ('Z100','Z100FS','ZFPV100'):
    render(k)
