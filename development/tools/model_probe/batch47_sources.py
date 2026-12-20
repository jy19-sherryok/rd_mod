"""Prepare local archives and hand-picked candidate parts. RD_CHI_BATCH=chi47."""

import sys, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import batch46_source as b
from batch46_source import OUT, SRC

assert OUT.name == "chi47"
bank = Path("D:/model_resource/3D/中国")
items = dict(
    Z8BASE="Z8LSUP.blend",
    Z20BASE="Z20SUP.blend",
    Y20BASE="Y20.blend",
    Y20LG="LGY20.blend",
    MS="CN008*glb",
    W09="CN003*glb",
    CHV="寻飞弹发射车.zip",
    PCL181="PCL-181*3mf",
    PHL03="phl-03-03.zip",
    P03B="CN040*glb",
    PLL05="CN037*glb",
    FPVR="CN093*Viktor*glb",
    CLAW="CN094*glb",
    SU35="CN133*glb",
    Z8G="CN002*glb",
    EQ2102=(7, "sketchfab01_42m.glb"),
    MV3=(6, "sketchfab01_chen.glb"),
    SX2190=(12, "sketchfab01_42m.glb"),
    FPVFO=(92, "sketchfab01_cg.gridfpv.glb"),
    ZBD04=(97, "warthunder01.gltf"),
    ZBD86A=(101, "warthunder01.gltf"),
    ZSD89=(104, "sketchfab01_42m.glb"),
    Z96A=(70, "warthunder01.gltf"),
    Z99=(72, "warthunder01.gltf"),
    Z96=(69, "warthunder01.gltf"),
    DF17=(33, "sketchfab01_chen.glb"),
    PHL11=(39, "sketchfab01_42m.glb"),
    PLZ05=(44, "warthunder01.gltf"),
    PLZ07=(46, "seapower01.obj"),
    PLZ89=(47, "seapower01.obj"),
    HQ11=(50, "warthunder01.gltf"),
    HQ16A=(52, "seapower02.obj"),
    HQ7B=(58, "sketchfab01_42m.glb"),
    PGZ04=(61, "warthunder01.gltf"),
    HQ6A=(57, "seapower02.obj"),
    MI171=(112, "seapower01.obj"),
    Z10H=(113, "warthunder01.gltf"),
    Z10AH=(113, "warthunder02.gltf"),
    VTU=(137, "sketchfab01_mikaillbayramm18.glb"),
    CH802=(121, "sketchfab01_malehakim.glb"),
    GJ2=(123, "warthunder01.gltf"),
    Y9EL=(136, "seapower01.obj"),
    KQ200=(144, "seapower01.obj"),
    Z18F=(152, "seapower01.obj"),
    Z20F=(153, "seapower01.obj"),
    KJ500=(79, "seapower01.obj"),
    Y9EW=(80, "seapower01.obj"),
    Z10B=(113, "seapower01.obj"),
    ZBD04B=(97, "sketchfab01_42m.glb"),
    Z96BAS=(69, "seapower01.obj"),
    PLA05=(44, "sketchfab01_42m.glb"),
    BJ=(111, "sketchfab01_42m.glb"),
    H7=(58, "sketchfab01_chen.glb"),
    KJ3K=(78, "variant01.glb"),
    BZK5=(120, "sketchfab01_flightclubua.glb"),
)


def source(k):
    item = items[k]
    if isinstance(item, str) and item.endswith(".blend"):
        return b.ART / item
    if isinstance(item, str):
        return next(SRC.glob(item))
    n, variant = item
    roots = (bank, SRC)
    for root in roots:
        candidates = list(root.glob(f"**/CN{n:03d}_*__{variant}"))
        if candidates:
            if len(candidates) != 1:
                raise ValueError((k, candidates))
            return candidates[0]
    raise FileNotFoundError((k, n, variant))


b.source = source
if __name__ == "__main__":
    if "--" in sys.argv:
        from batch46_scan import imported

        for k in sys.argv[sys.argv.index("--") + 1 :] or items:
            try:
                print("START", k, flush=True)
                if source(k).suffix != ".3mf":
                    imported(k)
            except Exception:
                traceback.print_exc()
    else:
        for k in sys.argv[1:] or items:
            try:
                b.unpack(k)
            except Exception:
                traceback.print_exc()
