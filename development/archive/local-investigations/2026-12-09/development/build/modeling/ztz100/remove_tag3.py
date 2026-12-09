"""Remove the ambiguous tag3 firing action from the authored unit source."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/Type_85_III_CHI.unit.wsd')
text = path.read_text(encoding='utf8')
marker = "( [ 'weapon_effet_tag3', 'tir_c', '1' ],"
start = text.index(marker)
# Walk to the comma that closes this map entry.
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
end = pos + 1
while end < len(text) and text[end] in ' \t\r\n,':
    end += 1
removed = text[start:end]
path.write_text(text[:start] + text[end:], encoding='utf8')
print('removed', len(removed), 'characters')
print(removed[:120])
