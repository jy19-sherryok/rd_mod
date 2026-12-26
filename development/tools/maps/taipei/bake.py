"""Sync an independent level project, then use WARNO's official build tools."""

import os
import re
import shutil
import sys
from pathlib import Path
from workspace import OUT, SRC, WORK
from PIL import Image

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1]),
    str(Path(__file__).resolve().parents[2] / "controller"),
]
import warno_build as engine  # noqa: E402

ROOT = WORK.parent
GAME = Path(os.environ.get("WARNO_DIR", engine.GAME))
IMPORT = ROOT / "development/build/modeling/toolkit-workspace/imports/taipei_core"
LOCAL = engine.LOCAL
PROJECTS = {
    "taipei": ("TaipeiCore", "taipei_core", "Taipei"),
    "tamsui": ("TamsuiEstuary", "tamsui_estuary", "Tamsui"),
    "keelung": ("KeelungHarbor", "keelung_harbor", "Keelung"),
    "tainan": ("TainanHarbor", "tainan_harbor", "Tainan"),
    "kaohsiung": ("KaohsiungHarbor", "kaohsiung_harbor", "Kaohsiung"),
    "okinawa": ("OkinawaWest", "okinawa_west", "Okinawa"),
    "kinmen": ("KinmenCrossing", "kinmen_crossing", "Kinmen"),
    "penghu-core": ("PenghuInnerSea", "penghu_inner_sea", "Penghu"),
}
AREA = os.environ.get("RD_LEVEL_PROJECT", "taipei")
NAME, KEY, SUBDIR = PROJECTS[AREA]
if AREA != "taipei":
    OUT = OUT / AREA
    IMPORT = IMPORT.parent / KEY
TARGET = LOCAL / "LevelBuild" / NAME
LOGS = OUT / "logs"
SOURCE = OUT / SUBDIR
engine.LOGS = LOGS
LARGE = AREA in {"tamsui", "keelung", "tainan", "kaohsiung", "okinawa"}
CASES = (4, 3) if LARGE else (3, 2)


def sync():
    template = SRC / "official"
    if not template.exists():
        assert AREA == "taipei"
        assert (TARGET / "Map.ndf").is_file() and not (TARGET / "Items.sav").exists()
        shutil.copytree(TARGET, template)
    text = (template / "Map.ndf").read_text()
    assert "MapName is 'TaipeiCore'" in text
    text = text.replace("'TaipeiCore'", repr(NAME))
    if AREA != "taipei" and TARGET.exists():
        assert (TARGET / ".rd-level").read_text() == KEY
    for key, value in [
        ("NbCaseX", CASES[0]),
        ("NbCaseY", CASES[1]),
        ("WaterHeightInLBU", 35),
    ]:
        text, n = re.subn(key + r" is \d+", f"{key} is {value}", text)
        assert n == 1
    TARGET.mkdir(exist_ok=True)
    if AREA != "taipei":
        (TARGET / ".rd-level").write_text(KEY)
    (TARGET / "Map.ndf").write_text(text)
    shutil.copy2(template / "GraphicSettings.ndf", TARGET / "GraphicSettings.ndf")
    for name in ("Items.sav", "HeightMap.png", "Splat_map.png", "sdb.png"):
        shutil.copy2(SOURCE / name, TARGET / name)
    for name in ("Overview", "Minimap", "Preview", "Div_map"):
        im = Image.open(SOURCE / (name + ".webp")).convert(
            "RGBA" if name == "Overview" else "RGB"
        )
        im.save(TARGET / (name + ".png"))
    Image.open(template / "WaterFlow.png").resize(tuple(v * 256 for v in CASES)).save(
        TARGET / "WaterFlow.png"
    )


def main(stage):
    LOGS.mkdir(exist_ok=True)
    os.environ["SteamAppId"] = "1611600"
    tools = GAME / "Tools"

    def run(k, args):
        engine.run(k, args, tools)

    if stage in ["all", "generate", "sync"]:
        sync()
    if stage in ["all", "generate"]:
        run(
            "generate",
            [
                GAME / "WARNO.exe",
                "CommonData:Clusters/Bootstrap/ClusterBootstrapGeneration.ndf",
                "-headless",
                "-uselocaldata",
            ],
        )
        run(
            "cook",
            [
                tools / "AssetCooker.exe",
                "-e",
                "ProgDir:/CoreCatalog.cat",
                "-g",
                "../Gen",
                "-l",
                "EugenSystems/WARNO",
            ],
        )
    if stage in ["all", "bake"]:
        run(
            "bake",
            [
                GAME / "WARNO.exe",
                "CommonData:Clusters/Bootstrap/ClusterBootstrapBaking.ndf",
                "-uselocaldata",
                "-mapname",
                NAME,
            ],
        )
    if stage in ["all", "pack"]:
        assert NAME in (GAME / "Gen/DatasMap/MapName.ndf").read_text()
        run(
            "pack-source",
            [
                tools / "DataPacker.exe",
                "pack",
                "DataPacking/datapack_local_maps.ndf",
                "-gendir",
                "../Gen",
                "-local-data",
                "EugenSystems/WARNO",
            ],
        )
        run(
            "pack-baked",
            [
                tools / "DataPacker.exe",
                "pack",
                "DataPacking/datapack_baked_map.ndf",
                "../Gen/DatasMap/MapName.ndf",
                "-gendir",
                "../Gen",
                "-local-data",
                "EugenSystems/WARNO",
                "-outputdir",
                LOCAL / "Datapacks/Maps",
            ],
        )
        raw = IMPORT / "original"
        raw.mkdir(parents=True, exist_ok=True)
        for path in (LOCAL / "Datapacks/Maps").glob(NAME + "*.dat"):
            shutil.copy2(path, raw / path.name)
            print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
