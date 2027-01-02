"""Compare installed and staged ship effects against the local finished hulls."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from weapon_targets import ciws, ciws_ports as ports, weapon_icons
from weapon_targets.small_arms_stage import AircraftEditor, Edat, MEMBER, META, NDF, OUT, STAGE, sources


@lru_cache(None)
def geometry(hull):
    if hull in ("combat_boat_90", "lcu_1610", "sovremenny"):
        return None  # No local round-trip triangle export for retail hulls.
    folder = "ustw" if hull.startswith("bu") else "china-next"
    if hull in ("zubr", "lst072", "yema726"):
        folder = "landing26"
    if hull == "jari":
        folder = "chi47"
    with np.load(STAGE.parent / folder / hull.upper() / "saved.npz") as data:
        return data["v"].astype(float)


def clearance(hull, xyz):
    """Signed height above the highest XY triangle hit, including barrel caps."""
    v = geometry(hull)
    if v is None:
        return None
    def cross(l, r):
        return l[:, 0]*r[:, 1] - l[:, 1]*r[:, 0]
    a, b, c = v.transpose(1, 0, 2)
    e, f, p = b-a, c-a, xyz-a
    det = cross(e, f)
    with np.errstate(divide="ignore", invalid="ignore"):
        u, w = cross(p, f)/det, cross(e, p)/det
        mask = (abs(det) > 1.e-9) & (u >= -1.e-5) & (w >= -1.e-5) & (u+w <= 1.00001)
    if mask.any():
        return (p[mask, 2] - e[mask, 2]*u[mask] - f[mask, 2]*w[mask]).min()


def locate(root):
    spk = Edat(root / ciws.fx.BANK).get(ciws.fx.SKELETONS)
    files, read = ciws.apron.skeleton_index(spk)
    result = {}
    for p, i in files.items():
        if p.endswith(("_mid.ase2ndfbin", "_low.ase2ndfbin")):
            continue
        result[ports.design(p)] = i
    def xyz(hull, port):
        v = ciws.fx.positions(read(result[hull])).get(port)
        if v is not None:
            return np.array(v) / (ports.SCALE, -ports.SCALE, ports.SCALE)
    return xyz


def previous(db, wm, art, row, xyz):
    hull, n = row["hull"], row["turret"]
    for tr in db.read(wm)["TurretDescriptorList"]:
        turret = db.read(tr["ref"])
        if turret["TagIndex"] != n:
            continue
        for mr in turret["MountedWeaponDescriptorList"]:
            mount = db.read(mr["ref"])
            if mount["Ammunition"]["ref"] != row["ammo"]:
                continue
            tag = mount["EffectTag"]
            hits = [q["ref"] for k, q in db.read(art)["Actions"] if k[0] == tag]
            if not hits:
                return "无开火事件"
            event, = hits
            if row["kind"] == "launcher":
                return "误用连射事件" if mount.get("TirContinu") else "沿用佩里骨架"
            if db.cls(event) == "TSoundHappening":
                return "仅声音"
            shot = db.read(db.read(event)["SubHappenings"][0]["ref"])
            port = db.read(shot["ActionDescriptor"]["ref"])["SousMobile"].lower()
            pos = xyz(hull, port)
            if pos is None:
                return "无对应炮口"
            gap = clearance(hull, pos)
            if gap is not None and gap < -.20:
                return f"低于表面 {-gap:.2f} 米"
            if shot.get("TargetPositionPhysicalPropertyName") != ciws.track(n)["TargetPositionPhysicalPropertyName"]:
                return "瞄准通道错配"
            if shot.get("WaitBetweenShot") != db.read(row["ammo"])["TempsEntreDeuxFx"]:
                return "曳光间隔错配"
            if hull in ports.FIXED:
                return "供体预设点"
            return "原有炮口"
    assert row["uid"] == 139426 and n == 8
    return "旧版无此挂载"


def run():
    sources()
    old = AircraftEditor(Edat(NDF).get(MEMBER)).db
    db = AircraftEditor(Edat(OUT / NDF.name).get(MEMBER)).db
    meta = json.loads((OUT / META.name).read_bytes())
    rows = ciws.audit(db, meta)
    assert rows == meta["ship_armament"]["ciws"]
    labels = {r["unit"]: r["name"] for section in ("china", "strait") for r in meta[section]["cards"]}
    names = weapon_icons.names(OUT)
    before, after = locate(META.parent), locate(OUT)
    table, counts = [], Counter()
    for uid, hull, wm, art in ciws.ships(old):
        title = labels.get(uid, db.read(uid)["ClassNameForDebug"].removeprefix("Unit_RD_SPECIAL_"))
        label = f"{title} · {uid}"
        channels = [r for r in rows if r["uid"] == uid]
        if not channels:
            table.append(f"| {label} | 无近防挂载 | — | — | — | — | — |")
        for r in channels:
            status = previous(old, wm, art, r, before)
            counts[status] += 1
            pos = after(hull, r["port"])
            assert pos is not None
            gap = clearance(hull, pos)
            if hull in ports.FIXED or hull in ("bukidd", "bukang", "bulcs", "busan"):
                assert gap is not None and gap > 0, (hull, r["port"], gap)
            elif gap is not None:
                assert gap > -.1, (hull, r["port"], gap)
            coord = " / ".join(f"{x:.2f}" for x in pos) if geometry(hull) is not None else "原版骨架"
            height = "未测" if gap is None else ("管口端面" if abs(gap) < .08 else f"{gap:.2f}")
            ammo = names[db.read(r["ammo"])["Name"]]
            number = r["turret"]
            tag = r["tag"].split("tag")[-1]
            table.append(f"| {label} | {ammo} | {number} / {tag} | {status} | `{r['port']}` | {coord} | {height} |")
    text = [
        "# 现代舰艇近防挂点核对表", "",
        "本地候选与 RD0566 对照。43 张卡、32 种舰体，含 88 路有拦弹射程的近防炮与兼用火器、4 路近防导弹。"
        "不计大口径主炮和区域防空弹。每路只列一项原配置现象。同一座炮可对应多个射界和库存。", "",
        "坐标单位为模型米，依次为纵向、横向、高度，舰艏为纵向正值。净空按静止高模三角面垂直测量，"
        "只代表该点高于同一平面坐标处最高表面的距离。活动炮管端面单列，三种原版舰体仅核对骨架。"
        "简化舰模的固定挂点按甲板或上层建筑估算，未新增炮模。导弹列为发射轴挂点，实际弹体出生、转向与遮挡待实战验证。", "",
        "| 单位与编号 | 武器 | 炮塔 / 事件标签 | RD0566 | 候选挂点 | 模型坐标（米） | 净空（米） |",
        "|---|---|---|---|---|---|---|", *table, "",
    ]
    path = STAGE / "ciws-audit.md"
    path.write_text("\n".join(text), encoding="utf-8")
    print(path, counts)


if __name__ == "__main__":
    run()
