"""Standalone local previews of the coastal maps, using their own scenario data."""

from base64 import b64encode
from pathlib import Path
import json
import math

ROOT = Path(__file__).resolve().parents[4] / "map creation/build"
MAPS = {
    "tamsui": ("淡水河口", "Tamsui Estuary"),
    "keelung": ("基隆港", "Keelung Harbor"),
    "tainan": ("台南港", "Tainan Harbor"),
    "kaohsiung": ("高雄港", "Kaohsiung Harbor"),
    "okinawa": ("冲绳西海岸", "Okinawa West Coast"),
}


def panel(area):
    folder = ROOT / area
    plan = json.loads((folder / "deployment.json").read_bytes())
    level = json.loads((folder / "map.json").read_bytes())
    ratio = level["offshore"]["areaKm2"] / 410.312
    title, en = MAPS[area]
    pic = b64encode((folder / area.title() / "Preview.webp").read_bytes()).decode()
    lines = [
        f"<section><header><h2>{title}</h2><span>{en}</span><b>外海 {ratio:.1%}</b></header>",
        f'<svg viewBox="0 0 1024 768" role="img" aria-label="{title}部署区与目标"><image width="1024" height="768" href="data:image/webp;base64,{pic}"/>',
    ]

    def pos(x, y):
        return (x + 250) * 1024 / 24300, (y + 180) * 768 / 17600

    lines.append('<g class="sea">')
    for ring in level["offshore"]["rings"]:
        coords = " ".join("%.1f,%.1f" % pos(x, y) for x, y in ring)
        lines.append(
            f'<polygon points="{coords}" fill="#54c9ea" fill-opacity=".12" stroke="#9ceaff" stroke-width="2" stroke-dasharray="9 7"/>'
        )
    lines.append('</g><g class="deploy">')
    for i, (tag, box, score) in enumerate(plan["homes"] + plan["zones"]):
        x, y = pos(*box[:2])
        u, v = pos(*box[2:])
        color = ["#64cdff", "#ff8469", "#ffe596"][min(i, 2)]
        text = ["A", "B"][i] if i < 2 else f"+{score}"
        lines.append(
            f'<rect x="{x}" y="{y}" width="{u - x}" height="{v - y}" fill="{color}" fill-opacity=".32" stroke="{color}" stroke-width="3"/>'
        )
        lines.append(f'<text x="{(x + u) / 2}" y="{(y + v) / 2 + 9}">{text}</text>')
    for i, (x, y, ang) in enumerate(plan["sea"]):
        x, y = pos(x, y)
        d = math.degrees(ang)
        lines.append(
            f'<path stroke="#172837" stroke-width="2" fill="white" transform="translate({x} {y}) rotate({d})" d="M 4 0 L -22 -12 V -4 H -102 V 4 H -22 V 12 Z"/>'
        )
    lines.append("</g></svg></section>")
    return "".join(lines)


PAGE = """<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name=viewport content="width=device-width,initial-scale=1">
<title>3v3 海陆征服 · 地图预览</title>
<style>
body{background:#101a20;color:#eef5ed;max-width:1500px;margin:3vw auto;padding:0 3vw;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}
h1,h2{margin:0}h1{font-size:clamp(24px,3vw,44px)}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,530px),1fr));gap:24px}
p,span,footer{color:#abc2c9}b{margin-left:auto;color:#90dfef}
header,nav{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;padding:12px 0}
section{background:#18272e;border:1px solid #36515a;padding:0 16px 16px;border-radius:10px}
svg{width:100%;display:block}text{font:bold 29px system-ui;fill:white;paint-order:stroke;stroke:#172837;stroke-width:5;text-anchor:middle}
body:has(#sea:not(:checked)) .sea,body:has(#deploy:not(:checked)) .deploy{display:none}
input{accent-color:#90dfef}footer{margin-top:24px;font-size:14px}a{color:#90dfef}
</style>
<h1>海陆征服 · 3v3</h1>
<p>五张 4 × 3 遭遇战地图。A、B 为双方部署区，白箭头标出海军增援方向，金色区域为中立目标。图中朝向与游戏地图一致。</p>
<nav><label><input id=deploy type=checkbox checked>部署区与目标</label>
<label><input id=sea type=checkbox checked>外海范围</label></nav><main>"""
END = """</main><footer>本地设计预览。外海按设计画布上距岸约 1 公里以上且与左上方海域连通的水面统计。底图根据高程和道路等要素生成。<br>
© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · <a href="https://download.geofabrik.de/asia.html">Geofabrik</a> ·
<a href="https://registry.opendata.aws/copernicus-dem/">Copernicus DEM GLO-30</a></footer></html>"""

if __name__ == "__main__":
    target = ROOT / "coast-release" / "atlas.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(PAGE + "".join(map(panel, MAPS)) + END, encoding="utf-8")
    print(target)
