"""Native campaign dialogues. Keep the editor's event list at one entry per trigger."""

from collections import defaultdict
import hashlib
import struct
import sys
import zlib

import business as ub
import stage_events as se
import taipei
import shop_art

ROOT = ub.ROOT / "campaign/events"
WORK = ub.WORK.parent / "dialog-art"
EVENTS = "GameData:/Assets/2D/Interface/UseStrategic/Events/"
PREFIX = EVENTS + "UBE_"
DIR = PREFIX.replace("GameData:/", "pc/texture/").replace("/", "\\").lower()
DIC = r"map\scenario\campdyn_ub\scriptingforalternative1\localization.dic"
PEOPLE = dict(
    zip(
        "雷达操作员 参谋 联络员 陆战队员 侦察兵 台军宪兵 特战 海军参谋 装甲兵 004舰长 空降兵 歼36飞行员 空军飞行员".split(),
        "Radar Staff Liaison Marine Scout MP SOF Navy Tanker Captain Para J36 Pilot".split(),
        strict=True,
    )
)
SCENES = {
    "open": ("001", "开局警报"),
    "south": ("", "2"),
    "flight": ("020", "台北周边"),
    "capital": ("026", "台北"),
    "mobilize": ("028", "82集团军"),
    "md1": ("029", "陆战1师"),
    "ford": ("031", "福特号"),
    "deck": ("031", "歼50"),
    "armor": ("053", "第一装甲师"),
    "bomber": ("059", "轰-6K"),
    "phase": ("068", "台北动员"),
    "major": ("073", "大胜"),
    "minor": ("073", "小胜"),
}
ART = {"UBE_" + name: ("士兵", key) for key, name in PEOPLE.items()}
ART.update(
    {
        "UBE_" + key: ("E" + code + "_*" if code else "", name)
        for key, (code, name) in SCENES.items()
    }
)
# Page numbers start at 1. An absent page deliberately clears the left panel.
PICTURES = {
    ("open", 1): "open",
    ("south", 1): "south",
    ("flight", 1): "flight",
    ("peace", 1): "capital",
    ("armed", 1): "capital",
    ("mobilize", 3): "mobilize",
    ("md1", 1): "md1",
    ("final", 1): "ford",
    ("final", 2): "deck",
    ("armor", 1): "armor",
    ("bomber", 1): "bomber",
    ("phase", 1): "phase",
    ("major", 2): "major",
    ("minor", 2): "minor",
}
FALLBACK = {
    "day6": ("海军参谋", "第 6 日　海军航空兵第 12 旅开放购买。"),
    "stealth": ("空军飞行员", "美军 F-22 和 F-35 增援，夏威夷、冲绳方向兵力增加。"),
}


def resource(key):
    return DIR + key.removeprefix("UBE_").lower() + ".tgv"


def dimensions(key):
    return (1280, 704) if ART[key][0] == "士兵" else (1200, 676)


def render():
    WORK.mkdir(parents=True, exist_ok=True)
    assert len({resource(k) for k in ART}) == len(ART)
    jobs = []
    for key, (folder, name) in ART.items():
        (src,) = [
            f
            for f in ROOT.glob((folder + "/" if folder else "") + name + ".*")
            if f.suffix.lower() in {".png", ".jpg"}
        ]
        kind = "speaker" if folder == "士兵" else "scene"
        jobs.append(
            "\t".join(
                map(str, [src, WORK / (key + ".bgra"), *dimensions(key), 100, kind])
            )
        )
    shop_art.rasterize(WORK, jobs)
    return {
        resource(k): shop_art.encode_bgra(
            *dimensions(k), (WORK / (k + ".bgra")).read_bytes()
        )
        for k in ART
    }


def enabled(raw):
    return PREFIX.encode() in ub.unpack_ndf(raw)[0]


def register(raw):
    b = ub.editor(raw)
    exports = taipei.symbols(raw, "EXPR")
    additions = {}
    for key, (folder, _) in ART.items():
        sample = "SKW_Superieur_bis" if folder == "士兵" else "SKW_LeninStatue"
        path = EVENTS + key + ".png"
        additions[key] = taipei.copy(
            b, exports[sample], FileName=taipei.string(b, path, 28)
        )
    return taipei.symbols(ub.emit(b), "EXPR", additions=additions)


def source(root):
    section = None
    for raw in (root / "通报文本.txt").read_text("utf-8-sig").splitlines():
        if not raw.strip() or raw.startswith("--"):
            continue
        if raw.endswith("："):
            section = raw[:-1]
            continue
        speaker, body = raw.split("：", 1)
        text, _, button = body.partition("【对话框：")
        assert text and (not button or button.endswith("】")) and "【" not in text
        yield section, speaker, text, button.removesuffix("】")


def translations(root):
    section = None
    for raw in (root / "briefings.en.txt").read_text("utf-8-sig").splitlines():
        if not raw:
            continue
        if raw.startswith("["):
            section = raw[1:-1]
            continue
        key, speaker, body = raw.split("|", 2)
        text, _, button = body.partition("|")
        yield section, speaker, key, text, button


def token(label):
    return int.from_bytes(bytes.fromhex(se.kg.token(label)), "little")


class Script:
    def __init__(self, root=ROOT):
        self.words = se.dictionary()
        self.lines = defaultdict(list)
        for n, (zh, en) in enumerate(
            zip(source(root), translations(root), strict=True)
        ):
            section, speaker, text, answer = zh
            title, role, key, english, button = en
            assert (section, speaker, bool(answer)) == (title, role, bool(button)), zh
            first = not self.lines[key] and key in {"open", *se.TEXT}
            line = se.text_id(key) if first else token("UBLine" + str(n))
            response = token("UBBtn" + str(n)) if answer else se.BUTTON
            self.words[line.to_bytes(8, "little")] = (english, text)
            if answer:
                self.words[response.to_bytes(8, "little")] = (button, answer)
            picture = PICTURES.get((key, len(self.lines[key]) + 1))
            self.lines[key].append(
                (
                    line,
                    response,
                    "UBE_" + PEOPLE[speaker],
                    "UBE_" + picture if picture in SCENES else "",
                )
            )
        assert len({line[0] for rows in self.lines.values() for line in rows}) == 41
        for key, (speaker, simplified) in FALLBACK.items():
            line = se.text_id(key)
            self.words[line.to_bytes(8, "little")] = (se.TEXT[key][0], simplified)
            self.lines[key].append((line, se.BUTTON, "UBE_" + PEOPLE[speaker], ""))
        self.lines["flightHint"] = self.lines["flight"] + self.lines.pop("hint")
        common = self.lines.pop("capital")
        for key in ("peace", "armed"):
            self.lines[key].extend(common)
        assert set(self.lines) == (set(se.TEXT) - {"stay", "detour"}) | {
            "open",
            "flightHint",
            "major",
            "minor",
            "setback",
        }
        assert {
            k for rows in self.lines.values() for r in rows for k in r[2:] if k
        } == ART.keys()

    @staticmethod
    def verdict(result):
        if result in ("MajorVictory", "TotalVictory"):
            return "major"
        return "minor" if result == "MinorVictory" else "setback"

    def post(self, graph, key, then):
        for line, button, speaker, picture in reversed(self.lines[key]):
            then = graph.post(
                line,
                then,
                opening=line == se.text_id("open"),
                button=button,
                speaker=speaker,
                picture=picture,
            )
        return then


def scripts(tier, plan, story):
    import korea_guide

    scene = korea_guide.entry(
        ub.Edat(tier / "DataMap.dat"), r"campdyn_ub\leveldesign.scenario"
    )
    graph = se.compose(plan, se.sector_guids(scene, plan), story)
    retail = ub.Edat(ub.PC / "49964/58710/ZZ_Win.dat")
    rows = {
        ub.rename(k): graph.pack(retail.get(k))
        for k in retail.entries
        if ub.OLD.lower() in k and k.endswith("effetmap.xyz")
    }
    assert len(rows) == 2
    return rows


def verify(tier, plan):
    import tactical

    story = Script()
    gfx = ub.Edat(tier / "NDF_Win.dat").get(taipei.GFX)
    symbols = taipei.symbols(gfx, "EXPR")
    graph = ub.editor(gfx)
    pack = ub.Edat(tactical.Buffer(ub.Edat(tier / "ZZ_4.dat").get(shop_art.PACK)))
    seen = set()
    for key in ART:
        i = symbols[key]
        assert i in graph.topos and graph.template.cls(i) == "TUIResourceTexture"
        assert graph.template.read(i)[0] == dict(
            UsefulnessMask=67125248, FileName=EVENTS + key + ".png"
        )
        raw = pack.get(resource(key))
        w, h = dimensions(key)
        assert struct.unpack_from("<4I", raw, 8) == (w, h, w, h)
        assert raw[28:40] == b"A8R8G8B8_LIN" and raw[64:68] == b"ZIPO"
        pixels = zlib.decompressobj().decompress(raw[72:])
        assert len(pixels) == w * h * 4 and hashlib.md5(pixels).digest() == raw[40:56]
        seen.add(raw[40:56])
        alpha = pixels[3::4]
        if ART[key][0] == "士兵":
            assert 0.1 < alpha.count(255) / len(alpha) < 0.45
            assert all(not any(alpha[i : i + 550]) for i in range(0, len(alpha), w))
        else:
            assert alpha.count(255) == len(alpha)
    assert len(seen) == len(ART)
    labels = ub.Edat(tier / "ZZ_Win.dat")
    for k, expected in scripts(tier, plan, story).items():
        actual = labels.get(k)
        assert expected == actual
        rows = se.ke.descriptors(actual)
        posts = [r for r in rows.values() if r["type"] == "DynamicCampaignPostDialog"]
        assert {
            r[f]
            for r in posts
            for f in ("GrandPortrait", "GrandPortraitGauche")
            if r[f]
        } == ART.keys()
        lines = {rows[r["DialogLines"][0]]["Line"] for r in posts}
        buttons = {r["Button1Text"] for r in posts}
        assert len(lines) == 42 and se.text_id("day6") not in lines and len(buttons) == 11
        assert rows["IR_227"]["DialogLines"] == ["IR_2"]
    for lang in ("sc", "us"):
        words = ub.dictionary(labels.get("pc\\localisation\\" + lang + "\\" + DIC))
        for token_id in lines | buttons:
            name = token_id.to_bytes(8, "little")
            value = words[name].decode("utf-16-le")
            assert (
                value == story.words[name][lang == "sc"]
                and "【对话框" not in value
                and "--" not in value
            )
    print(
        "Verified both scripts,",
        len(posts),
        "posts,",
        len(lines),
        "lines,",
        len(buttons),
        "button keys, SC/US dictionaries and",
        len(seen),
        "event textures.",
    )


def build():
    import shutil
    import time
    import sync_strategy as ss
    import battle_export

    ss.audit(ub.TARGET)
    ss.audit(ub.DIST)
    prev = ss.load(ss.INDEX)
    plan = ss.load(ss.SAVE)
    candidate = ss.STAGE / "candidate.json"
    record = ub.WORK / "build.json"
    assert prev == ss.load(record) == ss.load(candidate)["files"]
    assert plan == ss.load(ub.WORK / "built-project.json")
    source = ub.TARGET / ub.TIER
    tier = WORK / "candidate" / ub.TIER
    tier.mkdir(exist_ok=True, parents=True)
    changed = ["NDF_Win.dat", "ZZ_Win.dat", "ZZ_4.dat"]
    for name in [*changed, "DataMap.dat"]:
        shutil.copyfile(source / name, tier / name)
    story = Script()
    gfx = ub.Edat(tier / "NDF_Win.dat").get(taipei.GFX)
    labels = ub.Edat(tier / "ZZ_Win.dat")
    if not enabled(gfx):
        for key, raw in scripts(tier, plan, None).items():
            assert labels.get(key) == raw, key
        ss.patch(tier / "NDF_Win.dat", {taipei.GFX: register(gfx)})
    edits = scripts(tier, plan, story)
    for key in labels.entries:
        if key.endswith(DIC) and "\\deprecated\\" not in key:
            edits[key] = ub.localisation(
                labels.get(key), story.words, key.split("\\")[2] in ("sc", "tc")
            )
    ss.patch(tier / "ZZ_Win.dat", edits)
    art = tier / "ZZ_4.dat"
    pack = WORK / "commoninterface.ppk"
    pack.write_bytes(ub.Edat(art).get(shop_art.PACK))
    old = ub.Edat(pack)
    files = {k: old.get(k) for k in old.entries if not k.startswith(DIR)}
    files.update(render())
    ub.create(pack, files, pack)
    ss.patch(art, {shop_art.PACK: pack.read_bytes()})
    verify(tier, plan)
    ub.check_unit_overlay(tier.parent, next(iter(ub.SOURCES)), ub.UNITS)
    shop_art.verify(tier, plan)
    battle_export.verify(plan, tier)
    ss.audit(ub.DIST)
    backup = ss.STAGE / ("before-dialogs-" + str(time.time_ns()))
    backup.mkdir()
    targets = {ub.DIST / ub.TIER / name: tier / name for name in changed}
    for path in [*targets, record, candidate, ss.INDEX]:
        shutil.copy2(path, backup / path.name)
    print("Backup", backup)
    try:
        for path, staged in targets.items():
            shutil.copy2(staged, path)
        hashes = {k: ub.sha(ub.DIST / k) for k in prev}
        ss.save(record, hashes)
        ss.save(candidate, dict(index=prev, project=ub.sha(ss.SAVE), files=hashes))
        ss.audit(ub.DIST)
    except BaseException:
        for path in [*targets, record, candidate]:
            shutil.copy2(backup / path.name, path)
        raise


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Validation required")
    if sys.argv[1:] == ["build"]:
        build()
    elif sys.argv[1:] == ["verify"]:
        import sync_strategy as ss

        verify(ub.TARGET / ub.TIER, ss.load(ub.WORK / "built-project.json"))
    else:
        raise ValueError("build | verify")
