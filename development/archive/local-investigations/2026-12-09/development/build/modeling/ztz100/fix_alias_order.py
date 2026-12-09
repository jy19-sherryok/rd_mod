"""Move the tag4/tag5 aliases after the tag3 declaration."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
text = path.read_text(encoding='utf8')

lines = text.split('\n')
lines = [line for line in lines if "'weapon_effet_tag4', 'tir_c'" not in line and
         "'weapon_effet_tag5', 'tir_c'" not in line]
text = '\n'.join(lines)

marker = "( [ 'weapon_effet_tag3', 'tir_c', '1' ],"
start = text.index(marker)
depth = 0
pos = start
while True:
    char = text[pos]
    if char in '([':
        depth += 1
    elif char in ')]':
        depth -= 1
        if depth == 0:
            break
    pos += 1
# pos is the closing ')' of the entry value; include the following comma
end = pos + 1
while end < len(text) and text[end] in ' \t':
    end += 1
if text[end] == ',':
    end += 1
insert = ("\n                    ( [ 'weapon_effet_tag4', 'tir_c', '1' ], &object_97 ),"
          "\n                    ( [ 'weapon_effet_tag5', 'tir_c', '1' ], &object_97 ),")
text = text[:end] + insert + text[end:]
path.write_text(text, encoding='utf8')
print('moved aliases after tag3')
