"""Author deterministic WARNO source textures for the small amphibious test map.

Use a folder created by the official editor. This step does not bake or install.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw


def build(folder):
    map_file=folder/'Map.ndf'
    definition,count=re.subn(r'WaterHeightInLBU is \d+', 'WaterHeightInLBU is 35',map_file.read_text())
    assert count==1
    map_file.write_text(definition,encoding='utf-8')
    size = 2048
    y, x = np.mgrid[0:size, 0:size] / (size - 1)
    # The diagonal coast leaves opposite corners available to each force.
    distance = 1 - x - y + 0.025 * np.sin(5 * np.pi * (x - y))
    blend = np.clip((distance + 0.035) / 0.09, 0, 1)
    blend = blend * blend * (3 - 2 * blend)
    height = 65 + 55 * blend
    for cx, cy, peak, spread in [(0.23, 0.24, 47, .085), (.51, .16, 28, .055), (.15, .53, 33, .065)]:
        height += peak * np.exp(-((x-cx)**2 + (y-cy)**2) / (2*spread**2)) * blend
    # The older terrain converter rebases the minimum height to its origin;
    # water and scenery retain their source Z. Start the source sea floor at
    # zero so all layers share the same vertical origin after conversion.
    Image.fromarray(np.round((height-65) / 686 * 65535).astype(np.uint16)).save(folder / 'HeightMap.png')
    land = np.array([111, 125, 79.])
    sea = np.array([61, 101, 116.])
    color = sea + blend[..., None] * (land-sea)
    coast = np.abs(height-100) < 5
    color[coast] = [157, 151, 114]
    color = np.uint8(np.clip(color, 0, 255))
    Image.fromarray(color).resize((1024, 1024)).save(folder / 'Div_map.webp', lossless=True)
    Image.new('RGB', (size, size), (0, 0, 0)).save(folder / 'Splat_map.png')
    Image.new('RGB', (size, size), (0, 0, 0)).save(folder / 'sdb.png')
    minimap = Image.fromarray(color).resize((512, 512))
    minimap.save(folder / 'Minimap.webp', lossless=True)
    minimap.resize((1024,1024)).save(folder / 'Preview.webp', lossless=True)
    overview = minimap.resize((272,272)).convert('RGBA')
    card = Image.new('RGBA', (424,272), (20,29,34,255))
    card.alpha_composite(overview,(152,0))
    draw=ImageDraw.Draw(card)
    draw.text((12,24),'SHORELINE\nLAB',fill='white',spacing=7)
    draw.text((12,100),'1 vs 1\nAMPHIBIOUS',fill=(165,204,212),spacing=9)
    card.save(folder / 'Overview.webp',lossless=True)
    report={'name':'ShorelineLab','cases':[2,2],'heightmap':[size,size],
            'sea_floor_lbu':0,'water_height_lbu':35,'max_altitude_lbu':686,
            'under_water_fraction':float(np.mean(height<100)),
            'land_spawn_uv':[[.08,.80],[.80,.08]],
            'naval_spawn_uv':[[.35,.93],[.93,.35]],
            'stage':'source textures; no baked navigation or installed map yet'}
    (folder/'shoreline-source.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    build(parser.parse_args().folder)
