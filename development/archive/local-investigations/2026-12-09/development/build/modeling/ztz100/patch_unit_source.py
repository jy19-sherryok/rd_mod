"""Drop the smoke mortar weapon and its salvo slot from the ZTZ-100 source."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
text = path.read_text(encoding='utf8')

marker = 'MountedWeaponDescriptorList : t11 = ['
start = text.index(marker) + len(marker)
depth = 1
pos = start
entry_start = start
entries = []
while pos < len(text):
    char = text[pos]
    if char in '([':
        depth += 1
    elif char in ')]':
        depth -= 1
        if depth == 0:
            entries.append(text[entry_start:pos])
            break
    elif char == ',' and depth == 1:
        entries.append(text[entry_start:pos])
        entry_start = pos + 1
    pos += 1
print('mounted weapons:', len(entries), [e.strip()[:40] for e in entries])
if len(entries) != 4:
    raise SystemExit('unexpected mounted weapon count')
replacement = '\n                        ' + entries[0].strip() + ',\n                        ' + \
              entries[1].strip() + ',\n                        ' + entries[2].strip() + '\n                    '
text = text[:start] + replacement + text[pos:]

# The fourth salvo slot carried the mortar's 8 rounds.
salves_marker = 'Salves : t11 = ['
s = text.index(salves_marker) + len(salves_marker)
e = text.index(']', s)
values = [v.strip() for v in text[s:e].split(',') if v.strip()]
print('salves:', values[:6])
values[3] = '-1'
text = text[:s] + '\n                ' + ',\n                '.join(values) + '\n            ' + text[e:]
path.write_text(text, encoding='utf8')
print('patched source: 3 mounted weapons, salvo 4 disabled')
