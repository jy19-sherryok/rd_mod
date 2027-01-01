"""Local originals used by importers and the build. Never search incoming batches."""
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[2] / "build/model-sources"
CHI = ARCHIVE / "CHI"
US = ARCHIVE / "US"
SOLDIER = CHI / "soldier"
AIRPORT = ARCHIVE / "international-airport-fictional-civil-airport.zip"
PARACHUTE = ARCHIVE / "parachute.zip"

# The other CN093 GLB is the separate FPVR model used by batch47_sources.
SCV_FPV = CHI / "CN093_FPV无人机.glb"
