"""Build a reversible partial Simplified Chinese overlay for the installed campaign."""

# Project tools live in separate script directories, added before their imports below.
# ruff: noqa: E402

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "campaign/tools"))
import business as ub
import taipei
import campaign_terms as terms
from inventory import LANG, UNITS, HAN, decode, load, packs, TOOLS, OUT
from probe_sc import register, inspect_manager, font_chars, rewrite, SC, TC, MANAGER
from edat_create import create

sys.path.insert(0, str(TOOLS / "runtime"))
from weapon_targets.aps import APSEditor
from awacs.build_data import body

STAGE = OUT / "campaign-sc"
BATTLE = "localisation/battlegroup.dic"
AREA = "map/scenario/campdyn_ub/leveldesignlocalisation.dic"
TYPES = {
    "Air Force": "空军",
    "Land Forces": "陆军",
    "Naval Forces": "海军",
    "Anti-Aircraft Battlegroup": "防空战斗群",
    "Air lifted": "空运部队",
    "Helicopter Battlegroup": "直升机战斗群",
    "Mechanized Battlegroup": "机械化战斗群",
    "Airborne Battlegroup": "空降战斗群",
    "Armored Battlegroup": "装甲战斗群",
    "Marine Battlegroup": "陆战战斗群",
    "Infantry Battlegroup": "步兵战斗群",
    "Artillery Battlegroup": "炮兵战斗群",
    "Logistics Battlegroup": "保障战斗群",
    "Air Superiority Squadron": "制空中队",
    "HQ": "指挥部",
    "HQG": "司令部",
}


def equipment(graph, english, plan):
    ids = {
        row[field]
        for group in plan["groups"] + plan["formationTemplates"]
        for row in group.get("units", [])
        for field in ("unitId", "transportId")
        if row.get(field)
    }
    count = len(ids)
    for i in range(len(graph.o)):
        if graph.cls(i) == "TUniteAuSolDescriptor":
            u = graph.read(i)
            if "Factory" in u and u.get("_ShortDatabaseName", "").startswith("Descriptor_Unit_RD_"):
                ids.add(i)
    cards, weapons = {}, {}

    def add(table, token, fn):
        key = bytes.fromhex(token)
        src = english[key]
        dst = fn(src)
        assert HAN.search(dst), (token, src, dst)
        tags = r"#\w+|(?:AEW|EW)\d+%|'\d\d"
        assert all(tag in dst for tag in re.findall(tags, src)), (src, dst)
        assert table.setdefault(key, dst) == dst

    for i in sorted(ids):
        u = graph.read(i)
        add(cards, u["NameInMenuToken"], terms.unit)
        mods = dict(u["Modules"])
        if "WeaponManager" not in mods:
            continue
        manager = graph.read(body(graph, mods["WeaponManager"]))
        for t in manager.get("TurretDescriptorList", []):
            for mount in graph.read(t["ref"])["MountedWeaponDescriptorList"]:
                ammo = graph.read(graph.read(mount["ref"])["Ammunition"]["ref"])
                add(weapons, ammo["Name"], terms.weapon)
    for key in cards.keys() & weapons.keys():
        assert cards[key].strip() == weapons[key].strip(), (english[key], cards[key], weapons[key])
    print(
        "Campaign + templates",
        count,
        "with modern variants",
        len(ids),
        "card keys",
        len(cards),
        "weapon keys",
        len(weapons),
    )
    return cards | weapons


def translations(files, p, gameplay):
    zones = decode(files["tc", AREA])
    assert sorted(zones.values()) == sorted(z["name"] for z in p["zones"])
    area = {k: terms.sector(v) for k, v in zones.items()}
    assert len(set(area.values())) == len(area)
    en = decode(files["us", BATTLE])
    tc = decode(files["tc", BATTLE])
    groups = {taipei.token("group/" + g["id"]): g["name"] for g in p["groups"]}
    divisions = {taipei.token("division/" + o["division"]) for o in p["shop"]}
    assert all(tc[k] == v for k, v in groups.items())
    bg = {k: TYPES[v] for k, v in en.items() if v in TYPES}
    bg.update(groups)
    bg.update({k: tc[k] for k in divisions})
    graph = APSEditor(gameplay).db
    cards = equipment(graph, decode(files["us", UNITS]), p)
    print("Zones, groups, divisions, offers:", len(area), len(groups), len(divisions), len(p["shop"]))
    return {AREA: area, BATTLE: bg, UNITS: cards}


def member(lang, path):
    return f"pc/localisation/{lang}/{path}".replace("/", "\\")


def dictionaries(labels):
    for key, raw in labels.items():
        if key.startswith("pc\\localisation\\") and key.endswith(".dic"):
            _, _, lang, path = key.replace("\\", "/").split("/", 3)
            if lang in ("us", "tc") or path == LANG:
                yield (lang, path), raw


def generate(files, plan, gameplay):
    edits = translations(files, plan, gameplay)
    words = set()
    for path, rows in edits.items():
        assert rows.keys() <= decode(files["us", path]).keys()
        for value in rows.values():
            assert HAN.search(value), value
            words.update(HAN.findall(value))
    missing = words - font_chars(ub.PC / "48574/Data.dat")
    assert not missing, missing
    print("Han glyphs covered:", len(words))
    archive = {}
    for (lang, path), raw in files.items():
        if path == LANG and lang not in ("dev", "deprecated", "sc"):
            raw = rewrite(raw, decode(raw) | {SC: "简体中文", TC: "繁體中文"})
            archive[member(lang, path)] = raw
        if lang == "us":
            if path in edits:
                raw = rewrite(raw, decode(raw) | edits[path])
            if path.endswith("campdyn_ub/scriptingforalternative1/localization.dic"):
                import briefings
                if briefings.enabled(gameplay):
                    raw = ub.localisation(raw, briefings.Script().words, True)
            archive[member("sc", path)] = raw
    return archive


def refresh(labels, plan, gameplay):
    """Regenerate the SC counterparts of dictionaries shadowed by a campaign update."""
    edits = generate(dict(dictionaries(labels)), plan, gameplay)
    assert edits.keys() <= labels.keys()
    return {k: v for k, v in edits.items() if labels[k] != v}


def prepare(action):
    import sync_strategy as ss

    ss.audit(ub.TARGET)
    record = ss.load(ss.INDEX)
    pending = ss.load(ss.STAGE / "candidate.json")
    assert record == pending["files"] == ss.load(ub.WORK / "build.json")
    assert ub.ORDER.read_text(encoding="utf-8-sig").split() == [ub.BASE.name, ub.MOD]
    plan = ss.load(ub.WORK / "built-project.json")
    tier = ub.TARGET / ub.TIER
    ndf = ub.Edat(tier / "NDF_Win.dat")
    labels = ub.Edat(tier / "ZZ_Win.dat")
    # Inherit the final English resources, including all installed tactical maps.
    files = load(packs(ub.GAME)[1])
    dic = generate(files, plan, ndf.get(taipei.GFX))
    manager, langs = register(ub.Edat(ub.BASE / "131544/NDF_Win.dat").get(MANAGER))
    assert inspect_manager(manager)[-1] == langs
    if MANAGER in ndf.entries:
        assert ndf.get(MANAGER) == manager
    if action == "build":
        STAGE.mkdir(parents=True, exist_ok=True)
    # Avoid another append tier, which changes the engine's effective patch level.
    hashes = record.copy()
    changes = {}
    for name, arc, additions in (("NDF_Win.dat", ndf, {MANAGER: manager}), ("ZZ_Win.dat", labels, dic)):
        path = ub.TIER + "/" + name
        expected = {k: arc.get(k) for k in arc.entries}
        expected.update(additions)
        output = STAGE / name
        if action == "build":
            create(output, expected, tier / name)
        actual = arc if action == "verify" else ub.Edat(output)
        assert actual.entries.keys() == expected.keys(), name
        for key, raw in expected.items():
            assert actual.get(key) == raw, key
        if action != "verify":
            hashes[path] = ub.sha(output)
            if hashes[path] != record[path]:
                assert ub.sha(ub.DIST / path) == record[path]
                changes[ub.TARGET / path] = changes[ub.DIST / path] = output
    print("Checked", len(dic), "dictionaries and", len(langs), "languages")
    if action == "build":
        ss.save(STAGE / "inputs.json", dict(files=record, project=pending["project"], outputs=hashes))
    elif action == "install" and changes:
        import deck_layout as deck

        assert ss.load(STAGE / "inputs.json") == dict(
            files=record, project=pending["project"], outputs=hashes
        )
        assert (
            "wargame3.exe"
            not in subprocess.check_output(
                ["tasklist", "/FI", "IMAGENAME eq WarGame3.exe", "/FO", "CSV"], text=True
            ).lower()
        )
        ss.save(STAGE / "manifest.json", hashes)
        ss.save(STAGE / "candidate.json", dict(pending, files=hashes, index=record))
        changes[ss.INDEX] = changes[ub.WORK / "build.json"] = STAGE / "manifest.json"
        changes[ss.STAGE / "candidate.json"] = STAGE / "candidate.json"
        assert ss.load(ss.INDEX) == record and ub.sha(ss.SAVE) == pending["project"]
        deck.STAGE, deck.STATE = STAGE, STAGE / "patch.json"
        deck.transaction(changes, "installed")
        ss.audit(ub.TARGET)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use normal Python with validation enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "install", "verify"])
    prepare(parser.parse_args().action)
