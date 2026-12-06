import os
from pathlib import Path

DEVELOPMENT = Path(__file__).resolve().parents[2]
BASELINE = DEVELOPMENT / "baseline" / "131544"
OUTPUT = DEVELOPMENT / "build" / "audit-131544"
DATABASE = OUTPUT / "RedDragon_131544.sqlite"
GAME = Path(os.environ.get(
    "WGRD_GAME_DIR", r"D:\SteamLibrary\steamapps\common\Wargame Red Dragon"
))
