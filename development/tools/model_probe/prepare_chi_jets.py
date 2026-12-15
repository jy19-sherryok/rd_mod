"""Blender 4.5 background build. See CHI_CARDS.md for source credits and install steps."""
import hashlib
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_liveries import library, texcoords
from prepare_showroom import aircraft_texture

BASE = Path(__file__).resolve().parents[2]/'build'
WORK = BASE/'modeling/toolkit-workspace'
SOURCES = {
    'J35': ('motionmistry-j35-hrd4588', 'e8f84a1660607af8fde8b662bc96047563f7f1a5735cccef8f44a752b8f066d4'),
    'SU35': ('Su35_FlankerE_andertan', '5001281c96e54fd740cccb838cbc473ac497cf15a7cc5d9cb566797e5dae079d'),
    'J15': ('motionmistry-j15-42manako', '05c10be1ff36b4994b8a94b9be14941d013563e6004fbf220078d12c8072097c'),
    'J10': ('J10_andertan', '3677072388d86c9fd9731d0b83357b5a6d70b841f7eaeb0127632782ade3c4c7'),
}


def clean(model, body):
    # The GLBs contain disconnected wheel and strut parts in a single object.
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.transform(Matrix.Scale(bpy.context.scene.unit_settings.scale_length,4))
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.001 if model in ('J35','J15') else .00001)
    unseen = set(bm.verts)
    removed = []
    while unseen:
        group = [unseen.pop()]
        for v in group:
            for edge in v.link_edges:
                w = edge.other_vert(v)
                if w in unseen:
                    unseen.remove(w)
                    group.append(w)
        bottom = min(v.co.z for v in group)
        top = max(v.co.z for v in group)
        if ((model=='J35' and bottom<6.42) or
                (model=='J15' and bottom<44 and top<110) or
                (model=='J10' and bottom<-.109 and top<-.078)):
            removed.extend(group)
    print('AIRFRAME', model, 'removed vertices', len(removed))
    bmesh.ops.delete(bm, geom=removed, context='VERTS')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    if model in ('J35','J15'):
        bm.transform(Matrix.Rotation(1.57079632679 if model=='J35' else -1.57079632679, 4, 'Z'))
    low = Vector(min(v.co[i] for v in bm.verts) for i in range(3))
    high = Vector(max(v.co[i] for v in bm.verts) for i in range(3))
    scale = .3323/(high.x-low.x)
    shift = Vector(((high.x+low.x)/2,(high.y+low.y)/2,low.z+.0066/scale))
    for v in bm.verts:
        v.co = (v.co-shift)*scale
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(body.data)
    bm.free()
    if len(body.data.polygons)>32000:
        dec = body.modifiers.new('LOD0', 'DECIMATE')
        dec.ratio = 31000/len(body.data.polygons)
        bpy.ops.object.modifier_apply(modifier=dec.name)
    body.data.update()


def paint(model, body, material, row):
    mesh = body.data
    source = [m.name.lower() if m else '' for m in mesh.materials]
    for layer in list(mesh.uv_layers):
        mesh.uv_layers.remove(layer)
    uv = mesh.uv_layers.new(name='UVMap').data
    for f in mesh.polygons:
        x,y,z = f.center
        shade = source[f.material_index] if source else ''
        fixed = None
        if 'glass' in shade or 'canopy' in shade or (model=='J35' and .04<x<.095 and z>.021):
            fixed = (.88,.45)
        elif 'dark' in shade or 'engine' in shade or (x<-.104 and abs(y)<.031):
            fixed = (.37,.45)
        elif x>.122:
            fixed = (.62,.45)
        axis = max(range(3),key=lambda i:abs(f.normal[i]))
        for i in f.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            uv[i].uv = fixed or (.5+2.83*p[1 if axis==0 else 0],.747+1.85*p[1 if axis==2 else 2])
    mesh.materials.clear()
    mesh.materials.append(material)
    # Project raised markings onto the actual upper skin. Leave no free-floating labels.
    bpy.context.view_layer.update()
    for sign in (-1,1):
        for x in (-.069,-.057,-.08,-.046):
            y = sign*body.dimensions.y*.285
            verts = []
            for dx,dy in ((-.006,-.006),(.006,-.006),(.006,.006),(-.006,.006)):
                hit, p, _, _ = body.ray_cast((x+dx,y+dy,.25),(0,0,-1))
                if hit:
                    verts.append(p+Vector((0,0,.00025)))
            if len(verts)!=4 or max(v.z for v in verts)-min(v.z for v in verts)>.003:
                continue
            bm = bmesh.new()
            bm.from_mesh(mesh)
            face = bm.faces.new([bm.verts.new(p) for p in verts])
            layer = bm.loops.layers.uv.active
            for loop, point in zip(face.loops,texcoords(row['insignia'],row['country'])):
                loop[layer].uv = point
            bm.to_mesh(mesh)
            bm.free()
            break


def build(model):
    stem, digest = SOURCES[model]
    path, = (BASE/'chi-models').glob('*/'+stem+'.glb')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    row, _ = library(model)
    out = WORK/'imports/chi-jets'
    out.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    atlas = aircraft_texture(out,model)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = .01
    def anchor(name, parent=None, pos=(0,0,0)):
        obj = bpy.data.objects.new(name,None)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        obj.location = pos
        return obj
    chassis = anchor('Chassis')
    gun = anchor('Canon_01',anchor('Axe_Canon_01',anchor('Tourelle_01',chassis)))
    anchor('Fx_Tourelle1_Tir_01',gun,(.055,0,.01))
    anchor('Fx_Tourelle2_Tir_01',chassis)
    anchor('Cockpit',chassis,(.08,0,.032))
    anchor('Fx_Reacteur',chassis,(-.14,0 if model=='J10' else -.013,.012))
    if model!='J10':
        anchor('Fx_Reacteur_02',chassis,(-.14,.013,.012))
    anchor('Fx_Leurre',chassis,(-.11,0,.005))
    for side,suffix in ((1,'G'),(-1,'D')):
        anchor('Fx_Vortex_'+suffix,chassis,(-.05,side*.092,.01))
        anchor('Fx_Stress_0'+str(1 if side==1 else 2),chassis,(0,side*.024,.018))
    for group,count in ((1,2),(2,4)):
        for index in range(count):
            anchor(f'AA_{group}_{index+1}',chassis,(.03-.03*group,(-1)**index*(.02+.016*(index//2)),0))
    bpy.ops.mesh.primitive_cube_add(size=.0001)
    block = bpy.context.object
    block.name = 'Canon_01_geometry'
    block.parent = gun
    original = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.ops.object.select_all(action='DESELECT')
    objects = [o for o in bpy.data.objects if o not in original and o.type=='MESH']
    for o in objects:
        o.select_set(True)
    body = bpy.context.view_layer.objects.active = objects[0]
    if len(objects)>1:
        bpy.ops.object.join()
    world = body.matrix_world.copy()
    body.parent = None
    body.matrix_world = world
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    for o in list(bpy.data.objects):
        if o not in original and o!=body:
            bpy.data.objects.remove(o,do_unlink=True)
    clean(model,body)
    body.data.name = 'Chassis_geometry'
    mat = bpy.data.materials.new('CHI_'+model)
    mat.use_nodes = True
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(str(atlas))
    mat.node_tree.links.new(node.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    paint(model,body,mat,row)
    body.name = 'Chassis_geometry'
    body.parent = chassis
    body.location.z = -chassis.location.z
    for o in bpy.data.objects:
        if o.type=='MESH' and o!=body:
            o.data.materials.clear()
            o.data.materials.append(mat)
    bpy.context.view_layer.update()
    print('AIRFRAME',model,body.dimensions,len(body.data.polygons),flush=True)
    assert body.dimensions.x>.32 and body.dimensions.y>.16 and body.dimensions.z<.13
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(model+'.blend')))
    # Match prepare_j20's FBX node convention. Only bridge FBX embeds the atlas.
    for o in bpy.data.objects:
        o.location *= 100.
        if o.type=='MESH':
            o.data.transform(Matrix.Scale(100.,4))
    bpy.context.view_layer.update()
    axis = axis_conversion(to_forward='-Z',to_up='Y').to_4x4()
    worlds = {o:o.matrix_world.copy() @ axis.inverted() for o in bpy.data.objects}
    def depth(o):
        return 0 if o.parent is None else 1+depth(o.parent)
    for o in sorted(worlds,key=depth):
        if o.type=='MESH':
            o.data.transform(axis)
        o.matrix_world = worlds[o]
    bpy.context.view_layer.update()
    (out/'bridge').mkdir(exist_ok=True)
    for bridge in (False,True):
        destination=(out/'bridge' if bridge else out)/(model+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(destination),object_types={'MESH','EMPTY'},
                                 axis_forward='-Z',axis_up='Y',apply_unit_scale=True,add_leaf_bones=False,
                                 bake_anim=False,use_custom_props=True,path_mode='COPY' if bridge else 'RELATIVE',
                                 embed_textures=bridge)


for key in SOURCES:
    build(key)
