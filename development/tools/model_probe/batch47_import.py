"""Carrier staging only. Reload before importing and after stripping pilots."""

from batch46_source import OUT, ROOT
import batch46_import as api
import json, sys

assert OUT.name == "chi47"
KEYS = []
for n, name, k in json.loads((ROOT / "development/mod/chi47.json").read_bytes()).values():
    if k not in KEYS:
        KEYS.append(k)
        if k in "SU35 BZK5 WZ7 GJ2 Y9EW Y9EL KJ3K KQ200 KJ500 VTU CH802".split():
            KEYS.append("LG" + k)
KEYS.extend(["CHV", "DF17R"])

if __name__ == "__main__":
    api.KEYS = KEYS
    args = sys.argv[1:]
    if args == ["stage"]:
        api.stage("fa47c0de")
    elif args == ["effects"]:
        api.effects()
    else:
        assert set(args) <= set(KEYS)
        api.run(args or KEYS)
