"""Measure primary NDF mesh alternatives, including hidden transport and deck copies.

This reads unrounded SPK envelopes. Neither a box around a static rotor nor the
length of a gun-forward tank is a fuselage or hull measurement.
"""

import argparse
import csv
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path
import shutil
import struct
import sys

import numpy as np

DEV = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(DEV / "tools" / sub) for sub in ("runtime", "model_probe", "controller", ".")]
# ruff: noqa: E402
from fpv.build_data import Edat, MEMBER
from weapon_targets import apron, weapon_icons
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import appearance, mesh
from rotary_scale import PRECALIBRATED, MI8, GROUND

STAGE = DEV / "build/weapon-targets"
OUTPUT = DEV / "build/chi49/scale"
METRIC = {"地面": "M1A2", "旋翼": "Mi-8T", "舰艇": "071"}
TARGETS = {
    "Z100": 9.485,
    "Z100FS": 7.39,
    "Q15": 9.2,
    "Z99A": 11,
    "Z99B": 11,
    "Z96B": 10.65,
    "ZTL11": 9.716,
    "ZTD05": 9.5,
    "ZBD04A": 7.2,
    "ZBL09": 8,
    "Z09CMD": 8,
    "Z10CMD": 8,
    "Z09REC": 8,
    "ZSL10": 8,
    "MSAPC": 5.8,
    "MSLOG": 5.8,
    "MSAT": 5.35,
    "MSREC": 5.35,
    "MSCMD": 5.35,
    "LPD071": 210,
    "AGI815A": 132.6,
    "ORCA": 58,
}
ROTOR = {"Z10H": 13.5, "Z10AH": 13.5, "Z18F": 18.9, "Z19H": 11.93, "Z21H": 15.56, "ORCAVT": 7.57}
ROTOR.update({k: 18.9 if k.startswith("Z8") else 16.36 for k in PRECALIBRATED})
REF = {
    "Z19H": "直-19 参考盘径",
    "Z21H": "估算值，沿用改型方案",
    "ORCAVT": "据用户模型估算",
    "Z18F": "直-8 系参考盘径",
    "Z10H": "采用 13.5 米口径",
    "Z10AH": "采用 13.5 米口径",
}


def data_files(args):
    if args.mods:
        return (
            args.mods / "unfinished_business/131547/NDF_Win.dat",
            args.mods / "ztz85iia_model_probe/130278/131544/ZZ_1.dat",
        )
    return STAGE / "NDF_Win.dat", STAGE / "c625/130278/131544/ZZ_1.dat"


def collect(ndf, zz, report):
    d = APSEditor(Edat(ndf).get(MEMBER)).db
    spk = Edat(zz).get(r"pc\mesh\pack\gfxdescriptor\mesh_all.spk")
    start, size, n = struct.unpack_from("<III", spk, 52)
    bounds = {
        k: np.array(struct.unpack_from("<6f", spk, p + 8)).reshape(2, 3)
        for k, p in apron.directory(spk, start, start + size)
    }
    assert len(bounds) == n
    w = weapon_icons.names(STAGE)
    catalog = {x["ref"] for x in d.read(report["c625"]["catalog"])["PlayableUnits"]}
    formal = {c["unit"]: c["name"] for c in report["china"]["cards"]}
    land, navy = report["landing"], report["naval"]
    fleet = [navy, land, land["orca"]]
    deck = {v["option"] for v in fleet}
    extra = {v[k] for v in fleet for k in ("main", "ship", "heli", "option")} | {navy["solo"]}
    custom = (
        set(formal) | extra | {c["unit"] for k in ("airdrop", "landing", "naval") for c in report[k]["cards"]}
    )
    records = {}
    omitted = []
    for i in sorted(catalog | custom):
        u = d.read(i)
        m = dict(u["Modules"])
        if "GroupeCombat" in m or "AttacheAeroport" in m:
            continue
        move = u.get("UnitMovingType")
        if not move and i not in custom:
            omitted.append(i)
            continue
        typ = (
            "旋翼"
            if "HeliApparence" in m or i in deck
            else "舰艇"
            if move == 9 or (u.get("Factory") == 12 and move in (7, 8))
            else "地面"
        )
        a = d.read(appearance(d, m["ApparenceModel"]))

        def filename(ref):
            return d.read(ref["ref"])["FileName"].lower()

        first = filename(mesh(d, a))
        paths = dict.fromkeys(
            [first]
            + [
                filename(d.read(x["ref"])["MeshDescriptor"])
                for x in a["DepictionAlternatives"]
                if d.read(x["ref"]).get("MeshDescriptor")
            ]
        )
        ext = np.stack([bounds[p][1] - bounds[p][0] for p in paths])
        assert np.isfinite(ext).all() and (ext > 0).all(), (i, first)
        name = formal.get(i) or w.get(u.get("NameInMenuToken")) or u.get("AliasName") or str(i)
        key = first.split("/")[-1].split(".")[0].upper()
        if key.startswith("ZZ_XJU9_"):
            key = key[8:].removesuffix("_CHI")
        records[i] = dict(
            uid=i,
            scope="模组" if i in custom else "原版",
            nation=u.get("MotherCountry"),
            kind=typ,
            name=name.strip(),
            key=key,
            first=first,
            paths=list(paths),
            raw=ext.tolist(),
        )
    for v in fleet:
        for x, y in (("ship", "main"), ("heli", "option")):
            assert records[v[x]]["paths"] == records[v[y]]["paths"]
    refs = {"地面": 19391, "旋翼": 20462, "舰艇": land["main"]}
    ax, ay, _ = records[19391]["raw"][0]
    factors = {
        "地面": (ax / (387 * 0.0254) + ay / (144 * 0.0254)) / 2,
        "旋翼": records[20462]["raw"][0][0] / 25.24,
        "舰艇": records[land["main"]]["raw"][0][0] / 210,
    }
    assert abs(factors["地面"] - GROUND) < 0.05 and abs(factors["旋翼"] - MI8) < 0.01
    return records, factors, refs, omitted


def local_model(k):
    for sub in ("chi47", "china-next"):
        root = DEV / "build" / sub / k
        if (root / "export.npz").exists() and (root / "rig.json").exists():
            return root


def metrics(record, factor):
    from batch46_assemble import LENGTH
    from rotary_scale import units

    k = record["key"]
    dims = np.array(record["raw"]) / factor
    delta = float((np.abs(dims / dims[0] - 1)).max() * 100)
    value, goal = dims[0][0], TARGETS.get(k)
    label = "既定全长"
    note = ""
    if k in ("MSLOG", "MSAPC"):
        note = "长轴构型，实际子型待核"
    if k in ("MSAT", "MSREC", "MSCMD", "PCP001"):
        note = "短车体方案，实际子型待核"
    if k == "LPD071":
        note = "舰艇测量基线，排除独立尾门"
    if k == "MI_8T":
        note = "沿用原版米-8T 供体，保留不同资产的差异"
    if k in ("FPVR", "FPVFO"):
        note = "微型 FPV，选择器只用一个网格"
    if k in ("ZSL10", "Z10CMD", "Z09REC", "EWV", "PLL09"):
        label, value, goal = "同底盘宽度", dims[0][1], 3.01
    if k in ("SX2300", "PCL161", "PCL161L"):
        note = "含外部附件，未将总宽当成轮距"
    if record["kind"] == "舰艇" and k in LENGTH:
        goal = LENGTH[k]
    if k == "JARI":
        goal = 15.0
    if record["kind"] == "地面" and k in LENGTH:
        goal = LENGTH[k]
    root = local_model(k) if record["scope"] == "模组" else None
    body = None
    if root:
        with np.load(root / "export.npz") as a:
            v, g = a["v"], a["parts"]
        meta = json.loads((root / "rig.json").read_bytes())
        multiplier = units(k, meta["kind"]) / factor
        if k in ROTOR:
            r = g == "Helice_LS_1"
            # A translation of the shaft in Z does not change the XY radius.
            p = np.array(meta["nodes"]["Helice_LS_1"][1])
            diameter = 2 * np.linalg.norm((v[r] - p)[:, :, :2], axis=2).max()
            # Rescale by the packed vs. authored longitudinal extent so the
            # pre-fix audit can also detect a wrong export unit.
            multiplier = dims[0][0] / np.ptp(v[:, :, 0])
            label, value, goal = "主旋翼直径", diameter * multiplier, ROTOR[k]
            note = REF.get(k, "直-8 系参考盘径" if k.startswith("Z8") else "直-20 族估计盘径")
            body = np.ptp(v[~np.char.startswith(g, "Helice")][:, :, 0]) * multiplier
        elif (g == "Chassis").any():
            body = np.ptp(v[g == "Chassis"][:, :, 0]) * multiplier
        if goal is None:
            label, goal = "装配包围盒", np.ptp(v[:, :, 0])
    if goal is None:
        label = "只测外包"
        if not note:
            note = "保留原版外观" if "zz_xju9_" not in record["first"] else "缺独立尺寸依据"
    error = None if not goal else (value / goal - 1) * 100
    return dict(
        lods=dims.tolist(),
        spread=delta,
        length=body,
        label=label,
        goal=goal,
        value=value,
        error=error,
        note=note,
    )


def output(path, labels, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([labels, *rows])


def num(v):
    return "" if v is None else f"{v:.3f}"


def generate(args):
    report = json.loads((STAGE / "report.json").read_bytes())
    records, factors, refs, omitted = collect(*data_files(args), report)
    args.out.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    all_rows = []
    for i, r in records.items():
        factor = factors[r["kind"]]
        if r["scope"] == "模组":
            groups[r["first"]].append(i)
        for j, path in enumerate(r["paths"]):
            all_rows.append(
                [
                    i,
                    r["scope"],
                    r["nation"],
                    r["kind"],
                    r["name"],
                    METRIC[r["kind"]],
                    j,
                    *map(num, np.array(r["raw"][j]) / factor),
                    *map(num, r["raw"][j]),
                    path,
                ]
            )
    output(
        args.out / "all_lods.csv",
        [
            "ID",
            "范围",
            "国家",
            "分类",
            "单位",
            "基准",
            "网格序号",
            "长 m",
            "宽 m",
            "高 m",
            "X",
            "Y",
            "Z",
            "网格",
        ],
        all_rows,
    )
    overview, index = [], {}
    previous = json.loads(args.before.read_bytes())["models"] if args.before else {}
    failures = []
    for path, ids in groups.items():
        r = records[ids[0]]
        assert all(records[i]["paths"] == r["paths"] and records[i]["kind"] == r["kind"] for i in ids)
        k = r["key"]
        entry = metrics(r, factors[r["kind"]])
        old = previous.get(k, {})
        length = entry["lods"][0][0]
        if old:
            entry["before"] = old["lods"][0][0]
            entry["old_dims"] = old["lods"][0]
        custom = "zz_xju9_" in path
        # Original game proxies have intentionally simplified distant shapes.
        if custom and (entry["spread"] > 0.1 or (len(r["paths"]) != 3 and k not in ("FPVFO", "FPVR"))):
            failures.append(k + " LOD")
        if args.strict and custom and entry["error"] is not None and abs(entry["error"]) > 2:
            failures.append(k + " size")
        if args.strict and k in ROTOR and abs(entry["error"]) > 1.5:
            failures.append(k + " rotor")
        if args.strict and entry["label"] == "同底盘宽度" and abs(entry["error"]) > 0.5:
            failures.append(k + " width")
        names = " / ".join(dict.fromkeys(records[i]["name"].replace("#command ", "") for i in ids))
        entry.update(kind=r["kind"], key=k, ids=ids, names=names, custom=custom)
        assert k not in index
        index[k] = entry
        overview.append(
            [
                r["kind"],
                names,
                "自有" if custom else "原版",
                k,
                len(ids),
                len(r["paths"]),
                num(entry.get("before")),
                num(length),
                num(old["lods"][0][1] if old else None),
                *map(num, entry["lods"][0][1:]),
                num(entry["length"]),
                num(entry["spread"]),
                entry["label"],
                num(entry["value"]),
                num(entry["goal"]),
                num(entry["error"]),
                entry["note"],
            ]
        )
    if args.strict:
        assert set(ROTOR) <= set(index)
    labels = [
        "类别",
        "兵牌与实例",
        "外观",
        "编号",
        "引用数",
        "网格数",
        "原长",
        "全长",
        "原宽",
        "全宽",
        "全高",
        "固定部分长",
        "LOD 最大差 %",
        "比较项",
        "测量",
        "参考",
        "偏差 %",
        "说明",
    ]
    overview.sort(key=lambda row: (list(METRIC).index(row[0]), row[1]))
    counts = Counter(i["kind"] for i in index.values())
    print(
        "References",
        factors,
        "models",
        counts,
        "instances",
        sum(map(len, groups.values())),
        "all",
        len(records),
        "LOD references",
        len(all_rows),
        "retail buildings",
        len(omitted),
    )
    print("Checks", Counter(x["label"] for x in index.values()), "issues", failures)
    output(args.out / "models.csv", labels, overview)
    out = dict(
        version=report["version"], factors=factors, refs=refs, models=index, excluded_buildings=omitted
    )
    (args.out / "audit.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=float), encoding="utf8"
    )
    html_report(args.out, out, labels, overview)
    if failures:
        raise ValueError(failures)


def html_report(dest, info, labels, rows):
    def cell(tag, val):
        return f"<{tag}>{escape(str(val))}</{tag}>"

    header = "".join(cell("th", x) for x in labels)
    contents = []
    for row in rows:
        changed = row[6] and any(abs(float(row[j]) - float(row[j + 1])) > 0.01 for j in [6, 8])
        flag = "changed" if changed else "normal"
        cells = [cell("td", x) for x in row]
        root = local_model(row[3])
        if changed and root:
            links = []
            for stem, text in (("check", "装配"), ("saved", "回读"), ("pose", "转动")):
                src = root / (stem + ".jpg")
                if src.is_file():
                    target = dest / "views" / (root.name + "-" + src.name)
                    target.parent.mkdir(exist_ok=True)
                    shutil.copyfile(src, target)
                    links.append(f'<a href="views/{escape(target.name)}">{text}</a>')
            if links:
                cells[1] = f"<td>{escape(row[1])}<br>{'　'.join(links)}</td>"
        contents.append(f'<tr class="{flag}">' + "".join(cells) + "</tr>")
    scale = "　·　".join(f"{METRIC[k]}　{v:.3f}" for k, v in info["factors"].items())
    link = (
        '<a href="../z8g-compare.png">直-8G 舱门对照</a>　'
        if (dest.parent / "z8g-compare.png").is_file()
        else ""
    )
    doc = f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<title>红龙 · 单位尺寸复核</title>
<style>
body{{margin:28px;font:14px 'Microsoft YaHei',sans-serif;color:#21364a;background:#f5f7f9}}
h1{{font-size:26px}}h2{{font-size:17px;font-weight:500}}p{{line-height:1.8;max-width:1080px}}
a{{color:#156857}}input,select{{padding:8px;border:1px solid #bac7cd;border-radius:5px;margin-right:8px}}
section{{overflow:auto;max-height:65vh;border:1px solid #c7d6dc;background:white;margin-top:16px}}
table{{border-collapse:collapse;white-space:nowrap;font:13px 'Microsoft YaHei';font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:8px;border-bottom:1px solid #dfe9ec}}
th{{position:sticky;top:0;background:#244256;color:white}}td:nth-child(2),td:last-child{{text-align:left}}
td:nth-child(2){{max-width:380px;white-space:normal;min-width:150px}}.changed{{background:#e2f5eb}}
tbody tr:hover{{background:#fff5cd}}
section:not(.detail) :is(th,td):is(:nth-child(3),:nth-child(4),:nth-child(5),:nth-child(6),:nth-child(12),:nth-child(13)){{display:none}}
</style>
<h1>红龙　地面、旋翼与舰艇尺寸复核</h1>
<h2>{scale}　游戏单位 / 米</h2>
<p>按主网格合并同一外观的不同兵牌。尺寸均以米表示。浅绿行表示本轮长度或宽度有变化。
全长、全宽、全高包括静止桨叶、炮管、天线等主网格内附件。旋翼直径按桨尖与轴心的距离计算。
固定部分长按底盘骨骼或去除桨叶的机身计算，空格表示未取得可比数据。
“装配包围盒”仅检查导入前后是否保持一致，其余参考值包括同系列估值与项目既定尺寸。
LOD 最大差为各级相对主网格的最大轴向差异。</p>
<p>{link}<a href="models.csv">主表 CSV</a>　<a href="all_lods.csv">各国逐级测量 CSV</a>　<a href="audit.json">复核明细 JSON</a></p>
<input type="search" id="q" placeholder="搜索兵牌或网格名称">
<select id="category"><option value="">全部类型</option><option>地面</option><option>旋翼</option><option>舰艇</option></select>
<label><input type="checkbox" id="only">只看调整项</label>　<label><input type="checkbox" id="detail">展开模型与 LOD</label>　<output id="count"></output>
<section><table><thead><tr>{header}</tr></thead><tbody>{"".join(contents)}</tbody></table></section>
<script>
function filterRows(){{
 const q=document.querySelector('#q').value.trim().toLowerCase();
 const c=document.querySelector('#category').value;
 const changed=document.querySelector('#only').checked;
 document.querySelector("section").classList.toggle("detail", document.querySelector("#detail").checked);
 let n=0;
 for(const tr of document.querySelectorAll('tbody tr')){{
 tr.hidden=(c && c!==tr.cells[0].textContent)||!tr.textContent.toLowerCase().includes(q)
 ||(changed && !tr.classList.contains('changed'));
 if(!tr.hidden)n++;
 }}
 document.querySelector('#count').textContent=n+' / {len(rows)} 套外观';
}}
document.addEventListener('input',filterRows);filterRows();
</script></html>"""
    (dest / "index.html").write_text(doc, encoding="utf8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUTPUT)
    ap.add_argument("--mods", type=Path, help="Installed mods directory, in the standard campaign-last order")
    ap.add_argument("--before", type=Path, help="Earlier audit.json for the change column")
    ap.add_argument("--strict", action="store_true")
    generate(ap.parse_args())
