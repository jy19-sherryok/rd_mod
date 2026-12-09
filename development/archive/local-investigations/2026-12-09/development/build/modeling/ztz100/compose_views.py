import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SOURCE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
meta = json.loads((SOURCE.parent / 'parts/parts.json').read_text(encoding='utf8'))
by_index = {p['index']: p for p in meta}
try:
    font = ImageFont.truetype('C:/Windows/Fonts/consola.ttf', 20)
except OSError:
    font = ImageFont.load_default()

for index in [int(v) for v in sys.argv[3].split(',')]:
    views = ['iso', 'front', 'side', 'top']
    sheet = Image.new('RGB', (920, 920), (24, 24, 28))
    for slot, view in enumerate(views):
        image = Image.open(SOURCE / f'{index:03d}-{view}.png').convert('RGB')
        image = image.resize((460, 460))
        sheet.paste(image, ((slot % 2) * 460, (slot // 2) * 460))
    draw = ImageDraw.Draw(sheet)
    info = by_index[index]
    draw.text((8, 4), f"{index:03d} {info['name']} size={info['size']}", fill=(255, 230, 120), font=font)
    sheet.save(OUT / f'{index:03d}.jpg', quality=90)
    print(OUT / f'{index:03d}.jpg')
