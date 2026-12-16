"""Draw the two fuselage elevations, wing panels and engine swatches for Y-20."""
from math import sin, cos, pi
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports/wz8'
SWATCH = ['#444c5a','#171d25','#a8acb0','#555d69','#0f141c','#8b929c','#bbad83','#28313f']


def atlas():
    image = Image.new('RGB',(4096,4096),'#535e70')
    draw = ImageDraw.Draw(image)
    def polygon(points,color):
        draw.polygon([uv(x,z) for x,z in points],fill=color)
    def line(points,color='#424e5f',width=2):
        draw.line([uv(x,z) for x,z in points],fill=color,width=width)
    def box(x,z,w,h,color,outline=None,width=2,r=0):
        u,v=uv(x,z)
        draw.rounded_rectangle((u-w*40,v-h*40,u+w*40,v+h*40),r,color,outline,width)
    def star(x,z,r,color):
        polygon([(x+r*s*sin(i*pi/5),z+r*s*cos(i*pi/5)) for i,s in enumerate([1,.405]*5)],color)
    def text(x,z,label,size,color):
        draw.text(uv(x,z),label,font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size),
                  anchor='mm',fill=color)
    for side in (0,1):
        def uv(x,z):
            return 2048+(1-2*side)*80*x,1280*side+960-80*z
        box(0,4,51.2,16,'#535e70')
        box(0,-2.8,51.2,2.4,'#5c6676')
        for x in range(-21,22,2):
            line([(x,-3.9),(x,11.9)],'#495567')
            line([(x+.035,-3.9),(x+.035,11.9)],'#596477',1)
        for z in (-1.55,-.86,.86,2.8,4.9,7.2,9.7):
            line([(-25,z),(23,z)],'#485568')
        for x in (-8.1,11.6,16.1):
            box(x,.17,.97,1.98,'#566174','#293444',4,11)
            box(x,.17,.87,1.86,None,'#85909b',2,9)
            box(x,.61,.32,.31,'#151f2c','#89919b',2,10)
            box(x+.27,-.02,.13,.05,'#d2c598')
            for z in (-.52,.04,.73):
                box(x-.49,z,.09,.16,'#343e50')
        for x in (-9.6,-3.3,12.75,14.1):
            box(x,.55,.23,.24,'#111a26','#98a2ab',2,8)
        for x in (15,13.2,-2.4,10,-7.4):
            for j in range(4):
                box(x,-.2-j*.053,.22-.03*(j%2),.018,'#ccd1cd')
            box(x,-.55,.13,.14,'#d4af57')
        # Glazing, forward pressure bulkhead and a lighter grey radome.
        polygon([(20.8,-3.6),(21.26,1.21),(23,1.09),(24,-3.6)],'#828b9c')
        line([(20.8,-3.6),(21.26,1.21),(23,1.09)],'#3b4350',4)
        for x0,x1,z0,z1 in ((17.72,18.35,2.30,2.37),(18.40,19.04,2.37,2.43),
                             (19.10,19.76,2.43,2.29),(19.82,21.24,2.28,1.93)):
            pts=[(x0,1.59),(x0-.14,z0),(x1-.14,z1),(x1,1.57)]
            polygon(pts,'#101b2b')
            line(pts+[pts[0]],'#87909b',3)
            line([(x0+.07,1.71),(x1-.1,1.75)],'#293f57',5)
        text(13.87,1.66,'中国空军',56,'#202c40')
        text(17.84,.47,'20001',21,'#dce0e0')
        box(-16.5,8.27,2.69,1.8,'#c43332')
        star(-16.5-(1-2*side)*.84,8.72,.28,'#f6c54d')
        for xx,zz in [(-.37,.73),(-.17,.55),(-.17,.31),(-.37,.16)]:
            star(-16.5+(1-2*side)*xx,8.27+zz,.092,'#f9cf58')
        text(-15.9,6.67,'20001',46,'#e7c460')
        # Star and bars on the rear fuselage.
        box(-5.96,.17,2.93,.48,'#edbd4e')
        box(-5.96,.17,2.85,.36,'#bf3534')
        star(-5.96,.17,.93,'#f3c653')
        star(-5.96,.17,.78,'#c82b28')
        text(-5.96,.16,'八一',22,'#efc456')
        line([(-10,-1.37),(-12,1.1),(-17,2.15)],'#354255',5)
        line([(-18,3),(-19.8,9.9)],'#303b4a',4)
        line([(-17.9,3),(-19.7,9.9)],'#6f7884',2)
    def uv(x,y):
        return 2048+80*x,3980-54*abs(y)
    for x in np.arange(-24,20,1.5):
        line([(x,0),(x-11,25)],'#485468',2)
    for y in np.arange(.4,25,1.25):
        line([(-25,y),(22,y)],'#495569',2)
        line([(-25,y+.045),(22,y+.045)],'#667081',1)
    for start,slope in ((3.4,-.28),(4.1,-.28),(9.12,-.50),(-14.4,-.53),(-19,-.35)):
        line([(start,0),(start+25*slope,25)],'#343f51',5)
    # A subtle mottled matte finish with separate all-metal and shadow colours.
    pixels=np.asarray(image).copy()
    rng=np.random.default_rng(20)
    for j in range(0,4096,128):
        stripe=pixels[j:j+128]
        stripe[:]=np.clip(stripe+rng.normal(0,1.75,(*stripe.shape[:2],1)),0,255)
    image=Image.fromarray(pixels)
    draw=ImageDraw.Draw(image)
    for i,col in enumerate(SWATCH):
        draw.rectangle((512*i,4001,512*i+511,4095),fill=col)
    image.save(OUT/'Y20_paint.png')


if __name__=='__main__':
    atlas()
