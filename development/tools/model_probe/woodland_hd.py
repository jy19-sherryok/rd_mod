"""4K CHI woodland atlas. Same UV layout and shared alphabet as shared_liveries."""
from math import sin, cos, pi
import numpy as np
from PIL import Image, ImageDraw
from shared_liveries import ROOT, SPEC, PALETTE, tile


def build():
    dest = ROOT/'CHI'/'woodland_hd.png'
    spec = SPEC['countries']['CHI']
    rng = np.random.default_rng(spec['seed'])
    # Digital blocks in multiple sizes with smaller satellite clusters.
    field = np.zeros((112,224), np.uint8)
    for _ in range(350):
        x,y = rng.integers([224,112])
        tone = rng.choice([1,2,3,4],p=[.31,.19,.33,.17])
        for _ in range(rng.integers(3,8)):
            x,y = np.clip([x,y]+rng.integers(-4,5,2),0,[223,111])
            field[y:y+rng.integers(1,6),x:x+rng.integers(2,10)] = tone
    colors = np.array([list(bytes.fromhex(k)) for k in ('59693f','78814d','9c9a68','303e32','a47c50')],np.uint8)
    rgb = np.array(Image.fromarray(colors[field]).resize((4096,2048),Image.Resampling.NEAREST),dtype=np.int16)
    for scale, strength in [(64,8),(4,5)]:
        grain = rng.integers(0,2*strength+1,(2048//scale,4096//scale),dtype=np.uint8)
        rgb += np.asarray(Image.fromarray(grain).resize((4096,2048),Image.Resampling.BILINEAR),dtype=np.int16)[:,:,None]-strength
    atlas = Image.new('RGB',(4096,4096),'#59693f')
    atlas.paste(Image.fromarray(rgb.clip(0,255).astype(np.uint8)))
    for i,color in enumerate(PALETTE):
        x,y = i%4*1024,2048+i//4*384
        atlas.paste('#'+color,(x,y,x+1024,y+384))
    alphabet = Image.open(ROOT/'alphabet.png').resize((3456,512),Image.Resampling.LANCZOS)
    atlas.paste('#eeebd7',(0,3584,3456,4096),alphabet)
    logos = Image.open(dest.parent/'insignia.png').resize((576,512),Image.Resampling.LANCZOS)
    atlas.paste(logos,(3488,3584),logos)
    x,y,w,h = tile('star','CHI')
    cx,cy = x*2+w, y*2+h
    brush = ImageDraw.Draw(atlas)
    red,gold = ('#'+k for k in spec['colors'])
    for size,color in [(118,gold),(99,red)]:
        brush.polygon([(cx+sin(i*pi/5)*size*r,cy-cos(i*pi/5)*size*r)
                       for i,r in enumerate([1,.46]*5)],fill=color)
    # Stroke the 八一 device in the centre of the national insignia.
    for line in [[(-22,-11),(-26,1),(-36,13)],[(-17,-14),(-12,1),(-4,12)],[(2,0),(35,-1)]]:
        brush.line([(cx+x,cy+y) for x,y in line],fill=gold,width=6,joint='curve')
    atlas.save(dest)
    print(dest)


if __name__ == '__main__':
    build()
