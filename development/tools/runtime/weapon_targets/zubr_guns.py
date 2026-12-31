"""Give the Zubr's existing forward guns two independent Type 071 AK-630 channels."""
import math

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.landing import mesh_path

SEA, CARD, YEMA, LPD = 170517, 170521, 170345, 162747
MANAGER, TEMPLATE, ORDERS = 170504, 170498, 170508
AMMO = 172465
STOCK = 28
# Rotations about +Z, relative to the bow. The mesh pack reflects the FBX Y axis.
SIDES = (-1, 1)


class _Editor(APSEditor):
    def template(self, source, field):
        # Zubr used to be unarmed. Learn the two empty array types from the 726.
        if (source, field) == (MANAGER, "TurretDescriptorList"):
            source = 170330
        if (source, field) == (TEMPLATE, "Actions"):
            source = 170324
        return super().template(source, field)


def _module(d, uid, name):
    return body(d, dict(d.read(uid)["Modules"])[name])


def _hull(d):
    for uid, suffix in ((SEA, "_Sea"), (CARD, "")):
        assert d.read(uid)["ClassNameForDebug"] == "Unit_RD_SPECIAL_ZUBR" + suffix
        assert _module(d, uid, "WeaponManager") == MANAGER
        app = d.read(_module(d, uid, "ApparenceModel"))
        assert d.read(app["Depiction"]["ref"])["DepictionTemplate"]["ref"] == TEMPLATE
        assert app["GameplayBBoxBoneName"] == "Chassis"
        bones = d.read(_module(d, uid, "TurretSkeleton"))
        assert d.read(bones["MeshDescriptor"]["ref"])["FileName"] == mesh_path("ZUBR")
        model = d.read(TEMPLATE)
        paths = [d.read(d.read(v["ref"])["MeshDescriptor"]["ref"])["FileName"]
                 for v in model["DepictionAlternatives"]]
        assert paths == [mesh_path("ZUBR", n % 3) for n in range(6)]
    c = d.read(_module(d, SEA, "CompanyUnit"))["CompanyDescriptor"]["ref"]
    assert _module(d, c, "ModernWarfareOrderable") == ORDERS
    assert _module(d, SEA, "Transporter") == _module(d, 20290, "Transporter")
    assert not model["SubDepictions"]


def _channels(e):
    d = e.db
    mounts, actions, operators = [], [], [e.ref(58991)]
    source = d.read(_module(d, LPD, "WeaponManager"))
    app = d.read(_module(d, LPD, "ApparenceModel"))
    art = d.read(d.read(app["Depiction"]["ref"])["DepictionTemplate"]["ref"])
    for slot, side in enumerate(SIDES):
        tag, donor = slot + 1, slot + 7

        def own(i, part, **values):
            return e.ref(e.patch(e.clone(i, f"zubr/forward/{tag}/{part}"), **values))

        old, = (t["ref"] for t in source["TurretDescriptorList"]
                if d.read(t["ref"])["TagIndex"] == donor)
        weapon, = d.read(old)["MountedWeaponDescriptorList"]
        original = d.read(weapon["ref"])
        assert original["Ammunition"] == e.ref(AMMO)
        assert source["Salves"][original["SalvoStockIndex"]] == STOCK
        effect = f"weapon_effet_tag{tag}"
        label = f"tourelle{tag}"
        tracking = dict(TargetPositionPhysicalPropertyName=f"TargetPositionTurret{tag}",
                        FlyingTimeAndHitPhysicalPropertyName=f"FlyingTimeAndHit{tag}")
        # The combined row is display only. No shared stock or shared firing axis.
        gun = own(weapon["ref"], "gun", SalvoStockIndex=slot,
                  SalvoStockIndex_ForInterface=0, EffectTag=effect)
        base, arc, low, high = map(math.radians, (45 * side, 120, -4, 75))
        mounts.append(own(old, "turret", MountedWeaponDescriptorList=[gun],
                          Tag=label, TagIndex=tag, AngleRotationBase=base,
                          AngleRotationMax=arc, AngleRotationMinPitch=low,
                          AngleRotationMaxPitch=high, **tracking))
        op, = (v["ref"] for v in art["Operators"] if d.read(v["ref"]).get("OperatorId")==f"tourelle{donor}")
        operators.append(own(op, "operator", OperatorId=label,
                             ZAxisNode=f"Tourelle_{tag:02}", YAxisNode=f"Axe_Canon_{tag:02}",
                             ZAxisPhysicalPropertyName=label, YAxisPhysicalPropertyName=label+"axe",
                             MinZAngle=base-arc, MaxZAngle=base+arc, MinYAngle=low, MaxYAngle=high))
        (event, fx), = (item for item in art["Actions"] if item[0][0] == original["EffectTag"])
        assert event[1:] == ["tir_c", "1"]
        fire, sound = d.read(fx["ref"])["SubHappenings"]
        act = d.read(fire["ref"])["ActionDescriptor"]["ref"]
        muzzle = own(act, "muzzle", SousMobile=f"Fx_Tourelle{tag}_Tir_01")
        burst = own(fire["ref"], "fire", ActionDescriptor=muzzle, **tracking)
        actions.append([[effect, *event[1:]], own(fx["ref"], "fx", SubHappenings=[burst, sound])])
    return mounts, actions, operators


def repair(packed):
    if not __debug__:
        raise RuntimeError("Enable validation")
    e = _Editor(packed)
    d = e.db
    _hull(d)
    if d.read(MANAGER)["TurretDescriptorList"]:
        verify(d)
        return packed
    assert d.read(TEMPLATE)["Operators"] == [e.ref(58991)] and not d.read(TEMPLATE)["Actions"]
    assert d.read(MANAGER)["Salves"] == [-1]*29
    assert not any(d.read(ORDERS)[k] for k in ("CanShoot","CanAttack","CanMoveAndAttack"))
    mounts, actions, operators = _channels(e)
    e.patch(MANAGER, TurretDescriptorList=mounts, Salves=[STOCK, STOCK]+[-1]*27)
    e.patch(TEMPLATE, Actions=actions, Operators=operators)
    e.patch(ORDERS, CanShoot=True, CanAttack=True, CanMoveAndAttack=True)
    result, out = e.finish()
    verify(out)
    assert len(out.o) == len(d.o)+12
    assert {i for i, obj in enumerate(d.o) if obj!=out.o[i]} == {MANAGER,TEMPLATE,ORDERS}
    return result


def verify(d):
    _hull(d)
    orders = d.read(ORDERS)
    assert all(orders[k] for k in ("CanShoot","CanAttack","CanMoveAndAttack","CanLoadUnit"))
    assert orders["CanUnloadFromTransport"] is False  # custom four-slot unload
    mgr, art = d.read(MANAGER), d.read(TEMPLATE)
    smoke = mgr["Salves"][28] == 2
    assert mgr["Salves"] == [STOCK, STOCK] + [-1]*26 + [2 if smoke else -1]
    assert len(mgr["TurretDescriptorList"]) == 2 + smoke
    if smoke:
        reserve = d.read(mgr["TurretDescriptorList"][-1]["ref"])
        mount, = reserve["MountedWeaponDescriptorList"]
        hidden = d.read(mount["ref"])
        assert hidden["SalvoStockIndex"] == 28 and hidden["SalvoStockIndex_ForInterface"] == -1
        ammo = d.read(hidden["Ammunition"]["ref"])
        assert ammo["InterdireTirReflexe"] and not ammo["AffichageMenu"]
        assert not any(v for k, v in ammo.items() if k.startswith("PorteeMaximale"))
    assert len(art["Actions"]) == len(art["Operators"])-1 in (2, 3)
    if len(art["Actions"]) == 3:
        from weapon_targets.naval_cycle import verify_dust
        verify_dust(d, SEA)
    assert art["Operators"][0]=={"ref":58991}
    for slot, side in enumerate(SIDES):
        tag = slot+1
        op = d.read(art["Operators"][tag]["ref"])
        t = d.read(mgr["TurretDescriptorList"][slot]["ref"])
        w, = t["MountedWeaponDescriptorList"]
        gun = d.read(w["ref"])
        assert t["TagIndex"]==tag and t["Tag"]==op["OperatorId"]==f"tourelle{tag}"
        assert op["ZAxisNode"]==f"Tourelle_{tag:02}" and op["YAxisNode"]==f"Axe_Canon_{tag:02}"
        assert op["ZAxisPhysicalPropertyName"]==t["Tag"] and op["YAxisPhysicalPropertyName"]==t["Tag"]+"axe"
        for v, want in [(t["AngleRotationBase"],45*side),(t["AngleRotationMax"],120),
                        (op["MinZAngle"],45*side-120),(op["MaxZAngle"],45*side+120),
                        (t["AngleRotationMinPitch"],-4),(t["AngleRotationMaxPitch"],75)]:
            assert abs(math.degrees(v)-want)<.001
        assert (op["MinYAngle"],op["MaxYAngle"])==(t["AngleRotationMinPitch"],t["AngleRotationMaxPitch"])
        assert gun["Ammunition"]=={"ref":AMMO} and gun["TirContinu"] and gun["TirEnMouvement"]
        assert gun["SalvoStockIndex"]==slot and gun["SalvoStockIndex_ForInterface"]==0
        event, fx = art["Actions"][slot]
        assert event==[gun["EffectTag"],"tir_c","1"] and event[0]==f"weapon_effet_tag{tag}"
        fire, sound = d.read(fx["ref"])["SubHappenings"]
        desc = d.read(fire["ref"])
        assert sound=={"ref":89682}
        assert desc["TargetPositionPhysicalPropertyName"]==t["TargetPositionPhysicalPropertyName"]==f"TargetPositionTurret{tag}"
        assert desc["FlyingTimeAndHitPhysicalPropertyName"]==t["FlyingTimeAndHitPhysicalPropertyName"]==f"FlyingTimeAndHit{tag}"
        assert d.read(desc["ActionDescriptor"]["ref"])["SousMobile"]==f"Fx_Tourelle{tag}_Tir_01"
    assert d.read(AMMO)["NbTirParSalves"]==15
