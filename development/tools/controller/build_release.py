"""Build a release from the user's retail files without writing to the installation."""
import csv
import argparse
import ctypes as ct
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

from formats import Edat, dictionary, extend_dictionary, pack_ndf, u32, unpack_ndf

HERE = Path(__file__).resolve().parent
DEV = HERE.parents[1]
sys.path.insert(0, str(DEV / "tools/audit"))
from reader import DB, db, source, unitids
from paths import GAME

BUILD = DEV / "build/controller"
DIST = BUILD / "package"
NDF = r"pc\ndf\patchable\gfx\everything.ndfbin"
LOCAL = GAME / "Data/WarGame/PC/130278/131544/ZZ_Win.dat"
NUMBERS = {1: "B", 2: "i", 3: "I", 4: "Q", 5: "f", 6: "d", 24: "h", 25: "H"}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def change_number(raw, span, index, before, after):
    pos, end = span
    if index != "":
        if u32(raw, pos) != 17 or not 0 <= int(index) < u32(raw, pos + 4):
            raise ValueError("Invalid numeric list index")
        pos += 8
        for _ in range(int(index)):
            pos += 4 + struct.calcsize("<" + NUMBERS[u32(raw, pos)])
    kind = NUMBERS[u32(raw, pos)]
    fmt = "<" + kind
    if pos + 4 + struct.calcsize(fmt) > end:
        raise ValueError("Invalid numeric field bounds")
    parse = float if kind in "fd" else int
    old, new = parse(before), parse(after)
    if not math.isfinite(new) or struct.pack(fmt, old) != raw[pos + 4:pos + 4 + struct.calcsize(fmt)]:
        raise ValueError("Baseline value mismatch")
    struct.pack_into(fmt, raw, pos + 4, new)
    return struct.unpack_from(fmt, raw, pos + 4)[0]


def module_variants(object_id):
    descriptor = db.read(object_id)
    if db.cls(object_id) != "TModuleSelector":
        return [object_id]
    result = {descriptor.get("Default", {}).get("ref")}
    for selection in descriptor.get("Selection", []):
        result.add(db.read(selection["ref"]).get("Descriptor", {}).get("ref"))
    return sorted(result - {None})


def company_labels(unit_id):
    labels = set()
    module_id = dict(db.read(unit_id).get("Modules", [])).get("CompanyUnit", {}).get("ref")
    if module_id is None:
        return []
    for company_module in module_variants(module_id):
        company = db.read(company_module).get("CompanyDescriptor", {}).get("ref")
        if company is None:
            continue
        label = dict(db.read(company).get("Modules", [])).get("Label", {}).get("ref")
        if label is not None:
            labels.update(module_variants(label))
    return sorted(labels)


def edit_units(member, rows, log):
    data, sections = unpack_ndf(member)
    offset, size = sections["OBJE"]
    starts = []
    end = offset
    for obj in db.o:
        starts.append(end)
        end += len(obj) + 4
    if end != offset + size:
        raise ValueError("Object section length mismatch")
    names, checks, seen = {}, [], set()
    modules = {}
    owners = {}
    labels = {}
    label_owners = {}
    for uid in unitids:
        if "Factory" in db.read(uid):
            labels[uid] = company_labels(uid)
            for label in labels[uid]:
                label_owners.setdefault(label, set()).add(uid)
        selector = dict(db.read(uid).get("Modules", [])).get("TypeUnit", {}).get("ref")
        if selector is None:
            continue
        desc = db.read(selector)
        variants = {desc.get("Default", {}).get("ref", selector)}
        for cond in desc.get("Selection", []):
            variants.add(db.read(cond["ref"]).get("Descriptor", {}).get("ref"))
        modules[uid] = sorted(i for i in variants if i is not None and "NameInMenuToken" in db.read(i))
        for i in modules[uid]:
            owners.setdefault(i, set()).add(uid)
    for row in rows:
        uid, field, idx = int(row["unit_id"]), row["field"], row["index"]
        key = uid, field, idx
        if uid not in unitids or key in seen:
            raise ValueError(f"Duplicate or unknown target: {key}")
        seen.add(key)
        spans = {}
        original = db.decode(uid, spans)
        a, b = spans[field]
        span = starts[uid] + a, starts[uid] + b
        if field == "NameInMenuToken":
            if idx or not row["after"] or u32(data, span[0]) != 29:
                raise ValueError(f"Invalid name edit for {uid}")
            seed = hashlib.sha256(f"rd_mod/unit/{uid}".encode()).digest()[:8]
            token = (int.from_bytes(seed, "little") & ((1 << 60) - 1)).to_bytes(8, "little")
            old = bytes.fromhex(original[field])
            if row["before"] and row["before"].lower() != old.hex():
                raise ValueError(f"Original name token mismatch: {uid}")
            data[span[0] + 4:span[1]] = token
            for module in modules.get(uid, []):
                if owners[module] != {uid} or db.read(module)[field] != old.hex():
                    raise ValueError(f"Review shared or alternate battlefield name: unit {uid}, module {module}")
                module_spans = {}
                db.decode(module, module_spans)
                start, stop = module_spans[field]
                if stop - start != 12 or u32(data, starts[module] + start) != 29:
                    raise ValueError(f"Unsupported battlefield token: {module}")
                data[starts[module] + start + 4:starts[module] + stop] = token
                checks.append((module, field, "", token.hex()))
                log.append((uid, f"TypeUnit[{module}].{field}", "", "", old.hex(), token.hex()))
            for label in labels.get(uid, []):
                if label_owners[label] != {uid} or db.read(label).get("CompanyName") != old.hex():
                    raise ValueError(f"Review shared or alternate map label: unit {uid}, module {label}")
                label_spans = {}
                db.decode(label, label_spans)
                start, stop = label_spans["CompanyName"]
                if stop - start != 12 or u32(data, starts[label] + start) != 29:
                    raise ValueError(f"Unsupported company name token: {label}")
                data[starts[label] + start + 4:starts[label] + stop] = token
                checks.append((label, "CompanyName", "", token.hex()))
                log.append((uid, f"CompanyLabel[{label}].CompanyName", "", "", old.hex(), token.hex()))
            names[uid] = old, token, row["after"]
            result = token.hex()
            before = old.hex()
        else:
            result = change_number(data, span, idx, row["before"], row["after"])
            before = row["before"]
        checks.append((uid, field, idx, result))
        log.append((uid, field, idx, "", before, result))
    packed = bytes(pack_ndf(data))
    decoded, parts = unpack_ndf(packed)
    checked = DB({n: bytes(decoded[o:o+s]) for n, (o, s) in parts.items()})
    for uid, field, idx, expected in checks:
        val = checked.read(uid)[field]
        if (val[int(idx)] if idx != "" else val) != expected:
            raise ValueError(f"Read-back failed for {uid}/{field}")
    return packed, names


def edit_names(edat, names, log, labels=()):
    modified = {}
    for path in edat.entries:
        if not path.endswith(r"\localisation\unites.dic"):
            continue
        lang = path.split("\\")[2]
        original = edat.get(path)
        entries = dictionary(original)
        additions = {}
        for uid, (source_token, target, template) in names.items():
            old = entries[source_token].decode("utf-16-le") if source_token in entries else None
            if old is None and "{name}" in template:
                raise ValueError(f"No base name for {uid} in {path}. Supply a literal name.")
            new = template.replace("{name}", old or "")
            additions[target] = new.encode("utf-16-le")
            log.append((uid, "display_name", "", lang, old or "", new))
        for label in labels:
            token = bytes.fromhex(label['token'])
            value = label.get('translations',{}).get(lang,label['text'])
            additions[token] = value.encode('utf-16-le')
            log.append((label['unit_id'],'weapon_name','',lang,'',value))
        glyph_token = (1 << 63).to_bytes(8, "little")
        glyphs = entries[glyph_token].decode("utf-16-le")
        extra = "".join(dict.fromkeys(ch for val in additions.values() for ch in val.decode("utf-16-le") if ch not in glyphs))
        glyph_update = {glyph_token: (glyphs + extra).encode("utf-16-le")} if extra else {}
        if extra:
            log.append(("", "dictionary_glyphs_added", "", lang, "", extra))
        updated = extend_dictionary(original, additions, glyph_update)
        if dictionary(updated) != {**entries, **additions, **glyph_update}:
            raise ValueError(f"Dictionary read-back failed: {path}")
        modified[path] = updated
    if (names or labels) and not modified:
        raise ValueError("No active dictionaries")
    return modified


class DeltaInput(ct.Structure):
    _fields_ = [("data", ct.c_void_p), ("size", ct.c_size_t), ("editable", ct.c_int)]


def delta(source_path, target, patch):
    # MSDelta has a 32 MiB input limit. Large texture archives use verified sparse writes.
    if max(source_path.stat().st_size, target.stat().st_size) > 32 * 1024 * 1024:
        old, new = source_path.read_bytes(), target.read_bytes()
        records = []
        # EDAT resource content is aligned; unchanged blocks need no patch payload.
        block = 4096
        for pos in range(0, len(new), block):
            content = new[pos:pos+block]
            if content != old[pos:pos+block]:
                records.append((pos, content))
        with patch.open('wb') as f:
            f.write(b'RDSPLT1\0' + struct.pack('<QI', len(new), len(records)))
            for pos, content in records:
                f.write(struct.pack('<QI', pos, len(content)))
                f.write(content)
        reconstructed = bytearray(old[:len(new)])
        reconstructed.extend(bytes(max(0, len(new)-len(reconstructed))))
        for pos, content in records:
            reconstructed[pos:pos+len(content)] = content
        if reconstructed != new:
            raise ValueError('Sparse patch reconstruction failed')
        return
    dll = ct.WinDLL("msdelta", use_last_error=True)
    create = dll.CreateDeltaW
    create.argtypes = ([ct.c_int64] * 3 + [ct.c_wchar_p] * 4 +
                       [DeltaInput, ct.POINTER(ct.c_uint64), ct.c_uint32, ct.c_wchar_p])
    if not create(1, 0, 0, str(source_path), str(target), None, None,
                  DeltaInput(), ct.byref(ct.c_uint64(0)), 0, str(patch)):
        raise ct.WinError(ct.get_last_error())


def publish_archive(manifest, edat, changes, path):
    target = BUILD / path.name
    edat.write(target, changes)
    check = Edat(target)
    if check.entries.keys() != edat.entries.keys() or any(
        check.get(n) != (changes[n] if n in changes else edat.get(n)) for n in edat.entries
    ):
        raise ValueError(f"Archive read-back failed: {path}")
    patch = DIST / (path.stem + ".delta")
    delta(path, target, patch)
    ET.SubElement(manifest, "file", path=path.relative_to(GAME).as_posix(),
                  original=digest(path), modified=digest(target), patch=patch.name, sha256=digest(patch))


def main():
    global BUILD, DIST
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEV.parent / 'release')
    parser.add_argument('--build-dir', type=Path, default=BUILD)
    parser.add_argument('--editor', type=Path, default=DEV / 'mod/editor_changes.json')
    args = parser.parse_args()
    BUILD = args.build_dir.resolve()
    DIST = BUILD / 'package'
    DIST.mkdir(parents=True, exist_ok=True)
    if digest(LOCAL) != "1adcc75bb803761a9e1cb48eb4fd157899a3cde42222f4c62f0afff272280b7b":
        raise ValueError("Unsupported localisation archive")
    recipe_path = DEV / 'mod/combat_changes.json'
    recipe = json.loads(recipe_path.read_text(encoding='utf-8')) if recipe_path.exists() else {}
    manifest = ET.Element("release", schema="1", version=recipe.get('version', '0.1.1'), build="15652829")
    with (DEV / "mod/unit_changes.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    sys.path.insert(0, str(DEV / 'tools/editor'))
    from model import Catalogue, read_document, merge_unit_rows, apply_binary_editor
    from arsenal import validate_library, library_labels
    editor = read_document(args.editor)
    if editor['units'] or editor.get('loadouts') or any(editor['library'].values()):
        catalogue = Catalogue()
        validate_library(editor, catalogue)
        graph, project_names, _, _, _ = catalogue.project()
        for uid, values in editor['units'].items():
            catalogue.validate(int(uid), values, graph, project_names)
        for uid, loadout in editor.get('loadouts', {}).items():
            catalogue.validate_loadout(int(uid), loadout, graph, editor['library'])
        rows = merge_unit_rows(rows, editor, db)
        manifest.set('editor', hashlib.sha256(args.editor.read_bytes()).hexdigest())
    if not rows:
        raise ValueError("No edits configured")
    log = []
    ndf = Edat(source)
    member, names = edit_units(ndf.get(NDF), rows, log)
    resources = []
    if recipe:
        from scenario import edit_objects, edit_portraits
        member = edit_objects(member, recipe, log)
        resources = edit_portraits(recipe, DEV, GAME, BUILD, log)
    member = apply_binary_editor(member, editor, log)
    publish_archive(manifest, ndf, {NDF: member}, source)
    labels = recipe.get('localisation', []) + library_labels(editor)
    if names or labels:
        edat = Edat(LOCAL)
        publish_archive(manifest, edat, edit_names(edat, names, log, labels), LOCAL)
    for path, edat, changes in resources:
        publish_archive(manifest, edat, changes, path)
    report = DIST / "changes.csv"
    with report.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["unit_id", "field", "index", "language", "before", "after"])
        w.writerows(log)
    manifest.set("changes", digest(report))
    ET.indent(manifest)
    ET.ElementTree(manifest).write(DIST / "manifest.xml", encoding="utf-8", xml_declaration=True)
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([str(csc), "/nologo", "/optimize+", "/target:winexe", "/platform:x64",
                    "/utf8output", "/codepage:65001", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                    f"/out:{DIST / 'RDController.exe'}", str(HERE / "Controller.cs")], check=True)
    release = args.output.resolve()
    release.mkdir(exist_ok=True)
    for name in ["RDController.exe", "changes.csv", *(e.get("patch") for e in manifest), "manifest.xml"]:
        shutil.copy2(DIST / name, release / name)
    credits = DEV / 'mod/assets/CREDITS.md'
    if recipe.get('portraits') and credits.exists():
        shutil.copy2(credits, DIST / 'CREDITS.md')
        shutil.copy2(credits, release / 'CREDITS.md')
    print(f"{len(rows)} rules, {len(log)} audit rows -> {release}")


if __name__ == "__main__":
    main()
