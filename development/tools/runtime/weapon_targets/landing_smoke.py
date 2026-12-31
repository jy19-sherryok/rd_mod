"""Use the fleet's inert smoke carrier on the six small landing craft."""
from collections import defaultdict

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.small_craft import CRAFT
from weapon_targets.smoke_stock import SLOT


CAPACITY = 2
DONOR = 162747  # Type 071 with the fleet's isolated reserve, after smoke_stock.isolate.
LANDING = {
    "Unit_RD_SPECIAL_ZUBR",
    "Unit_RD_SPECIAL_ZUBR_Sea",
    "Unit_RD_SPECIAL_YEMA726",
    "Unit_RD_US109_1",  # US LCAC
    "Unit_RD_US110_1",  # LCU-1700
    "Unit_RD_SPECIAL_Support_JP_LCAC",
    "Unit_RD_SPECIAL_Support_ROC_LCU",
}


def _split(d, w):
    """Keep every firing turret unchanged. Only accept an isolated last reserve."""
    turrets = w["TurretDescriptorList"]
    for t in turrets:
        mounts = d.read(t["ref"])["MountedWeaponDescriptorList"]
        for m in mounts:
            hidden = d.read(m["ref"])
            if hidden.get("SalvoStockIndex", 0) != SLOT:
                continue
            assert t == turrets[-1] and len(mounts) == 1
            assert hidden["SalvoStockIndex_ForInterface"] == -1
            ammo = d.read(hidden["Ammunition"]["ref"])
            assert not ammo["AffichageMenu"] and ammo["InterdireTirReflexe"] and not ammo["TirReflexe"]
            assert not any(v for k, v in ammo.items() if k.startswith("PorteeMaximale"))
            return turrets[:-1], t, hidden["Ammunition"]["ref"]
    return turrets, None, None


def plan(d, meta):
    assert LANDING <= CRAFT and SLOT == 28
    owners, units = defaultdict(set), {}
    for uid in range(len(d.o)):
        if d.cls(uid) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        u = d.read(uid)
        mods = dict(u.get("Modules", []))
        if "WeaponManager" not in mods:
            continue
        wm = body(d, mods["WeaponManager"])
        owners[wm].add(uid)
        key = u.get("ClassNameForDebug")
        if key in LANDING:
            assert u["Factory"] == 12 and uid not in meta["fleet"]["units"]
            units[uid] = dict(unit=uid, name=key, guid=u["DescriptorId"], manager=wm)
    assert len(units) == len(LANDING) and {u["name"] for u in units.values()} == LANDING
    assert len({u["guid"] for u in units.values()}) == len(LANDING)
    assert d.read(DONOR)["ClassNameForDebug"] == "Unit_RD_SPECIAL_LPD071_Sea"
    fleet = d.read(body(d, dict(d.read(DONOR)["Modules"])["WeaponManager"]))
    _, carrier, ammo = _split(d, fleet)
    assert carrier and ammo == meta["fleet"]["ammo"]
    assert d.read(ammo)["SupplyCost"] == meta["fleet"]["price"]
    tag = d.read(carrier["ref"])["TagIndex"]
    edits = {}
    for wid in sorted({u["manager"] for u in units.values()}):
        assert owners[wid] <= units.keys(), (wid, owners[wid] - units.keys())
        w = d.read(wid)
        guns, reserve, _ = _split(d, w)
        assert all(d.read(t["ref"])["TagIndex"] != tag for t in guns)
        stock = list(w["Salves"])
        assert len(stock) == SLOT + 1
        assert stock[SLOT] in ((16, CAPACITY) if reserve else (-1,))
        if stock[SLOT] != CAPACITY or carrier != reserve:
            stock[SLOT] = CAPACITY
            edits[wid] = dict(Salves=stock, TurretDescriptorList=guns + [carrier])
    return edits, dict(capacity=CAPACITY, slot=SLOT, donor=DONOR, ammo=ammo,
                       carrier=carrier["ref"], units=list(units.values()))


def verify(before: bytes, after: bytes, meta: dict):
    if not __debug__:
        raise RuntimeError("Enable validation")
    d, out = APSEditor(before).db, APSEditor(after).db
    changes, report = plan(d, meta)
    assert report == meta["landing_smoke"] and plan(out, meta) == ({}, report)
    assert len(d.o) == len(out.o)
    assert {i for i, row in enumerate(d.o) if row != out.o[i]} == changes.keys()
    for wid, fields in changes.items():
        assert d.cls(wid) == out.cls(wid)
        assert out.read(wid) == dict(d.read(wid), **fields)
        assert _split(d, d.read(wid))[0] == _split(out, out.read(wid))[0]
        assert d.read(wid)["Salves"][:SLOT] == out.read(wid)["Salves"][:SLOT]


def build(packed: bytes, meta: dict) -> bytes:
    if not __debug__:
        raise RuntimeError("Enable validation")
    editor = APSEditor(packed)
    changes, report = plan(editor.db, meta)
    meta["landing_smoke"] = report
    if not changes:
        return packed
    for wid, fields in changes.items():
        editor.patch(wid, **fields)
    result, _ = editor.finish()
    verify(packed, result, meta)
    return result


def header(text: str, meta: dict) -> str:
    # A separate list prevents an accidental opt-in to the large warships'
    # missile assignment logic and overrides any old 16-charge naval binding.
    cfg = meta["landing_smoke"]
    assert cfg["capacity"] == CAPACITY and cfg["slot"] == SLOT
    guids = ["Guid{{" + ",".join(map(str, bytes.fromhex(u["guid"]))) + "}}" for u in cfg["units"]]
    block = "\n".join([
        "#define RD_LANDING_SMOKE 1",
        f"inline constexpr unsigned landing_smoke_capacity={CAPACITY};",
        "inline constexpr Guid landing_smoke[]={" + ",".join(guids) + "};",
        "",
    ])
    marker = "inline constexpr Guid fleet_smoke[]="
    if text.count(marker) != 1 or ("RD_LANDING_SMOKE" in text and text.count(block + marker) != 1):
        raise ValueError("Unexpected fleet smoke bindings")
    return text if block in text else text.replace(marker, block + marker)
