"""Review only. Do not promote an assembly audit to an in-game observation."""

from batch47_sources import OUT, source
from batch47_import import KEYS
from batch46_source import ART
import batch46_record as check
import numpy as np, sys, json, hashlib, csv, html
import batch47_air

check.AIR = batch47_air.keys
check.TEL = set(check.TEL) | {"HQ11", "HQ16A", "HQ16FE", "HQ16B"}


def family(k):
    return "DF17" if k == "DF17R" else k.removeprefix("LG")


def assess(file):
    v = np.load(file)["v"].astype("f")
    assert np.isfinite(v).all(), file
    xyz = np.ascontiguousarray(v.round(5))
    xyz[xyz == 0] = 0
    ids = np.unique(xyz.view("V12"), return_inverse=True)[1].reshape(-1, 3)
    faces = np.sort(ids, axis=1)
    oriented = np.take_along_axis(ids, (ids.argmin(1)[:, None] + np.arange(3)) % 3, axis=1)
    coincident = len(v) - len(np.unique(faces, axis=0))
    same = len(v) - len(np.unique(oriented, axis=0))
    return dict(
        faces=len(v),
        size=np.ptp(v, (0, 1)).tolist(),
        coincident=coincident,
        same_winding=same,
        backface=check.facing(file),
    )


def origins(k):
    info = json.loads((OUT / k / "rig.json").read_bytes())
    src = [v[0] for v in info["source"]]
    if k in ("PCL171", "PCL181"):
        src.append("PCL181")
    return list(dict.fromkeys(src))


def inspect(keys):
    for k in keys:
        root = OUT / k
        check.pose(k)
        stats = {}
        for stage in ("prepared", "export", "saved"):
            file = root / (stage + ".npz")
            if not file.exists():
                continue
            stats[stage] = assess(file)
        for name in origins(k):
            original = OUT / name / "source-inspect.json"
            if not original.exists():
                original.write_text(json.dumps(assess(OUT / name / "raw.npz")))
            stats[name] = json.loads(original.read_bytes())
        (root / "inspect.json").write_text(json.dumps(stats))
        row = stats["export"]
        print(
            k,
            row["coincident"],
            row["same_winding"],
            stats.get("saved", {}).get("same_winding", "-"),
            max(row["backface"]),
            flush=True,
        )


def describe(k):
    if k.startswith("LG"):
        return "单独的军械库起落架。接地点与主机的地面挂点分开检查。"
    return {
        "JARI": "按早期 15 米验证艇重建单体船身、桅杆和遥控炮。供体主炮的通道是 2，炮座和发射点均采用同一通道。",
        "KJ3K": "沿用运-20 和原有坐标，自建雷达背架和圆盘。候选型号，外形为推测。起落架内柱端面已收进外套。",
        "Z20F": "沿用直-20 机体，转接海军型部件，单独处理灰色涂装。",
        "Z8G": "以项目直-8 为基础，修正原始双面壳去重后的反向面。",
        "BZK5": "候选文件为近似机型。保留部分主翼与机身，按双尾梁轮廓重建尾部。",
        "EQ2102": "货厢面朝向已按连通部件修正，另制驾驶室和三轴底盘。",
        "FPVR": "仅军械库预览。桨盘与机身独立。",
        "FPVFO": "与无线型共用来源，另制线轴。仅军械库预览。",
        "DF17": "弹体和车身分离，裸架挂点为 AA_1_1，需实战复核发射和补给。",
        "DF17R": "单独的挂载模型，坐标相对于发射架。用发射车图作对照。",
        "CHV": "巡飞弹发射车。战斗弹体保留项目已有模型。",
        "SU35": "去除样弹，改为按挂载方案显示。武器发射后的空架待实战确认。",
        "GJ2": "推进桨独立。攻击-2 与翼龙 I 分开，空架待实战确认。",
        "Z10H": "保留机身和挂架，重建旋翼及机炮活动部分，清除桨毂重面。",
        "Z10AH": "另用第二套直-10 机体，重建旋翼及机炮活动部分，清除桨毂重面。",
        "HQ11": "行军姿态与竖起姿态分开，雷达另用独立关节。",
        "WZ7": "按联翼布局自建。进排气口、翼面细节及底部为近似。",
        "FOB": "自建物资堆场，原有碰撞和补给模块不变。",
    }.get(k, "转接独立发射架，按竖起姿态检查支撑与铰座。" if k.startswith("HQ16") else "")


def report():
    htmlout = [
        '<!doctype html><meta charset="utf-8"><title>中国模型第三批离线检查</title>',
        "<style>body{background:#1d272d;color:#cbd7dc;font:15px system-ui;margin:2rem}a{color:#ace5f7}h2{border-top:1px solid #587086;padding-top:20px}img{vertical-align:top} section{display:flex;flex-wrap:wrap;gap:8px}p{max-width:78em;line-height:1.65}a{margin-right:12px}</style>",
        "<h1>中国模型第三批 · 离线检查</h1><p>图组含前后、左右、顶底和六个斜视角。红色代表前两层深度很接近，部分属于几何边缘。蓝色为俯仰件或旋转件，黄绿色为转台。仅有照片的方向可作外形对照。底面、内侧、遮挡处与未公开细节按近似处理。关节图为离线摆姿，实战仍需复核。</p>",
    ]
    catalog = json.loads((OUT.parents[1] / "mod/chi47.json").read_bytes())
    aliases = {k: " / ".join(name for _, name, key in catalog.values() if key == family(k)) for k in KEYS}
    aliases["CHV"] = "CH-901"
    htmlout.append(
        "<p>资料图含实物、模型及近似机型，仅作轮廓对照。尺寸含天线、炮管或旋翼。数据表按模型记录原件、缩放、近重面及各级检查。</p><nav>"
        + "".join(f'<a href="#{k}">{k}</a> ' for k in KEYS if not k.startswith("LG"))
        + "</nav>"
    )
    rows = []
    seen = set()
    provenance = {}
    refs = {}
    lods = json.loads((OUT / "lods.json").read_bytes()) if (OUT / "lods.json").is_file() else {}
    for k in KEYS:
        root = OUT / k
        key = family(k)
        refs[key] = []
        for f in sorted(OUT.glob(key + "_?.json")):
            entries = json.loads(f.read_text(encoding="utf-8-sig"))["refs"]
            for j, r in enumerate(entries):
                path = OUT / "refs" / key / (f.stem[-1] + str(j) + ".jpg")
                if path.exists():
                    refs[key].append({**r, "path": path.relative_to(OUT).as_posix()})
        pics = refs[key]
        assert pics, key
        meta = json.loads((root / "rig.json").read_bytes())
        hash = hashlib.sha256((ART / (k + "_paint.png")).read_bytes()).hexdigest()
        assert hash not in seen, k
        seen.add(hash)
        sources = origins(k)
        checks = json.loads((root / "inspect.json").read_bytes())
        finished = k in lods and "saved" in checks
        size = checks["saved" if finished else "export"]["size"]
        notes = " ".join(f"{v:.3f}" for v in size)
        htmlout.append(
            f'<h2 id="{k}">{k} · {html.escape(aliases[k])}</h2><p>{notes} 米 · {describe(k)}</p><p>参考图 {len(pics)} 张 · 组装源 {", ".join(sources) or "按照片自建"} · '
            + ("已回读三级 LOD" if finished else "尚未验证成包")
            + "</p>"
        )
        metrics = checks["saved" if finished else "export"]
        htmlout.append(
            f"<p>三角面 {metrics['faces']:,} · 同向重面 {metrics['same_winding']} · 反向重面 {metrics['coincident'] - metrics['same_winding']} · 三轴背面在前像素比 {metrics['backface']}。反向重面按单面渲染保留，近共面像素见图。<br>原件缩放与轴序 {html.escape(str(meta['source']))}。</p>"
        )
        imgs = []
        for a in sources:
            if a not in provenance:
                asset = source(a)
                with asset.open("rb") as fp:
                    provenance[a] = dict(
                        path=str(asset), sha256=hashlib.file_digest(fp, "sha256").hexdigest()
                    )
            orig = json.loads((OUT / a / "source.json").read_bytes())
            assert len(orig["views"]) == 12
            imgs.append((a + "/source.jpg", a + " 源件"))
        for stage, label in [("check", "组装"), ("pose", "摆姿"), ("saved", "回读")]:
            f = root / (stage + ".json")
            if not f.exists():
                continue
            assert len(json.loads(f.read_bytes())["views"]) == 12
            imgs.append((k + "/" + stage + ".jpg", label))
        htmlout.append("".join(f'<a href="{src}">{name}</a>' for src, name in imgs))
        htmlout.append(
            "<section>"
            + "".join(
                f'<a href="{src}"><img width="492" loading="lazy" src="{src}"></a>'
                for src, name in imgs
                if src.startswith(k + "/") and "source" not in src
            )
            + "</section>"
        )
        htmlout.append(
            "<section>"
            + "".join(
                f'<a href="{p["path"]}"><img loading="lazy" height="85" src="{p["path"]}"></a>' for p in pics
            )
            + "</section>"
        )
        if finished:
            assert len(lods[k]["lods"]) == 3 and all(
                rec["faces"] == checks["saved"]["faces"] for rec in lods[k]["lods"]
            )
        rows.append(
            [
                k,
                " ".join(sources),
                len(pics),
                notes,
                *(json.dumps(checks.get(stage, {})) for stage in ("prepared", "export", "saved")),
                hash,
                finished,
                json.dumps({name: checks[name] for name in sources}),
                json.dumps(meta["source"]),
            ]
        )
    with (OUT / "inspection.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "模型",
                "源件",
                "参考图数",
                "长宽高米",
                "组装",
                "导出",
                "工具回读",
                "贴图 SHA256",
                "三级LOD已回读",
                "原件未校正",
                "比例和轴序",
            ]
        )
        w.writerows(rows)
    (OUT / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=1), encoding="utf8"
    )
    (OUT / "references.json").write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf8")
    (OUT / "index.html").write_text("\n".join(htmlout), encoding="utf8")
    print("Assets", len(rows), "Unique maps", len(seen), "Verified", sum(row[-3] for row in rows))


if __name__ == "__main__":
    if "index" in sys.argv:
        report()
    else:
        inspect(sys.argv[1:] or KEYS)
