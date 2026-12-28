"""Compile the campaign list banner, briefing video pair and native menu strings."""

import hashlib
import mmap
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

import battle_preview
import briefings
import business as ub
import shop_art
import tactical
import taipei
from strait_endings import MENU

PACK = r"pc\texture\pack\outgamemap.ppk"
BANNER = "GameData:/Assets/2D/Interface/UseOutGame/Campagne/ban_UB.png"
ASSET = battle_preview.resource(BANNER)
ALT = "Briefing/SC.dat"
WORK = ub.WORK.parent / "front"
FLAGS = ("chi", "us", "jap", "roc")
PICTURES = ("phase", "md1", "bomber", "armor")
WORDS = {
    "Name": ("Unfinished Business", "未竟之事"),
    "Date": ("2030", "2030"),
    "Description": (
        "In 1959, 230 founding generals of the People’s Republic sang\n"
        "“We Must Plant the Flag of Victory on Taiwan.” All have since died.\n"
        "During Exercise Joint Sword 2030, high-resolution imagery\n"
        "of Taiwan revealed something unusual.\n"
        "Commander, can we still trust the wisdom of future generations?",
        "1959年，230位开国将军合唱《一定要把胜利的旗帜插到台湾》，\n"
        "如今他们已经全部离世。\n"
        "联合利剑2030演习期间，\n"
        "对台湾岛的高清图像侦查传回了一些异常的信号。\n"
        "司令员，我们是否还要继续相信后人的智慧？",
    ),
    "Balance": (
        "China    /    United States, Japan, Taiwan",
        "中国    /    美国、日本、台湾",
    ),
    "Length": (MENU[0], "控制金门、澎湖。第14日结束前控制台北，第21日结束时结算。"),
}
VIDEO = r"assets\videos\campagne\ub."


def localize(files):
    edits = {}
    for name, raw in files.items():
        if name.endswith(r"\localisation\maps.dic") and ub.TOKENS[
            "Name"
        ] in ub.dictionary(raw):
            text = WORDS | ({"Length": MENU} if name.split("\\")[2] == "tc" else {})
            edits[name] = ub.localisation(
                raw,
                {ub.TOKENS[k]: v for k, v in text.items()},
                name.split("\\")[2] in ("sc", "tc"),
            )
    assert all(
        f"pc\\localisation\\{lang}\\localisation\\maps.dic" in edits
        for lang in ("us", "sc")
    )
    return edits


def menu(raw):
    b = ub.editor(raw)
    a = b.template
    (index,) = [
        i
        for i in b.topos
        if a.cls(i) == "TWargameStrategicMapInfo"
        and a.read(i)[0]["GUID"] == ub.GUID.hex()
    ]
    row = a.read(index)[0]
    donor = row["Banner"]["ref"]
    if a.read(donor)[0]["FileName"] == BANNER:
        return raw
    assert donor == 332 and a.read(323)[0]["Banner"] == row["Banner"]
    new = len(b.objects)
    b.objects.append(ub.edit(b, donor, {"FileName": taipei.string(b, BANNER, 28)}))
    b.topos.append(new)
    b.objects[index] = ub.edit(b, index, {"Banner": b.encode(b.ref(new, a.cls(donor)))})
    result = ub.emit(b)
    db = ub.editor(result).template
    assert all(db.objects[i] == obj for i, obj in enumerate(a.objects) if i != index)
    return result


def ff(*cmd):
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *cmd],
        cwd=WORK,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout


def banner():
    # The 2170 x 725 source is a letterboxed strip. Address only its printed rectangle.
    w, h = 828, 103
    pixels = ff(
        "-i",
        briefings.ROOT / "封面.png",
        "-vf",
        f"crop=2170:290:0:215,scale={w}:{h}:flags=lanczos",
        "-frames:v",
        "1",
        "-pix_fmt",
        "bgra",
        "-f",
        "rawvideo",
        "-",
    )
    return shop_art.encode_bgra(w, h, pixels)


def menu_pack():
    donor = ub.Edat(ub.PC / "48574/ZZ_4.dat").get(PACK)
    original = ub.Edat(tactical.Buffer(donor))
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        tmp = Path(directory) / "menu.ppk"
        tmp.write_bytes(donor)
        members = {k: original.get(k) for k in original.entries}
        members[ASSET] = banner()
        ub.create(tmp, members, tmp)
        result = ub.Edat(tmp)
        assert all(result.get(k) == data for k, data in members.items())
        return tmp.read_bytes()


def ingredients(art):
    with (
        (ub.PC / "48574/Data.dat").open("rb") as f,
        mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf,
    ):
        stock = ub.Edat(tactical.Buffer(buf))
        for face in ("bombard", "msjhbd"):
            (WORK / (face + ".ttf")).write_bytes(
                stock.get("assets\\fonts\\" + face + ".ttf")
            )
    flags = ub.Edat(tactical.Buffer(art.get(taipei.PACK)))
    for key in FLAGS:
        raw = flags.get(
            "pc\\texture\\assets\\2d\\interface\\common\\flags\\normal\\"
            + key
            + "_flag.tgv"
        )
        assert (
            struct.unpack_from("<II", raw, 8) == (80, 48)
            and raw[28:40] == b"A8R8G8B8_LIN"
        )
        pixels = zlib.decompressobj().decompress(raw[72:])
        assert len(pixels) == 80 * 48 * 4
        # Original flags share a format tag. Only the custom flag uses a pixel digest.
        if key == "roc":
            assert hashlib.md5(pixels).digest() == raw[40:56]
        (WORK / (key + ".bgra")).write_bytes(pixels)


def video(lang):
    # Match the native framed-video control. Leave the middle free for the
    # game's localized main text, which scales with the user's UI setting.
    inputs = ["-i", briefings.ROOT / "内部封面.png"]
    for key in PICTURES:
        folder, stem = briefings.ART["UBE_" + key]
        (src,) = [
            p
            for p in briefings.ROOT.glob(folder + "/" + stem + ".*")
            if p.suffix.lower() in (".jpg", ".png")
        ]
        inputs.extend(["-i", src])
    for key in FLAGS:
        inputs.extend(
            ["-f", "rawvideo", "-pix_fmt", "bgra", "-s", "80x48", "-i", key + ".bgra"]
        )
    zh = lang == "sc"
    face = "msjhbd" if zh else "bombard"
    title = WORDS["Name"][int(zh)].upper()
    year = "年份   2030" if zh else "YEAR   2030"
    # Reserve a masthead above the supplied scene. The gate roof begins at
    # y=68+123 and the native date rule starts at y=395. Crop only the
    # lower margin behind the photo strip to preserve both skylines' scale.
    chain = [
        "[0:v]scale=1280:960:flags=lanczos,setsar=1,format=rgba,"
        "crop=1280:892:0:0,pad=1280:960:0:68:color=0x020912,"
        "drawbox=x=662:y=28:w=556:h=108:c=0x061823@0.62:t=fill,"
        f"drawtext=fontfile={face}.ttf:text='{title}':fontsize={48 if zh else 54}:fontcolor=0xf4faf8:x=1200-tw:y=40:shadowx=1:shadowy=2:shadowcolor=black@0.6,"
        "drawbox=x=662:y=100:w=556:h=36:c=0xc2e5e6@0.90:t=fill,"
        f"drawtext=fontfile={face}.ttf:text='{year}':fontsize={25 if zh else 32}:fontcolor=0x0c202a:x=1200-tw:y=118-th/2[base0]"
    ]
    for i, x in enumerate((64, 360, 656, 952)):
        chain.append(
            f"[{i + 1}:v]scale=260:192:force_original_aspect_ratio=increase:flags=lanczos,crop=260:192,setsar=1,format=rgba,drawbox=c=0x101c21:t=3[still{i}]"
        )
        chain.append(f"[base{i}][still{i}]overlay={x}:724:format=rgb[base{i + 1}]")
    for i, x in enumerate((64, 156, 248, 340)):
        chain.append(f"[base{i + 4}][{i + 5}:v]overlay={x}:38:format=rgb[base{i + 5}]")
    chain.append("[base8]format=yuv420p[v]")
    raw = ff(
        *inputs,
        "-filter_complex",
        ";".join(chain),
        "-map",
        "[v]",
        "-frames:v",
        "1",
        "-f",
        "rawvideo",
        "-",
    )
    assert len(raw) == 1280 * 960 * 3 // 2
    frame = WORK / (lang + ".yuv")
    frame.write_bytes(raw)
    result = {}
    for suffix, codec in (("wmv", "wmv2"), ("webm", "libvpx")):
        dest = WORK / (lang + "." + suffix)
        ff(
            "-stream_loop",
            "-1",
            "-f",
            "rawvideo",
            "-s",
            "1280x960",
            "-pix_fmt",
            "yuv420p",
            "-framerate",
            "12",
            "-i",
            frame,
            "-t",
            "4",
            "-an",
            "-c:v",
            codec,
            "-b:v",
            "3200k",
            dest,
        )
        result[VIDEO + suffix] = dest.read_bytes()
    ff("-i", lang + ".wmv", "-frames:v", "1", lang + ".png")
    return result


def build(tier):
    import sync_strategy as ss

    WORK.mkdir(parents=True, exist_ok=True)
    ndf = tier / "NDF_Win.dat"
    ss.patch(ndf, {ub.MENU: menu(ub.Edat(ndf).get(ub.MENU))})
    labels = tier / "ZZ_Win.dat"
    db = ub.Edat(labels)
    ss.patch(
        labels, localize({k: db.get(k) for k in db.entries if k.endswith("maps.dic")})
    )
    art = tier / "ZZ_4.dat"
    outer = ub.Edat(art)
    ingredients(outer)
    packs = {k: outer.get(k) for k in outer.entries}
    packs[PACK] = menu_pack()
    ub.create(art, packs, art)
    for path, lang in ((tier / "Data.dat", "us"), (tier.parent / ALT, "sc")):
        path.parent.mkdir(exist_ok=True)
        ub.create(path, video(lang), ub.PC / "130278/131544/Data.dat")
    verify(tier)


def verify(tier):
    db = ub.editor(ub.Edat(tier / "NDF_Win.dat").get(ub.MENU))
    a = db.template
    (row,) = [
        a.read(i)[0]
        for i in db.topos
        if a.cls(i) == "TWargameStrategicMapInfo"
        and a.read(i)[0]["GUID"] == ub.GUID.hex()
    ]
    icon = row["Banner"]["ref"]
    assert (
        icon in db.topos
        and a.read(icon)[0]["FileName"] == BANNER
        and a.read(323)[0]["Banner"]["ref"] == 332
    )
    assert (
        row["TitleToken"] == ub.TOKENS["Name"].hex()
        and row["BriefingDate"] == ub.TOKENS["Date"].hex()
    )
    assert row["MainTextToken"] == ub.TOKENS["Description"].hex()
    labels = ub.Edat(tier / "ZZ_Win.dat")
    assert all(
        labels.get(k) == raw
        for k, raw in localize(
            {k: labels.get(k) for k in labels.entries if k.endswith("maps.dic")}
        ).items()
    )
    texture = ub.Edat(tactical.Buffer(ub.Edat(tier / "ZZ_4.dat").get(PACK))).get(ASSET)
    assert texture == banner()
    for suffix in ("wmv", "webm"):
        values = [
            ub.Edat(path).get(VIDEO + suffix)
            for path in (tier / "Data.dat", tier.parent / ALT)
        ]
        assert values[0] != values[1] and min(map(len, values)) > 10000
    print("Verified UB menu, banner and both localized briefing packs.")
