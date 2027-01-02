"""Replace the temporary FPV bomb body and keep each projectile's own effects."""
import struct

from weapon_targets import bomb_fx, loiter_trails
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import appearance


LEGACY = 133461  # original IL-102 LINK projectile, also used as a donor
MK82 = "GameData:/Assets/3D/Units/Ammo/Bombes/Mk_82.Ase2NdfBin"


def _chain(db, entity):
    app = dict(db.read(entity)["Modules"])["ApparenceModel"]["ref"]
    carrier = db.read(app)["Depiction"]["ref"]
    template = db.read(carrier)["DepictionTemplate"]["ref"]
    depiction, = db.read(template)["DepictionAlternatives"]
    return app, carrier, template, depiction["ref"]


def _file(db, depiction):
    return db.read(db.read(depiction)["MeshDescriptor"]["ref"])["FileName"]


def _audit(db, report):
    # Look through the live TAmmunition links too. Scripted bodies such as
    # CH-901 exist in the target table without a matching MissileDescriptor.
    targets = report["ammo_tags"]["targets"]
    fpv = {r["id"] for r in targets if {"FPV", "PLAYER_CONTROL"} <= set(r["tags"])}
    loiter = {r["id"] for r in targets if r["kind"] == "LOITERING"}
    assert loiter == {report["loitering"]["entity"], report["chi46"]["ch901"]}
    entities = {t["id"] for t in targets} | {LEGACY}
    active = db.read(bomb_fx.LINK)["MissileDescriptor"]["ref"]
    owners = []
    for aid in range(len(db.o)):
        if db.cls(aid) != "TAmmunition":
            continue
        projectile = db.read(aid).get("MissileDescriptor")
        if projectile:
            entities.add(projectile["ref"])
            if projectile["ref"] == active:
                owners.append(aid)
    blue = report["bomb_fx"]["blue"]
    assert len(owners) == 32 and set(owners) == set(blue["ammo"]) - {141357}
    assert db.read(141357)["MissileDescriptor"] == {"ref": 141355}  # GJ-11 GBU-10
    assert blue["owners"][str(active)] == _chain(db, LEGACY)[0]
    users = set()
    for entity in entities:
        model = dict(db.read(entity)["Modules"]).get("ApparenceModel")
        if model:
            template = db.read(appearance(db, model))
            for dep in template.get("DepictionAlternatives", []):
                if db.read(dep["ref"]) == {"SelectorId": "high"}:  # empty proxy
                    continue
                if "fpv" in _file(db, dep["ref"]).lower():
                    users.add(entity)
    assert len(fpv) == 10 and fpv <= users
    return active, owners, users - fpv - loiter


def _private(db, oid, owners):
    link = struct.pack("<III", 9, 0xBBBBBBBB, oid) + db.o[oid][:4]
    assert {i for i, raw in enumerate(db.o) if link in raw} == set(owners), oid


def _shape(e, oid, donor, **fields):
    # Replace the whole private record in place. Setting just the mesh
    # would leave an FPV rotor operator and a nonexistent Chassis bone.
    assert e.db.cls(oid) == e.db.cls(donor) and "DescriptorId" not in e.db.read(oid)
    e.objects[oid] = e.db.o[donor]
    e.sources[oid] = donor
    e.patch(oid, **fields)


def _bombs(e, report):
    db = e.db
    active, owners, unexpected = _audit(db, report)
    assert unexpected == {LEGACY, active}, unexpected
    donor = report["bomb_fx"]["groups"]["Mk82"]["proxy"]
    model, _, template, shape = _chain(db, donor)
    assert _file(db, shape) == MK82
    chains = {entity: _chain(db, entity) for entity in (LEGACY, active)}
    body, = {chain[3] for chain in chains.values()}
    _private(db, body, [chain[2] for chain in chains.values()])
    assert _file(db, body).endswith("/ZZ_XJU9_FPV_Link_Bomb_CHI.Ase2NdfBin")
    assert dict(db.read(body), MeshDescriptor=db.read(shape)["MeshDescriptor"]) == db.read(shape)
    e.patch(body, MeshDescriptor=db.read(shape)["MeshDescriptor"])
    events = {}
    for entity, (app, carrier, art, _) in chains.items():
        for oid, parent in ((app, entity), (carrier, app), (art, carrier)):
            _private(db, oid, [parent])
        assert db.read(app)["GameplayBBoxBoneName"] == "Chassis"
        rotor, = db.read(art)["Operators"]
        assert db.cls(rotor["ref"]) == "TCosmeticRotorPortingDesc"
        actions = db.read(art)["Actions"]
        events[str(entity)] = actions
        _shape(e, app, model, Depiction=e.ref(carrier))
        _shape(e, art, template, DepictionAlternatives=[e.ref(body)], Actions=actions)
    assert events[str(LEGACY)] == [] and events[str(active)][0][0] == ["fx_propulsion_on"]
    report["bomb_fx"]["generic_body"] = dict(proxy=donor, ammo=owners, actions=events)


def verify(db, report):
    active, owners, unexpected = _audit(db, report)
    assert not unexpected, unexpected
    _private(db, 133640, [])  # no remaining reference to the old five-times FPV mesh
    info = report["bomb_fx"]["generic_body"]
    assert info["ammo"] == owners
    model, _, template, shape = _chain(db, info["proxy"])
    for entity in (LEGACY, active):
        app, carrier, art, body = _chain(db, entity)
        assert db.read(app) == dict(db.read(model), Depiction={"ref": carrier})
        assert db.read(art) == dict(db.read(template), DepictionAlternatives=[{"ref": body}],
                                    Actions=info["actions"][str(entity)])
        assert db.read(body) == db.read(shape) and _file(db, body) == MK82
    loiter_trails.verify(db, report)


def build(packed, report):
    if not __debug__ or "generic_body" in report["bomb_fx"]:
        raise ValueError("Apply projectile visuals once with assertions enabled")
    e = APSEditor(packed)
    _bombs(e, report)
    loiter_trails.apply(e, report)
    assert {oid for oid in e.changes if oid < len(e.db.o)} == {
        133639, 133641, 133643, 161991, 161993, 133699, 147192,
    }
    output, db = e.finish()
    verify(db, report)
    print("PASS Mk 82 on 32 guided bomb records, FPV isolation, GBU-10 trails on both loitering bodies")
    return output
