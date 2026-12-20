"""Generate a local inspection index and exercise rig motion in model coordinates."""

import csv
import json
from scipy.spatial.transform import Rotation
import hashlib
import numpy as np
from batch46_source import OUT, ART, source
from batch46_checks import audit, overview
from batch46_assemble import LENGTH, AIR, TEL
from batch46_import import KEYS


def pose(k, *, cache=OUT, pivots=None):
    root = cache / k
    data = np.load(root / "export.npz")
    v, g = data["v"], data["parts"]
    tree = json.loads((root / "rig.json").read_bytes())["nodes"]
    for label in reversed(list(tree)):
        axis = "z"
        if label.startswith("Axe_Canon"):
            axis = "y"
            angle = -90 if k in TEL else -24
        elif label.startswith("Tourelle"):
            angle = 0 if k in TEL else 41
        elif label == "radar" or label.startswith("Helice_LS"):
            axis = "y" if label.endswith("_2") else "z"
            angle = 41
        elif label.startswith("Prop") or label.startswith("Roue_") and not label.startswith("Roue_Elev"):
            axis = "x" if k in AIR else "z" if label.startswith("Prop") else "y"
            if k == "VTU" and label in {"Prop1", "Prop2", "Prop3", "Prop4"}:
                axis = "z"
            angle = 47
        else:
            continue

        def has(n):
            return n == label or (n and has(tree[n][0]))

        sel = np.isin(g, [n for n in tree if has(n)])
        if not sel.any():
            continue
        piv = np.array(tree[label][1] if pivots is None else pivots[label.lower()])
        v[sel] = (v[sel] - piv) @ Rotation.from_euler(axis, angle, degrees=True).as_matrix().T + piv
    tint = np.array(
        [
            [172, 177, 159]
            if t == "Chassis"
            else [100, 144, 164]
            if t.startswith(("Axe", "Prop", "radar"))
            else [144, 152, 107]
            for t in g
        ]
    )
    audit(v, g, k, root / "pose", w=380, h=235, shade=tint)


def facing(path):
    """Compare first opposing layers. Signed volume alone fails on hollow, open vehicles."""
    from batch46_checks import raster

    v = np.load(path)["v"]
    ratios = []
    for j in range(3):
        q = np.roll(v, 2 - j, axis=2).copy()
        q[:, :, :2] = (q[:, :, :2] - q[:, :, :2].min((0, 1))) * (
            738.0 / np.ptp(q[:, :, :2], axis=(0, 1)).max()
        ) + 8.41
        back, _, f, _ = raster(q, 756, 756)
        q[:, :, 0] = 755 - q[:, :, 0]
        front, _, other, _ = raster(q, 756, 756)
        mask = (f >= 0) & (other[:, ::-1] >= 0)
        delta = front[:, ::-1][mask] - back[mask]
        ratios.append(round(float(np.mean(delta < -0.0001 * np.ptp(v, axis=(0, 1)).max())), 5))
    return ratios


def report():
    data = json.loads((OUT / "lods.json").read_bytes())
    seen = set()
    rows = []
    for k in KEYS + ["ZFPV100"]:
        folder = OUT / k
        rig = json.loads((folder / "rig.json").read_bytes())
        src = rig["source"]
        family = k.removeprefix("LG")
        refs = {"Z19H": "Z19", "Z21H": "Z21", "Z92FS": "ZSL92"}.get(family, family)
        refs = "ORCA" if k=="ORCAVT" else refs
        if k in ("AGI815A","ORCA","ORCAVT"):
            refs="../../chi48/refs/"+refs
        reference = OUT / "refs" / refs
        count = len(list(reference.glob("*.jpg")))
        assert count
        sha = hashlib.sha256((ART / (k + "_paint.png")).read_bytes()).hexdigest()
        assert sha not in seen
        seen.add(sha)
        raw, assembled, saved = [
            json.loads(p.read_bytes())
            for p in [OUT / (k if k=="ORCAVT" else src) / "source.json", folder / "check.json", folder / "saved.json"]
        ]
        for rec in raw, assembled, saved:
            assert len(rec["views"]) >= 12
        lods = data[k]["lods"]
        assert all(x["faces"] == saved["faces"] for x in lods) and len(lods) == 3

        def warnings(d):
            return sum(row[-1] for row in d["views"])

        rows.append(
            [
                k,
                source(src).name,
                refs,
                count,
                raw["faces"],
                assembled["faces"],
                saved["faces"],
                (LENGTH | {"AGI815A":132.6,"ORCA":58.,"ORCAVT":7.4})[family],
                *np.round(saved["size"], 3),
                raw["volume"],
                round(saved["volume"], 4),
                saved["degenerate"],
                *facing(folder / "saved.npz"),
                *[warnings(x) for x in (raw, assembled, saved)],
                len(data[k]["rig"][0]) if data[k]["rig"] else 0,
                sha,
                " ".join(str(x["faces"]) for x in lods),
                "仅离线检查。近深度采样见 saved.jpg，实机闪烁、关节、外露挂载和补给待核",
            ]
        )
        pose(k)
    overview(KEYS + ["ZFPV100"], "pose")
    with (OUT / "inspection.csv").open("w", encoding="utf-8-sig", newline="") as f:
        table = csv.writer(f)
        table.writerow(
            "资源 源文件 参考目录 参考图片数 源面数 成品面数 回读面数 标定尺寸米 回读长米 宽米 高米 源有向体积 回读有向体积 回读退化面 X轴反向比例 Y轴反向比例 Z轴反向比例 源近深度像素 成品近深度像素 回读近深度像素 骨架节点 贴图SHA256 LOD面数 实测状态".split()
        )
        table.writerows(rows)
    provenance = []
    for meta in sorted(OUT.glob("*_?.json")):
        ref = json.loads(meta.read_text(encoding="utf-8-sig"))
        for i, item in enumerate(ref["refs"]):
            path = OUT / "refs" / ref["key"] / (meta.stem[-1] + str(i) + ".jpg")
            if path.exists():
                provenance.append(dict(path=path.relative_to(OUT).as_posix(), **item))
    (OUT / "references.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    write_gallery(rows)
    print(len(rows), "private materials,", len(provenance), "local references")


def write_gallery(rows):
    from html import escape

    manifest = json.loads((OUT.parents[1] / "mod/chi46.json").read_bytes())
    content = [
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>中国装备 0.46 · 模型检查</title><style>
    body{margin:auto;max-width:1150px;padding:2em 4%;font:16px/1.6 system-ui;color:#dfe8e6;background:#151b1d}
    small,aside{color:#98b6b4} h1{font-size:2rem} h2{margin:.15em 0} a{color:#ade0cb}
    summary{cursor:pointer;border-top:1px solid #415052;padding:1em 0;display:grid;gap:.4em;grid-template-columns:2fr 1fr 1fr;align-items:center}
    summary:hover{background:#243032} img{width:100%;height:auto} details[open]{padding-bottom:2em} nav{padding-bottom:1em}
    @media(max-width:740px){summary{grid-template-columns:1fr}}
    </style><body><small>RD MOD &nbsp; / &nbsp; CHI &nbsp; / &nbsp; 0.46</small><h1>中国装备模型检查</h1>
    <p>展开型号查看 6 个正交视图与 6 个斜视图。上图为离线材质采样，下图为骨架转动示意。橙红区域标记深度相近的表面。细小接缝也会产生标记，实际闪烁与动作仍需在游戏内确认。</p>
    <nav><a href="inspection.csv">逐项记录</a>　<a href="references.json">图片来源</a>　<a href="lods.json">LOD 与骨架回读</a></nav>"""
    ]
    for i, row in enumerate(rows):
        k = row[0]
        names = [esc for _, esc, key in manifest.values() if key == k]
        label = escape(
            " / ".join(names)
            or {
                "ZFPV100": "Type-100 SCV 独立 FPV",
                "LGKJ600": "空警-600 起落架",
                "LGAG600": "AG600 起落架",
                "AGI815A": "815A 电子侦察船",
                "ORCA": "虎鲸无人艇",
                "ORCAVT": "虎鲸舰载无人直升机",
            }.get(k, k)
        )
        dims = " × ".join(f"{float(a):.2f}" for a in row[8:11])
        content.append(f"""<details {"open" if i == 0 else ""}><summary><strong>＋　{label}</strong><span>{dims} m</span><small>{row[6]:,} 面 / 三级 LOD</small></summary>
        <aside>{escape(row[1])}　<a href="{k}/saved.jpg">导入回读</a>　<a href="{k}/rig.json">关节</a>　<a href="refs/{row[2]}/">{row[3]} 张参考图</a></aside>
        <p>成品材质采样</p><img loading="lazy" alt="{label} 材质检查" src="{k}/check.jpg">
        <p>关节转动示意</p><img loading="lazy" alt="{label} 关节示意" src="{k}/pose.jpg"></details>""")
    (OUT / "index.html").write_text("".join(content) + "</body></html>", encoding="utf8")


if __name__ == "__main__":
    report()
