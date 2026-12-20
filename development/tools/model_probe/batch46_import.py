"""Stage private visual carriers. Reopen the workspace after staging and after pilot stripping."""

import sys
import re
import json
from batch46_source import OUT
from flight_import import run, mod
from toolkit_client import Client
import shutil

KEYS = "AFT09 AFT10 ZBD03 ZBD05 ZBD05A VN20 ZSL92 ZSL92B Z92FS C625 HQ9 HQ9B HQ17 HQ17A PGZ09 S300C S400C HQ12 CJ1K CJ100 CH901 Z19H Z21H KJ600 LGKJ600 AG600 LGAG600 D055 D052C D052D D052DL F054A F054B C056A AGI815A ORCA ORCAVT".split()


def stage(prefix="fa46c0de"):
    units = mod / "source/units"
    sample = (units / "XJU9_WZ8_CHI.unit.wsd").read_text(encoding="utf8")
    for i, k in enumerate(KEYS, 1):
        u = "XJU9_" + k + "_CHI"
        w = units / (u + ".unit.wsd")
        if w.exists():
            continue
        m = mod / "assets/meshes" / (u.lower() + ".fbx")
        if not m.exists():
            shutil.copyfile(m.with_name("xju9_wz8_chi.fbx"), m)
        txt = (
            sample.replace("XJU9_WZ8_CHI", u)
            .replace("xju9_wz8_chi.fbx", m.name)
            .replace("fa20c0de00000001", f"{prefix}{i:08x}")
        )
        w.write_text(txt, encoding="utf8", newline="\n")


def effects(keys=None):
    """Give the disposable carrier one channel per imported muzzle group.
    The actual unit's turrets and actions are built solely from the retail donor.
    """
    for k in (keys or KEYS):
        if k in {"LPD071", "F35A", "F35N", "AGI815A", "ORCA", "ORCAVT", "Z8LTR", "Z20TR"}:
            # The importer's effect replay resolves actual sockets, including
            # nonconsecutive channels and legacy flight rig anchors.
            data=(mod / f"assets/meshes/xju9_{k.lower()}_chi.fbx").read_bytes()
            groups={int(tag) for tag in re.findall(rb"fx_tourelle_?0?(\d+)_tir_", data, re.I)}
        else:
            desc = json.loads((OUT / k / "rig.json").read_bytes())
            groups = {int(m[1]) for name in desc["nodes"] if (m := re.match(r"Fx_Tourelle_?0?(\d+)_Tir_", name))}
        if len(groups) < 2:
            continue
        assert 1 in groups
        path = mod / f"source/units/XJU9_{k}_CHI.unit.wsd"
        text = path.read_text(encoding="utf8")
        if text.count(" TTurretUnitDescriptor (") == len(groups):
            continue
        assert text.count(" TTurretUnitDescriptor (") == 1
        a = text.index("                @object_232 TTurretUnitDescriptor (")
        b = text.index("\n            ]\n            Salves", a)
        original = text[a:b]
        rows = [original]
        for i in sorted(groups - {1}):
            copy = original.replace("@object_232", f"@object_{2000 + i * 2}").replace(
                "@object_233", f"@object_{2001 + i * 2}"
            )
            for term in [
                "tourelle",
                "TargetPositionTurret",
                "FlyingTimeAndHit",
                "weapon_effet_tag",
                "TagIndex : t03 = ",
            ]:
                copy = copy.replace(term + "1", term + str(i))
            rows.append(copy)
        path.write_text(text[:a] + ",\n".join(rows) + text[b:], encoding="utf8", newline="\n")


def gui(op, **params):
    c = Client()
    params["expected_revision"] = c.call("gui_context")["structuredContent"]["context_revision"]
    q = c.call("gui_" + op, params)["structuredContent"]
    print(str(q)[:380])
    assert not q.get("error")


if __name__ == "__main__":
    keys = sys.argv[1:]
    if keys == ["stage"]:
        stage()
    elif keys == ["effects"]:
        effects()
    elif keys == ["open"]:
        gui("workspace_open")
    elif keys == ["reload"]:
        gui("mod_select", name="wz8_chi")
    elif keys == ["repack"]:
        gui("mod_repack", name="wz8_chi")
    else:
        assert set(keys) <= set(KEYS + ["ZFPV100"])
        run(keys or KEYS + ["ZFPV100"])
