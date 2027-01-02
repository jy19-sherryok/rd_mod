"""Derive the LINK target index from the final unit archive, after all overlays."""
import re

from datalink.build_data import target_kind
from weapon_targets.campaign_cards import LANDING


def _registry(db, meta):
    # Neither the airborne factory nor the naval ticket's factory describes
    # the unit after disembarkation. Keep its donor's reservation priority.
    cargo = {c["unit"]: c for c in meta["lift"]["cards"] if c["role"] == "AIR_CARGO"}
    china = {c["name"]: c["unit"] for c in meta["china"]["cards"]}
    landing = {f"Unit_RD_SPECIAL_USLanding{sid}": donor for sid, _, donor in LANDING}
    landing.update(Unit_RD_SPECIAL_Landing_0=china["ZTZ-100"],
                   Unit_RD_SPECIAL_Landing_1=china["Type-100 SCV"])
    # Six FPV variants have generic card IDs. Looking for 'FPV' in the
    # debug name alone classifies them as normal vehicles.
    fpv = {row["id"] for row in meta["ammo_tags"]["targets"] if "FPV" in row["tags"]}
    assert fpv == {row["unit"] for row in meta["fpv_profiles"]["airframes"]}
    rows = {}
    donors = {}
    for i in range(len(db.o)):
        if db.cls(i) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(i)
        name = unit.get("ClassNameForDebug", "")
        if i in fpv or name.endswith("_Option") or "AttacheAeroport" in dict(unit["Modules"]):
            continue
        kind = target_kind(db, unit)
        if kind is None:
            continue
        if i in cargo:
            assert cargo[i]["guid"] == unit["DescriptorId"]
            donors[i] = cargo[i]["donor"]
        elif name in landing:
            donors[i] = landing[name]
        guid = bytes.fromhex(unit["DescriptorId"])
        assert len(guid) == 16 and guid not in rows
        rows[guid] = kind
    assert cargo.keys() <= donors.keys()
    for unit, donor in donors.items():
        key = bytes.fromhex(db.read(unit)["DescriptorId"])
        parent = bytes.fromhex(db.read(donor)["DescriptorId"])
        assert parent in rows and key != parent
        rows[key] = rows[parent]
    return rows


def _block(text):
    header, = re.finditer(r"(?m)^inline const(?:expr)? std::array<TargetClass,(\d+)> classes\{\{\r?\n", text)
    end = text.index("}};", header.end())
    lines = text[header.end():end].splitlines()
    if len(lines) != int(header[1]) or not all(line.startswith("TargetClass{") for line in lines):
        raise ValueError("Malformed LINK target table")
    return header, end, lines


def refresh(text, db, meta):
    """Replace only the sorted class table, leaving launch profiles intact."""
    header, end, _ = _block(text)
    rows = _registry(db, meta)
    # Use one read-only table. A dynamic initializer can scatter the GUIDs
    # and class assignments across the binary, preventing a direct readback.
    lines = [f"inline constexpr std::array<TargetClass,{len(rows)}> classes{{{{"]
    for guid, kind in sorted(rows.items()):
        lines.append("TargetClass{{{" + ",".join(map(str, guid)) + "}}," + str(kind) + "},")
    newline = "\r\n" if header[0].endswith("\r\n") else "\n"
    return text[:header.start()] + newline.join(lines) + newline + text[end:]


def verify(text, db, meta):
    """The native lookup uses lower_bound, so order and uniqueness matter."""
    _, _, lines = _block(text)
    actual = []
    for line in lines:
        match = re.fullmatch(r"TargetClass\{\{\{([\d,]+)\}\},([012])\},", line)
        if not match:
            raise ValueError("Malformed LINK class entry")
        actual.append((bytes(map(int, match[1].split(","))), int(match[2])))
    if actual != sorted(_registry(db, meta).items()):
        raise ValueError("LINK target table differs from the final gameplay archive")


def verify_plugin(binary, db, meta):
    """Verify the compiler used the staged header and the x86 TargetClass layout."""
    rows = sorted(_registry(db, meta).items())
    table = b"".join(guid + kind.to_bytes(4, "little") for guid, kind in rows)
    if not rows or binary.count(table) != 1:
        raise ValueError("Expected one complete LINK target index in the candidate DLL")
    print(f"PASS compiled LINK target table, {len(rows)} classes")
