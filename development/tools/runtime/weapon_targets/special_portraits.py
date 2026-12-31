"""Build local card art using isolated textures. Never modifies the game."""
import argparse
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from weapon_targets.balance_overlay import ROOT, STAGE, NDF, META, MEMBER, Edat, digest
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import ICON
from weapon_targets.kinmen_repair import write_checked
from weapon_targets.wz8 import INTERFACE, ICONS
from equipment_polish.build_data import texture_entry, decode
from scenario import portrait

RECIPE = ROOT / "development/mod/special_portraits.json"
PHOTOS = ROOT / "development/build/portrait-update/photos"


def filename(key):
    return ICON.replace("C625E", "Z_SPECIAL_" + key)


def convert(folder, original, spec):
    result = {}
    for key, row in spec.items():
        path = PHOTOS / row["file"]
        assert path.parent == PHOTOS and digest(path) == row["sha256"], key
        with Image.open(path) as photo:
            source = ImageOps.exif_transpose(photo).convert("RGB")
        if "crop" in row:
            x, y, x2, y2 = row["crop"]
            assert 0 <= x < x2 <= source.width and 0 <= y < y2 <= source.height
            source = source.crop((x, y, x2, y2))
        if row.get("preserve_credit"):
            art = ImageOps.pad(source, (164, 84), method=Image.Resampling.LANCZOS, color="#101722")
        else:
            art = ImageOps.fit(source, (164, 84), method=Image.Resampling.LANCZOS, centering=(0.5, 0.56))
        path = folder / (key + ".png")
        art.save(path)
        card = portrait(original, path, folder / (key + "-card.png"))
        result[texture_entry(filename(key))] = card
    assert len(set(result.values())) == len(spec)
    return result


def preview(folder, inner, spec):
    sheet = Image.new("RGB", (5 * 176, 110 * ((len(spec) + 4) // 5)), "#17222a")
    draw = ImageDraw.Draw(sheet)
    for i, key in enumerate(spec):
        icon = decode(inner.get(texture_entry(filename(key))))
        assert icon.size == (164, 84)
        x, y = 176 * (i % 5) + 6, 110 * (i // 5) + 6
        sheet.paste(icon, (x, y))
        draw.text((x, y + 85), key, fill="#f4f8fa")
    sheet.save(folder / "preview.png")


def link(raw, spec):
    editor = APSEditor(raw)
    d = editor.db
    keys = {name: key for key, row in spec.items() for name in row["units"]}
    assert len(keys) == sum(len(row["units"]) for row in spec.values())
    targets = {}
    for i in range(len(d.o)):
        if d.cls(i) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        name = d.read(i).get("ClassNameForDebug")
        if name in keys:
            assert name not in targets
            targets[name] = i
    assert targets.keys() == keys.keys(), keys.keys() - targets.keys()
    changes, links = {}, {}
    for key, row in spec.items():
        tex = editor.clone(23749, "special-card/" + key)
        editor.patch(tex, FileName=filename(key))
        links[key] = dict(texture=tex, units=[], sha256=row["sha256"])
        for name in row["units"]:
            uid = targets[name]
            links[key]["units"].append(uid)
            unit = d.read(uid)
            fields = dict(TextureForInterface=editor.ref(tex))
            if unit.get("TextureTransportForInterface") == unit["TextureForInterface"]:
                fields["TextureTransportForInterface"] = editor.ref(tex)
            editor.patch(uid, **fields)
            changes[uid] = fields
    packed, actual = editor.finish()
    assert len(actual.o) == len(d.o) + len(spec)
    assert {i for i, row in enumerate(d.o) if actual.o[i] != row} == changes.keys()
    for uid, fields in changes.items():
        assert actual.read(uid) == dict(d.read(uid), **fields)
    for key, row in links.items():
        assert actual.read(row["texture"]) == dict(d.read(23749), FileName=filename(key))
    return packed, links


def campaign_bank(source, output, cards, installed):
    """UB's shop bank takes precedence over the tactical commoninterface."""
    import business as ub
    import shop_art

    name = Path(ub.TIER) / "ZZ_4.dat"
    work = output / "campaign-cards"
    work.mkdir(exist_ok=True)
    old = Edat(source / name)
    previous = old.get(ICONS)
    packed = shop_art.merge(output / INTERFACE, work, previous)
    before, after = Edat(work / "previous-shop.ppk"), Edat(work / "common-shop.ppk")
    assert after.entries.keys() == before.entries.keys() | cards.keys()
    assert all(after.get(k) == before.get(k) for k in before.entries)
    assert all(after.get(k) == data for k, data in cards.items())
    target = output / name
    if not installed:
        target.parent.mkdir(exist_ok=True)
        write_checked(old, target, {ICONS: packed})
    else:
        assert digest(target) == digest(ub.DIST / name) == digest(ub.TARGET / name)
    actual = Edat(target)
    assert actual.entries.keys() == old.entries.keys()
    assert all(actual.get(k) == (packed if k == ICONS else old.get(k)) for k in old.entries)
    preview(output, after, json.loads(RECIPE.read_bytes()))
    print("PASS campaign commoninterface", len(cards), "cards,", len(before.entries), "preserved")


def stage(source, output, installed):
    if not __debug__ or not output.resolve().is_relative_to(STAGE.resolve().parent):
        raise ValueError("Run with assertions under development/build")
    spec = json.loads(RECIPE.read_bytes())
    meta = json.loads((source / META.name).read_bytes())
    assert "landing_smoke" in meta and "special_portraits" not in meta
    resource = meta["c625"]["resources"][INTERFACE]
    # The subsequent campaign overlays changed this bank after the c625 report.
    # Bind to the installed campaign manifest's input, preserving its extra assets.
    assert digest(source / INTERFACE) == "0f26dfceeb37215e87ead28d94ad45ca7cb4f65bb0ba05b877da1e73965b8cc4"
    current = output if installed else source
    dll = "runtime/smoke_capture.wrgp.dll"
    for path, name in [(NDF, NDF.name), (META, META.name), (META.parent / INTERFACE, INTERFACE),
                       (META.parent / Path(dll).name, dll)]:
        assert digest(path) == digest(current / name), name
    if not installed:
        output.mkdir(parents=True, exist_ok=False)
    work = output / "cards"
    work.mkdir(exist_ok=True)
    bank = Edat(source / INTERFACE)
    path = work / "commoninterface.ppk"
    path.write_bytes(bank.get(ICONS))
    old = Edat(path)
    template = texture_entry(ICON)
    prefix = template.rpartition("\\")[0]
    anchor = max(k for k in old.entries if k.rpartition("\\")[0] == prefix)
    cards = convert(work, old.get(template), spec)
    old.add_siblings(path, anchor, cards)
    actual = Edat(path)
    assert actual.entries.keys() == old.entries.keys() | cards.keys()
    assert all(actual.get(k) == old.get(k) for k in old.entries)
    assert all(actual.get(k) == card for k, card in cards.items())
    master = Edat(source / NDF.name)
    packed, links = link(master.get(MEMBER), spec)
    if not installed:
        (output / INTERFACE).parent.mkdir(parents=True, exist_ok=True)
        write_checked(bank, output / INTERFACE, {ICONS: path.read_bytes()})
        write_checked(master, output / NDF.name, {MEMBER: packed})
        (output / dll).parent.mkdir(exist_ok=True)
        for name in [dll] + [p.name for p in source.glob("*.h")]:
            shutil.copyfile(source / name, output / name)
    resource["sha256"] = digest(output / INTERFACE)
    meta["special_portraits"] = links
    meta["components"].append("special-portraits")
    if not installed:
        (output / META.name).write_text(json.dumps(meta, indent=2))
    assert json.loads((output / META.name).read_bytes()) == meta
    assert digest(output / dll) == digest(source / dll)
    assert all(digest(p) == digest(output / p.name) for p in source.glob("*.h"))
    for name, base, member, data in [(NDF.name, master, MEMBER, packed), (INTERFACE, bank, ICONS, path.read_bytes())]:
        checked = Edat(output / name)
        assert checked.entries.keys() == base.entries.keys()
        for key in base.entries:
            assert checked.get(key) == (data if key == member else base.get(key)), key
    campaign_bank(source, output, cards, installed)
    print("PASS", "installed" if installed else "staged", len(cards), "BC1 cards,",
          sum(len(r["units"]) for r in links.values()), "references")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check-installed", action="store_true")
    args = parser.parse_args()
    stage(args.source, args.output, args.check_installed)
