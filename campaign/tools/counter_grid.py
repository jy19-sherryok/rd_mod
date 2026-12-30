"""Keep native campaign grid origins separate from visual rally points."""
import numpy as np
import shapely as sh
from shapely.geometry import shape
from terrain import OFFSET

STEP = 8500
HALF = 32


def stencil(zone, sites):
    poly = shape(zone["geometry"])
    center = poly.centroid
    axis = np.arange(-HALF, HALF+1) * STEP
    x, y = np.meshgrid(axis + round(center.x), axis + round(center.y))
    quality = np.zeros(x.shape, dtype=np.uint8)
    # Smaller clearances are last resorts on narrow islands. Protect static
    # airport and harbour markers even when the nearest ring is crowded.
    for margin, facility in [(5000, 14500), (11500, 24000), (18000, 33500), (30000, 50000)]:
        region = poly.buffer(-margin)
        sh.prepare(region)
        ok = sh.contains_xy(region, x, y)
        for sx, sy in sites:
            ok &= (x-sx)**2 + (y-sy)**2 > facility**2
        quality += ok
    return quality


def generate(plan, guid, path, sectors=None):
    forms_meta = []
    zones, pawns = [], []
    from strait_stage import MAINLAND
    from stage_events import UNITY_NATIVE
    island, masks = [], []
    nantou = -1
    if plan.get("day0"):
        for zone in plan["zones"]:
            if zone.get("name")=="南投": nantou=len(zones)
            island.append(str(int(zone.get("name") in MAINLAND)))
            sites = [s["xy"] for s in plan["sites"] if s["zone"] == zone["id"]]
            mask = stencil(zone, sites)
            if not mask.any():
                raise ValueError(f"No usable rally cells in {zone['id']}")
            poly = shape(zone["geometry"])
            def pair(x, y):
                return f"{{{round(x+OFFSET)}.f,{round(y+OFFSET)}.f}}"
            origin = pair(*zone["center"])
            rally = pair(*poly.centroid.coords[0])
            left, top, right, bottom = poly.bounds
            rows = "\n".join('"' + ''.join(map(str,row)) + '"' for row in mask)
            zones.append(f"{{{origin},{rally},{pair(left,top)},{pair(right,bottom)},\n{rows}}},")
        for g in plan["groups"]:
            forms = [("",g["category"])]
            if g["transport"]["mode"] == "sea":
                forms.append(("_Ship","fleet"))
            if g.get("day0Airlift"):
                forms.append(("_Air","transportPlane"))
            if g.get("rapidAir"):
                forms.append(("_Rapid","transportPlane"))
            for suffix, kind in forms:
                forms_meta.append((g,suffix,kind))
                hull = kind == "fleet" and g.get("strategicHull") and not suffix
                size = "Deck" if hull else {"fleet":"Ship", "air":"Plane", "helicopter":"Helo",
                                           "transportPlane":"Plane"}.get(kind,"Land")
                varied = g.get("nation")=="TW" and g["arrival"]=="start" and not suffix
                watch = (1 if g.get("waitLanding") else 2 if g.get("regroup") else 0)
                if g.get("wave")=="mobilizeTW": watch |= 4
                if g.get("wave")=="mass": watch |= 8
                if g.get("nation")=="TW" and g["arrival"]=="start": watch |= 64
                if g.get("stationaryGuard"): watch |= 128
                if size in ("Land","Helo"):watch |= 16 if g.get("side")=="red" else 32
                masks.append(str(watch))
                key = ",".join(map(str,guid(g,suffix)))
                pawns.append(f"{{{{{key}}},{size},{int(varied)}}},")
    from fleet_policy import emit
    metadata = emit(plan, forms_meta, sectors)
    path.write_text(
        f"static_assert(half=={HALF} && step=={STEP});\n"
        f"static constexpr unsigned openingSize={sum(g['arrival']=='start' for g in plan.get('groups', []))};\n"
        f'static constexpr char unitySector[]="{UNITY_NATIVE if plan.get("straitStage")==2 else ""}";\n'
        f"static constexpr int nantou={nantou};\n"
        "static constexpr unsigned char status[]={"+",".join(masks+["0"])+"};\n"
        "static constexpr bool onIsland[]={"+",".join(island+["0"])+"};\n"
        "static constexpr Board boards[]={\n" + "\n".join(zones) +
        "\n{} };\nstatic constexpr Piece pieces[]={\n" + "\n".join(pawns) +
        "\n{} };\n"+metadata,encoding="ascii")
