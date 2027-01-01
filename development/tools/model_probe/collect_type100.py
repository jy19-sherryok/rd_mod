"""Collect independent print parts in their local coordinate systems."""
from pathlib import Path
import re
import json
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import fast_simplification as reduce
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'development/build/modeling/type100'
OUT.mkdir(parents=True, exist_ok=True)


def collect(key, file):
    z = zipfile.ZipFile(CHI / file)
    doc = ET.fromstring(z.read('3D/3dmodel.model'))
    config = ET.fromstring(z.read('Metadata/model_settings.config'))
    info = {o.get('id'):o for o in config.findall('object')}
    assembly = {o.get('object_id'):o for o in config.find('assemble')}
    cache, result = {}, {}
    for obj in doc.findall('.//{*}object'):
        number = obj.get('id')
        if number not in info:
            continue
        name = info[number].find('metadata').get('value')
        parts, faces, paints, count = [], [], [], 0
        base = int(info[number].find("metadata[@key='extruder']").get('value'))
        for entry in obj.find('{*}components'):
            path = next(v for k,v in entry.attrib.items() if k.endswith('}path'))
            if path not in cache:
                data = z.read(path[1:])
                cache[path] = dict(re.findall(rb'<object id="(\d+)"(.*?)</object>', data, re.S))
            raw = cache[path][entry.get('objectid').encode()]
            v = np.fromstring(b' '.join(re.findall(rb' [xyz]="([^"]+)"',raw)),sep=' ').reshape(-1,3)
            f = np.fromstring(b' '.join(re.findall(rb' v[123]="(\d+)"',raw)),dtype=np.int32,sep=' ').reshape(-1,3)
            colors = {b'4':1,b'8':2,**{('%XC'%i).encode():i+3 for i in range(10)}}
            paints += [colors.get(code,base) for code in re.findall(rb'<triangle [^>]*?(?:paint_color="([^"]+)")?\s*/>',raw)]
            x = np.fromstring(entry.get('transform'),sep=' ').reshape(4,3)
            parts.append(v@x[:3]+x[3])
            faces.append(f+count)
            count += len(v)
        v,f = np.vstack(parts), np.vstack(faces)
        off = np.fromstring(assembly[number].get('offset'),sep=' ')
        src = [float(i.get('value')) for i in info[number].find('part').findall('metadata') if i.get('key','').startswith('source_offset_')]
        assert len(paints)==len(f)
        print(number,name.replace('untitled-','')[:19],len(f),*np.ptp(v,axis=0).round(1),'|',*off.round(1),'|',*np.round(src,1))
        limit = (1500 if key=='Z100' else 2200 if number in ('2','338','14') else 380)
        if len(f)>limit:
            centers=cKDTree(v[f].mean(axis=1))
            v,f = reduce.simplify(v,f,target_count=limit)
            paints=np.array(paints)[centers.query(v[f].mean(axis=1))[1]]
        result['p'+number]=paints
        result['v'+number],result['f'+number]=v,f
        result['o'+number]=off
        result['n'+number]=name
    np.savez(OUT/(key+'.npz'),**result)
    palette=json.loads(z.read('Metadata/project_settings.config'))['filament_colour']
    # Source filament palette, with detail swatches for the added running gear.
    atlas=Image.new('RGB',(2048,2048),palette[0])
    draw=ImageDraw.Draw(atlas)
    rng=np.random.default_rng(102 if key=='Z100' else 103)
    # Dedicated whole-vehicle parade livery. Staggered blocks in the supplied
    # source sand, light fabric, grey khaki and dark olive palette.
    draw.rectangle((0,0,2048,1024),fill='#c4b691')
    for shade,count,span in [('#a69e83',240,6),('#e1d8be',175,5),('#8a896d',84,4),('#525848',67,3)]:
        for _ in range(count):
            x,y=rng.integers(-4,144),rng.integers(-4,72)
            for _ in range(rng.integers(2,5)):
                w,h=rng.integers(1,span+1),rng.integers(1,span)
                draw.rectangle((x*14,y*14,(x+w)*14,(y+h)*14),fill=shade)
                x+=rng.integers(-1,3)
                y+=rng.integers(1,3)
    colors=[palette[0],'#9a886c','#8c806f','#564d42','#19191b','#373735','#565552','#223139',
            '#ae2417',palette[0],palette[1],palette[2],palette[3],palette[4] if len(palette)>4 else '#171515',
            '#c7b794','#cbbb9d']
    for i,color in enumerate(colors):
        x,y=i%4*512,1024+i//4*192
        draw.rectangle((x,y,x+511,y+191),fill=color)
    # Original insignia from the project's mark library, no shared camouflage.
    from shared_liveries import library
    src=Image.open(library(key)[1])
    atlas.paste(src.crop((0,1792,2048,2048)),(0,1792))
    glyphs=Image.open(OUT.parent/'toolkit-workspace/imports/shared/alphabet.png')
    atlas.paste('#c1b694',(0,1792,1740,2048))
    atlas.paste('#fffef8',(0,1792,1728,2048),glyphs)
    atlas.save(OUT/(key+'.png'))


if __name__ == '__main__':
    collect('Z100','ztz-100.3mf')
    collect('Z100FS','Type-100 SCV.3mf')
