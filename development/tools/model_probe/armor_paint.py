"""Dedicated colour atlases for the armor refresh. Work in source UV space."""
from pathlib import Path
import json
import re
import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'development/build/modeling'
BASE=BUILD/'armor'
ART=BUILD/'toolkit-workspace/imports/wz8'
SOURCES=ROOT/'model resources/CHI'
TANKS=('ZBD04A','Z100FS','Z100','Z99A','Z99B')
PALETTES=[
    ['#65714a','#454e37','#313d31','#948a62','#828758'],
    ['#b4a780','#8f896a','#625e49','#ddd0ae','#77795a'],
    ['#b5a986','#979275','#646853','#d8cead','#858163'],
    ['#5a694b','#384434','#2e3430','#888966','#79704f'],
    ['#586847','#3c5243','#263635','#7d835d','#847651']]


def finish(a,rng,strength):
    a=np.array(a,dtype=np.float32)
    h,w=a.shape[:2]
    noise=rng.standard_normal((h,w),dtype='f')*2.5
    for u,v,amp in [(13,13,3),(55,16,2.6),(4,5,1.6),(2,41,1.8)]:
        n=rng.standard_normal((h//v,w//u),dtype='f')
        noise+=cv2.resize(n,(w,h),interpolation=cv2.INTER_CUBIC)*amp
    return Image.fromarray(np.clip(a+noise[:,:,None]*strength,5,250).astype('uint8'))


def save(key,img):
    img.save(ART/(key+'_paint.png'),compress_level=2)
    print(key,img.size,flush=True)


def tank(key):
    index=TANKS.index(key)
    rng=np.random.default_rng(index+901)
    sand=key in ('Z100','Z100FS')
    src=BUILD/'type100'/(key+'.png') if sand else ART.parent/'shared/CHI/woodland_hd.png'
    img=Image.open(src).convert('RGB').resize((2048,2048),Image.Resampling.LANCZOS)
    # Retain the swatch and marking coordinates used by vehicle_art.
    d=ImageDraw.Draw(img)
    colors=PALETTES[index]
    d.rectangle((0,0,2047,1023),fill=colors[0])
    for col,n in [(1,104),(4,62),(2,42),(3,51)]:
        for _ in range(n):
            x,y=rng.integers(-6,145),rng.integers(-5,74)
            for j in range(rng.integers(3,8)):
                w,h=rng.integers(1,7),rng.integers(1,5)
                if y<74:
                    d.rectangle((int(x*14),int(y*14),int((x+w)*14),min(int((y+h)*14),1023)),fill=colors[col])
                x+=rng.integers(-3,4)
                y+=rng.integers(0,3)
    if not sand:
        for n,c in enumerate(['#677154','#424d3c','#565f47','#343c36','#242321','#3e3e37','#56554c','#1b3440']):
            x,y=n%4*512,1024+n//4*192
            d.rectangle((x,y,x+511,y+191),fill=c)
    # Welds, bevel highlights, inspection covers and recessed fasteners.
    def joint(x,y,u,v):
        d.line((x,y+1,u,v+1),fill=(159,155,127) if sand else (111,121,91))
        d.line((x,y,u,v),fill=(83,78,62) if sand else (51,55,43))
        for a in np.arange(.03,.99,.10):
            i,j=round(x+a*(u-x))+3,round(y+a*(v-y))+3
            d.ellipse((i-1,j-1,i+1,j+1),fill=(56,57,46))
            d.point((i,j-1),fill=(150,149,125))
    for x in range(307,1790,146):
        for y in (358,543,693):
            joint(x,y,x+138,y)
            joint(x,y,x,y+67)
        for dx in [27,98]:
            d.rounded_rectangle((x+dx,553,x+dx+17,561),2,outline='#484739',width=2)
            d.line((x+dx+2,555,x+dx+15,555),fill='#aba58c')
    for x in (645,1372):
        for y in (392,619):
            d.rounded_rectangle((x,y,x+64,y+26),4,outline='#434536')
            for n in range(4):
                d.line((x+9,y+5+n*5,x+55,y+5+n*5),fill='#333630',width=2)
    for _ in range(3100):
        x,y=map(int,rng.integers([0,0],[2048,1021]))
        d.line((x,y,x+int(rng.integers(1,6)),y+1),fill=rng.choice(['#8d866b','#544e3e','#aaa187']))
    # A second region supplies weathered side armor, without wrapping the
    # vehicle number over the top deck. Never overlay a second mesh.
    if key.startswith('Z99'):
        strip=img.crop((335,458,1715,634)).resize((2048,192))
        img.paste(strip,(0,1600))
        d=ImageDraw.Draw(img)
        for x in range(62,2040,220):
            d.line((x,1602,x,1790),fill='#212b23',width=3)
            for y in (1621,1767):
                d.ellipse((x+9,y-3,x+15,y+3),fill='#343725',outline='#8f9377')
        # Use the mark library only for the existing stencils.
        from shared_liveries import texcoords
        marks=Image.open(src).convert('RGB')
        for n,c in enumerate(['star',*('716' if key=='Z99A' else '829')]):
            u,v=zip(*texcoords(c,'CHI'))
            box=(round(min(u)*marks.width),round((1-max(v))*marks.height),
                 round(max(u)*marks.width),round((1-min(v))*marks.height))
            a=np.array(marks.crop(box).resize((148 if not n else 39,59)))
            mask=(a.max(2)>170).astype('uint8')*255
            img.paste(Image.fromarray(a),(1296 if not n else 472+n*41,1661),Image.fromarray(mask))
    a=np.array(img,dtype='f')
    for y in range(1024,1792,192):
        a[y:y+192]*=(.78+.23*np.sin(np.linspace(0,np.pi,192)))[:,None,None]
    save(key,finish(a,rng,1.08))


def light_tank():
    import zipfile,io
    outer=zipfile.ZipFile(SOURCES/'ztq-15-armored-warfare.zip')
    archive=zipfile.ZipFile(io.BytesIO(outer.read('source/ZTQ-15.zip')))
    layout=json.loads((BASE/'tiles.json').read_bytes())
    mtl=archive.read('ZTQ-15.mtl').decode()
    out=Image.new('RGB',(4096,4096),'#b59b72')
    sand=np.array([[190,164,122],[145,119,83],[94,84,67],[224,205,167]])
    rng=np.random.default_rng(1500)
    for name,(tile,du,dv) in layout.items():
        rec=next(r for r in mtl.split('newmtl') if 'map_Kd textures/'+name in r)
        def load(field):
            path=re.search(field+r'\s+(\S+)',rec)[1]
            im=Image.open(io.BytesIO(archive.read(path))).convert('RGB')
            return np.asarray(im.resize((1008,1008),Image.Resampling.LANCZOS),dtype='f')
        diffuse=load('map_Kd')
        if 'glass' not in name:
            ao=load('map_ao').mean(2)/255
            nx,ny,nz=np.moveaxis(load('map_normal')-127.,2,0)
            base=diffuse.mean(2)
            detail=(nx*.24-ny*.32)+np.clip((ao-cv2.GaussianBlur(ao,(0,0),5))*65,-30,21)
            if tile in (4,9):
                rgb=np.array([66,63,54]) if tile==9 else np.array([142,121,91])
            else:
                patches=cv2.resize(rng.choice(4,(48,48),p=[.64,.16,.09,.11]).astype('uint8'),(1008,1008),interpolation=0)
                rgb=sand[patches]
            lum=np.clip(base/max(20,np.percentile(base,76)),.25,1.24)*(.32+.79*ao)
            diffuse=rgb*lum[:,:,None]+detail[:,:,None]
        t=finish(diffuse,rng,.83)
        t=Image.fromarray(np.tile(np.array(t),(int(dv),int(du),1))).resize((1008,1008),Image.Resampling.LANCZOS)
        out.paste(Image.fromarray(np.pad(np.asarray(t),((8,8),(8,8),(0,0)),mode='edge')),(tile%4*1024,tile//4*1024))
    # Free atlas tile 14 supplies the new fenders, their steel fittings and rubber.
    assert all(tile!=14 for tile,_,_ in layout.values())
    indices=rng.choice(4,(16,23),p=[.63,.19,.08,.10]).astype('uint8')
    panel=sand[cv2.resize(indices,(1024,1024),interpolation=cv2.INTER_NEAREST)]
    panel[768:848]=[133,111,78]
    panel[848:928]=[67,60,49]
    panel[928:]=[42,40,37]
    out.paste(finish(panel,rng,1.1),(2048,3072))
    save('Q15',out)

def aircraft(key):
    # Capture the first-pass GJ-11 sheet once per original export. WZ-8
    # is always read from the unmodified 512 x 256 source.
    gj=key!='WZ8'
    if gj:
        source=BASE/(key+'_primer.png')
        if not source.exists():
            source.write_bytes((ART/(key+'_paint.png')).read_bytes())
    else:
        source=SOURCES/'WZ-8/CN135_WZ-8wz-8_tex.png'
    im=Image.open(source).convert('RGB')
    if not gj:
        im=im.resize((2048,1024),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype='f')
    rng=np.random.default_rng({'WZ8':108,'GJ11AT':113,'GJ11LB':114}[key])
    a=a*1.10+([0,1,2] if key=='GJ11AT' else [5,4,0] if gj else [9,10,11])
    img=Image.fromarray(np.clip(a,5,245).astype('uint8'))
    d=ImageDraw.Draw(img,'RGBA')
    def seam(p,q,alpha=78,rivets=False):
        x,y=p
        u,v=q
        d.line((x,y+2,u,v+2),(208,214,210,alpha//3),2)
        d.line((*p,*q),(14,20,25,alpha),2)
        if rivets:
            for t in np.arange(0,1,18/max(1,np.hypot(u-x,v-y))):
                i,j=x+t*(u-x),y+t*(v-y)+5
                d.ellipse((i-1,j-1,i+1,j+1),(184,187,175,75))
    def hatch(x,y,w,h):
        d.rounded_rectangle((x,y,x+w,y+h),4,(38,41,42,37),(19,26,33,132),2)
        d.line((x+4,y+3,x+w-3,y+3),(164,172,169,86),1)
        for i in [x+5,x+w-5]:
            for j in [y+5,y+h-5]:
                d.ellipse((i-1,j-1,i+1,j+1),(201,203,198,129))
        d.line((x+9,y+10,x+18,y+10),(224,187,108,134),2)
    if gj:
        for y in [0,2048]:
            for s in [-1,1]:
                def at(x,w):
                    return (1024+s*w*2048/25.2,y+1024-x*2048/21.4)
                for edge in [8.25,6.84,4.77,1.66]:
                    seam(at(edge-1.41*1.31,1.31),at(edge-1.41*8.85,8.85),53)
                for w in (1.75,3.44,5.4,7.1,9.37):
                    seam(at(8.95-1.41*w,w),at(-1.18-.542*w,w),65,True)
                for x,w in ((4.0,1.63),(2.67,1.95),(-.33,3.74),(-3.94,4.03),(-4.04,7.76),(-5.22,8.81)):
                    i,j=at(x,w)
                    hatch(i-15,j-23,30,46)
                for i in range(2):
                    x,z=at(.93,1.03+i*.11)
                    for j in range(8):
                        d.line((x,z+j*5,x+6*s,z+j*5+1),(23,30,34,145),2)
                if not y:
                    for i in range(26):
                        x,z=at(-2.12-i*.18,.85)
                        d.line((x,z,x+19*s,z+3),(31,28,27,53),3)
        for y in (1510,1610,1705):
            seam((943,y),(1105,y),88,True)
    else:
        # Coordinates are on the supplied UV islands, including the
        # mirrored wing, body halves and engine shroud.
        for lo,hi in ((60,180),(715,930)):
            for x in (235,360,541,677,914,1114,1402,1570,1810):
                seam((x,lo),(x+11,hi),80,True)
        for x in (281,574,862,1021,1178,1308,1501,1704,1859):
            seam((x,233),(x+7,655),104,True)
        for x,y in [(203,344),(464,491),(636,347),(894,431),(1513,350),(1639,490),(1706,282)]:
            hatch(x,y,65,37)
        for x in (98,147,196,245,294):
            for j in range(6):
                d.line((x,582+j*7,x+33,582+j*7),(12,15,18,201),4)
        for x in [1178,1245,1367,1445]:
            seam((x,719),(x+101,991),100,True)
        for j in range(3):
            seam((975+j*86,237),(1940,509+j*21),68)
        for i in range(85):
            x=int(rng.integers(45,470))
            y=int(rng.integers(515,670))
            d.line((x,y,x+int(rng.integers(20,195)),y+1),(91,71,47,29),3)
    save(key,finish(img,rng,.57 if gj else .64))


if __name__=='__main__':
    BASE.mkdir(exist_ok=True)
    for k in TANKS:
        tank(k)
    light_tank()
    for k in ('WZ8','GJ11AT','GJ11LB'):
        aircraft(k)
