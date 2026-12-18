"""Review front-face depth pairs in exported airframes. Run flight_views.py first."""

from pathlib import Path
import numpy as np
import sys
from armor_depth import view

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_probe"))
from flight_defs import PLANES, M, STORES
from flight_sources import out


def inspect(k):
    v = np.load(out / (k + "-tri.npy"))
    size = np.ptp(v, axis=(0, 1)).max()
    v = v * M + [1, 0, 3.9]
    samples = []
    for yaw, elevation in [(0, 0), (180, 0), (90, 0), (-90, 0), (0, 90), (0, -90)] + [
        (a, b) for a in (45, 135, 225, 315) for b in (-28, 28)
    ]:
        z, z2, f, _ = view(v, yaw, elevation, 512, 512, 392 / size / M)
        samples.append((z - z2)[f >= 0])
    depths = np.concatenate(samples)
    return len(v), *[
        round(100 * (depths < t).mean(), 4) for t in (0.018, 0.004, 0.00005)
    ]


if __name__ == "__main__":
    print("mesh triangles below_0.018_pct below_0.004_pct below_0.00005_pct")
    planes = [*PLANES, "GJ11AT", "GJ11LB", "WZ8", "Y20"]
    for k in sys.argv[1:] or [*planes, *["LG" + k for k in planes], *STORES]:
        print(k, *inspect(k), flush=True)
