"""Configure the cloned J-20 unit: four-ship flights, cannon only, name and year."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/XJU9_J20_CHI.unit.wsd')
text = path.read_text(encoding='utf8')

text = text.replace('NameInMenuToken : t1d = tok 93d4340805000000',
                    'NameInMenuToken : t1d = tok fa20c0de00000001', 1)
text = text.replace('ProductionYear : t03 = 1984u', 'ProductionYear : t03 = 2025u', 1)
text = text.replace('ProductionPrice : t11 = [ 70, 200, 200, 200, 200 ]',
                    'ProductionPrice : t11 = [ 180, 200, 200, 200, 200 ]', 1)
text = text.replace('NbUniteInCompagnieToSpawn : t02 = 1', 'NbUniteInCompagnieToSpawn : t02 = 4', 1)
text = text.replace('NbUniteInCompagnieMax : t02 = 1', 'NbUniteInCompagnieMax : t02 = 4', 1)

marker = 'TurretDescriptorList : t11 = ['
start = text.index(marker) + len(marker)
depth = 1
pos = start
entries = []
entry_start = start
while pos < len(text):
    char = text[pos]
    if char in '([':
        depth += 1
    elif char in ')]':
        depth -= 1
        if depth == 0:
            entries.append(text[entry_start:pos])
            break
        if depth == 1 and char == ']':
            pass
    elif char == ',' and depth == 1:
        entries.append(text[entry_start:pos])
        entry_start = pos + 1
    pos += 1

print('turret entries:', len(entries))
first = entries[0].strip()
replacement = '\n                    ' + first + '\n                '
text = text[:start] + replacement + text[pos:]
path.write_text(text, encoding='utf8')
print('patched unit: token/2025/180/4-ship/1 turret')
