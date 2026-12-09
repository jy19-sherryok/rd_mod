import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PARTS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
meta = json.loads((PARTS / 'parts.json').read_text(encoding='utf8'))

cell = 300
cols, rows = 6, 5
per = cols * rows
try:
    font = ImageFont.truetype('C:/Windows/Fonts/consola.ttf', 22)
except OSError:
    font = ImageFont.load_default()

for page in range((len(meta) + per - 1) // per):
    sheet = Image.new('RGB', (cols * cell, rows * cell), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for slot, part in enumerate(meta[page * per:(page + 1) * per]):
        x, y = (slot % cols) * cell, (slot // cols) * cell
        image = Image.open(PARTS / f"{part['index']:03d}.png").convert('RGB')
        image.thumbnail((cell - 8, cell - 34))
        sheet.paste(image, (x + (cell - image.width) // 2, y + 30))
        draw.text((x + 6, y + 4), f"{part['index']:03d}", fill=(255, 230, 120), font=font)
    sheet.save(OUT / f'sheet-{page + 1}.jpg', quality=88)
    print(OUT / f'sheet-{page + 1}.jpg')
