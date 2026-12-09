from pathlib import Path
p=Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
t=p.read_text(encoding='utf8')
i=t.index('@object_143 TMountedWeaponDescriptor')
j=t.index("EffectTag : t07 = 'weapon_effet_tag3'", i)
t=t[:j] + "EffectTag : t07 = 'weapon_effet_tag2'" + t[j+len("EffectTag : t07 = 'weapon_effet_tag3'"):]
p.write_text(t, encoding='utf8')
print('patched 143')
