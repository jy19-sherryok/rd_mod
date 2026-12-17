"""Shared Blender geometry and export helpers for the ground fleet."""
from pathlib import Path
from math import pi, cos, sin
import bpy
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_liveries import library, texcoords
import bmesh
from mathutils import Vector
from bpy_extras.io_utils import axis_conversion

key = sys.argv[sys.argv.index('--')+1]
OUT = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace/imports/chi-ground'/key
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
livery, texture_path = library(key)
woodland_hd = '--woodland-hd' in sys.argv
if woodland_hd:
    assert livery['scheme'] == 'woodland'
    texture_path = texture_path.with_name('woodland_hd.png')
    livery = dict(livery, scheme='woodland_hd')
source_paint = '--source-paint' in sys.argv
if source_paint:
    texture_path = Path(__file__).resolve().parents[2]/'build/modeling/type100'/(key+'.png')
    livery = dict(livery,scheme=key)
image = bpy.data.images.load(str(texture_path))
paint = bpy.data.materials.new('RD_'+livery['country']+'_'+livery['scheme'])
paint.use_nodes = True
tex = paint.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = image
paint.node_tree.links.new(tex.outputs['Color'], paint.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])


def pivot(name, pos, parent=None):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = Vector(pos) - (parent.matrix_world.translation if parent else Vector())
    bpy.context.view_layer.update()
    return obj


verts, faces, inks = [], [], []


def loft(rings, ink, top=None):
    start = len(verts)
    n = len(rings[0])
    for ring in rings:
        verts.extend(ring)
    faces.append(tuple(range(start, start+n))[::-1])
    inks.append(ink)
    for j in range(len(rings)-1):
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a,b,b+n,a+n))
            inks.append(ink)
        start += n
    faces.append(tuple(range(start, start+n)))
    inks.append(ink if top is None else top)


def plate(x,y,z,l,w,h,c,b=.0,taper=0,top=None):
    def ring(a,d,k):
        return [(x+i,y+j,k) for i,j in
                ([(a,-d),(a,d),(-a,d),(-a,-d)] if not b else
                 [(a,-d+b),(a,d-b),(a-b,d),(-a+b,d),(-a,d-b),
                  (-a,-d+b),(-a+b,-d),(a-b,-d)])]
    loft([ring(l/2,w/2,z-h/2),ring(l/2-taper,w/2-taper,z+h/2)],c,top)


def disk(x,y,z,r,length,axis,c,n=12):
    def ring(a):
        points = []
        for i in range(n):
            p = [a,r*cos(2*pi*i/n),r*sin(2*pi*i/n)]
            points.append(Vector((x,y,z))+Vector(p[-axis:]+p[:-axis]))
        return points
    loft([ring(-length/2),ring(length/2)],c)


def marking(s,x,y,z,width,height,key):
    start = len(verts)
    verts.extend((x-s*i*width/2,s*y,z+j*height/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)])
    faces.append(tuple(range(start,start+4)))
    inks.append(key)


def bind(parent):
    name = parent.name+'_geometry'
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([Vector(v)-parent.matrix_world.translation for v in verts], [], faces)
    mesh.update()
    uv = mesh.uv_layers.new()
    for f, c in zip(mesh.polygons, inks):
        for i, idx in enumerate(f.loop_indices):
            angle = 2*pi*i/len(f.vertices)
            if isinstance(c,str):
                uv.data[idx].uv = texcoords(c,livery['country'])[i]
            elif (source_paint and c in (0,1,2,9,14,15)) or (not source_paint and c in (0,14,15) and (woodland_hd or f.area > .17)):
                x,y,z = verts[mesh.loops[idx].vertex_index]
                a = max(range(3),key=lambda axis: abs(f.normal[axis]))
                u,v = ((y,z-4.5),(x,z-4.5),(x,y))[a]
                uv.data[idx].uv = (.5+u/28,.75+v/25) if source_paint else (.5+u/30,.75+v/32)
            else:
                uv.data[idx].uv = ((c%4+.5+.31*cos(angle))/4,0.5-(c//4+.5+.31*sin(angle))*192/2048)
    mesh.materials.append(paint)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = parent
    verts.clear()
    faces.clear()
    inks.clear()


def sidewall(y, width, outline, c):
    loft([[(x, y+d, z) for x,z in outline] for d in (-width/2,width/2)], c)


def rod(start, end, r, c, n=8):
    a, b = Vector(start), Vector(end)
    unit = (b-a).normalized()
    u = unit.orthogonal().normalized()*r
    v = unit.cross(u)
    loft([[p+u*cos(i*2*pi/n)+v*sin(i*2*pi/n) for i in range(n)] for p in (a,b)],c)


def rail(pts, r=.038, c=1):
    for a,b in zip(pts,pts[1:]):
        rod(a,b,r,c)


def cover(x,y,z,l,w):
    plate(x,y,z,l,w,.044,3,.078)
    plate(x,y,z+.036,l-.058,w-.058,.051,0,.077)
    for s in [-1,1]:
        disk(x+s*l*.31,y+w*.46,z+.104,.051,.24,0,6,10)
    rail([(x-.17,y-.21*w,z+.045),(x-.17,y-.21*w,z+.15),
          (x+.17,y-.21*w,z+.15),(x+.17,y-.21*w,z+.045)])


def tire(x,y,z,side,rad):
    def section(d,r):
        return [(x+r*rad*cos(i*pi/24),y+d*rad*side,z+r*rad*sin(i*pi/24)) for i in range(48)]
    loft([section(d,r) for d,r in [(-.33,.77),(-.30,.89),(-.22,.956),(.22,.956),(.30,.89),(.33,.77)]],4)
    # staggered zigzag tread blocks, separate shoulders and sidewall bead
    for i in range(34):
        for k in [-1,1]:
            a=(i+.17*k)*pi/17
            def block(r):
                return [(x+r*rad*cos(a+b),y+rad*k*v,z+r*rad*sin(a+b))
                        for b,v in [(-.075,.008),(.042,.008),(.135,.245),(.018,.245)]]
            loft([block(.909),block(1)],5 if i%6==2 else 4)
    for d,r,c in ((.324,.794,4),(.341,.718,5),(.354,.693,4),(.37,.57,6),(.39,.546,3),
                  (.407,.485,1),(.415,.429,14),(.43,.25,3),(.465,.203,6),(.50,.16,1)):
        disk(x,y+d*rad*side,z,r*rad,.048*rad,1,c,36)
    for j in range(10):
        a=pi*j/5
        disk(x+rad*.389*cos(a),y+.443*rad*side,z+rad*.389*sin(a),.054*rad,.014*rad,1,4,8)
        disk(x+rad*.288*cos(a+.314),y+.453*rad*side,z+rad*.288*sin(a+.314),.038*rad,.054*rad,1,6,6)


def export(front,roof):
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            # The only open islands are flat side numbers and insignia. Blender
            # cannot infer their outside from enclosed volume.
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for f in bm.faces:
                if all(e.is_boundary for e in f.edges) and f.normal.y*f.calc_center_median().y<0:
                    f.normal_flip()
            bm.to_mesh(obj.data)
            bm.free()

    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.01
    triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                    for face in obj.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'cargo.blend'))
    image.filepath = bpy.path.relpath(str(texture_path))
    bpy.ops.wm.save_mainfile()

    to_fbx = axis_conversion(to_forward='-Z', to_up='Y').to_4x4()
    to_blender = to_fbx.inverted()
    bpy.context.view_layer.update()
    objects = list(bpy.data.objects)
    worlds = {obj: obj.matrix_world.copy() for obj in objects}
    rebased = {obj: world @ to_blender for obj, world in worlds.items()}


    def depth(obj):
        return 0 if obj.parent is None else 1 + depth(obj.parent)


    for obj in sorted(objects, key=depth):
        if obj.type == 'MESH':
            obj.data.transform(to_fbx)
        obj.matrix_world = rebased[obj]
    bpy.context.view_layer.update()
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(use_selection=True, filepath=str(OUT / 'cargo.fbx'), object_types={'MESH', 'EMPTY'},
                             axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                             add_leaf_bones=False, bake_anim=False, path_mode='RELATIVE', embed_textures=False)
    # Toolkit 0.13.6 drops unembedded textures during whole-unit import.
    # Keep the master files external and embed only in the disposable bridge.
    if '--bridge' in sys.argv:
        bridge = OUT/'bridge'
        bridge.mkdir(exist_ok=True)
        bpy.ops.export_scene.fbx(use_selection=True, filepath=str(bridge/'cargo.fbx'),
                                 object_types={'MESH','EMPTY'}, axis_forward='-Z', axis_up='Y',
                                 apply_unit_scale=True, add_leaf_bones=False, bake_anim=False,
                                 path_mode='COPY', embed_textures=True)
    print('EXPORTED', triangles, 'triangles')


    camera = bpy.data.cameras.new('Preview')
    obj = bpy.data.objects.new('Preview',camera)
    scene.collection.objects.link(obj)
    scene.camera = obj
    camera.type = 'ORTHO'
    camera.ortho_scale = max(20,2.49*front)
    obj.location = (21,-37,19)
    obj.rotation_euler = (Vector((0,0,roof*.5))-obj.location).to_track_quat('-Z','Y').to_euler()
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.color_type = 'TEXTURE'
    scene.display.shading.studio_light = 'paint.sl'
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.render.resolution_x, scene.render.resolution_y = 1360, 970
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.filepath = str(OUT/'preview.png')
    bpy.ops.render.render(write_still=True)
    obj.location = (-28,35,18)
    obj.rotation_euler = (Vector((0,0,roof*.5))-obj.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath = str(OUT/'rear.png')
    bpy.ops.render.render(write_still=True)
