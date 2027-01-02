"""Bind the stock GBU-10 propulsion effects to both managed loitering bodies."""
import struct

from weapon_targets.c625 import appearance


GBU10 = 111808
MISSILE_SOCKET = "FX_Fumee_Missile"
METHOD = "retail-GBU10-propulsion-actions"


def _events(db):
    # The original GBU-10 selects the T1 particles with parPower=1. The
    # Hellfire uses the same two imports but selects a different tier (5).
    stock = dict(db.read(101178)["Modules"])["ApparenceModel"]
    assert appearance(db, stock) == GBU10
    events = db.read(GBU10)["Actions"][:2]
    assert [key for key, _ in events] == [["fx_propulsion_on"], ["fx_propulsion_off"]]
    for i, (_, event) in enumerate(events):
        launch = db.read(db.read(event["ref"])["ActionDescriptor"]["ref"])
        assert launch["SousMobile"] == MISSILE_SOCKET
        call = db.read(launch["EffetToLaunch"]["ref"])
        assert call["Action"] == {"import": 188 + i}
        (name, power), = call["NamedParams"]
        assert name == "parPower" and db.read(power["ref"])["Value"] == 1.0
    return events


def _targets(db, report):
    # All three CH-901 skeletons contain Chassis and two coincident parts,
    # with no FX_Fumee_Missile locator. Use the common rigid root.
    for entity, name, socket, mesh in (
        (report["loitering"]["entity"], "Vasilek_Loitering", MISSILE_SOCKET, "Hellfire"),
        (report["chi46"]["ch901"], "CH901", "Chassis", "ZZ_XJU9_CH901_CHI"),
    ):
        unit = db.read(entity)
        assert unit["ClassNameForDebug"] == "Projectile_RD_" + name
        app = dict(unit["Modules"])["ApparenceModel"]["ref"]
        carrier = db.read(app)["Depiction"]["ref"]
        template = db.read(carrier)["DepictionTemplate"]["ref"]
        # Rewriting an existing template is safe only for a private chain.
        for obj, owner in ((template, carrier), (carrier, app), (app, entity)):
            link = struct.pack("<III", 9, 0xBBBBBBBB, obj) + db.o[obj][:4]
            assert [i for i, raw in enumerate(db.o) if link in raw] == [owner]
        depiction, = db.read(template)["DepictionAlternatives"]
        resource = db.read(depiction["ref"])["MeshDescriptor"]["ref"]
        assert db.read(resource)["FileName"].endswith("/" + mesh + ".Ase2NdfBin")
        yield template, socket


def apply(e, report):
    db = e.db
    events = _events(db)
    exhaust = report["loitering"]["exhaust"]
    if exhaust["method"] == METHOD:
        verify(db, report)
        return
    assert exhaust["method"] == "retail-Hellfire-propulsion-actions"
    for template, socket in _targets(db, report):
        actions = list(db.read(template)["Actions"])
        assert actions == db.read(111735)["Actions"]
        for i, (key, event) in enumerate(events):
            if socket != MISSILE_SOCKET:
                source = db.read(event["ref"])["ActionDescriptor"]["ref"]
                prefix = "loitering/ch901/" + key[0]
                launch = e.patch(e.clone(source, prefix + "/socket"), SousMobile=socket)
                private = e.patch(e.clone(event["ref"], prefix), ActionDescriptor=e.ref(launch))
                event = e.ref(private)
            actions[i] = [key, event]
        e.patch(template, Actions=actions)
    exhaust.update(method=METHOD, donor_template=GBU10)


def verify(db, report):
    events = _events(db)
    exhaust = report["loitering"]["exhaust"]
    assert exhaust["method"] == METHOD and exhaust["donor_template"] == GBU10
    for template, socket in _targets(db, report):
        actions = db.read(template)["Actions"]
        assert actions[2:] == db.read(111735)["Actions"][2:]  # keep launch FX
        for i, (key, event) in enumerate(events):
            actual, ref = actions[i]
            assert actual == key
            donor = db.read(event["ref"])["ActionDescriptor"]["ref"]
            launch = db.read(ref["ref"])["ActionDescriptor"]["ref"]
            assert db.cls(launch) == db.cls(donor)
            assert db.read(launch) == dict(db.read(donor), SousMobile=socket)
