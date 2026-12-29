"""Apply after the integrated naval balance pass; no changes to retail units."""

from collections import Counter, defaultdict
from weapon_targets import panel_tags, ammo_tags
from weapon_targets.naval_salvos import (
    installed_racks,
    variants,
    AIM,
    RELOAD,
    BURST,
    DISPLAY,
    SEA,
)
from weapon_targets.strait import Private

# 071 loaded/unloaded, 055, both 052D hulls, 054B, Flight III/IIA and Zumwalt.
ASSIGN = (162747, 162777, 139313, 139332, 139351, 139389, 151715, 151767, 151819)
YJ7R = 91271


def apply(raw, r):
    e = Private(raw)
    db = e.db
    tags = r["ammo_tags"]
    by_id = {row["id"]: row for row in tags["ammo"]}
    users = defaultdict(set)
    selected = defaultdict(set)
    counts = Counter()
    corrections = {}
    interceptors = {a["ammo"] for a in r["interceptors"] if a["group"]}
    mounts = set()
    ref = db.read(YJ7R)
    for uid, domain, manager, turret, mount, aid, idx in installed_racks(db):
        users[aid].add(uid)
        if uid in ASSIGN and aid in interceptors:
            mounts.add((uid, turret))
        # First new gameplay descriptor, after the frozen retail table.
        if uid < 134000:
            continue
        kind = by_id.get(aid, {}).get("kind")
        if kind not in ("ATGM", "ANTISHIP"):
            continue
        a = db.read(aid)
        if not a.get("IsFireAndForget"):
            continue
        if domain == "plane":
            category = "plane-" + kind
        elif kind == "ANTISHIP" and (
            db.read(uid).get("UnitMovingType") == 6 or uid in (162574, 162927)
        ):
            category = "rotor-ANTISHIP"
            total = a[BURST] * db.read(manager)["Salves"][idx]
            assert total in (2, 4)
            if aid != 90387:  # native Ka-27 deck visitor already matches retail
                assert aid in (142723, 142726)
                fields = {
                    f: ref[f]
                    for f in (
                        AIM,
                        RELOAD,
                        "TempsEntreDeuxTirs",
                        "TempsEntreDeuxFx",
                        SEA,
                        "PorteeMinimaleBateaux",
                        "PhysicalDamages",
                        "Puissance",
                    )
                }
                fields.update({BURST: total, DISPLAY: total})
                assert db.read(manager)["Salves"][idx] == 1
                assert corrections.setdefault(aid, fields) == fields
        elif domain == "ship" and kind == "ANTISHIP":
            category = "ship-ANTISHIP"
        else:
            # Current 100 and 105 mm GLATGMs require continued guidance.
            continue
        if uid not in selected[aid]:
            counts[category] += 1
        selected[aid].add(uid)
    assert set(ASSIGN) == {u for u, _ in mounts}
    assert set(corrections) == {142723, 142726}
    assert not ({141454, 163062} & selected.keys())
    shared = {}
    for aid, ids in selected.items():
        if users[aid] - ids:
            # Same ammo, sometimes even the same turret, on a retail card.
            # Authorize by launcher at shot creation. Do not relabel stock cards.
            shared[aid] = sorted(ids)
        elif "TGS" not in by_id[aid]["tags"]:
            by_id[aid]["tags"].append("TGS")
    copies = variants(db, r["ew_balance"])
    patched = {}
    for aid, values in corrections.items():
        for j in [aid] + [x[1] for x in copies[aid]]:
            original = db.read(j)
            fields = dict(values)
            fields[SEA] = values[SEA] * original[SEA] / db.read(aid)[SEA]
            e.patch(j, **fields)
            patched[j] = fields
    packed, d = e.finish()
    for j, fields in patched.items():
        assert all(
            abs(d.read(j)[k] - v) < max(0.001, abs(v) * 1.0e-6)
            for k, v in fields.items()
        )
    assert len(d.o) == len(db.o)
    assert all(d.o[j] == v for j, v in enumerate(db.o) if j not in patched)
    tags["counts"] = dict(Counter(x for t in tags["ammo"] for x in t["tags"]))
    r["tides"] = dict(
        categories=dict(counts),
        guidance={k: sorted(v) for k, v in selected.items()},
        shared=shared,
        defenders=sorted(mounts),
        heli=sorted(patched),
    )
    print(counts, len(selected), shared, len(mounts), len(patched))
    return packed, d


def header(d, r):
    def guid(i):
        return (
            "Guid{{"
            + ",".join(map(str, bytes.fromhex(d.read(int(i))["DescriptorId"])))
            + "}}"
        )

    pairs = [(a, u) for a, ids in r["tides"]["shared"].items() for u in ids]
    return [
        "#define RD_TIDES 1",
        "inline constexpr Guid assigned_hulls[]={" + ",".join(map(guid, ASSIGN)) + "};",
        "struct SharedTgs { Guid ammo,unit; };",
        "inline constexpr SharedTgs shared_tgs[]={"
        + ",".join("{" + guid(a) + "," + guid(u) + "}" for a, u in pairs)
        + "};",
    ]


def generate(before, after, old, r, src, dst):
    text = src.read_text()
    for make in (lambda d, x: ammo_tags.header(x["ammo_tags"]), panel_tags.header):
        old_lines = "\n".join(make(before, old))
        assert text.count(old_lines) == 1
        text = text.replace(old_lines, "\n".join(make(after, r)))
    dst.write_text(
        text.replace(
            "enum class Tag :", "\n".join(header(after, r)) + "\nenum class Tag :"
        )
    )
