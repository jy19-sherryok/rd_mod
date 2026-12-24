"""Stage private Toolkit units without touching any existing unit or launching a repack."""

import re
import shutil

from toolkit_client import WORKSPACE
from weapon_targets.riflemen import MESHES, TRUCKS


def stage():
    mod = WORKSPACE / "mods/wz8_chi"
    units = mod / "source/units"
    meshes = mod / "assets/meshes"
    donors = {"MSLOG": "SX2300", "MSAPC": "ZBL09"}
    for i, key in enumerate([*MESHES, *TRUCKS, "SRIOT"], 1):
        base = donors.get(key, "WZ8")
        dst = units / f"XJU9_{key}_CHI.unit.wsd"
        if dst.exists():
            continue
        src = (units / f"XJU9_{base}_CHI.unit.wsd").read_text(encoding="utf8")
        token = re.search(r"NameInMenuToken : t1d = tok ([0-9a-f]+)", src).group(1)
        mesh = meshes / f"xju9_{key.lower()}_chi.fbx"
        src = (
            src.replace(f"XJU9_{base}_CHI", f"XJU9_{key}_CHI")
            .replace(f"xju9_{base.lower()}_chi", mesh.stem)
            .replace(token, f"fa28c0de{i:08x}")
        )
        assert mesh.name in src
        if not mesh.exists():
            shutil.copyfile(meshes / f"xju9_{base.lower()}_chi.fbx", mesh)
        dst.write_text(src, encoding="utf8", newline="\n")


if __name__ == "__main__":
    stage()
