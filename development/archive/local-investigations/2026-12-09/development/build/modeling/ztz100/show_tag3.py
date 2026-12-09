from pathlib import Path
p = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
t = p.read_text(encoding='utf8')
i = t.index("'weapon_effet_tag3'")
j = t.index("'Fx_Cadavre_OnCrash'", i)
block = t[i:j]
print('len', len(block))
print('TFiringHappening', block.count('TFiringHappening'))
print('SousMobile', block.count('SousMobile'))
print('LaunchEffetOnSousMobile', block.count('LaunchEffetOnSousMobile'))
import re
for m in re.finditer(r"SousMobile : t07 = '([^']+)'", block):
    print('mount', m.group(1))
for m in re.finditer(r"TFiringHappening|TSoundHappening|TCompositeHappening|TSequencingActionHappening", block):
    pass
print(block[-1200:])
