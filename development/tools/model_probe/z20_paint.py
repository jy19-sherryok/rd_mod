"""Per-airframe atlas. CN001 has base colour factors but no image textures."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports/wz8'
KEYS = ('Z20SUP', 'Z20TR', 'Z20AA', 'Z20AT')


def paint(key, number):
    rng = np.random.default_rng(number)
    base = (32, 58, 43) if key == 'Z20SUP' else (24, 28, 31)
    # Both sides have their own projection so the serial reads correctly.
    im = Image.new('RGB', (4096, 2048), base)
    pen = ImageDraw.Draw(im)
    for side in (0, 1):
        def xy(x, z):
            u = (x + 14) / 21
            return round(4095 * (1-u if side else u)), round(side*768 + 192*(.75-z))
        def line(a, b):
            x, y = xy(*a)
            xx, yy = xy(*b)
            pen.line((x+2,y+2,xx+2,yy+2), tuple(c+9 for c in base), 2)
            pen.line((x,y,xx,yy),tuple(c-11 for c in base), 2)
            for t in range(5, int(math.hypot(xx-x,yy-y)), 16):
                f = t / math.hypot(xx-x,yy-y)
                pen.point((x+4+f*(xx-x),y+4+f*(yy-y)),(96,100,98))
        for x in (-11.9,-10.4,-9,-7.5,-5.2,-4.1,-3.2,-2.95,-1.6,1.38,2.25,3.25,4.27,5.4,6.08):
            line((x,.65),(x,-3))
        for z in (-.22,-1.37,-1.97,-2.28):
            line((-4.2,z),(5.75,z))
        for z in (-.88,-1.55):
            line((-11.5,z),(-4.2,z))
        for j in range(12):
            x=-3.85+j*.046
            pen.line((*xy(x,.41),*xy(x-.068,.06)),(10,14,15),5)
        pen.text(xy(-6.36,-1.12),str(61020+number),font=ImageFont.truetype('arialbd.ttf',45),
                 anchor='mm',fill=(188,182,145))
        cx,cy=xy(-4.47,-1.35)
        pen.rectangle((cx-85,cy-13,cx+85,cy+13),(173,49,37),outline=(216,173,79),width=3)
        star=[(cx+math.sin(i*math.pi/5)*r,cy-math.cos(i*math.pi/5)*r)
              for i,r in enumerate([49,21]*5)]
        pen.polygon(star,(181,45,34),outline=(218,177,78),width=4)
        for x in (-2.77,1.14,3.47):
            for j in range(3):
                p=xy(x,-1.47-.026*j)
                pen.line((*p,p[0]+18-j*3,p[1]),(147,142,115),2)
        if key=='Z20SUP':
            pen.text(xy(-.65,-1.78),'SUPPLY',font=ImageFont.truetype('arialbd.ttf',41),
                     anchor='mm',fill=(192,188,153))
    for j,rgb in enumerate([(13,16,18),(48,56,58),(72,78,74),(30,49,59),(179,150,64),
                            (23,28,29),base,(108,115,104)]):
        pen.rectangle((j*512,1792,j*512+511,2047),rgb)
    data=np.asarray(im,dtype=np.int16)
    data+=rng.normal(0,2,(2048,4096,1)).astype(np.int16)
    Image.fromarray(np.clip(data,0,255).astype('uint8')).save(OUT/(key+'_paint.png'),compress_level=2)


if __name__=='__main__':
    for i,key in enumerate(KEYS,1):
        paint(key,i)
