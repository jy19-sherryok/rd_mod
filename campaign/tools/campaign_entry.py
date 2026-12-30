"""Update only the UB campaign selector in a verified, installed overlay."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

import business as ub
import sync_strategy as ss

STAGE = ss.STAGE / "campaign-entry"
ARCHIVE = ub.TIER + "/NDF_Win.dat"
CHAIN = ub.ROOT / "development/build/weapon-targets/deployment.json"


def prepare(action):
    if not __debug__ or ub.sha(ub.GAME / "WarGame3.exe") != ub.ENGINE:
        raise RuntimeError("Require validation and the supported game build")
    assert ub.ORDER.read_text(encoding="utf-8-sig").split() == [ub.BASE.name, ub.MOD]
    candidate = ss.STAGE / "candidate.json"
    build = ub.WORK / "build.json"
    before = ss.load(ss.INDEX)
    pending = ss.load(candidate)
    assert before == pending["files"] == ss.load(build)
    ss.audit(ub.TARGET)
    for name, digest in before.items():
        assert ub.sha(ub.DIST / name) == digest, name
    deployment = ss.load(CHAIN)
    assert deployment["status"] == "installed"
    for name, row in deployment["files"].items():
        assert ub.sha(Path(name)) == row["installed"], name

    source = ub.TARGET / ARCHIVE
    original = ub.Edat(source)
    menu = ub.independent_campaign(original.get(ub.MENU))
    if menu == original.get(ub.MENU):
        print("Verified six independent campaigns and all installation records")
        return
    if action == "verify":
        raise ValueError("UB still requires a prior campaign")

    output = STAGE / source.name
    if action == "build":
        STAGE.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, output)
        ss.patch(output, {ub.MENU: menu})
    actual = ub.Edat(output)
    assert actual.entries.keys() == original.entries.keys()
    for key in actual.entries:
        assert actual.get(key) == (menu if key == ub.MENU else original.get(key)), key
    assert ub.independent_campaign(actual.get(ub.MENU)) == menu
    print("Verified menu and", len(actual.entries) - 1, "unchanged NDF members")
    inputs = dict(before=before, project=pending["project"], output=ub.sha(output))
    if action == "build":
        ss.save(STAGE / "inputs.json", inputs)
        return

    if inputs != ss.load(STAGE / "inputs.json"):
        raise RuntimeError("Inputs changed. Rebuild the menu.")
    hashes = {**before, ARCHIVE: inputs["output"]}
    ss.save(STAGE / "manifest.json", hashes)
    ss.save(STAGE / "candidate.json", dict(pending, files=hashes, index=before))
    changes = {
        source: output,
        ub.DIST / ARCHIVE: output,
        ss.INDEX: STAGE / "manifest.json",
        build: STAGE / "manifest.json",
        candidate: STAGE / "candidate.json",
    }
    # Keep the release verifier's installed hashes in sync, preserving the rollback chain.
    assert deployment == ss.load(CHAIN)
    for path, replacement in changes.items():
        if str(path) in deployment["files"]:
            deployment["files"][str(path)]["installed"] = ub.sha(replacement)
    ss.save(STAGE / "chain.json", deployment)
    changes[CHAIN] = STAGE / "chain.json"
    sys.path.insert(0, str(ub.ROOT / "development/tools/runtime"))
    import deck_layout as deck

    if b"wargame3.exe" in subprocess.check_output(["tasklist", "/FI", "IMAGENAME eq WarGame3.exe"]).lower():
        raise RuntimeError("Exit Red Dragon before installation")
    assert ss.load(ss.INDEX) == ss.load(build) == before and ss.load(candidate) == pending
    assert ub.sha(ss.SAVE) == pending["project"]
    assert ub.sha(source) == ub.sha(ub.DIST / ARCHIVE) == before[ARCHIVE]
    deck.STAGE, deck.STATE = STAGE, STAGE / "receipt.json"
    deck.transaction(changes, "installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "install", "verify"])
    prepare(parser.parse_args().action)
