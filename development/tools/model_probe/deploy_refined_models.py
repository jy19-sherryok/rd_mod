"""Install a completed Toolkit build into the existing combined model entry."""
from refinement_io import *
from scenario import edit_objects

candidate = ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
metadata = json.loads((candidate/'mod.json').read_text())
archive = Edat(candidate/'131544/NDF_Win.dat')
settings = json.loads((ROOT/'development/mod/combat_changes.json').read_text(encoding='utf8'))['national_deck_points']
patched = edit_objects(archive.get(MEMBER), {'objects': [], 'national_deck_points': settings}, [])
ndf = STAGE/'refined-models-NDF_Win.dat'
archive.write(ndf, {MEMBER: patched})
files = {rel: candidate/rel for rel in metadata['packs']
         if rel not in ('130278/131544/ZZ_Win.dat', '116084/130278/ZZ_4.dat')}
files['131544/NDF_Win.dat'] = ndf
active_metadata = json.loads((ACTIVE/'mod.json').read_text())
active_metadata['packs'] = list(dict.fromkeys(active_metadata['packs'] + metadata['packs']))
metaout = STAGE/'refined-mod.json'
metaout.write_text(json.dumps(active_metadata, indent=2), encoding='utf8')
files['mod.json'] = metaout
install('03-refined-models', files)
(GAME/'mods/load_order.txt').write_text('ztz85iia_model_probe\n', encoding='utf8')
print('Installed rebuilt model packs with national deck totals preserved')
