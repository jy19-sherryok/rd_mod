"""Build the standalone, version-pinned upgrade repair for a split RD release."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DIST = ROOT / "dist"
PACKAGES = ROOT / "development/build/friend-package"
IDENTITY = ("files.sha256.json", "release/manifest.xml", "release/bundle.xml", "release/RDController.exe")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_index(dist, tag):
    raw = (dist / f"{tag}.zip.index.json").read_bytes()
    index = json.loads(raw)
    assert index["tag"] == tag and index["schema"] == 1
    hashes = {f["name"]: f["sha256"] for f in index["files"]}
    assert len(hashes) == len(index["files"]) and set(IDENTITY) <= hashes.keys()
    return raw, index, hashes


def build(tag, dist=DIST, packages=PACKAGES):
    if not __debug__ or not re.fullmatch(r"RD[0-9]{4}", tag) or int(tag[2:]) <= 560:
        raise ValueError("Use an RD release after RD0560 with assertions enabled")
    package = packages / tag
    archive = dist / (tag + ".zip")
    index, info, target = read_index(dist, tag)
    with archive.open("rb") as stream:
        expected = hashlib.file_digest(stream, "sha256").hexdigest()
    assert archive.with_suffix(".zip.sha256").read_text("ascii").split() == [expected, archive.name]
    parts = sorted(dist.glob(tag + ".zip.[0-9][0-9][0-9]"))
    assert [p.name for p in parts] == [f"{tag}.zip.{i:03}" for i in range(1, len(parts)+1)]
    assert len(parts) > 1 and sum(p.stat().st_size for p in parts) == info["bytes"] == archive.stat().st_size
    assert all(target[name] == sha((package / name).read_bytes()) for name in IDENTITY)
    script = (package / "Update-RD.ps1").read_bytes()
    assert sha(script) == target["Update-RD.ps1"]
    for function in ("Initialize-RDLog", "Restore-RDOriginal", "Confirm-RDOriginal", "Expand-RDPlan"):
        assert f"function {function}" in script.decode("utf-8-sig")
    assert "--update-check".encode("utf-16-le") in (package / "release/RDController.exe").read_bytes()
    probe = {name: (package / "release" / name).read_bytes() for name in
             ("RDController.exe", "changes.csv", "manifest.xml", "bundle.xml", "recovery.xml")}
    assert all(sha(data) == target["release/" + name] for name, data in probe.items())
    old = []
    for n in range(560, int(tag[2:])):
        key = f"RD{n:04}"
        _, _, hashes = read_index(dist, key)
        old.append({"tag": key, "hashes": {name: hashes[name] for name in IDENTITY}})
    config = json.dumps(dict(tag=tag, old=old, archive=expected, index=sha(index), updater=sha(script),
                             check={name: sha(data) for name, data in probe.items()},
                             parts=[p.stat().st_size for p in parts]), indent=2).encode()
    name = tag + "-UpgradeRepair"
    output = dist / (name + ".zip")
    command = (
        '@echo off\r\nsetlocal\r\nset "PSModulePath="\r\n'
        '"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -NoProfile -STA '
        '-ExecutionPolicy Bypass -File "%~dp0Repair-RD.ps1"\r\n'
        'if errorlevel 1 (\r\n  pause\r\n  exit /b 1\r\n)\r\n'
    )
    tool = (HERE / "Repair-RD.ps1").read_text(encoding="utf-8-sig")
    assert tool.count("@@HASH@@") == 1
    contents = {
        "升级修复.cmd": command.encode("ascii"),
        "Repair-RD.ps1": tool.replace("@@HASH@@", sha(config)).encode("utf-8-sig"),
        "repair.json": config, "Update-RD.ps1": script, f"{tag}.zip.index.json": index,
        "使用说明.md": (HERE / "UpgradeRepair.md").read_bytes(),
        **{"check/" + name: data for name, data in probe.items()},
    }
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path, data in contents.items():
            entry = zipfile.ZipInfo(name + "/" + path)
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, data)
    with zipfile.ZipFile(output) as z:
        assert {k: z.read(k) for k in z.namelist()} == {f"{name}/{k}": data for k, data in contents.items()}
    checksum = f"{sha(output.read_bytes())}  {output.name}\n"
    output.with_suffix(".zip.sha256").write_text(checksum, encoding="ascii")
    print(checksum.strip())
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="RD0567")
    build(parser.parse_args().tag)
