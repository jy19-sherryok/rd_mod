"""Build the bilingual local reader from the installed game and the authored event index."""

import re
import struct
from pathlib import Path

from business import Edat, PC, WORK, dictionary, editor
from korea_events import extract, verify
from scenario_io import Scenario
import transport

DOC = Path(__file__).resolve().parents[2] / "docs/2nd-korean-war/README.md"
OUT = WORK.parent / "campaign-map-research/2nd-korean-war/README.md"
CAMPAIGN = "2nd_korean_war"
ROOT = "campdyn_" + CAMPAIGN + "\\"
LANGS = ("tc", "us")


def entry(archive, suffix):
    (key,) = [k for k in archive.entries if k.endswith(suffix)]
    return archive.get(key)


def strings(arc, suffix, lang):
    (key,) = [k for k in arc.entries if "\\" + lang + "\\" in k and k.endswith(suffix)]
    return {
        k.hex(): v.decode("utf-16-le")
        for k, v in dictionary(arc.get(key)).items()
        if k != bytes.fromhex("0000000000000080")
    }


def pair(arc, suffix):
    return [strings(arc, suffix, lang) for lang in LANGS]


def display(tables, key):
    if not key:
        return "—"
    values = [t[key].strip() for t in tables]
    return " / ".join(dict.fromkeys(values)) or "—"


def imports(db):
    pos, size = db.sections["TRAN"]
    end = pos + size
    strings = []
    while pos < end:
        (length,) = struct.unpack_from("<I", db.data, pos)
        pos += 4
        strings.append(bytes(db.data[pos : pos + length]).decode())
        pos += length

    def walk(pos):
        name, idx, n = struct.unpack_from("<3I", db.data, pos)
        if idx != 0xFFFFFFFF:
            yield idx, strings[name]
        for child in struct.unpack_from(f"<{n}I", db.data, pos + 12):
            yield from walk(pos + 12 + child)

    return dict(walk(db.sections["IMPR"][0]))


def sectors(arc, graph):
    suffix = ROOT + "leveldesignlocalisation.dic"
    keys = {v: k for k, v in strings(arc, suffix, "dev").items()}
    tables = pair(arc, suffix)
    scenario = Scenario(entry(Edat(PC / "48574/DataMap.dat"), ROOT + "leveldesign.scenario")).ndf
    rows = (scenario.read(i)[0] for i in range(len(scenario.objects)))
    lookup = {o["GUID"]: o["SectorName"] for o in rows if "SectorName" in o}
    result = {}
    for ref, o in graph.items():
        if o["type"] == "CampDynSector":
            guid = struct.pack(">4i", *(o[f"GUID{i}"] for i in range(1, 5))).hex()
            name = lookup[guid]
            result[name] = (display(tables, keys[name]), ref)
    assert len(result) == len(keys) == 41
    return result


def groups(arc, ndf):
    db = editor(entry(ndf, ROOT + "ndfscripting.ndfbin")).template
    tables = pair(arc, r"\battlegroup.dic")
    result = {}
    for i in range(len(db.objects)):
        if db.cls(i) != "TModularUnitDescriptor":
            continue
        obj = db.read(i)[0]
        key = obj.get("_ShortDatabaseName", "")
        if not key or "Cadavre" in key:
            continue
        mods = {k: db.read(v["ref"])[0] for k, v in obj["Modules"] if "ref" in v}
        bg = mods.get("BattleGroup", {})
        if "BattleGroupName" not in bg:
            continue
        p = mods.get("DynamicCampaignProducerModule", {})
        result[key] = dict(
            id=i,
            name=display(tables, bg["BattleGroupName"]),
            group=display(tables, p.get("DivisionName")),
            category=display(tables, p.get("Category")),
            country=bg.get("MotherCountry", "—"),
            price=p.get("Price", "—"),
        )
    return result


def rosters(ndf):
    alt = editor(entry(ndf, ROOT + "ndfscriptingforalternative1.ndfbin")).template
    names = imports(alt)
    config = alt.read(95)[0]
    pools = {}
    for field in ("PurchasableBattleGroupDescriptorList", "StartingBattleGroupDescriptorList"):
        for side, refs in sorted(config[field]):
            rows = []
            for ref in refs:
                item = alt.read(ref["ref"])[0]
                params = alt.read(item["InitialisationParameters"]["ref"])[0]
                rows.append(
                    (
                        names[item["Descriptor"]["import"]],
                        params.get("DepartureZone"),
                        params.get("ProductionSlot", "—"),
                    )
                )
            pools[field, side] = rows
    assert list(map(len, pools.values())) == [71, 42, 16, 56]
    plans = []
    for i in range(467, 474):
        item = alt.read(i)[0]
        plans.append((i, names[item["Descriptor"]["import"]], item["Date"], item["ZoneList"]))
    return pools, plans


def read_game():
    variants = extract()
    verify(variants)
    graph = variants["0110"]
    arc = Edat(PC / "48574/ZZ_Win.dat")
    ndf = Edat(PC / "131544/NDF_Win.dat")
    names = groups(arc, ndf)
    places = sectors(arc, graph)
    pools, plans = rosters(ndf)
    forms = transport.scan(ndf, CAMPAIGN)
    transport.verify(forms)
    dialogs = pair(arc, ROOT + r"scriptingforalternative1\localization.dic")
    return graph, names, places, pools, plans, forms["pairs"], dialogs


def table(out, headers, rows):
    out.extend(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)])
    for row in rows:
        assert len(row) == len(headers)
        cells = [str(s).replace("|", r"\|").replace("\n", " ") for s in row]
        out.append("| " + " | ".join(cells) + " |")
    out.append("")


def quote(text):
    return "\n".join(
        "> " + re.sub(r"([\\*_\[\]<>])", r"\\\1", line) + "  " for line in text.strip().splitlines()
    ).rstrip()


def token(name):
    value = 0
    for char in name:
        value = value * 64 + " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz".index(
            char
        )
    return value.to_bytes(8, "little").hex()


def check_labels(guide):
    arc = Edat(PC / "48574/ZZ_Win.dat")
    labels = {}
    for suffix, keys in (
        (r"\battlegroup.dic", "SKW_OBJ_P1 SKW_OBJ_P2 SKW_OBJ_P3 SKW_OBJ_S3"),
        (r"\interface_ingame.dic", "BR_TOTVICT BR_TOTDEF BR_MAJVICT BR_MINVICT BR_DRAW BR_MINDEF"),
        (r"\interface_outgame.dic", "EG_TOTVICT EG_TOTDEFE EG_MAJVICT EG_MINVICT EG_DRAW EG_MINDEFE"),
    ):
        tables = pair(arc, suffix)
        for key in keys.split():
            cn, en = (lang[token(key)].strip() for lang in tables)
            assert cn in guide and en in guide, key
            if key.startswith("BR_"):
                labels[en.title().replace(" ", "")] = f"{cn} / {en}"
    return labels


def add_dialogs(out, guide, graph, dialogs):
    ratings = check_labels(guide)
    index = re.findall(r"\[D(\d+) ([^\]]+)\]\(#d(\d+)\)", guide)
    titles = {i: title for i, title, _ in index}
    expected = {k[3:] for k, o in graph.items() if o["type"] == "DynamicCampaignPostDialog"}
    assert len(index) == len(expected) == 82 and titles.keys() == expected, (
        expected - titles.keys(),
        len(index),
    )
    assert all(i == target for i, _, target in index)
    out += [
        "## 逐段对白",
        "",
        "按上文首次出现的顺序排列。标题为中文提要，引用框保留游戏繁中和英文。头像字段是素材键。点“返回”可查看触发条件。",
        "",
    ]
    lines = {}
    for i, title, _ in index:
        o = graph["IR_" + i]
        (line,) = o["DialogLines"]
        tok = struct.pack("<Q", graph[line]["Line"]).hex()
        lines[i] = dialogs[0][tok].strip()
        button = display(dialogs, struct.pack("<Q", o["Button1Text"]).hex())
        assert (
            o["Action1"] == "None" and display(dialogs, struct.pack("<Q", o["Button2Text"]).hex()) == "—"
        )
        portraits = "、".join(
            f"`{o[f]}`" for f in ("GrandPortrait", "GrandPortraitGauche", "PetitPortrait") if o[f]
        )
        after = o["Action0"]
        dest = after[3:]
        if dest in titles:
            after = f"[D{dest} {titles[dest]}](#d{dest})"
        elif after != "None":
            after = ratings[graph[after]["VictoryType"].split(".")[-1]] + "（结算）"
        else:
            after = "返回所属事件链"
        out += [f"### D{i}", "", f"**{title}** · [返回](#ref{i}) · `{line}` · {portraits}", ""]
        for label, lang in zip(("繁中", "English"), dialogs):
            assert lang[tok].strip()
            out += [f"**{label}**", "", quote(lang[tok]), ""]
        out += [f"按钮 **{button}** → {after}", ""]
    assert lines["515"] == lines["516"]
    comparison = []
    table(
        comparison,
        ["[撤离成功 D389](#d389)", "[青岛线 D515](#d515) 与 [清津线 D516](#d516)"],
        [[lines["389"], lines["515"]]],
    )
    heading = "## 目标与结局"
    assert guide.count(heading) == 1
    guide = guide.replace(heading, "\n".join(comparison) + "\n" + heading)
    return re.sub(r"\[D(\d+) ", r'<a id="ref\1"></a>[D\1 ', guide)


def add_tables(out, graph, names, places, pools, plans, forms, guide):
    def place(key):
        return places[key][0]

    def label(key):
        name = names[key]["name"]
        return name + "（原表占位）" if name.startswith("SKW_") else name

    out += ["## 地图地名", "", "按地图区块 GUID 匹配，最右列便于反查事件。", ""]
    table(
        out,
        ["繁中 / 英文", "场景名", "脚本区块"],
        [(v, key, ref) for key, (v, ref) in sorted(places.items())],
    )
    actions = {}
    for ref, obj in graph.items():
        for field in ("Pawn", "PawnName", "BattleGroupName"):
            if field not in obj:
                continue
            key = obj[field]
            kind = (
                obj["type"]
                .replace("DynamicCampaign", "")
                .replace("ConditionIsPawn", "")
                .replace("Descriptor", "")
            )
            verb = {
                "InSector": "进入",
                "OnMap": "在场",
                "Destroyed": "被摧毁",
                "Spawn": "出场",
                "LockPurchasableBattleGroup": "关闭",
                "UnlockPurchasableBattleGroup": "开放",
            }[kind]
            actions.setdefault(key, []).append(verb + ref[3:])
    assert len(actions) == 103
    assert all(names[key]["name"] in guide for key in actions.keys() | {r[1] for r in plans})
    out += [
        "## 编制索引",
        "",
        "103 个事件直接引用的编制。这里列的是具体动作或条件编号，上文多列其所在的整条事件链。相同名字可按国家和脚本键区分。",
        "",
    ]
    table(
        out,
        ["显示名", "国家", "脚本键", "用途与节点"],
        [(label(k), names[k]["country"], f"`{k}`", "、".join(actions[k])) for k in sorted(actions)],
    )
    for (field, side), rows in pools.items():
        heading = ("蓝方" if side == 0 else "红方") + (
            "购买池" if field.startswith("Purchasable") else "开局编制"
        )
        out += [
            f"## {heading}",
            "",
            f"共 {len(rows)} 条，按场景清单顺序列出。价格为描述中的政治点，开局编制不会因此扣费。空缺以 — 标记。原表占位表示两个语言版本都只提供内部字符串。",
            "",
        ]
        table(
            out,
            ["显示名", "上级 / 菜单分组", "分类", "点数", "出发区", "槽位", "脚本键"],
            [
                (
                    label(k),
                    names[k]["group"],
                    names[k]["category"],
                    names[k]["price"],
                    place(zone),
                    slot,
                    f"`{k}`",
                )
                for k, zone, slot in rows
            ],
        )
    out += ["## 预购表", ""]
    table(
        out,
        ["记录", "日期", "显示名", "区域", "脚本键"],
        [(i, date, label(k), "、".join(map(place, zones)), f"`{k}`") for i, k, date, zones in plans],
    )
    out += ["## 运输对照", ""]
    table(
        out,
        ["方式", "本体名", "运输名", "本体对象与键", "运输对象与键"],
        [
            (
                "海运" if a["needed"] == 1 else "空运",
                label(a["name"]),
                label(b["name"]),
                f"{a['id']} `{a['name']}`",
                f"{b['id']} `{b['name']}`",
            )
            for pair in forms
            for a, b in [(pair["source"], pair["target"])]
        ],
    )


def main():
    graph, names, places, pools, plans, forms, dialogs = read_game()
    guide = DOC.read_text(encoding="utf8").replace(
        "../../build/campaign-map-research/2nd-korean-war/README.md#", "#"
    )
    body = []
    guide = add_dialogs(body, guide, graph, dialogs)
    add_tables(body, graph, names, places, pools, plans, forms, guide)
    result = guide.rstrip() + "\n\n" + "\n".join(body)
    anchors = set(re.findall(r'<a id="([^"]+)">', result))
    anchors.update(s.lower() for s in re.findall(r"^#{1,6} (.+)$", result, re.M))
    missing = set(re.findall(r"\]\(#([^)]+)\)", result)) - anchors
    if missing:
        raise ValueError(f"Unresolved links: {missing}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(result, encoding="utf8")
    print(
        OUT,
        "82 dialogs in TC/US, 41 sectors, 103 referenced groups, 113 purchases, 72 starters, 7 plans, 18 pairs",
    )


if __name__ == "__main__":
    main()
