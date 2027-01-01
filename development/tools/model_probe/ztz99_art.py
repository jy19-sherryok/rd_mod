"""Build private atlases for the assembled 99A OBJ and its SCV-station derivative."""

from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / "development/build/modeling/toolkit-workspace/imports/wz8"
SIZE = 4096
# Pixel boxes in top-left coordinates, with replicated gutters for mipmaps.
TILES = {
    "ztz_99a_body": (0, 0, 2688, 2688),
    "ztz_99a_turret": (0, 2688, 2688, 1344),
    "ztz_99a_gun": (2688, 0, 1408, 704),
    "cn_ztz_99a_track": (2688, 704, 448, 1984),
    "ztz_99a_mg": (3136, 704, 960, 480),
    "mg_qjc88": (3136, 1184, 960, 480),
    "mg_pkt": (3136, 1664, 640, 320),
    "mg_dshkm_ammo": (3776, 1664, 320, 320),
    "us_turret_glass": (3136, 1984, 320, 320),
    "headlight_glass": (3456, 1984, 320, 320),
    "smooth_barrel_a": (3776, 1984, 320, 320),
    "cn_ztz_99_phys_track": (3136, 2304, 960, 384),
    "SCV": (2688, 2688, 1408, 1408),
}
PAD = 8


def archive():
    outer = ZipFile(CHI / "chinese-ztz-99a.zip")
    inner = ZipFile(BytesIO(outer.read("source/ztz99a-war-thunder.zip")))
    return outer, ZipFile(BytesIO(inner.read("source/ZTZ99A.zip")))


def paint():
    from PIL import Image
    import numpy as np
    import cv2

    outer, src = archive()
    for key in ("Z99A", "Z99B"):
        canvas = Image.new("RGB", (SIZE, SIZE), "#373d30")
        for name, (x, y, w, h) in TILES.items():
            if name == "SCV":
                if key == "Z99A":
                    continue
                img = Image.open(ART / "Z100FS_paint.png")
            elif name in ("ztz_99a_body", "ztz_99a_turret", "ztz_99a_gun"):
                img = Image.open(BytesIO(outer.read("textures/" + name + ".png")))
            else:
                filename = next(
                    f
                    for f in src.namelist()
                    if f.startswith("textures/" + name + "_c.") or f.startswith("textures/" + name + "_c_")
                )
                img = Image.open(BytesIO(src.read(filename)))
            img = img.convert("RGB")
            if name == "cn_ztz_99a_track":
                img = Image.fromarray(np.tile(np.asarray(img), (14, 1, 1)))
            w -= 2 * PAD
            h -= 2 * PAD
            img = img.resize((w, h), Image.Resampling.LANCZOS)
            if name in ("ztz_99a_body", "ztz_99a_turret", "ztz_99a_gun"):
                # Bring back surface relief lost on conversion to a single opaque diffuse map.
                normal = Image.open(BytesIO(src.read("textures/" + name + "_n_n.jpg"))).resize((w, h))
                n = np.asarray(normal, dtype="f") / 255 - 0.5
                a = np.asarray(img, dtype="f")
                edge = a - cv2.GaussianBlur(a, (0, 0), 1.7)
                # The provided paint is dark when lit by RD. Lift midtones
                # towards the 04A woodland palette, leaving stencils and metal intact.
                lum = a.mean(2)
                mask = np.clip((lum - 15) / 22, 0, 1) * np.clip((159 - lum) / 48, 0, 1)
                mask *= np.clip((a[:, :, 1] - a[:, :, 2]) / 13, 0, 1)
                offset = (20, 26, 29) if key == "Z99A" else (17, 24, 30)
                target = 0.88 * a + 0.12 * lum[:, :, None] + offset
                a = (
                    a
                    + (target - a) * mask[:, :, None]
                    + edge * 0.58
                    + (n[:, :, 1] * 19 - n[:, :, 0] * 12)[:, :, None]
                    + 3
                )
                img = Image.fromarray(np.clip(a, 4, 249).astype("uint8"))
            if name == "SCV":
                # Retain the original station detail and dark metal, match painted areas to the turret.
                a = np.asarray(img, dtype="f")
                lum = a.mean(2)
                weight = np.clip((lum - 45) / 48, 0, 1) * np.clip((a[:, :, 0] - a[:, :, 2]) / 18, 0, 1)
                olive = lum[:, :, None] * (0.58, 0.64, 0.41)
                img = Image.fromarray((a + (olive - a) * weight[:, :, None]).astype("uint8"))
            tile = np.pad(np.asarray(img), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge")
            canvas.paste(Image.fromarray(tile), (x, y))
        canvas.paste((40, 43, 36), (0, 4032, 2688, 4096))
        canvas.save(ART / (key + "_paint.png"), compress_level=2)
        print(key, "opaque", canvas.size)


if __name__ == "__main__":
    paint()
