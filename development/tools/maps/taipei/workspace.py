"""Paths shared by the Taipei source builder and offline map editor."""

from pathlib import Path
import sys

WORK = Path(__file__).resolve().parents[4] / "map creation"
SRC = WORK / "sources"
OUT = WORK / "build"
sys.path.insert(0, str(WORK / "lib"))
