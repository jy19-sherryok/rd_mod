"""Build a private, planar two-sided paint atlas and a matte Blender study for the GJ-11."""
from pathlib import Path
import sys
from math import cos,sin,pi
import numpy as np
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare_gj11 import OUT
from prepare_wz8 import mapped


def panel(x,y,top,rng):
    # x points to the nose. Fold only the paint layout, never the mesh.
    w=np.abs(y)
    tone=83+1.4*np.cos(1.67*w+.26*x)+1.1*np.sin(.56*x-.16*w)
    tone+=rng.normal(0,1.25,tone.shape)
    def stripe(t,limit,delta,width=.014):
        tone[(np.abs(t)<width)&limit]+=delta
    def line(x1,y1,x2,y2,width=.014,delta=-15):
        dx,dy=x2-x1,y2-y1
        t=np.clip(((x-x1)*dx+(w-y1)*dy)/(dx*dx+dy*dy),0,1)
        tone[(x-x1-t*dx)**2+(w-y1-t*dy)**2<width**2]+=delta
    lead=x+1.41*w
    edge=x+.542*w
    tone[lead>9.26]+=5
    tone[lead>9.70]+=4
    stripe(lead-9.26,w>1.74,-10)
    stripe(lead-8.94,(w>2.4)&(w<11.25),-4,.011)
    tone[(edge<-1.14)&(w>4.45)&(w<10.3)]-=8
    stripe(edge+1.14,(w>4.45)&(w<10.3),-26,.023)
    for z in (4.47,7.93,10.27):
        stripe(w-z,edge<-1.15,-23,.022)
    stripe(w-4.38,(edge>-1.1)&(lead<9.24),-7)
    stripe(w-2.26,(x>-5.35)&(lead<9.26),-5)
    stripe(w-1.28,(x<-1.76)&(x>-7.77),-18)
    stripe(x+1.68+.14*np.abs(((w+.09)*3.1)%1-.5),w<1.28,-20)
    stripe(x-3.51,(w<2.24)&(w>.41),-6)
    stripe(x+.78,(w<2.23)&(w>1.33),-9)
    if top:
        # Two narrow hollow bars and an outlined star, parallel to each elevon.
        a=.427
        u=(w-6.26)*cos(a)-(x+2.74)*sin(a)
        v=(x+2.74)*cos(a)+(w-6.26)*sin(a)
        bar=np.maximum(abs(abs(u)-.91)-.51,abs(v)-.127)
        tone[abs(bar)<.027]+=51
        def star(radius):
            inside=np.zeros_like(tone,dtype=bool)
            points=[(sin(i*pi/5)*radius*t,cos(i*pi/5)*radius*t)
                    for i,t in enumerate([1,.397]*5)]
            for (x0,y0),(x1,y1) in zip(points,points[1:]+points[:1]):
                if abs(y1-y0)>1e-6:
                    inside^=((v>y0)!=(v>y1))&(u<(x1-x0)*(v-y0)/(y1-y0)+x0)
            return inside
        tone[star(.575)&~star(.425)]+=56
        # Pale paired angle marks frame the intake. Keep the recess charcoal.
        tone[x>7.21+.38*w]-=12
        stripe(x-7.21-.38*w,w<1.47,-9)
        tone[(x>7.12+.88*w)&(x<8.38-.44*w)&(w<.79)]-=44
        line(7.88,1.12,6.94,1.37,.044,62)
        line(6.94,1.37,7.32,.61,.044,62)
        tone[(x< -7.98+1.45*w)&(w<1.29)&(x> -8.96+.55*w)]-=37
        tone[(x< -1.76)&(w<1.26)]-=5
        for z in [.85,1.47,2.92,3.32]:
            line(z,.77,z-.14,.77,.018,16)
        for x0,y0 in [(1.4,2.04),(-2.7,3.65),(4.21,1.43)]:
            stripe(np.hypot(x-x0,w-y0)-.105,True,-20,.019)
        for z in (1.7,3.95,6.45,8.87):
            line(9.24-1.41*z,z,8.42-1.41*z,z+.04,.013,-12)
    else:
        tone+=4
        for center,half,front,rear in [(1.68,.58,2.82,-4.18),(3.13,.58,.47,-2.49),(0,.57,7.59,4.62)]:
            stripe(abs(w-center)-half,(x>rear)&(x<front),-19,.017)
            for p in [front,rear]:
                stripe(x-p+.28*(abs((w*2.6)%1-.5)-.25),abs(w-center)<half,-17,.017)
    return tone


def finish(obj,seed=135,path=OUT/'GJ11_matte.png'):
    size=2048
    tex=bpy.data.images.new('GJ11_matte',size,size*2,alpha=False)
    pixels=np.ones((2*size,size,4),dtype='f')
    rng=np.random.default_rng(seed)
    for j in range(0,2*size,128):
        y=(.5-(np.arange(size,dtype='f')+.5)/size)*25.2
        x=(((np.arange(j,j+128,dtype='f')+.5)%size)/size-.5)*21.4
        grey=panel(x[:,None],y[None,:],j>=size,rng)
        pixels[j:j+128,:,:3]=(grey[:,:,None]+[-5.,1.,8.])/255
    tex.pixels.foreach_set(pixels.ravel())
    tex.filepath_raw=str(path)
    tex.file_format='PNG'
    tex.save()
    bpy.data.images.remove(tex)
    tex=bpy.data.images.load(str(path))
    m=bpy.data.materials.new('CHI_GJ11_matte')
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.86
    p.inputs['Metallic'].default_value=.015
    p.inputs['Specular IOR Level'].default_value=.24
    node=m.node_tree.nodes.new('ShaderNodeTexImage')
    node.location=(-360,320)
    node.image=tex
    m.node_tree.links.new(node.outputs['Color'],p.inputs['Base Color'])
    obj.data.materials.clear()
    obj.data.materials.append(m)
    for layer in list(obj.data.uv_layers):
        obj.data.uv_layers.remove(layer)
    uv=obj.data.uv_layers.new()
    assert uv.active_render
    for f in obj.data.polygons:
        shift=.75 if f.normal.z>=0 else .25
        coords=[(.5-obj.data.vertices[i].co.y/25.2,shift+obj.data.vertices[i].co.x/42.8) for i in f.vertices]
        for j,co in zip(f.loop_indices,mapped(coords),strict=True):
            uv.data[j].uv=co
    tex.filepath='//'+path.name


def studio():
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('Cloud')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.58,.63,.74,1)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.45
    for name,pos,energy,size,color in [('Softbox',(9,-11,25),7100,14,(1,.94,.88)),
                                      ('Rim',(-15,6,11),5000,9,(.79,.88,1)),
                                      ('Bounce',(8,14,7),2600,15,(.84,.9,1))]:
        data=bpy.data.lights.new(name,'AREA')
        data.energy=energy
        data.size=size
        data.color=color
        light=bpy.data.objects.new(name,data)
        sc.collection.objects.link(light)
        light.location=pos
        light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=500,location=(0,0,-3.45))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Studio floor')
    mat.diffuse_color=(.415,.455,.50,1)
    ground.data.materials.append(mat)
    cam=bpy.data.cameras.new('Camera')
    obj=bpy.data.objects.new('Camera',cam)
    sc.collection.objects.link(obj)
    sc.camera=obj
    cam.type='ORTHO'
    sc.render.engine='CYCLES'
    sc.cycles.samples=5
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=2
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.resolution_percentage=100
    for label,pos,target,width,height,size in [
            ('front',(27,19,27),(-2.65,0,0),1400,920,29.5),
            ('top',(0,0,50),(0,0,0),1240,1080,26.7),
            ('side',(0,-38,2),(0,0,-.2),1300,350,23)]:
        obj.location=pos
        obj.rotation_euler=(0,0,-pi/2) if label=='top' else (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
        cam.ortho_scale=size
        sc.render.resolution_x,sc.render.resolution_y=width,height
        sc.render.filepath=str(OUT/('GJ11-'+label+'.png'))
        bpy.ops.render.render(write_still=True)


def export_game():
    import prepare_showroom as scene
    scene.floor=-2.38
    def gear():
        front=scene.floor+.313
        rear=scene.floor+.457
        for side in (-1,1):
            scene.tire(5.68,.155*side,front,.313,.208)
            scene.link((5.85,.064*side,-.95),(5.68,.036*side,front),.057)
            scene.tire(-2.03,side*3.12,rear,.457,.384)
            foot=(-2.03,side*2.86,rear)
            scene.tube(foot,(-2.03,side*3.12,rear),.096,6)
            scene.link((-1.81,side*2.67,-.73),foot,.102)
            scene.link((-2.85,side*2.73,-.78),(-1.99,side*2.82,rear+.24),.054)
        scene.link((5.06,0,-1.01),(5.78,0,front+.4),.061)
    for key,seed in [('GJ11AT',135),('GJ11LB',136)]:
        bpy.ops.wm.open_mainfile(filepath=str(OUT/'shell.blend'))
        obj=bpy.context.object
        texture=scene.OUT/(key+'_paint.png')
        finish(obj,seed,texture)
        uv=obj.data.uv_layers.active.data
        scene.v.extend(tuple(v.co) for v in obj.data.vertices)
        for f in obj.data.polygons:
            scene.face(f.vertices,tuple(tuple(uv[i].uv) for i in f.loop_indices))
        # Both showroom props sit on the same plane as the three tyres.
        # Mesh origins differ. Compiled minimum Z is -35.921 and -60.559.
        z=scene.floor+(.35921 if key=='GJ11AT' else .60559)
        # The importer drops custom empty names, but retains native AA anchors.
        # Neither card owns a MissileCarriage controller.
        displays=[('AA_1_1',(3.8,7.4,z)),('AA_1_2',(3.8,-7.4,z))]
        scene.export(key,lambda:None,(-8.1,0,-7.6,11.9),stations=(),texture=texture,
                     displays=displays,smooth_angle=.55)
        if '--body-only' not in sys.argv:
            scene.export('LG'+key,gear,axle=(5.68,0,scene.floor+.313))


if __name__=='__main__' and '--export' in sys.argv:
    export_game()
elif __name__=='__main__':
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'shell.blend'))
    body=bpy.context.object
    finish(body)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'GJ11.blend'))
    studio()
