"""Register the actual ground vertical SAM mounts, including their EW variants."""

import math

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.naval_salvos import variants


ERECT = {"HQ-9B", "HQ-9", "S-300PMU2", "S-400 CHI", "HQ-11", "HQ-16A", "HQ-16B", "HQ-16FE"}
INTERNAL = {"HQ-17", "HQ-17A"}


def profiles(db, meta):
    tags = {r["id"]: r for r in meta["ammo_tags"]["ammo"]}
    copies = variants(db, meta["ew_balance"])
    rows = []
    for c in meta["china"]["cards"]:
        name = c["name"].strip()
        if name not in ERECT | INTERNAL:
            continue
        uid = c["unit"]
        unit = db.read(uid)
        assert unit["UnitMovingType"] in (3, 5, 7)
        assert (uid in meta["chi46"]["tel"]) == (name in ERECT)
        item, = c["equipment"]
        aid = item["ammo"]
        ammo = db.read(aid)
        assert tags[aid]["kind"] == "RADAR_AA" and tags[aid]["guid"] == ammo["DescriptorId"]
        assert ammo["ProjectileType"] == 5 and ammo["PorteeMaximaleHA"] > 0
        assert tags[aid]["entity"] == ammo["MissileDescriptor"]["ref"]
        manager = db.read(body(db, dict(unit["Modules"])["WeaponManager"]))
        matches = []
        for t in manager["TurretDescriptorList"]:
            turret = db.read(t["ref"])
            for m in turret["MountedWeaponDescriptorList"]:
                mount = db.read(m["ref"])
                if mount["Ammunition"]["ref"] == aid:
                    assert manager["Salves"][mount.get("SalvoStockIndex", 0)] > 0
                    matches.append(turret)
        turret, = matches
        assert math.isclose(turret["AngleRotationMaxPitch"], math.pi / 2, abs_tol=1e-5)
        assert math.isclose(turret["AngleRotationBasePitch"], math.pi / 2, abs_tol=1e-5) == (name in ERECT)
        assert copies[aid]
        for _, vid, role, _ in copies[aid]:
            assert role == "defence" and db.read(vid)["MissileDescriptor"] == ammo["MissileDescriptor"]
        rows.append(dict(name=name, unit=uid, ammo=aid, unit_guid=unit["DescriptorId"],
                         ammo_guid=ammo["DescriptorId"], check_pitch=name in INTERNAL,
                         ew_variants=len(copies[aid])))
    assert {r["name"] for r in rows} == ERECT | INTERNAL
    assert len(rows) == len({r["ammo_guid"] for r in rows}) == len(ERECT | INTERNAL)
    return rows


def build(packed: bytes, meta: dict) -> bytes:
    # The projectile descriptors also fly from non-vertical launchers. Keep
    # every NDF object intact and apply the turn to the live instance only.
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    meta["vls_maneuver"] = dict(delay_s=0.5, radius_m=50, launchers=profiles(APSEditor(packed).db, meta))
    if "vls-maneuver" not in meta["components"]:
        meta["components"].append("vls-maneuver")
    meta["combat_tested"] = False
    return packed


def header(text, meta):
    def guid(value):
        return "Guid{{" + ",".join(map(str, bytes.fromhex(value))) + "}}"

    cfg = meta["vls_maneuver"]
    lines = [
        "#define RD_LAND_VLS 1",
        "struct LandVls { Guid unit,ammo; bool check_pitch; };",
        f'inline constexpr double land_vls_delay={cfg["delay_s"]},land_vls_radius={cfg["radius_m"]};',
        "inline constexpr LandVls land_vls[]={",
    ]
    for r in cfg["launchers"]:
        lines.append("{" + guid(r["unit_guid"]) + "," + guid(r["ammo_guid"]) + ","
                     + str(r["check_pitch"]).lower() + "},")
    block = "\n".join(lines + ["};", ""])
    marker = "inline constexpr Guid chi_tel[]="
    if text.count(marker) != 1 or ("RD_LAND_VLS" in text and text.count(block + marker) != 1):
        raise ValueError("Unexpected ground launcher table")
    return text if block in text else text.replace(marker, block + marker)
