"""Verify the standalone release tool against disposable retail game copies.

Run after build_upgrade_repair.py. No actual Steam installation is written.
"""
import argparse
from contextlib import ExitStack, nullcontext
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_upgrade_repair import DIST, PACKAGES, IDENTITY
from verify_bundle import CACHE, GAME, digest, package_inventory


def seed_game(game, release):
    manifest = ET.parse(release / "manifest.xml").getroot()
    bundle = ET.parse(release / "bundle.xml").getroot()
    originals = {e.get("path"): e.get("original") for e in manifest}
    inputs = {e.get("base"): e.get("original") for e in bundle if e.get("kind") == "delta"}
    inputs["WarGame3.exe"] = bundle.get("executable")
    for name, sha in (inputs | originals).items():
        source = CACHE / sha
        if not source.exists():
            source = GAME / name
        assert digest(source) == sha
        target = game / name
        assert target.resolve().is_relative_to(game)
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, target)
    return originals


def prepare(fixture, tag, prior):
    old = fixture / "RD0560"
    shutil.copytree(PACKAGES / prior, old)
    return fixture, package_inventory(old), seed_game(fixture / "Steam Library/Game", PACKAGES / tag / "release")


def verify(tag, prior, identity_only=False, prepared=None):
    archive = DIST / (tag + "-UpgradeRepair.zip")
    assert archive.with_suffix(".zip.sha256").read_text("ascii").split() == [digest(archive), archive.name]
    with (nullcontext(prepared[0]) if prepared else TemporaryDirectory(prefix="rd-repair-test-")) as temp:
        fixture = Path(temp).resolve()
        old = fixture / "RD0560"  # an in-place upgrade retains the older folder name
        game = fixture / "Steam Library/Game"
        new = fixture / tag
        state = old / "controller-data/installs"
        tool = fixture / archive.stem
        with zipfile.ZipFile(archive) as z:
            assert all((fixture / name).resolve().is_relative_to(tool) for name in z.namelist())
            z.extractall(fixture)
        config = json.loads((tool / "repair.json").read_bytes())
        assert config["tag"] == tag
        assert digest(tool / f"{tag}.zip.index.json") == digest(DIST / f"{tag}.zip.index.json")
        if identity_only:
            for name in IDENTITY:
                (old / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(PACKAGES / prior / name, old / name)
        else:
            _, previous, originals = prepared or prepare(fixture, tag, prior)

        def tool_run(case, reason=None):
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                   "-File", HERE / "UpgradeRepairRegression.ps1", "-Fixture", fixture, "-Dist", DIST,
                   "-Tag", tag, "-Case", case]
            p = subprocess.run(cmd, capture_output=True)
            out = (p.stdout + p.stderr).decode("utf8", errors="replace").strip()
            if reason:
                assert p.returncode and reason in out, (case, out)
                assert reason in (tool / "update.log").read_text("utf-8-sig")
                assert not new.exists()
            else:
                assert p.returncode == 0, (case, out)
            print(prior, case, reason or out.splitlines()[-1], flush=True)

        tool_run("identity")
        if identity_only:
            return
        assert not new.exists()
        key = hashlib.sha256(str(game).upper().encode()).hexdigest()[:24]
        store = state / key
        store.mkdir(parents=True)
        sentinel = store / "keep.txt"
        sentinel.write_bytes(b"private")
        unrelated = game / "mods/other/personal.txt"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_bytes(b"keep")
        for name in ("save.wargamesave", "record.wargamereplay"):
            (game / name).write_bytes(b"private")

        def controller(root, mode):
            proc = subprocess.run([root / "release/RDController.exe", "--game", game, "--state",
                                   root / "controller-data/installs", "--" + mode], capture_output=True)
            assert proc.returncode == 0, (proc.stdout, proc.stderr)
            return proc.stdout.strip()

        def check_retail():
            assert all(digest(game / name) == sha for name, sha in originals.items())
            assert not (game / "version.dll").exists() and not (game / "version_real.dll").exists()
            assert unrelated.read_bytes() == b"keep" and sentinel.read_bytes() == b"private"
            for name in ("save.wargamesave", "record.wargamereplay"):
                assert (game / name).read_bytes() == b"private"

        journal = store / "pending.xml"
        journal.write_bytes(b"interrupted")
        tool_run("reject", "上次游戏切换尚未完成")
        assert journal.read_bytes() == b"interrupted"
        journal.unlink()
        # A detached Steam profile in an unconfirmed library must never be
        # silently overwritten. ProfileRegression.cs also covers slot conflicts.
        conflict = game / "RDMod-Profiles/TEST/profiles.xml"
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"pending")
        tool_run("reject", "Steam")
        assert conflict.read_bytes() == b"pending"
        conflict.unlink()
        conflict.parent.rmdir()
        conflict.parent.parent.rmdir()
        (fixture / "bad.zip").write_bytes(b"corrupt")
        tool_run("bad-archive", "校验不符")
        check_retail()
        for case in ("indexed", "offline"):
            if case == "offline":
                assert controller(old, "enable") == b"mod"
                assert (game / "version.dll").is_file()
                tool_run("bad-archive", "校验不符")
                assert controller(old, "status") == b"mod"
            tool_run(case)
            check_retail()
            assert controller(new, "update-check") == b"vanilla"
            assert package_inventory(old) == previous
            assert digest(new / "files.sha256.json") == digest(PACKAGES / tag / "files.sha256.json")
            package_inventory(new)
            for sha in originals.values():
                for home in (old, new):
                    assert digest(home / "controller-data/installs" / key / "objects" / sha) == sha
            assert str(fixture).lower() not in (tool / "update.log").read_text("utf-8-sig").lower()
            if case == "indexed":
                new.rename(fixture / "verified-indexed")
        print("PASS", prior, "->", tag, "clean, enabled, interrupted, detached profile, bad archive, hidden GUI", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="RD0567")
    parser.add_argument("--prior", choices=("RD0563", "RD0566"), action="append")
    parser.add_argument("--identity-only", action="store_true")
    parser.add_argument("--pause-after-copy", action="store_true",
                        help="Wait for other controller tests before taking the Windows single-instance lock")
    args = parser.parse_args()
    if not __debug__ or args.tag != "RD0567":
        raise ValueError("Use assertions and the RD0567 standalone tool")
    sources = args.prior or ["RD0563", "RD0566"]
    with ExitStack() as scope:
        prepared = {}
        if args.pause_after_copy and not args.identity_only:
            for source in sources:
                path = Path(scope.enter_context(TemporaryDirectory(prefix="rd-repair-test-"))).resolve()
                prepared[source] = prepare(path, args.tag, source)
                print("Prepared", source, flush=True)
            input("Ready for exclusive controller tests. Press Enter to continue.")
        for source in sources:
            verify(args.tag, source, args.identity_only, prepared.get(source))
