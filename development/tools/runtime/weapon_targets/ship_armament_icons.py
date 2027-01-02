"""Add five naval weapon sprites to both RD0566 commoninterface banks."""
from pathlib import Path
from tempfile import TemporaryDirectory

from weapon_targets import weapon_icons as icons
from weapon_targets.balance_overlay import META, STAGE, Edat, digest, ub
from weapon_targets.kinmen_repair import write_checked
from weapon_targets.wz8 import INTERFACE, ICONS


KEYS = ("H/PJ-38 130mm", "H/PJ-87 100mm", "H/PJ-100 100mm", "H/PJ-26 76mm", "HHQ-10")
MAIN = "b1f4a0daf5fe96965aaec941f7323a65ec6d2bc15e76370ef6ea9cb6bfb78ca1"
CAMPAIGN = "ebeb791b1a72b14f6e5fb014479f82157e8967e624714e06f6ed44aabc94681c"
DONOR = 170942  # the existing RIM-116 icon, used for format metadata only


def filename(key):
    # New leaves must sort after the existing ZZZ_ROLE_* entries.
    return icons.filename("ZZZZ_SHIP_" + key)


def apply(e):
    assert e.db.cls(DONOR) == "TUIResourceTexture"
    assert e.db.read(DONOR)["FileName"] == icons.filename("RIM-116 RAM")
    refs = {}
    for key in KEYS:
        tex = e.clone(DONOR, "ship-armament/icon/" + key)
        refs[key] = e.patch(tex, FileName=filename(key))
    return refs


def verify(db, refs):
    assert refs.keys() == set(KEYS) and len(set(refs.values())) == len(KEYS)
    for key, tex in refs.items():
        assert db.cls(tex) == "TUIResourceTexture"
        assert db.read(tex) == dict(db.read(DONOR), FileName=filename(key))


def _pack(archive, path):
    path.write_bytes(archive.get(ICONS))
    old = Edat(path)
    # The last leaf is a 42x26 role badge. Use that leaf only for EDAT
    # ordering. Encode from a proper 132x50 weapon header, not a badge.
    template = icons.texture_entry(icons.filename("RIM-116 RAM"))
    folder = template.rpartition("\\")[0]
    anchor = max(k for k in old.entries if k.rpartition("\\")[0] == folder)
    source = old.get(template)
    additions = {icons.texture_entry(filename(k)): icons.encode(source, icons.draw(k)) for k in KEYS}
    assert len(additions) == len(KEYS) and min(additions) > anchor
    old.add_siblings(path, anchor, additions)
    actual = Edat(path)
    assert actual.entries.keys() == old.entries.keys() | additions.keys()
    assert all(actual.get(k) == old.get(k) for k in old.entries)
    pixels = set()
    for key in KEYS:
        sprite = icons.decode(actual.get(icons.texture_entry(filename(key))))
        assert sprite.size == (132, 50) and sprite.getextrema() == (0, 255)
        assert sprite.tobytes() == icons.draw(key).tobytes()
        pixels.add(sprite.tobytes())
    assert len(pixels) == len(KEYS)
    return path.read_bytes()


def archives(out, report):
    if not __debug__ or not out.resolve().is_relative_to(STAGE.resolve().parent):
        raise ValueError("Build naval icons under development/build with assertions enabled")
    banks = (
        (META.parent / INTERFACE, out / INTERFACE, MAIN),
        (ub.TARGET / ub.TIER / "ZZ_4.dat", out / "campaign" / ub.TIER / "ZZ_4.dat", CAMPAIGN),
    )
    resource = report["c625"]["resources"][INTERFACE]
    assert resource["sha256"] == MAIN
    for source, _, expected in banks:
        if digest(source) != expected:
            raise ValueError(f"Unexpected RD0566 interface bank at {source}")
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for source, target, _ in banks:
            # The campaign has additional shop artwork. Patch its own bank.
            target.parent.mkdir(parents=True, exist_ok=True)
            old = Edat(source)
            packed = _pack(old, Path(tmp) / "commoninterface.ppk")
            write_checked(old, target, {ICONS: packed})
    resource["sha256"] = digest(out / INTERFACE)
