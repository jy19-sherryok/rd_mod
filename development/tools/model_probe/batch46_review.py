"""Offline per-model export review. Keep images out of source control."""

import sys
import numpy as np
from batch46_source import ART, OUT
from batch46_checks import audit, overview
from PIL import Image
from batch46_assemble import LENGTH


def run(k):
    root = OUT / k
    f = np.load(root / "export.npz")
    v, t, g = f["v"], f["t"], f["parts"]
    pic = np.array(Image.open(ART / (k + "_paint.png")).convert("RGB"))
    tc = t.mean(1)
    c = pic[((1 - tc[:, 1]) * (len(pic) - 1)).astype(int), (tc[:, 0] * (len(pic) - 1)).astype(int)]
    res = audit(v, g, k, root / "check", shade=c.astype("f"), w=374, h=210)
    n = sum(a[-1] for a in res["views"])
    print(k, len(v), round(res["volume"], 4), n, flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:]:
        if (OUT / k / "export.npz").exists():
            run(k)
    overview(list(LENGTH) + ["LGKJ600", "LGAG600"], "check")
