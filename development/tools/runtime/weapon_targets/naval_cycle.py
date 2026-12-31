"""Use the existing intra-burst interval on ship-only weapons, including EW copies."""

from weapon_targets import naval_salvos, zubr_motion
from weapon_targets.aps import APSEditor
from awacs.build_data import body

SHORT = "TempsEntreDeuxTirs"
LONG = naval_salvos.RELOAD
MOVE = "fx_deplacement"


def plan(db, meta):
    sea, _ = zubr_motion.craft(db)
    ship, other = {}, set()
    for uid, kind, _, _, _, aid, _ in naval_salvos.installed_racks(db):
        if kind == "ship" or uid == sea:
            assert db.read(uid)["Factory"] == 12
            ship.setdefault(aid, set()).add(uid)
        else:
            other.add(aid)
    # No changes to cargo/other branches sharing stock retail weapons, or
    # the hidden ammunition counters used by the active smoke ability.
    variants = naval_salvos.variants(db, meta["ew_balance"])
    changes, hulls, matched = {}, set(), []
    for aid in sorted(ship.keys() - other):
        a = db.read(aid)
        if not a.get("AffichageMenu"):
            assert a["InterdireTirReflexe"] and not any(
                v for k, v in a.items() if k.startswith("PorteeMaximale"))
            continue
        assert 0 < a[SHORT] <= a[LONG]
        if a[SHORT] == a[LONG]:
            continue
        matched.append(aid)
        hulls.update(ship[aid])
        group = variants.get(aid, [])
        if group:
            assert {level for level, *_ in group} == {
                i for i, tier in enumerate(meta["ew_balance"]["tiers"]) if tier != "1"}
        for i in [aid] + [j for _, j, _, _ in group]:
            assert i not in other and i not in changes
            assert (db.read(i)[SHORT], db.read(i)[LONG]) == (a[SHORT], a[LONG])
            changes[i] = a[SHORT]
    return changes, dict(units=sorted(hulls), ammo=matched, shared=sorted(ship.keys() & other),
                         variants=len(changes)-len(matched))


def template(db, uid):
    app = body(db, dict(db.read(uid)["Modules"])["ApparenceModel"])
    return db.read(db.read(app)["Depiction"]["ref"])["DepictionTemplate"]["ref"]


def dust(db, sea):
    # Reuse the land-only operator and the native tracked-vehicle plume.
    # The hovercraft has a Chassis root but no left/right track bones.
    art = db.read(template(db, sea))
    assert db.read(58997) == dict(OperatorId=MOVE, FXName=MOVE)
    assert db.read(59084)["OnWater"] and db.read(59084)["FXName"] != MOVE
    assert db.read(59046) == dict(ActionDescriptor={"ref": 81221})
    assert db.read(81221)["Actions"][0] == {"ref": 94149}
    assert db.read(94149) == dict(EffetToLaunch={"ref": 102863}, SousMobile="FX_Fumee_Chenille_G1")
    assert not any(k == [MOVE] for k, _ in art["Actions"])
    assert {"ref": 58997} not in art["Operators"]
    return art


def verify_dust(db, sea):
    art = db.read(template(db, sea))
    assert art["Operators"][-1] == {"ref": 58997}
    assert art["Operators"].count({"ref": 58997}) == 1
    assert not db.read(58997).get("OnWater", False)
    event, = [ref["ref"] for k, ref in art["Actions"] if k == [MOVE]]
    action = db.read(event)["ActionDescriptor"]["ref"]
    assert db.cls(event) == db.cls(59046) and db.cls(action) == db.cls(94149)
    assert db.read(action) == dict(db.read(94149), SousMobile="Chassis")


def build(raw, meta):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    edit = APSEditor(raw)
    db = edit.db
    sea, ticket = zubr_motion.craft(db)
    changes, record = plan(db, meta)
    if "naval_cycle" in meta:
        assert not changes
        verify_dust(db, sea)
        return raw
    assert changes and not ({meta["fleet"]["ammo"]} & changes.keys())
    for i, seconds in changes.items():
        edit.patch(i, **{LONG: seconds})
    tid = template(db, sea)
    assert tid == template(db, ticket)
    art = dust(db, sea)
    fx = edit.clone(94149, "zubr/dust/centre")
    event = edit.clone(59046, "zubr/dust/movement")
    edit.patch(fx, SousMobile="Chassis")
    edit.patch(event, ActionDescriptor=edit.ref(fx))
    patch = dict(Operators=art["Operators"]+[edit.ref(58997)],
                 Actions=art["Actions"]+[[[MOVE], edit.ref(event)]])
    edit.patch(tid, **patch)
    result, out = edit.finish()
    assert len(out.o) == len(db.o) + 2
    assert {i for i, old in enumerate(db.o) if old != out.o[i]} == changes.keys() | {tid}
    assert out.read(tid) == dict(art, **patch)
    verify_dust(out, sea)
    for i, seconds in changes.items():
        assert out.read(i) == dict(db.read(i), **{LONG: seconds})
    meta["naval_cycle"] = dict(record, dust=tid)
    return result
