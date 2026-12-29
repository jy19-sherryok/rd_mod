"""Build the RD0559 balance overlay offline from verified integrated data."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import ROOT, STAGE, CONFIG
from weapon_targets import ammo_tags, modern_guns, naval_salvos, weapon_icons
from weapon_targets.classification import Kind
from fpv.build_data import Edat, MEMBER, extend_dictionary, dictionary
from fpv.deploy import ACTIVE
from airborne_ew.build_data import AircraftEditor, digest

sys.path.insert(0, str(ROOT/"campaign/tools"))
sys.path.insert(0, str(ROOT/"development/tools/localization"))
import business as ub
import taipei
import briefings
import campaign_terms

OUT = STAGE/"ordnance60"
NDF = ACTIVE/"131544/NDF_Win.dat"
LOC = ACTIVE/"130278/131544/ZZ_Win.dat"
META = ACTIVE/"weapon_targets.json"


def guid(db, i):
    return "{{"+",".join(map(str,bytes.fromhex(db.read(i)["DescriptorId"])))+"}}"


def rounds(db, r):
    items = r["ew_balance"]["ammo"]
    ids = [db.read(i)["DescriptorId"] for i, _ in items]
    assert sorted(set(ids)) == ids
    rows = [f"inline constexpr std::array<Round,{len(items)}> rounds{{{{"]
    rows += ["Round{"+guid(db,i)+","+str(role=="defence").lower()+"}," for i,role in items]
    return "\n".join(rows+["}};"])


def permissions(db, r):
    bits = {k.name:1<<int(k) for k in Kind if k!=Kind.OTHER}
    bits.update(FIXED_WING_AAM=bits["RADAR_AAM"] | (1<<12),FPV=1<<13)
    link = json.loads(CONFIG.read_bytes())["c625"]["prefer_unassigned"]
    items = [v for v in r["interceptors"] if v["group"]]
    items.sort(key=lambda v:db.read(v["ammo"])["DescriptorId"])
    assert len({db.read(v["ammo"])["DescriptorId"] for v in items})==len(items)
    lines = [f"inline const std::array<Permission,{len(items)}> permissions{{{{"]
    for v in items:
        a, group = v["ammo"], v["group"]
        mask = sum(bits[k] for k in set(r["interception"]["native_pairs"][v["role"]]))
        flags = ",".join(str(x).lower() for x in (v["rule"]=="radar",group in ("C625_GUN","RADAR_GUN"),
                                                   group.startswith("C625_") and link))
        ranges = ",".join(repr(float(x))+"f" for x in
                          (v["base_range"],v["range"],db.read(a).get("PorteeMinimaleProjectile",0.)))
        lines.append(f'Permission{{{guid(db,a)},{mask},"{group}",{flags},{ranges}}},')
    return "\n".join(lines+["}};"])


def headers(before, after, original, revised):
    for file, functions in [("weapon_targets_data.h", [permissions,lambda db,r:"\n".join(ammo_tags.header(r["ammo_tags"]))]),
                            ("spectrum_data.h", [rounds])]:
        text = (STAGE/file).read_text()
        for render in functions:
            old = render(before,original)
            assert text.count(old)==1, (file,render)
            text = text.replace(old,render(after,revised))
        (OUT/file).write_text(text)


def tables():
    assert digest(NDF)=="07ad9ffffeadc9e1851bffe9eb018f085eabf9c3ba1abae18dc4d369b9a11343"
    OUT.mkdir(exist_ok=True)
    raw = Edat(NDF).get(MEMBER)
    r = json.loads(META.read_bytes())
    data, _, labels = naval_salvos.revise(raw, r, weapon_icons.names(LOC.parent))
    data, db = modern_guns.apply(data,r,labels)
    (OUT/"units.ndfbin").write_bytes(data)
    (OUT/"final.json").write_text(json.dumps(r,indent=2))
    (OUT/"names.json").write_text(json.dumps({k.hex():v for k,v in labels.items()}))


def pack():
    import shutil
    for source in STAGE.glob("*.h"):
        if source.name not in ("weapon_targets_data.h","spectrum_data.h"):
            shutil.copy2(source, OUT/source.name)
    archive = Edat(NDF)
    before = AircraftEditor(archive.get(MEMBER)).db
    data = (OUT/"units.ndfbin").read_bytes()
    after = AircraftEditor(data).db
    r = json.loads((OUT/"final.json").read_bytes())
    names = json.loads((OUT/"names.json").read_bytes())
    headers(before, after, json.loads(META.read_bytes()), r)
    archive.write(OUT/NDF.name, {MEMBER:data})
    assert Edat(OUT/NDF.name).get(MEMBER)==data
    units = Edat(LOC)
    def localize(raw, sc=False):
        added = {bytes.fromhex(k):(campaign_terms.weapon(v) if sc else v).encode("utf-16le")
                 for k,v in names.items()}
        packed = extend_dictionary(raw,added,{})
        assert dictionary(packed)==dictionary(raw)|added
        return packed
    units.write(OUT/LOC.name, {k:localize(units.get(k)) for k in units.entries if k.endswith("\\unites.dic")})
    target = OUT/"campaign"/ub.TIER
    target.mkdir(parents=True,exist_ok=True)
    campaign = ub.TARGET/ub.TIER
    script = Edat(campaign/NDF.name)
    key, = [k for k in script.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin")]
    gfx = taipei.pawn_exports(taipei.gameplay(data),script.get(key))
    if briefings.enabled(script.get(MEMBER)):
        gfx = briefings.register(gfx)
    script.write(target/NDF.name,{MEMBER:gfx})
    loc = Edat(campaign/LOC.name)
    updates = {}
    taipei.add_labels(updates,Edat(OUT/LOC.name))
    sc = r"pc\localisation\sc\localisation\unites.dic"
    updates[sc] = localize(loc.get(sc),True)
    loc.write(target/LOC.name,updates)
    ub.check_unit_overlay(OUT/"campaign",OUT/NDF.name,OUT/LOC.name)
    print("Staged units, campaign, labels and headers", len(after.o), len(names))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    tables()
    pack()
