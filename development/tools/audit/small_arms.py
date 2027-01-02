"""Compare installed, retail and optionally staged infantry mounts offline."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from fpv.build_data import Edat, Editor, MEMBER, dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from weapon_targets.build_data import STAGE
from weapon_targets.elite_fire import slot
from weapon_targets.naval_salvos import installed_racks

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "development/build"
MG = {"LMG", "MMG", "SAW", "HMG"}
# UI training tokens are shared. The stock ZZ archive only contains unit strings.
TRAINING = {"8f37594f19619c07": "精英", "5593495d19619c07": "突击",
            "d6173d5c19619c07": "正规", "de644d5719619c07": "民兵"}
MAIN = "主枪"
ALT = "主枪副档"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def database(ndf, loc):
    data = Edat(loc).get(r"pc\localisation\us\localisation\unites.dic")
    strings = {k.hex(): v.decode("utf-16-le").strip() for k, v in dictionary(data).items()}
    return Editor(Edat(ndf).get(MEMBER)).db, strings


def timing(shots, interval, reload, display, hit):
    """Events and displayed rounds have different numerators. Aim is a separate delay."""
    period = (shots - 1) * interval + reload
    if shots <= 0 or period <= 0:
        return dict(period=None, rpm=None, events=None, hits=None)
    return dict(period=round(period, 5), rpm=round(60 * display / period, 2),
                events=round(60 * shots / period, 2), hits=round(60 * shots * hit / period, 2))


def metres(ammo, field):
    return round(ammo.get(field, 0) * 7 / 520, 4)


def characters(db):
    for uid in range(len(db.o)):
        if db.cls(uid) == "TUniteAuSolDescriptor":
            mods = dict(db.read(uid)["Modules"])
            if {"GroupeCombat", "WeaponManager"} <= mods.keys():
                yield uid


def mounts(db, wm):
    for group, tr in enumerate(wm["TurretDescriptorList"], 1):
        for ref in db.read(tr["ref"])["MountedWeaponDescriptorList"]:
            mount = db.read(ref["ref"])
            if slot(mount) >= 0:
                yield group, ref["ref"], mount


def classify(rows):
    # The engineer's first UI slot holds tools. Precision rifles may also carry
    # AffecteParNombre. Use the first live squad-gun slot, not every such mount.
    guns = [r for r in rows if r["by_size"] and r["damage"] and r["arme"] == 0]
    first = min(r["slot"] for r in guns)
    primary = [r for r in guns if r["slot"] == first]
    if len({r["stock"] for r in primary}) != 1:
        raise ValueError(f"Multiple primary inventories on {rows[0]['unit']}")
    main = max(primary, key=lambda r: r["land"])
    if len(primary) == 1:
        mode = "单档缺近距" if main["minimum"] else "单档"
    elif len({(r["minimum"], r["land"]) for r in primary}) == 1:
        mode = "双档同范围"
    elif min(r["minimum"] for r in primary) == 0:
        mode = "分档" if any(r["land"] == main["minimum"] for r in primary) else "分档边界不齐"
    else:
        mode = "检查分档"
    for r in primary:
        r.update(kind=MAIN if r is main else ALT, mode=mode)
    for r in rows:
        if r["kind"]:
            continue
        typ = r["type"]
        if typ in MG:
            r["kind"] = "重机枪" if typ == "HMG" else "轻中机枪"
        elif typ == "Sniper Rifle" or r in guns:
            r["kind"] = "精确射手"
        elif typ in ("Autocannon", "Grenade Launcher"):
            r["kind"] = "榴弹"
        else:
            r["kind"] = "其他"


def squad(db, words, uid, source, side, parent, interceptors, armor):
    u = db.read(uid)
    mods = dict(u["Modules"])
    wm_id = body(db, mods["WeaponManager"])
    wm = db.read(wm_id)
    behaviour = db.read(body(db, mods["GroupeCombat"]))["BehaviourDescriptor"]
    train = db.read(body(db, mods["TypeUnit"])).get("Training")
    base = dict(source=source, unit=uid, name=words.get(u["NameInMenuToken"], str(uid)), side=side,
                size=db.read(behaviour["ref"])["NbSoldatInGroupeCombat"], parent=parent,
                training=TRAINING.get(train, "未标注"), price=u["ProductionPrice"][0],
                protected=uid in armor, manager=wm_id)
    rows = []
    for group, mid, m in mounts(db, wm):
        aid = m["Ammunition"]["ref"]
        a = db.read(aid)
        h = db.read(a["HitRollRule"]["ref"]) if "HitRollRule" in a else {}
        stock = m.get("SalvoStockIndex", 0)
        salvos = wm["Salves"][stock]
        qty = a.get("AffichageMunitionParSalve", 0)
        hit = h.get("HitProbability", 0)
        nr = a.get("NbTirParSalves", 0)
        interval = round(a.get("TempsEntreDeuxTirs", 0), 5)
        reload = round(a.get("TempsEntreDeuxSalves", 0), 5)
        rows.append(dict(
            **base, slot=slot(m)+1, group=group, stock=stock, salvos=salvos, rounds=salvos*qty,
            mount=mid, ammo=aid, weapon=words.get(a.get("Name"), str(aid)), kind="", mode="",
            type=words.get(a.get("TypeArme"), ""), arme=a.get("Arme", 0),
            land=metres(a, "PorteeMaximale"), minimum=metres(a, "PorteeMinimale"),
            helo=metres(a, "PorteeMaximaleTBA"), helo_min=metres(a, "PorteeMinimaleTBA"),
            projectile=metres(a, "PorteeMaximaleProjectile"),
            fpv=None if source == "原版" else aid in interceptors and a.get("PorteeMaximaleProjectile", 0)>0,
            by_size=bool(a.get("AffecteParNombre")), move=bool(m.get("TirEnMouvement")),
            hit=round(100*hit, 3), moving=round(100*h.get("HitProbabilityWhileMoving", 0), 3),
            aim=round(a.get("TempsDeVisee", 0), 5), shots=nr, display=qty,
            interval=interval, reload=reload, simultaneous=a.get("NbrProjectilesSimultanes", 1),
            damage=round(a.get("PhysicalDamages", 0), 5), suppression=a.get("SuppressDamages", 0),
            suppression_radius=metres(a, "RadiusSplashSuppressDamages"),
            blast_radius=metres(a, "RadiusSplashPhysicalDamages"),
            **timing(nr, interval, reload, qty, hit)))
    classify(rows)
    helo = max((r["helo"] for r in rows
                if r["kind"] != ALT and r["salvos"] > 0 and r["damage"]), default=0)
    for row in rows:
        row["squad_helo"] = helo
    return rows


def vehicle_guns(db, words, cards, modern, tags):
    equipment = {uid: {e["ammo"] for e in c.get("equipment", [])}
                 for uid, c in cards.items() if uid not in modern}
    for uid, _, wm, _, _, aid, idx in installed_racks(db):
        if aid not in equipment.get(uid, ()):
            continue
        a = db.read(aid)
        typ = words.get(a.get("TypeArme"))
        if typ not in MG or "DIRECT" not in tags[aid] or "NO_DIRECT_DAMAGE" in tags[aid]:
            continue
        if not a.get("PhysicalDamages") or db.read(wm)["Salves"][idx] <= 0:
            continue
        u = db.read(uid)
        platform = {6: "直升机", 9: "舰艇"}.get(u["UnitMovingType"], "地面")
        yield dict(unit=uid, name=words[u["NameInMenuToken"]], platform=platform, ammo=aid,
                   weapon=words[a["Name"]], type=typ, caliber=words.get(a.get("Caliber")),
                   land=metres(a, "PorteeMaximale"), helo=metres(a, "PorteeMaximaleTBA"))


def collect(ndf, loc, meta, original, names):
    db, words = database(ndf, loc)
    cards = {c["unit"]: c for key in ("china", "strait") for c in meta[key]["cards"]}
    modern = set(meta["modern_guns"]["infantry"])
    direct = set(meta["modern_guns"]["ammo"])
    live = set(characters(db))
    assert modern == live.intersection(cards)
    tags = {a["id"]: a["tags"] for a in meta["ammo_tags"]["ammo"]}
    permissions = {a["ammo"] for a in meta["interceptors"]}
    armor = {a["unit"] for a in meta["infantry_armor"]["cards"]}
    owners = {}
    rows = []
    for uid in sorted(modern):
        country = "台军" if cards[uid]["source"].startswith("TW") else {"US":"美国", "CHI":"中国"}[db.read(uid)["MotherCountry"]]
        mounts_for_unit = squad(db, words, uid, "现代", country, None, permissions, armor)
        for r in mounts_for_unit:
            if r["ammo"] in direct:
                if r["ammo"] in owners and owners[r["ammo"]][0] != uid:
                    raise ValueError(f"Ambiguous owner for ammunition {r['ammo']}")
                owners[r["ammo"]] = (uid, country)
        rows.extend(mounts_for_unit)
    assert owners.keys() == direct
    for uid in sorted(live - modern):
        wm = db.read(body(db, dict(db.read(uid)["Modules"])["WeaponManager"]))
        used = {m["Ammunition"]["ref"] for _, _, m in mounts(db, wm)}
        matches = {owners[aid] for aid in used & direct}
        if matches:
            (parent, country), = matches
            rows.extend(squad(db, words, uid, "副卡", country, parent, permissions, armor))
    for uid in characters(original):
        rows.extend(squad(original, names, uid, "原版", original.read(uid)["MotherCountry"], None, (), ()))
    # Verify that the named reference weapons survived all later overlays. The
    # installed SEAL's extra FPV and smoke slots are outside the retail comparison.
    keys = ("Name", "PorteeMinimale", "PorteeMaximale", "PorteeMaximaleTBA", "TempsDeVisee",
            "NbTirParSalves", "TempsEntreDeuxTirs", "TempsEntreDeuxSalves", "AffichageMunitionParSalve",
            "PhysicalDamages", "SuppressDamages", "RadiusSplashSuppressDamages", "HitRollRule")
    for uid in (18882, 20111, 19698, 18993, 18963, 19842):
        wm = db.read(body(db, dict(db.read(uid)["Modules"])["WeaponManager"]))
        active = {m["Ammunition"]["ref"] for _, _, m in mounts(db, wm)}
        for row in rows:
            if row["source"] == "原版" and row["unit"] == uid:
                aid = row["ammo"]
                old, new = original.read(aid), db.read(aid)
                assert aid in active and all(old.get(k) == new.get(k) for k in keys)
                hid = old["HitRollRule"]["ref"]
                assert original.read(hid) == db.read(hid)
    return dict(sha256=meta["ndf_sha256"], rows=rows, direct=sorted(direct),
                armor_factors=meta["infantry_armor"]["factors"],
                vehicles=list(vehicle_guns(db, words, cards, modern, tags)))


def check_comparison(installed, staged):
    # Only the close branch can be new. Never pair by ammunition ID, since
    # candidate builds can clone private ammunition and hit rules.
    def slots(rows, alt):
        result = {}
        for r in rows:
            if r["source"] == "原版" or (r["kind"] == ALT) != alt:
                continue
            key = (r["unit"], r["group"], r["slot"])
            if key in result:
                raise ValueError(f"Ambiguous comparison slot {key}")
            result[key] = r
        return result

    before, after = slots(installed, False), slots(staged, False)
    if before.keys() != after.keys():
        raise ValueError(f"Unmatched comparison slots: {before.keys() ^ after.keys()}")
    primaries = {k: v for k, v in after.items() if v["kind"] == MAIN}
    close = slots(staged, True)
    if close.keys() != primaries.keys():
        raise ValueError("Missing or extra candidate close branches")
    for key, gun in primaries.items():
        alt = close[key]
        if (gun["mode"] != "分档" or gun["minimum"] != 1.75 or alt["minimum"] != 0
                or alt["land"] != gun["minimum"] or alt["helo"]
                or any(alt[k] != gun[k] for k in ("stock", "rounds", "type"))):
            raise ValueError(f"Inconsistent candidate primary modes on {key}")


def scan(package, candidate=False):
    base = BUILD / "source-game"
    retail = {Path(f["path"]).name: (base / f["path"], f["sha256"])
              for f in read_json(ROOT / "development/config/game_sources.json")["files"]}
    ndf, loc = ACTIVE / "131544/NDF_Win.dat", ACTIVE / "130278/131544/ZZ_Win.dat"
    meta = read_json(ACTIVE / "weapon_targets.json")
    build = read_json(BUILD / "friend-package" / package / "build-info.json")
    if build["ndf_sha256"] != meta["ndf_sha256"]:
        raise ValueError("Installed runtime metadata and package disagree")
    for path, expected in [retail[ndf.name], retail[loc.name], (ndf, build["ndf_sha256"]),
                           (loc, build["localisation_sha256"])]:
        if digest(path) != expected:
            raise ValueError(f"Unexpected source for {package}: {path}")
    original, names = database(retail[ndf.name][0], retail[loc.name][0])
    installed = collect(ndf, loc, meta, original, names)
    installed.update(version=build["package_version"], localisation=build["localisation_sha256"],
                     retail=retail[ndf.name][1])
    if not candidate:
        return installed

    installed_loc = loc
    stage = STAGE / "small-arms"
    ndf, loc = stage / "NDF_Win.dat", stage / "ZZ_Win.dat"
    meta = read_json(stage / "weapon_targets.json")
    if digest(ndf) != meta["ndf_sha256"]:
        raise ValueError(f"Candidate NDF and metadata disagree: {ndf}")
    localisation = digest(loc)
    if localisation != installed["localisation"]:
        # The integrated fleet revision adds one naval label. Check each
        # member against the anchored install, including non-unit text.
        from weapon_targets.ship_armament import labels
        before, after = Edat(installed_loc), Edat(loc)
        if "ship_armament" not in meta or before.entries.keys() != after.entries.keys():
            raise ValueError(f"Unexpected change to RD0566 localisation: {loc}")
        for key in before.entries:
            expected = before.get(key)
            if key.endswith(r"\unites.dic") and "deprecated" not in key:
                expected = labels(expected)
            if after.get(key) != expected:
                raise ValueError(f"Unexpected localisation change in {key}")
    candidate_data = collect(ndf, loc, meta, original, names)
    check_comparison(installed["rows"], candidate_data["rows"])
    installed["rows"] = [r for r in installed["rows"] if r["source"] != "原版"]
    installed["package"] = package
    candidate_data.update(version="本地候选", localisation=localisation,
                          retail=installed["retail"], installed=installed)
    return candidate_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", default="RD0566", help="Installed friend-package build to check")
    parser.add_argument("--candidate", action="store_true", help="Compare staged small-arms data with the installed build")
    args = parser.parse_args()
    report = scan(args.package, candidate=args.candidate)
    dest = BUILD / ("small-arms-candidate" if args.candidate else "small-arms-review")
    dest.mkdir(parents=True, exist_ok=True)
    data = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (dest / "audit.json").write_text(data, encoding="utf-8")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    assert template.count("__AUDIT_DATA__") == 1
    (dest / "index.html").write_text(template.replace("__AUDIT_DATA__", data.replace("<", r"\u003c")), encoding="utf-8")
    print(dest / "index.html", Counter(r["source"] for r in report["rows"] if r["kind"] == MAIN))


if __name__ == "__main__":
    main()
