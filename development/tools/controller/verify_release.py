"""Exercise the shipped Windows executable against private copies of the retail files."""
import csv
import ctypes
from ctypes import wintypes
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from uuid import uuid4
import xml.etree.ElementTree as ET

from build_release import BUILD, DEV, GAME, NDF, digest
from formats import Edat, dictionary, unpack_ndf
from reader import DB, db


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def click_controls(executable, root, state, hashes, targets):
    api = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    api.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    api.EnumChildWindows.argtypes = [wintypes.HWND, callback, wintypes.LPARAM]
    api.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    api.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    api.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    api.PostMessageW.argtypes = api.SendMessageW.argtypes
    startup = subprocess.STARTUPINFO()
    startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    proc = subprocess.Popen([executable, "--game", root, "--state", state], startupinfo=startup)

    def window(label, parent=None):
        result = []

        @callback
        def match(handle, _):
            pid = wintypes.DWORD()
            api.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value == proc.pid:
                name = ctypes.create_unicode_buffer(256)
                api.GetWindowTextW(handle, name, len(name))
                if name.value == label:
                    result.append(handle)
            return True

        until = time.monotonic() + 12
        while time.monotonic() < until:
            if parent:
                api.EnumChildWindows(parent, match, 0)
            else:
                api.EnumWindows(match, 0)
            if result:
                return result[0]
            time.sleep(.1)
        raise RuntimeError("Window control unavailable: " + label)

    try:
        main = window("红龙 Mod 控制器")
        for label, attr in [("启用 Mod", "modified"), ("恢复原版", "original")]:
            button = window(label, main)
            api.PostMessageW(button, 0x00F5, 0, 0)  # BM_CLICK on the released WinForms button
            expected = [t.get(attr) for t in targets]
            until = time.monotonic() + 15
            while hashes() != expected and time.monotonic() < until:
                time.sleep(.2)
            check(hashes() == expected, "GUI " + label)
        window("启用 Mod", main)
        api.PostMessageW(main, 0x0010, 0, 0)
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()


def validate_content(root, release):
    targets = ET.parse(release / "manifest.xml").getroot().findall("file")
    ndf = Edat(root / targets[0].get("path"))
    raw, sec = unpack_ndf(ndf.get(NDF))
    mod = DB({n: bytes(raw[o:o+s]) for n, (o,s) in sec.items()})
    loc = Edat(root / targets[1].get("path"))
    names = {n.split("\\")[2]: dictionary(loc.get(n)) for n in loc.entries if n.endswith(r"\localisation\unites.dic")}
    expected = {}
    with (release / "changes.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            field = row["field"]
            if field == "dictionary_glyphs_added":
                continue
            uid = int(row["unit_id"])
            if field == "display_name":
                key = bytes.fromhex(mod.read(uid)["NameInMenuToken"])
                check(names[row["language"]][key].decode("utf-16-le") == row["after"], str(row))
                continue
            if field.startswith(("TypeUnit[", "CompanyLabel[")):
                uid = int(field.split("[")[1].split("]")[0])
                field = field.split("].", 1)[1]
            import copy
            values = expected.setdefault(uid, copy.deepcopy(db.read(uid)))
            if field in ("NameInMenuToken", "CompanyName"):
                values[field] = row["after"]
            elif row["index"]:
                i = int(row["index"])
                values[field][i] = type(values[field][i])(row["after"])
            else:
                values[field] = type(values[field])(row["after"])
    check(len(db.o) == len(mod.o), "NDF object count")
    for i in range(len(db.o)):
        if i in expected:
            check(expected[i] == mod.read(i), f"Unexpected object values: {i}")
        else:
            check(db.o[i] == mod.o[i], f"Unexpected object edit: {i}")
    return len(expected), len(names)


def main():
    release = DEV.parent / "release"
    exe = release / "RDController.exe"
    manifest = release / "manifest.xml"
    targets = ET.parse(manifest).getroot().findall("file")
    paths = [Path(t.get("path")) for t in targets]
    originals = [t.get("original") for t in targets]
    modified = [t.get("modified") for t in targets]
    check([digest(GAME / p) for p in paths] == originals, "Retail baseline")
    checks = []
    with tempfile.TemporaryDirectory(prefix="rd-test-", dir=BUILD) as folder:
        base = Path(folder)
        root, state = base / "game", base / "state"
        for path in [Path("WarGame3.exe"), *paths]:
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(GAME / path, dest)

        def command(action, success=True):
            p = subprocess.run([exe, "--" + action, "--game", root, "--state", state], capture_output=True, timeout=30)
            check((p.returncode == 0) == success, (action, p.stdout, p.stderr))
            return p.stdout.decode().strip()

        def hashes():
            return [digest(root / p) for p in paths]

        check(command("status") == "vanilla", "Original state")
        check(command("enable") == command("enable") == "mod" and hashes() == modified, "Enable")
        count, langs = validate_content(root, release)
        checks.append(f"Enable and repeat enable; all 126019 objects compared, {count} edited objects, {langs} dictionaries checked")
        check(command("restore") == command("restore") == "vanilla" and hashes() == originals, "Restore")
        checks.append("Restore and repeat restore match retail SHA-256")
        # Deny replacement of the second archive while allowing reads.
        with (root / paths[1]).open("rb"):
            command("enable", False)
        check(hashes() == originals and command("status") == "vanilla", "Rollback after sharing violation")
        checks.append("Second target write failure rolled back the first target")
        store = next(state.iterdir())
        txn = ET.Element("switch", transaction=uuid4().hex, manifest=digest(manifest))
        for t in targets:
            ET.SubElement(txn, "file", path=t.get("path"), before=t.get("original"))
        ET.ElementTree(txn).write(store / "pending.xml")
        shutil.copyfile(store / "objects" / modified[0], root / paths[0])
        check(command("status") == "pending", "Interrupted transaction visibility")
        check(command("restore") == "vanilla" and hashes() == originals, "Recovery")
        checks.append("Partial commit with pending journal recovered on restart")
        with (root / paths[1]).open("ab") as f:
            f.write(b"external change")
        altered = hashes()
        check(command("status") == "unknown", "Unknown state")
        command("enable", False)
        check(hashes() == altered, "Unrecognized file preservation")
        shutil.copyfile(GAME / paths[1], root / paths[1])
        checks.append("Unrecognized file blocked the switch without changing either target")
        click_controls(exe, root, state, hashes, targets)
        checks.append("Shipped GUI enable and restore buttons reached both expected file hashes")
        check(not list(root.rglob("*.tmp")) and not (store / "pending.xml").exists(), "Orphaned transaction")
        shutil.copyfile(store / "history.xmls", BUILD / "verification-history.xmls")
    check([digest(GAME / p) for p in paths] == originals, "Live installation after verification")
    result = dict(installation=str(GAME), live_writes=0, manifest_sha256=digest(manifest),
                  files=[dict(t.attrib) for t in targets], checks=checks)
    (BUILD / "verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("\n".join(checks))


if __name__ == "__main__":
    main()
