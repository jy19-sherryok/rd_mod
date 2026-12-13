"""Generate the original 625E game miniature and its rigid animation hierarchy in Blender."""
from pathlib import Path
from math import pi, cos, sin
import bpy
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_liveries import library, texcoords
import bmesh
from mathutils import Vector
from bpy_extras.io_utils import axis_conversion

OUT = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace/imports/c625'
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
livery, texture_path = library('C625E')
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
            elif c in (0,14,15) and f.area > .17:
                x,y,z = verts[mesh.loops[idx].vertex_index]
                a = max(range(3),key=lambda axis: abs(f.normal[axis]))
                u,v = ((y,z-4.5),(x,z-4.5),(x,y))[a]
                uv.data[idx].uv = (.5+u/21,.75+v/32)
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


base = pivot('Chassis',(0,0,0))
wheels = (6.38,2.59,-2.59,-6.38)
plate(0,0,2,15.4,5,2.02,3,.64)
sidewall(0,4.83,[(-8.94,2.36),(-8.94,5.04),(5.11,5.04),(8.5,4.14),
                 (8.5,2.66),(7.31,1.35),(-7.64,1.35)],14)
sidewall(0,6.86,[(-8.94,3.315),(-8.94,5.04),(5.11,5.04),(8.5,4.14),(8.5,3.315)],0)
plate(-1.83,0,5.04,14.24,7.23,.14,0,.16)
plate(8.55,0,2.73,1,7.47,.47,1,.13)
plate(8.93,0,3.55,.28,4.57,1.14,0,.1)
plate(9.1,0,3.56,.11,3.84,.99,4)
for i in range(11):
    plate(9.171,0,3.09+i*.094,.074,3.86,.037,6)
for y in (-1.88,-.92,0,.92,1.88):
    plate(9.21,y,3.56,.033,.046,1.05,1)
for i in range(3):
    plate(9.059,0,2.62+i*.11,.046,2.84,.053,3)
for i in range(16):
    y = -2.25+.30*i
    rod((7.96,y,1.38),(8.82,y,2.51),.069,6)
# Offset cab, framed windshield and sloping nose.
sidewall(1.32,3.65,[(4.71,5),(5.06,5.94),(6.49,5.94),(7.17,4.42)],0)
sidewall(1.32,3.71,[(5,5.16),(5.18,5.83),(6.4,5.83),(6.81,5.04)],7)
plate(5.72,1.32,5.94,1.77,3.86,.105,15,.12)
cover(5.67,1.44,6.01,1.36,1.83)
rod((5.88,3.03,5.95),(5.88,3.03,6.25),.05,3)
sidewall(1.32,3.38,[(6.52,5.8),(6.56,5.81),(6.94,4.96),(6.89,4.96)],7)
for y in [-.45,3.09]:
    rod((6.52,y,5.95),(7.03,y,4.78),.092,0)
for y in [.06,1.78]:
    rail([(6.56,y+.41,5.85),(6.75,y+.21,5.41),(6.77,y-.34,5.38)],.035,4)
    rod((6.77,y-.37,5.38),(6.77,y+1.03,5.38),.032,5)
for i in range(10):
    disk(6.62,-.28+i*.36,5.895,.037,.054,0,6,8)
cover(4.25,-1.64,5.14,1.74,2.42)
for s in [-1,1]:
    # Angular wheel arches cut into a continuous upper body.
    y = s*3.55
    outline = [(-8.97,5.1),(5.23,5.1),(8.84,4.14),(8.84,2.76)]
    for x in wheels:
        outline.extend([(x+1.91,2.42),(x+1.18,3.32),(x-1.18,3.32),(x-1.81,2.42)])
    outline.append((-8.97,2.42))
    sidewall(y,.36,outline,0)
    for x in wheels:
        sidewall(s*3.12,1.16,[(x-1.81,2.42),(x-1.18,3.32),(x+1.18,3.32),(x+1.91,2.42),
                             (x+1.8,2.42),(x+1.1,3.21),(x-1.1,3.21),(x-1.7,2.42)],3)
    plate(-8.21,s*3.26,1.95,.12,1.06,1.37,4)
    plate(-8.93,s*2.66,2.04,.78,2.58,.47,1,.06)
    plate(-9.07,s*2.67,2.78,.15,1.67,.61,3)
    for j in range(4):
        plate(-9.17,s*2.67,2.56+j*.145,.076,1.68,.05,6)
    plate(-9.02,s*2.67,3.97,.27,1.69,1.68,14,.08)
    for z in (3.62,4.35):
        disk(-9.2,s*2.67,z,.351,.097,0,4,24)
        disk(-9.28,s*2.67,z,.104,.087,0,6)
        for j in range(8):
            a=j*pi/4
            rod((-9.27,s*2.67,z),(-9.27,s*2.67+.34*cos(a),z+.34*sin(a)),.017,6)
    for j in range(10):
        plate(-9.31,s*2.67+.16*j-.72,3.97,.06,.034,1.59,1)
    # Off-white work lights and sculpted recesses.
    plate(8.64,s*2.81,3.59,.36,1.38,1.02,14,.12)
    plate(8.9,s*2.76,3.31,.12,1.13,.55,3)
    for j in [-1,1]:
        disk(9,s*2.78+j*.3,3.32,.215,.16,0,6,16)
        disk(9.09,s*2.78+j*.3,3.32,.169,.04,0,9 if j==s else 11,16)
    for z in (3.06,3.55):
        plate(9.13,s*2.77,z,.059,1.22,.051,1)
    plate(9.066,s*3.37,2.74,.05,.44,.12,9)
    rail([(8.62,s*3.38,4.12),(8.69,s*4.07,4.67),(8.69,s*4.07,5.26)],.046,5)
    plate(8.69,s*4.07,5.13,.17,.39,.75,1,.072)
    plate(8.597,s*4.07,5.13,.047,.31,.61,6)
    for x in (.03,4.47):
        low = 1.57 if x<1 else 2.32
        path=[(x-1.1,low+.22),(x-.81,low),(x+.56,low),(x+1.11,low+.68),
              (x+1.11,4.74),(x+.93,4.92),(x-.96,4.92),(x-1.1,4.76)]
        sidewall(s*3.74,.18,path,3)
        sidewall(s*3.84,.092,[(x+(a-x)*.94,3.5+(b-3.5)*.962) for a,b in path],0)
        for z in (low+.85,4.45):
            plate(x+.99,s*3.93,z,.32,.105,.18,14)
            disk(x+.98,s*4,z,.057,.24,2,6)
        rail([(x-.84,s*3.86,3.28),(x-.84,s*4,3.28),(x-.84,s*4,3.86),(x-.84,s*3.86,3.86)])
        plate(x-.55,s*3.94,3.85,.35,.09,.09,1)
    marking(s,4.47,3.895,4.08,.82,.78,livery['insignia'])
    number = livery['number']
    for i,ch in enumerate(number):
        marking(s,.03-s*(i-(len(number)-1)/2)*.384,3.895,4.23,.39,.501,ch)
    rail([(-.94,s*3.34,1.97),(-.94,s*3.87,1.17),(.86,s*3.87,1.17),(.86,s*3.34,1.97)],.074,6)
    for x in (-7.48,-5.54):
        plate(x,s*3.76,4.58,1.86,.19,.71,15,.045)
        plate(x,s*3.88,4.58,1.61,.1,.49,7)
        plate(x,s*3.94,4.75,1.53,.031,.052,6)
    for j in range(3):
        rail([(-8.41,s*3.75,3.53+j*.267),(-8.41,s*4,3.53+j*.267),
              (-6.6,s*4,3.53+j*.267),(-6.6,s*3.75,3.53+j*.267)],.045)
    plate(-3.09,s*3.74,4.11,1.24,.12,.88,1,.05)
    plate(-3.09,s*3.83,4.11,1.16,.08,.79,0)
    for x in (2.21,6.94):
        for z in (3.78,4.14):
            rail([(x-.26,s*3.71,z),(x-.26,s*3.88,z),(x+.26,s*3.88,z),(x+.26,s*3.71,z)])
    for x in (-7.76,-5.73):
        cover(x,1.59*s,5.11,1.74,2.84)
        for j in range(12):
            plate(x-.68+j*.12,1.59*s,5.22,.071,2.01,.067,3)
    for x in (-8.58,-4.62,3.05):
        rail([(x-.17,s*3.06,5.08),(x-.17,s*3.06,5.28),(x+.17,s*3.06,5.28),(x+.17,s*3.06,5.08)])
plate(-9.1,0,3.17,.38,3.09,3.66,1,.15)
plate(-9.32,0,3.17,.14,2.87,3.39,0,.09)
plate(-9.46,0,4.39,.16,1.33,.34,7)
for z in (2,3,4.15):
    disk(-9.42,1.42,z,.096,.52,2,6)
plate(-9.45,-.87,3.22,.18,.61,.118,1)
disk(-.88,0,5.24,3.44,.29,2,3,48)
disk(-.88,0,5.43,3.33,.15,2,1,48)
bind(base)
for side,sign in [('G',1),('D',-1)]:
    for i,x in enumerate(wheels,1):
        y,z = 3.04*sign,1.51
        elev = pivot('Roue_Elev_'+side+str(i),(x,y,z),base)
        wheel = pivot('Roue_'+side+str(i),(x,y,z),elev)
        rings = []
        for d,r in [(-.62,1.14),(-.57,1.34),(-.45,1.465),(.45,1.465),(.57,1.34),(.62,1.14)]:
            rings.append([(x+r*cos(a*pi/32),y+d,z+r*sin(a*pi/32)) for a in range(64)])
        loft(rings,4)
        for j in range(42):
            a = j*pi/21
            for s in (-1,1):
                def lug(depth):
                    return [(x+depth*cos(a+da),y+dy*s,z+depth*sin(a+da))
                            for da,dy in [(-.058,.01),(.044,.01),(.13,.48),(.03,.48)]]
                loft([lug(1.399),lug(1.519)],4)
        for dy,r,c in [(.606,1.24,4),(.628,1.115,5),(.65,1.06,4),(.667,.89,6),
                       (.687,.82,1),(.707,.739,15),(.748,.397,1),(.813,.31,6),(.858,.246,14)]:
            disk(x,y+dy*sign,z,r,.075,1,c,40)
        for j in range(10):
            dx,dz = cos(j*pi/5),sin(j*pi/5)
            disk(x+.54*dx,y+.77*sign,z+.54*dz,.099,.088,1,3)
            disk(x+.54*dx,y+.83*sign,z+.54*dz,.069,.077,1,6,6)
        bind(wheel)
head = pivot('Tourelle_01',(-.88,0,5.47),base)
plate(-1.21,0,6.09,7.24,5.84,1.22,14,.71,.1,0)
plate(-1.91,0,6.85,5.75,5.67,1.34,0,.54,.22,15)
for s in [-1,1]:
    sidewall(s*1.49,1.69,[(.46,6.32),(2.98,6.58),(2.98,6.98),(.46,7.52)],0)
    cover(-.71,1.42*s,7.55,1.67,1.46)
    for j in range(7):
        disk(-4.43+j*.62,s*2.66,7.29,.061,.13,2,6,8)
    for z in (5.97,6.45):
        for j in range(4):
            disk(-4.79,s*(1.42+j*.27),z,.117,.2,0,1)
    plate(-4.74,s*1.89,6.23,.16,1.45,1.09,14,.061)
    plate(-2.61,s*1.91,7.63,1.37,1.13,.21,1,.095)
    disk(-2.61,s*1.91,7.86,.5,.36,2,6,24)
    plate(-2.61,s*1.91,8.45,1.02,1.36,1.04,14,.18,.072,15)
    for j in (-1,1):
        disk(-2.61,s*1.91+.649*j,8.43,.268,.17,1,1,20)
    plate(-2.08,s*1.91,8.46,.08,1.12,.85,1)
    for dy,dz,r in [(-.21,-.053,.24),(.274,.12,.149),(.27,-.207,.079)]:
        disk(-2.01,s*1.91+dy,8.46+dz,r,.105,0,4,20)
        disk(-1.943,s*1.91+dy,8.46+dz,r*.76,.044,0,7,16)
        disk(-1.912,s*1.91+dy,8.46+dz,r*.37,.021,0,8,16)
    for j in range(3):
        plate(-2.61,s*1.91,7.78+.097*j,1.08,1.04,.052,3)
    for j in range(14):
        disk(-4.19+j*.425,s*2.92,5.66,.039,.064,1,6,8)
    disk(-1.09,s*2.91,6.75,.68,.63,1,1,24)
    rail([(-4.27,s*2.28,7.49),(-4.27,s*2.28,7.71),(-3.57,s*2.28,7.71),(-3.57,s*2.28,7.49)])
plate(-4,0,7.59,1.31,1.51,.19,1,.12)
plate(-3.95,0,8.35,1.16,1.19,1.61,14,.14,.24)
for s in (-1,1):
    rod((-3.19,s*.54,7.61),(-3.81,s*.49,9.12),.096,6)
disk(-3.92,0,9.17,.6,.21,2,1,24)
bind(head)
screen = pivot('radar',(-3.92,0,9.25),head)
plate(-3.92,0,10.46,.62,3.91,2.53,1,.09)
plate(-3.571,0,10.46,.118,3.79,2.39,6)
plate(-3.493,0,10.46,.041,3.59,2.18,5)
for j in range(9):
    plate(-3.92,-1.66+j*.416,11.82,.32,.28,.21,14,.025)
for s in [-1,1]:
    plate(-4.39,s*.92,10.46,.39,1.59,2.17,14,.09)
    for k in range(12):
        plate(-4.61,s*.92,9.52+.168*k,.084,1.31,.079,3)
    for j in range(4):
        plate(-4.68,s*(.33+.41*j),10.46,.082,.052,2.12,1)
    for j in range(8):
        disk(-3.463,s*1.846,9.46+.284*j,.034,.043,0,13,8)
bind(screen)
axis = pivot('Axe_Canon_01',(.59,0,6.83),head)
bar = pivot('Canon_01',(.59,0,6.83),axis)
disk(1.01,0,6.83,.88,1.64,1,0,32)
disk(2.24,0,6.83,.665,1.79,0,1,32)
for j in range(8):
    y,z = .59*cos(j*pi/4),6.83+.59*sin(j*pi/4)
    rod((2.91,y,z),(5.21,y*.668,6.83+(z-6.83)*.668),.075,6)
for j in range(6):
    y,z = .244*cos(j*pi/3),6.83+.244*sin(j*pi/3)
    disk(5.39,y,z,.103,4.76,0,5,16)
    disk(7.802,y,z,.082,.056,0,4,16)
for j,x in enumerate((2.99,3.21,3.72,4.19,4.81,5.16,5.74,6.71,7.58)):
    disk(x,0,6.83,max(.395,.681-.117*j*.45),.132 if j%2 else .18,0,1 if j<6 else 6,24)
bind(bar)
for i,y in enumerate((.17,-.17),1):
    pivot('Fx_Tourelle1_Tir_0'+str(i),(7.84,y,6.83),bar)
second = pivot('Tourelle_02',(-.88,0,5.47),base)
aux = pivot('Axe_Canon_02',(-1.09,0,6.75),second)
pods = pivot('Canon_02',(-1.09,0,6.75),aux)
for s in [-1,1]:
    plate(-.38,3.61*s,6.76,6.68,1.57,.24,1,.091)
    # Only the rack belongs to the exported vehicle. Preview rounds are
    # separate objects in the .blend and are excluded from the FBX.
    for j in (-1,1):
        plate(-.19,3.71*s+j*.51,6.76,6.55,.32,.35,14,.06)
        for x in (-2.72,-.46,1.57):
            plate(x,3.71*s,6.76,.205,2.03,.43,1,.05)
        plate(-.21,4.72*s,6.76+j*.154,6.71,.17,.14,0,.046)
        for i in range(8):
            disk(-3.19+.83*i,4.82*s,6.76+j*.154,.042,.085,1,6,8)
    marking(s,-.98,4.886,6.76,.61,.32,'bar')
bind(pods)
preview_rounds = []
for i in range(8):
    s = 1 if i%2==0 else -1
    y = s*(3.71 + (.52 if i%4<2 else -.52))
    z = 6.76 + (.62 if i<4 else -.62)
    socket = pivot(f'AA_1_{i+1}',(.08,y,z),pods)
    disk(0,y,z,.326,5.91,0,14,28)
    for x in (-2.65,-1.18,1.39,2.73):
        disk(x,y,z,.36,.107,0,1,24)
    disk(-3.04,y,z,.341,.26,0,6,24)
    disk(-3.18,y,z,.28,.09,0,3,24)
    loft([[(x,y+r*cos(a*pi/12),z+r*sin(a*pi/12)) for a in range(24)]
          for x,r in [(2.948,.327),(3.24,.25),(3.43,.09)]],6)
    bind(socket)
    preview_rounds.append(socket.children[0])

for i,s in enumerate((1,-1),1):
    pivot('Fx_Tourelle2_Tir_0'+str(i),(3.52,4.23*s,7.38),pods)
for key,pos in {'Moteur':(-8,2,4.4),'Incendie':(0,0,3.8),
                'Stress_01':(0,1,5),'Stress_02':(0,-1,5),
                'Fumee_Roue_D1':(-7,-3,.1),'Fumee_Roue_G1':(-7,3,.1)}.items():
    pivot('Fx_'+key,pos,base)

for obj in bpy.data.objects:
    if obj.type == 'MESH':
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()

scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.01
triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                for face in obj.data.polygons)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'c625.blend'))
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
    obj.select_set(obj not in preview_rounds)
bpy.ops.export_scene.fbx(use_selection=True, filepath=str(OUT / 'c625.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, path_mode='RELATIVE', embed_textures=False)
# Toolkit 0.13.6 drops unembedded textures during whole-unit import.
# Keep the master files external and embed only in the disposable bridge.
if '--bridge' in sys.argv:
    bridge = OUT/'bridge'
    bridge.mkdir(exist_ok=True)
    bpy.ops.export_scene.fbx(use_selection=True, filepath=str(bridge/'c625.fbx'),
                             object_types={'MESH','EMPTY'}, axis_forward='-Z', axis_up='Y',
                             apply_unit_scale=True, add_leaf_bones=False, bake_anim=False,
                             path_mode='COPY', embed_textures=True)
print('EXPORTED', triangles-sum(len(f.vertices)-2 for obj in preview_rounds for f in obj.data.polygons), 'triangles')


camera = bpy.data.cameras.new('Preview')
obj = bpy.data.objects.new('Preview',camera)
scene.collection.objects.link(obj)
scene.camera = obj
camera.type = 'ORTHO'
camera.ortho_scale = 27
obj.location = (21,-37,19)
obj.rotation_euler = (Vector((0,0,5.6))-obj.location).to_track_quat('-Z','Y').to_euler()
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
obj.rotation_euler = (Vector((0,0,5.6))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath = str(OUT/'rear.png')
bpy.ops.render.render(write_still=True)
