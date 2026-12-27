"""Read the installed cards and strategic templates without writing game data."""

import csv
import re
from functools import lru_cache
from pathlib import Path

from business import BASE, MOD, ORDER, PC, TARGET, TIER, UNITS, Edat, editor
from korea_guide import ROOT, entry, imports, strings
from taipei import GFX, symbols


COUNTRIES = dict(
    CHI="中国",
    US="美国",
    TW="台湾",
    SA="南非",
    URSS="苏联",
    NK="朝鲜",
    ROK="韩国",
    JAP="日本",
    RDA="东德",
    RFA="德国",
    TCH="捷克斯洛伐克",
    POL="波兰",
    UK="英国",
    FR="法国",
    CAN="加拿大",
    ANZ="澳新",
    ISR="以色列",
    ITA="意大利",
    DAN="丹麦",
    FIN="芬兰",
    HOL="荷兰",
    NOR="挪威",
    SWE="瑞典",
    YUG="南斯拉夫",
)
FACTORIES = {
    3: "后勤",
    6: "步兵",
    7: "固定翼",
    8: "车辆",
    9: "坦克",
    10: "侦察",
    11: "直升机",
    12: "海军",
    13: "火炮",
    14: "防空",
    15: "空运",
}
MESHES = Path(__file__).parents[1] / "story/pawn_models.csv"
STOCK = PC / "131544/NDF_Win.dat"
LABELS = PC / "48574/ZZ_Win.dat"


def active_files():
    enabled = (
        ORDER.read_text(encoding="utf-8-sig").splitlines() if ORDER.is_file() else []
    )
    for mod in reversed(enabled):
        if mod == MOD:
            return TARGET / TIER / "NDF_Win.dat", TARGET / TIER / "ZZ_Win.dat"
        if mod == BASE.name:
            return BASE / "131544/NDF_Win.dat", UNITS
    return STOCK, LABELS


def cards(graph, labels):
    """Keep the menu token's displayed text separate from the inline icons."""
    tables = [strings(labels, r"\unites.dic", lang) for lang in ("tc", "us")]
    playable = {r["ref"] for r in graph.read(18632)[0]["PlayableUnits"]}
    result = {}
    for i in range(len(graph.objects)):
        if graph.cls(i) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        u = graph.read(i)[0]
        if "Factory" not in u:
            continue
        token = u.get("NameInMenuToken")
        raw = next((t[token].strip() for t in tables if t.get(token, "").strip()), "")
        name = re.sub(r"#(?:command|reco[123])\b", "", raw).strip()
        country = u["MotherCountry"]
        flag = u.get("TextureMotherCountryForInterface", {})
        if country == "SA" and "ref" in flag:
            if (
                graph.read(flag["ref"])[0]
                .get("FileName", "")
                .upper()
                .endswith("/ROC_FLAG.PNG")
            ):
                country = "TW"
        carrier = dict(u["Modules"]).get("Transportable", {}).get("ref")
        options = (
            graph.read(carrier)[0].get("TransportListAvailableForSpawn", [])
            if carrier
            else []
        )
        result[i] = dict(
            id=i,
            name=name or u.get("AliasName") or f"#{i}",
            country=country,
            price=(u.get("ProductionPrice") or [None])[0],
            category=FACTORIES.get(u["Factory"], "其他"),
            playable=i in playable,
            tags=re.findall(r"#(\w+)", raw),
            transports=[r["ref"] for r in options],
        )
    return result


def strategic_models(graph):
    """These seven standalone meshes have no tactical menu token."""
    with MESHES.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            i = int(row["原版GFX对象"])
            path = graph.read(i)[0]["FileName"].split("/")
            if path[-2] != row["原版棋子"]:
                raise ValueError("战略模型编号与游戏不一致")
            yield dict(
                id=i,
                name=row["战略模型"],
                country=path[path.index("Units") + 1],
                category="战略专用",
                mesh=True,
            )


def deck_rows(graph, deck, external=None):
    def resolve(link):
        return link["ref"] if "ref" in link else external[link["import"]]

    for item in graph.read(deck)[0]["UnitLimitations"]:
        card = graph.read(item["ref"])[0]
        yield (
            resolve(card["Descriptor"]),
            resolve(card["Transporter"]) if "Transporter" in card else None,
            card["NbUnitByLevel"],
        )


def inherited_rosters(archive, graph, exports, vision=None):
    """The editor template number addresses a campaign instance, not a GFX unit."""
    root = "campdyn_ub\\"
    if not any(k.endswith(root + "ndfscripting.ndfbin") for k in archive.entries):
        return {}
    script = editor(entry(archive, root + "ndfscripting.ndfbin")).template
    alt = editor(entry(archive, root + "ndfscriptingforalternative1.ndfbin")).template
    instances, decks = imports(alt), imports(script)
    external = {index: exports[key] for index, key in decks.items() if key in exports}
    descriptors = {
        script.read(i)[0].get("_ShortDatabaseName"): i
        for i in range(len(script.objects))
        if script.cls(i) == "TModularUnitDescriptor"
    }
    result = {}
    for i in range(len(alt.objects)):
        if alt.cls(i) != "TBattleGroupInstanceDescriptor":
            continue
        ref = alt.read(i)[0].get("Descriptor", {}).get("import")
        oid = descriptors.get(instances.get(ref))
        if oid is None:
            continue
        modules = dict(script.read(oid)[0]["Modules"])
        if vision is not None and "BattleGroupVision" in modules:
            values = script.read(modules["BattleGroupVision"]["ref"])[0]
            vision[i] = dict(visionRange=values.get("VisionRange"),
                             defaultVisibilityLevel=values.get("DefaultVisibilityLevel"))
        module = modules.get("BattleGroupUnitList")
        if not module:
            continue
        deck = script.read(module["ref"])[0]["Deck"]
        if "ref" in deck:
            result[i] = list(deck_rows(script, deck["ref"], external))
        else:
            result[i] = list(deck_rows(graph, external[deck["import"]]))
    return result


def korea_templates(graph, exports, units):
    """Read SKW stats and real Descriptor/Transporter pairs, including campaign-only loads."""
    scenario = editor(entry(Edat(STOCK), ROOT + "ndfscripting.ndfbin")).template
    decks = imports(scenario)
    texts = strings(Edat(LABELS), r"\battlegroup.dic", "tc")
    for i in range(len(scenario.objects)):
        if scenario.cls(i) != "TModularUnitDescriptor":
            continue
        obj = scenario.read(i)[0]
        refs = dict(obj["Modules"])
        if "BattleGroupUnitList" not in refs or "Cadavre" in obj.get(
            "_ShortDatabaseName", ""
        ):
            continue

        def module(key):
            return scenario.read(refs[key]["ref"])[0]

        bg, battle = module("BattleGroup"), module("BattleGroupBattle")
        state, order = (
            module("DynamicCampaignPawnModule"),
            module("BattleGroupOrderable"),
        )
        deck = decks[module("BattleGroupUnitList")["Deck"]["import"]]
        roster = list(deck_rows(graph, exports[deck]))
        for uid, tid, _ in roster:
            if tid and tid not in units[uid]["transports"]:
                units[uid].setdefault("campaignTransports", [])
                if tid not in units[uid]["campaignTransports"]:
                    units[uid]["campaignTransports"].append(tid)
        name = texts[bg["BattleGroupName"]].strip()
        division = texts.get(
            module("DynamicCampaignProducerModule").get("DivisionName"), ""
        ).strip()
        # Several unused rows literally have SKW_* in both language dictionaries.
        fallback = name.startswith("SKW_")
        if fallback:
            main = max(
                roster, key=lambda r: (units[r[0]]["category"] != "后勤", sum(r[2]))
            )
            name = " · ".join(filter(None, (division, units[main[0]]["name"])))
        if obj["_ShortDatabaseName"].endswith("_TR"):
            name += "（运输形态）"
        yield dict(
            id=i,
            name=name,
            country=bg["MotherCountry"],
            roster=roster,
            fallback=fallback,
            stats=dict(
                morale=battle.get("MoralInitial"),
                maxMorale=battle.get("MoralMax"),
                cohesion=battle.get("BaseCohesion"),
                maxCohesion=battle.get("CohesionMax"),
                ap=state.get("InitialActionPoints"),
                maxAP=state.get("MaxActionPoints"),
                health=state.get("InitialHealthPoints"),
                maxHealth=state.get("MaxHealthPoints"),
                moveCost=order.get("APCostMove"),
                restCost=order.get("APCostRestOrSupply"),
                visionRange=module("BattleGroupVision").get("VisionRange"),
                defaultVisibilityLevel=module("BattleGroupVision").get("DefaultVisibilityLevel"),
                minUnitPoints=battle.get("MinimalUnitPointsForDestruction"),
                canSurviveWithoutUC=battle.get("CanSurviveWithoutUC"),
            ),
        )


@lru_cache(maxsize=1)
def _read(ndf, loc, stamp):
    archive = Edat(ndf)
    raw = archive.get(GFX)
    graph = editor(raw).template
    units = cards(graph, Edat(loc))
    exports = symbols(raw, "EXPR")
    presets = list(korea_templates(graph, exports, units))
    vision = {}
    return dict(
        units=list(units.values()),
        models=list(strategic_models(graph)),
        inherited=inherited_rosters(archive, graph, exports, vision),
        inheritedVision=vision,
        presets=presets,
        countries=COUNTRIES,
        source=ndf.parent.parent.name,
    )


def read_catalog():
    ndf, loc = active_files()
    stamp = tuple(p.stat().st_mtime_ns for p in (ndf, loc, STOCK, LABELS, MESHES))
    return _read(ndf, loc, stamp)
