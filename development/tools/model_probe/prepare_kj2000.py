"""Build a static, textured KJ-2000 FBX from the locally downloaded CadNav 3DS.

No moving control surfaces. Raw assets remain outside version control.
Run using Blender --background --python this_file.
"""
import bpy,bmesh,json,struct,hashlib,math
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.io_utils import axis_conversion

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'development/build/awacs/source/cadnav.com_model/Models_E0505A079/KJ-2000.3DS'
OUT=ROOT/'development/build/modeling/toolkit-workspace/imports/kj2000'
OUT.mkdir(parents=True,exist_ok=True)
data=SOURCE.read_bytes();parts=[]
def parse(start,end,obj=None):
    while start+6<=end:
        tag,size=struct.unpack_from('<HI',data,start);p=start+6;stop=start+size
        assert size>=6 and stop<=end
        if tag in (0x4d4d,0x3d3d,0x4100):parse(p,stop,obj)
        elif tag==0x4000:
            name_end=data.index(0,p);obj={};parts.append(obj);parse(name_end+1,stop,obj)
        elif tag in (0x4110,0x4120):
            n=struct.unpack_from('<H',data,p)[0];fmt='3f' if tag==0x4110 else '4H';stride=struct.calcsize(fmt)
            obj['v' if tag==0x4110 else 'f']=[struct.unpack_from('<'+fmt,data,p+2+i*stride) for i in range(n)]
        start=stop
parse(0,len(data))
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
vs=[v for p in parts for v in p.get('v',[])];lo=Vector([min(v[i] for v in vs) for i in range(3)]);hi=Vector([max(v[i] for v in vs) for i in range(3)])
# The 3DS vertices are already in world coordinates. Its matrix is a pivot,
# not an additional world transform. Nose +Y becomes game +X, Z stays up.
# Native large aircraft use a compressed display scale. Keep this transport
# larger than the 0.3323-unit J-7 donor without clipping the native hangar.
scale=.55/(hi.y-lo.y)
center=(lo+hi)/2
belly=min(v[2] for p in parts[:3] for v in p.get('v',[]))
lift=-.006-(belly-center.z)*scale
chassis=bpy.data.objects.new('Chassis',None);bpy.context.collection.objects.link(chassis)
def material(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True
    im=bpy.data.images.new(name,64,64,alpha=False);im.pixels[:]=list((*color,1))*4096
    im.filepath_raw=str(OUT/(name+'.png'));im.file_format='PNG';im.save();im.pack()
    n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=im;m.node_tree.links.new(n.outputs['Color'],m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    m.diffuse_color=(*color,1);return m
paint=material('kj2000_airframe',(.65,.68,.70));dark=material('kj2000_radome',(.12,.15,.17))
for i,p in enumerate(parts):
    # Keep the native aircraft's independent Landing Gear subdepiction; the
    # source's loose wheel/strut parts must not be baked into the flying body.
    if i>=3:continue
    if not p.get('v') or not p.get('f'):continue
    vertices=[((v[1]-center.y)*scale,-(v[0]-center.x)*scale,(v[2]-center.z)*scale+lift) for v in p['v']]
    mesh=bpy.data.meshes.new('KJ2000_'+str(i));mesh.from_pydata(vertices,[],[f[:3] for f in p['f']]);mesh.update()
    ob=bpy.data.objects.new('Chassis_geometry_'+str(i),mesh);bpy.context.collection.objects.link(ob);ob.parent=chassis
    mesh.materials.append(paint);mesh.materials.append(dark)
    uv=mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        # Dark antenna disc and cockpit windows, retaining the source geometry.
        z=sum(mesh.vertices[k].co.z for k in poly.vertices)/len(poly.vertices)
        poly.material_index=int(z>(hi.z-center.z-8)*scale+lift)
        poly.use_smooth=True
        for k in poly.loop_indices:
            v=mesh.vertices[mesh.loops[k].vertex_index].co;uv.data[k].uv=(v.x,v.y)
# CadNav's forward fuselage doors are open holes on both sides. Locate their
# rounded boundary loops on a welded analysis copy, then cap only those loops.
# Do not recalculate the source airframe normals or fill engine/gear openings.
caps=[]
for ob in [o for o in bpy.data.objects if o.type=='MESH']:
    bm=bmesh.new();bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
    remaining={e for e in bm.edges if e.is_boundary}
    while remaining:
        todo=[remaining.pop()];group=set(todo)
        while todo:
            for v in todo.pop().verts:
                for e in v.link_edges:
                    if e in remaining:remaining.remove(e);group.add(e);todo.append(e)
        verts={v for e in group for v in e.verts}
        lo_d=[min(v.co[i] for v in verts) for i in range(3)]
        hi_d=[max(v.co[i] for v in verts) for i in range(3)]
        if not (len(group)==21 and .173<lo_d[0]<.174 and .186<hi_d[0]<.187
                and .013<lo_d[2]<.014 and .037<hi_d[2]<.038):continue
        first=next(iter(verts));ordered=[first];previous=None;current=first
        while True:
            neighbours=[e.other_vert(current) for e in current.link_edges if e in group]
            assert len(neighbours)==2
            following=next(v for v in neighbours if v!=previous)
            if following==first:break
            ordered.append(following);previous,current=current,following
        assert len(ordered)==21
        coords=[v.co.copy() for v in ordered]
        normal=sum((coords[i].cross(coords[(i+1)%len(coords)]) for i in range(len(coords))),Vector())
        if normal.y*sum(v.y for v in coords)<0:coords.reverse()
        caps.append(coords)
    bm.free()
assert len(caps)==2, f'Expected exactly two forward door openings, found {len(caps)}'
for i,coords in enumerate(caps):
    mesh=bpy.data.meshes.new(f'Closed_door_{i}')
    mesh.from_pydata(coords,[],[list(range(len(coords)))]);mesh.update();mesh.materials.append(paint)
    for face in mesh.polygons:face.use_smooth=True
    ob=bpy.data.objects.new(f'Closed_door_{i}',mesh);bpy.context.collection.objects.link(ob);ob.parent=chassis
    mesh.uv_layers.new(name='UVMap')
# One rigid mesh and one atlas keeps the import's file/mesh table bijective.
bpy.ops.object.select_all(action='DESELECT')
meshes=[o for o in bpy.data.objects if o.type=='MESH']
for ob in meshes:ob.select_set(True)
bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join()
body=bpy.context.object;body.name='Chassis_geometry'
atlas=bpy.data.images.new('kj2000_atlas',128,64,alpha=False)
atlas.pixels[:]=[c for y in range(64) for x in range(128) for c in ((.65,.68,.70,1) if x<64 else (.12,.15,.17,1))]
atlas.filepath_raw=str(OUT/'kj2000_atlas.png');atlas.file_format='PNG';atlas.save();atlas.pack()
paint.node_tree.nodes.get('Image Texture').image=atlas
for face in body.data.polygons:
    is_dark=body.data.materials[face.material_index]==dark
    for li in face.loop_indices:body.data.uv_layers.active.data[li].uv=(.75 if is_dark else .25,.5)
    face.material_index=0
body.data.materials.clear();body.data.materials.append(paint)
# Toolkit's aircraft importer requires an explicit rigid weapon installation
# node even for an unarmed airframe. The tiny enclosed block has no gameplay
# weapon and no visible/moving control surface.
def anchor(name,parent,location=(0,0,0)):
    ob=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(ob);ob.parent=parent;ob.location=location;return ob
pitch=anchor('Axe_Canon_01',anchor('Tourelle_01',chassis))
gun=anchor('Canon_01',pitch)
bpy.ops.mesh.primitive_cube_add(size=.0001)
block=bpy.context.object;block.name='Canon_01_geometry';block.parent=gun;block.data.materials.append(paint)
anchor('Cockpit',chassis,(.3,0,.025))
# Four nozzle centres measured from the source engine boundary loops.
exhausts=[(.06768,-.07361,.02956),(.06768,.07361,.02956),
          (.04202,-.12414,.02714),(.04202,.12414,.02714)]
for i,point in enumerate(exhausts):
    anchor('Fx_Reacteur'+(f'_{i+1:02}' if i else ''),chassis,point)
anchor('Fx_Tourelle1_Tir_01',gun)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'kj2000.blend'))
objects=[o for o in bpy.data.objects if o.type in {'MESH','EMPTY'}]
to_fbx=axis_conversion(to_forward='-Z',to_up='Y').to_4x4()
worlds={o:o.matrix_world.copy() for o in objects}
for o in objects:
    o.location*=100
    if o.type=='MESH':o.data.transform(Matrix.Scale(100,4))
bpy.context.view_layer.update()
worlds={o:o.matrix_world.copy() for o in objects}
def depth(o):return 0 if o.parent is None else 1+depth(o.parent)
for o in sorted(objects,key=depth):
    if o.type=='MESH':o.data.transform(to_fbx)
    o.matrix_world=worlds[o]@to_fbx.inverted()
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(OUT/'kj2000.fbx'),object_types={'MESH','EMPTY'},apply_unit_scale=True,axis_forward='-Z',axis_up='Y',path_mode='COPY',embed_textures=True,bake_anim=False,add_leaf_bones=False)
(OUT/'source.json').write_text(json.dumps({'source':'https://www.cadnav.com/3d-models/model-46530.html','source_sha256':hashlib.sha256(data).hexdigest(),'static_airframe':True,'pilot':False,'closed_forward_doors':len(caps),'scale':scale,'bounds_source':[list(lo),list(hi)],'polygons':sum(len(p.get('f',[])) for p in parts)},indent=2))
# Inspectable three-quarter preview, separate from the exported model.
bpy.ops.wm.open_mainfile(filepath=str(OUT/'kj2000.blend'));scene=bpy.context.scene
bpy.ops.object.camera_add(location=(1.7,-1.9,1.3));camera=bpy.context.object;camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.type='ORTHO';camera.data.ortho_scale=1.65;scene.camera=camera
bpy.ops.object.light_add(type='AREA',location=(1,-1,2));bpy.context.object.data.energy=180;bpy.context.object.data.shape='DISK';bpy.context.object.data.size=3
scene.world.color=(.18,.18,.18);scene.render.engine='CYCLES';scene.cycles.samples=24;scene.render.resolution_x=1000;scene.render.resolution_y=720;scene.render.resolution_percentage=100;scene.render.filepath=str(OUT/'preview.png');bpy.ops.render.render(write_still=True)
