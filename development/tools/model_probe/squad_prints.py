from zipfile import ZipFile
from pathlib import Path
import numpy as np, re, fast_simplification
from model_sources import SOLDIER

out = Path("development/build/modeling/people/local")
for p in (SOLDIER / "out source weapons").glob("*.3mf"):
    k = "95" if "95" in p.name else "201B"
    content = ZipFile(p).read("3D/Objects/object_1.model")
    v = np.array(re.findall(rb'<vertex x="(.*?)" y="(.*?)" z="(.*?)"', content), float)
    f = np.array(
        re.findall(rb'<triangle v1="(.*?)" v2="(.*?)" v3="(.*?)"', content), np.int32
    )
    print(k, len(v), len(f), np.ptp(v, axis=0), flush=True)
    if len(f) > 30000:
        v, f = fast_simplification.simplify(v, f, target_count=26000)
    np.savez(out / (k + ".npz"), v=v, f=f)
