"""Build country paint libraries once. No model-specific artwork or number strings in textures."""
import hashlib
import json
import math
from pathlib import Path
import string

DEV = Path(__file__).resolve().parents[2]
CONFIG = DEV/'mod/shared_liveries.json'
ROOT = DEV/'build/modeling/toolkit-workspace/imports/shared'
SPEC = json.loads(CONFIG.read_text(encoding='utf8'))
PALETTE = ['556343','384936','84905a','222e2a','161b1c','353d3b','596461','152d34',
           '72b1ac','d8d9b6','be3731','f4b953','283831','a9b184','485739','65764c']


def library(unit):
    row = SPEC['units'][unit]
    country = row['country']
    spec = SPEC['countries'][country]
    assert row['scheme'] in spec['schemes']
    assert row['insignia'] in spec['insignia']
    assert set(row['number']) <= set(SPEC['alphabet'])
    return row, ROOT/country/(row['scheme']+'.png')


def tile(name, country):
    # Bottom 256 pixels of each atlas. Fixed slots allow different schemes
    # to use exactly the same mesh, including letters and digits.
    if len(name)==1:
        i = SPEC['alphabet'].index(name)
        return (i%18)*96,1792+(i//18)*84,96,84
    i = SPEC['countries'][country]['insignia'].index(name)
    return 1744+(i%2)*144,1792+(i//2)*128,144,128


def texcoords(name,country):
    x,y,w,h=tile(name,country)
    return [((x+5+(w-10)*i)/2048,1-(y+5+(h-10)*j)/2048)
            for i,j in [(0,1),(1,1),(1,0),(0,0)]]


def generate():
    import numpy as np
    from PIL import Image,ImageDraw,ImageFont
    assert SPEC['alphabet']==string.digits+string.ascii_uppercase+'-'
    # Use Pillow's built-in scalable font. Only a single shared glyph master.
    font = ImageFont.load_default(size=76)
    glyphs = Image.new('L',(1728,256))
    draw = ImageDraw.Draw(glyphs)
    for ch in SPEC['alphabet']:
        x,y,w,h = tile(ch,None)
        box = font.getbbox(ch,stroke_width=2)
        draw.text((x+(w-box[2]-box[0])/2,y-1792+(h-box[3]-box[1])/2),ch,font=font,
                  fill=255,stroke_width=2,stroke_fill=255)
    ROOT.mkdir(parents=True,exist_ok=True)
    glyphs.save(ROOT/'alphabet.png')
    for country,spec in SPEC['countries'].items():
        assert 3<=len(spec['schemes'])<=4 and 3<=len(spec['insignia'])<=4
        out = ROOT/country
        out.mkdir(exist_ok=True)
        marks = Image.new('RGBA',(288,256))
        painter = ImageDraw.Draw(marks)
        red,gold = ['#'+c for c in spec['colors']]
        for mark in spec['insignia']:
            x,y,w,h = tile(mark,country)
            x,y = x-1744+w//2, y-1792+h//2
            if mark=='roundel':
                for r,ink in [(54,red),(39,gold),(29,red)]:
                    painter.ellipse((x-r,y-r,x+r,y+r),fill=ink)
            elif mark=='bar':
                painter.rectangle((x-60,y-20,x+60,y+20),fill=red)
                painter.rectangle((x-50,y-5,x+50,y+5),fill=gold)
            elif mark=='star':
                for size,ink in [(58,gold),(49,red)]:
                    painter.polygon([(x+math.sin(i*math.pi/5)*size*r,y-math.cos(i*math.pi/5)*size*r)
                                     for i,r in enumerate([1,.46]*5)],fill=ink)
            else:
                raise ValueError(mark)
        marks.save(out/'insignia.png')
        for scheme,tones in spec['schemes'].items():
            rng = np.random.default_rng(spec['seed'])
            field = np.ones((64,128),int)
            for _ in range(275):
                x,y = rng.integers([128,64])
                tone = rng.choice([0,2,3,4],p=[.42,.31,.19,.08])
                for _ in range(rng.integers(2,6)):
                    x,y = np.clip([x,y]+rng.integers(-3,4,size=2),0,[127,63])
                    field[y:y+rng.integers(1,5),x:x+rng.integers(2,9)] = tone
            table = np.array([list(bytes.fromhex(c)) for c in tones],dtype=np.int16)
            rgb = table[field[::-1]].repeat(16,0).repeat(16,1)
            # Limit noise entropy for DXT compression. No geometry reduction.
            rgb += rng.integers(-3,4,size=(256,512,1),dtype=np.int16).repeat(4,0).repeat(4,1)
            atlas = Image.new('RGB',(2048,2048),'#'+tones[0])
            atlas.paste(Image.fromarray(rgb.clip(0,255).astype('uint8')))
            for i,color in enumerate(PALETTE):
                x,y = i%4*512,1024+i//4*192
                atlas.paste('#'+color,(x,y,x+512,y+192))
            atlas.paste('#ebe8cf',(0,1792,1728,2048),glyphs)
            atlas.paste(marks,(1744,1792),marks)
            dest = out/(scheme+'.png')
            atlas.save(dest,optimize=True)
            print(country,scheme,hashlib.sha256(dest.read_bytes()).hexdigest()[:16])
    for unit in SPEC['units']:
        assert library(unit)[1].is_file()


if __name__=='__main__':
    generate()
