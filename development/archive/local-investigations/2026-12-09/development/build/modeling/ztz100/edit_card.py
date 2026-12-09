from pathlib import Path
p = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/_effect_bindings.card.wsd')
text = p.read_text(encoding='utf8')
idx = text.index('"target" "Type_85_III_CHI"')
marker = '''                (
                    "bone" "fx_tourelle2_tir_01"
                    "ordinal" 2
                    "role" "muzzle"
                )
'''
pos = text.find(marker, idx - 1200)
print('pos', pos, 'target', idx)
if pos < 0 or pos > idx:
    raise SystemExit('marker not in expected range')
p.write_text(text[:pos] + text[pos + len(marker):], encoding='utf8')
print('removed')
