"""Give the two extra ZTZ-100 weapons distinct firing tags with aliased actions."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
text = path.read_text(encoding='utf8')

anchor = "( [ 'weapon_effet_tag1', 'tir', '1' ],"
index = text.index(anchor)
line_start = text.rindex('\n', 0, index) + 1
indent = text[line_start:index]
extra = (f"{indent}( [ 'weapon_effet_tag4', 'tir_c', '1' ], &object_97 ),\n"
         f"{indent}( [ 'weapon_effet_tag5', 'tir_c', '1' ], &object_97 ),\n")
text = text[:line_start] + extra + text[line_start:]

for obj, tag in (('@object_142 TMountedWeaponDescriptor', 'weapon_effet_tag4'),
                 ('@object_143 TMountedWeaponDescriptor', 'weapon_effet_tag5')):
    start = text.index(obj)
    pos = text.index("EffectTag : t07 = 'weapon_effet_tag3'", start)
    end = pos + len("EffectTag : t07 = 'weapon_effet_tag3'")
    text = text[:pos] + f"EffectTag : t07 = '{tag}'" + text[end:]

path.write_text(text, encoding='utf8')
print('patched tags 4/5 and weapons 142/143')
