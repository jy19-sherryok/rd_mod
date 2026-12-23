"""Repackage official map output for the local Red Dragon importer's source format."""

import shutil
import time
from bake import IMPORT, GAME, NAME, OUT, engine
from edat_create import create, Edat
from ndf_source import unpack
from shoreline_compat import explicit_empty_count, legacy_heightfield
from shoreline_scenario import SEED
from water import cleaned_water


def run():
    source = IMPORT / "original"
    target = IMPORT / "compat"
    target.mkdir(parents=True, exist_ok=True)
    for path in source.glob("*.dat"):
        if path.name in [NAME + ".dat", NAME + "_Definition.dat"]:
            continue
        shutil.copy2(path, target / path.name)
    for suffix, folder in [("_Definition", "definition"), ("", "body")]:
        name = NAME + suffix + ".dat"
        root = OUT / "unpack" / folder
        if root.exists():
            root.rename(root.with_name(f"{folder}-{time.time_ns()}"))
        root.mkdir(exist_ok=True, parents=True)
        if suffix and not (source / name).exists():
            root = GAME / "Gen/NDF/Maps" / NAME
        else:
            engine.run(
                "unpack-" + folder,
                [
                    GAME / "Tools/DataPacker.exe",
                    "unpack",
                    source / name,
                    "-outputdir",
                    root,
                ],
                GAME / "Tools",
            )
        if suffix:
            files = {
                f"ndf/maps/{p.stem.lower()}/{NAME.lower()}.ndfbin": bytes(
                    unpack(p.read_bytes())
                )
                for p in root.rglob("*.txn")
            }
            assert len(files) >= 3
        else:
            files = {
                p.relative_to(root).as_posix(): p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            }
            for k, data in list(files.items()):
                if k.endswith(".Kdt") and len(data) < 390:
                    files[k] = explicit_empty_count(data)
            k = "Output/HeightFieldWithDisplacement.tgv"
            files[k] = legacy_heightfield(files[k])
            k = "Output/WaterMeshes_v2.ndfbin"
            if k in files:
                files[k], removed = cleaned_water(files[k], expected_height=35 * 215)
                assert cleaned_water(files[k])[1] == 0
                print("Collapsed surface triangles removed", removed)
        create(target / name, files, SEED, flat=True)
        print(name, len(Edat(target / name).entries))


if __name__ == "__main__":
    run()
