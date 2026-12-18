"""Opaque, individually painted CN001 and CN002 liveries. No source bitmaps."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports/wz8'
KEYS = ('Z20SUP', 'Z20TR', 'Z20AA', 'Z20AT', 'Z8LSUP', 'Z8LTR')


def paint(key, number):
    rng = np.random.default_rng(number)
    large = key.startswith('Z8L')
    supply = key.endswith('SUP')
    if large:
        base = (68, 79, 69) if supply else (66, 73, 74)
    else:
        base = (39, 67, 50) if supply else (38, 43, 47)
    length, aft, top, scale = (32, 20, 3.7, 112) if large else (21, 14, 1.8, 144)
    im = Image.new('RGB', (4096, 2048), base)
    pen = ImageDraw.Draw(im)
    mask = Image.new('L', im.size)
    dirt = ImageDraw.Draw(mask)
    pale = (183, 182, 160)
    yellow = (218, 173, 76)

    def tone(offset):
        return tuple(max(8, c+offset) for c in base)

    for side in (0, 1):
        def xy(x, z):
            u = (x + aft) / length
            return round(4095 * (1-u if side else u)), round(side*768 + scale*(top-z))

        def text(x, z, value, size, color=pale):
            pen.text(xy(x, z), value, font=ImageFont.truetype('arialbd.ttf', size),
                     anchor='mm', fill=color)

        def seam(x, z, xx, zz, heavy=False):
            x, y = xy(x, z)
            xx, yy = xy(xx, zz)
            dirt.line((x, y, xx, yy), 23 if heavy else 13, 17)
            pen.line((x+3, y+3, xx+3, yy+3), tone(24), 3)
            pen.line((x, y, xx, yy), tone(-32), 4 if heavy else 2)
            dist = math.hypot(xx-x, yy-y)
            for t in range(7, int(dist), 15):
                a, b = round(x+7+t*(xx-x)/dist), round(y+7+t*(yy-y)/dist)
                pen.ellipse((a-2, b-2, a+2, b+2), tone(-24))
                pen.ellipse((a-1, b-2, a+1, b), tone(43))

        def hatch(x, z, w, h, vents=False):
            a, b = xy(x, z)
            w, h = round(w*scale/2), round(h*scale/2)
            rect = (a-w, b-h, a+w, b+h)
            dirt.rounded_rectangle(rect, 10, outline=24, width=13)
            pen.rounded_rectangle(rect, 9, tone(8), tone(-28), 4)
            pen.rounded_rectangle((a-w+5, b-h+5, a+w-4, b+h-4), 6, outline=tone(29), width=2)
            if vents:
                for y in range(b-h+11, b+h-9, 9):
                    pen.line((a-w+9, y, a+w-9, y), (10, 15, 17), 6)
                    pen.line((a-w+9, y+3, a+w-9, y+3), tone(32), 2)
            else:
                pen.rounded_rectangle((a-15, b-5, a+15, b+5), 4, tone(-28))
                pen.line((a-10, b-2, a+10, b-2), tone(58), 3)

        def danger(x, z):
            a, b = xy(x, z)
            pen.polygon([(a-17,b-12), (a+17,b-12), (a,b+17)], (157,53,39), yellow, 3)
            text(x, z-.18, 'DANGER', 11)

        if large:
            for x in (-16.1,-14.8,-13,-11,-9,-7.8,-4.35,-2.9,-1.65,-.3,1.05,2.4,3.7,5.2,6.8,8.1,9.1):
                seam(x, 3.3, x, -2.55, x in (-4.35, 3.7, 5.2, 6.8))
            for z in (1.34, .86, -.52, -1.36, -2.04):
                seam(-4.5, z, 9.45, z)
            seam(-16, 1.17, -7.5, .63)
            seam(-15, .54, -7.6, -.15)
            for x in (-3.4, -.95, 1.2, 3.65):
                hatch(x, 1.88, 1.21, .63, True)
            for x in (-1, 1.74, 4.45, 7.44):
                hatch(x, -.98, .88, .53)
            text(-10.55, .9, str(63070+number), 46)
            star_x, star_z = -5.87, .47
            danger(5.84, .48)
            danger(-14.15, .89)
            labels = (-4.07, .32, 3.3, 5.65, 8.16)
            if supply:
                text(-.53, -1.69, 'SUPPLY', 35)
        else:
            for x in (-11.9,-10.4,-9,-7.55,-5.2,-4.16,-3.09,-2.91,-1.63,1.38,2.25,3.25,4.27,5.4,6.08):
                seam(x, 1.46, x, -2.65, x in (-2.91, 1.38, 3.25))
            for z in (.49,-.22,-1.37,-1.97,-2.28):
                seam(-4.2, z, 5.75, z)
            for z in (-.52,-1.43):
                seam(-11.5, z, -4.2, z)
            for x in (-3.57,-2.26, .46, 2.82):
                hatch(x, .64, .87, .48, True)
            for x in (-2.37, .79, 3.74, 5.64):
                hatch(x, -1.69, .65, .39)
            text(-6.36, -.85, str(61020+number), 45)
            star_x, star_z = -3.64, -1.09
            danger(-1.86, .13)
            danger(4.7, -1.6)
            labels = (-2.74,-1.19,1.68,3.47,5.33)
            if supply:
                text(-.59, -1.67, 'SUPPLY', 40)
        for x in labels:
            z = -.72 if large else -1.45
            text(x, z, 'LIFT', 12)
            a, b = xy(x, z)
            for j in range(3):
                pen.line((a-13,b+9+j*4,a+13-j*4,b+9+j*4), pale, 2)
        cx, cy = xy(star_x, star_z)
        w = 151 if large else 89
        pen.rectangle((cx-w,cy-14,cx+w,cy+14), (161,45,33), yellow, 3)
        star = [(cx+math.sin(i*math.pi/5)*r,cy-math.cos(i*math.pi/5)*r)
                for i,r in enumerate(([53,23] if large else [46,20])*5)]
        pen.polygon(star, (175,43,31), yellow, 4)
        for x, z in ([(-1.8,2.1),(2,2.2)] if large else [(-3.8,1)]):
            for j in range(50):
                a,b = xy(x, z+rng.normal(0,.17))
                dirt.line((a,b,*xy(x-rng.uniform(.25,2),z+rng.normal(0,.17))), 33, 7)

    for j,rgb in enumerate([(14,17,19),(54,61,63),(86,90,87),(29,48,58),(187,157,70),
                            (32,37,39),base,(114,117,110)]):
        pen.rectangle((j*512,1792,j*512+511,2047),rgb)
    for y in range(256):
        glow = math.exp(-((y-69)/47)**2)
        pen.line((1536,1792+y,2047,1792+y), tuple(round(c+g*glow) for c,g in
                 zip((13,24,30),(36,49,55))))
    # Coarse faded paint survives mip reduction. Fine grain breaks up the
    # highlights, while baked occlusion follows doors, seams and exhausts.
    shade = -np.asarray(mask.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32)
    for step, strength in ((219,4.6),(38,3.4),(8,2.6),(1,3.5)):
        noise = rng.standard_normal((2048//step,4096//step), dtype=np.float32)
        shade += strength*np.asarray(Image.fromarray(noise).resize(im.size, Image.Resampling.BICUBIC))
    shade[1550:] *= .25
    data = np.asarray(im,dtype=np.int16) + shade.astype(np.int16)[:,:,None]
    Image.fromarray(np.clip(data,0,255).astype('uint8')).save(OUT/(key+'_paint.png'),compress_level=2)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    for i,key in enumerate(KEYS,1):
        paint(key,i)
