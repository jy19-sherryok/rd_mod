"""Stage the integrated FPV and aircraft repair without installing or launching.

From development/tools/runtime run
python -m weapon_targets.kinmen_repair <matching header directory> <new output directory>
Compile the weapon-targets DLL with the new header directory first on the include path.
"""
import argparse
import json
from pathlib import Path
import shutil

from weapon_targets import ammo_tags, elite_fire, fpv_profiles as fp, strike_repair as strike
from weapon_targets.balance_overlay import (
    AircraftEditor, Edat, LOC, MEMBER, META, NDF, briefings, dictionary, extend_dictionary,
    taipei, ub,
)


def localize(original, sc):
    current = dictionary(original)
    labels = {token: names[int(sc)].encode("utf-16le") for token, names in fp.NAMES.items()}
    if labels.keys() & current.keys():
        assert labels.items() <= current.items()
        return original
    packed = extend_dictionary(original, labels, {})
    assert dictionary(packed) == current | labels
    return packed


def write_checked(src, dst, updates):
    src.write(dst, updates)
    result = Edat(dst)
    assert src.entries.keys() == result.entries.keys()
    for name in result.entries:
        assert result.get(name) == (updates[name] if name in updates else src.get(name)), name


def archives(output, data):
    live = ub.TARGET / ub.TIER
    folder = output / "campaign" / ub.TIER
    folder.mkdir(parents=True, exist_ok=True)
    ub.check_unit_overlay(ub.TARGET, NDF, LOC)
    write_checked(Edat(NDF), output / NDF.name, {MEMBER: data})
    script = Edat(live / NDF.name)
    key, = [k for k in script.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin")]
    gfx = taipei.pawn_exports(taipei.gameplay(data), script.get(key))
    if briefings.enabled(script.get(MEMBER)):
        gfx = briefings.register(gfx)
    write_checked(script, folder / NDF.name, {MEMBER: gfx})
    units = Edat(LOC)
    labels = {k: localize(units.get(k), "\\sc\\" in k) for k in units.entries
              if k.endswith("\\unites.dic") and "deprecated" not in k}
    write_checked(units, output / LOC.name, labels)
    campaign = Edat(live / LOC.name)
    updates = {}
    taipei.add_labels(updates, Edat(output / LOC.name))
    sc = r"pc\localisation\sc\localisation\unites.dic"
    updates[sc] = localize(campaign.get(sc), True)
    write_checked(campaign, folder / LOC.name, updates)
    ub.check_unit_overlay(output / "campaign", output / NDF.name, output / LOC.name)


def headers(output, previous, revised, profiles, aircraft):
    d = AircraftEditor(revised).db
    meta = json.loads(META.read_bytes())
    tags = meta["ammo_tags"]
    old = "\n".join(ammo_tags.header(tags))
    fp.update_tags(tags, profiles)
    new = "\n".join(ammo_tags.header(tags))
    meta.update(fpv_profiles=profiles, strike_repair=aircraft, combat_tested=False)
    (output / META.name).write_text(json.dumps(meta, indent=2))
    for f in previous.glob("*.h"):
        dst = output / f.name
        if f.name == "weapon_targets_data.h":
            source = f.read_text()
            assert source.count(old) == 1
            dst.write_text(source.replace(old, new))
        elif f.name == "fpv_variants_data.h":
            dst.write_text(fp.operator_header(d, f.read_text()))
        else:
            shutil.copy2(f, dst)
    assert new in (output / "weapon_targets_data.h").read_text()
    registry = elite_fire.operators(previous)
    assert registry == elite_fire.operators(output)
    before = AircraftEditor(Edat(NDF).get(MEMBER)).db
    assert list(elite_fire.candidates(before, registry)) == list(elite_fire.candidates(d, registry))


def stage(previous, output):
    if not __debug__:
        raise RuntimeError("Enable assertions for archive verification")
    output.mkdir(parents=True, exist_ok=False)
    original = Edat(NDF).get(MEMBER)
    interim, profiles = fp.repair(original)
    fp.verify(original, interim, profiles)
    revised, aircraft = strike.repair(interim)
    strike.verify(interim, revised, aircraft)
    assert fp.repair(revised)[0] == strike.repair(revised)[0] == revised
    headers(output, previous, revised, profiles, aircraft)
    archives(output, revised)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("previous", type=Path)
    args.add_argument("output", type=Path)
    cli = args.parse_args()
    stage(cli.previous, cli.output)
