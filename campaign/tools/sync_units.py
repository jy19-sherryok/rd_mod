"""Stage only the campaign resources that shadow the verified main unit build."""
import json
import sys
from pathlib import Path

import business as ub
import taipei


def prepare(stage, installed=None):
    if not __debug__:
        raise RuntimeError("Campaign synchronisation requires validation")
    work = ub.WORK
    record = json.loads((work / "installed.json").read_bytes())
    source_root = installed or ub.DIST
    if installed is None and record != json.loads((work / "build.json").read_bytes()):
        raise ValueError("Campaign has a separate, uninstalled build")
    out = stage / "campaign"
    tier = out / ub.TIER
    tier.mkdir(exist_ok=True, parents=True)
    ndf, units = stage / "NDF_Win.dat", stage / "ZZ_Win.dat"
    report = json.loads((stage / "report.json").read_bytes())
    art_key = "116084/130278/ZZ_4.dat"
    art = stage / "c625" / art_key
    assert ub.sha(ndf) == report["ndf_sha256"]
    assert ub.sha(units) == report["loc_sha256"]
    assert ub.sha(art) == report["c625"]["resources"][art_key]["sha256"]

    def entries(name):
        key = ub.TIER + "/" + name
        source = source_root / key
        if ub.sha(source) != record[key]:
            raise ValueError(f"Campaign build changed: {key}")
        a = ub.Edat(source)
        return {k: a.get(k) for k in a.entries}

    # Keep map, briefing and story data as installed. The three unit-related
    # archives are rebuilt from the candidate, never from the lower FPV layer.
    members = entries("NDF_Win.dat")
    import briefings
    story = briefings.enabled(members[taipei.GFX])
    taipei.inject(members, ub.Edat(ndf))
    if story:
        members[taipei.GFX] = briefings.register(members[taipei.GFX])
    import shop_art
    packs = entries("ZZ_4.dat")
    import battle_preview
    import campaign_cover
    assert taipei.PACK in packs and set(packs) <= {taipei.PACK, shop_art.PACK, battle_preview.PACK, campaign_cover.PACK}
    shop = None
    if shop_art.PACK in packs:
        members[taipei.UI] = shop_art.export_ui(members[taipei.UI])
        script, = [k for k in members if k.endswith(shop_art.NDF)]
        shop_art.validate(members[script], json.loads((work / "built-project.json").read_bytes()), members[taipei.UI])
        shop = shop_art.merge(art, out, packs[shop_art.PACK])
    ub.create(tier / "NDF_Win.dat", members, source_root / ub.TIER / "NDF_Win.dat")
    labels = entries("ZZ_Win.dat")
    taipei.add_labels(labels, ub.Edat(units))
    if r"pc\localisation\sc\localisation\unites.dic" in labels:
        sys.path.insert(0, str(ub.ROOT / "development/tools/localization"))
        from campaign_sc import refresh
        plan = json.loads((work / "built-project.json").read_bytes())
        labels.update(refresh(labels, plan, members[taipei.GFX]))
    if campaign_cover.PACK in packs:
        labels.update(campaign_cover.localize(labels))
    ub.create(tier / "ZZ_Win.dat", labels, source_root / ub.TIER / "ZZ_Win.dat")
    taipei.textures(tier / "ZZ_4.dat", art=art, work=out, shop=shop, previews=packs.get(battle_preview.PACK),
                    menu_art=packs.get(campaign_cover.PACK))
    ub.check_unit_overlay(out, ndf, units)
    for name in ("NDF_Win.dat", "ZZ_Win.dat", "ZZ_4.dat"):
        record[ub.TIER + "/" + name] = ub.sha(tier / name)
    (out / "build.json").write_text(json.dumps(record, indent=2), encoding="utf8")


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
