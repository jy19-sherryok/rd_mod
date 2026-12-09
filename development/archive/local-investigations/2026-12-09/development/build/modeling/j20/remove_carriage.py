"""Remove the missile-carriage module from the J-20 clone (cannon-only unit)."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/XJU9_J20_CHI.unit.wsd')
text = path.read_text(encoding='utf8')
marker = '    MissileCarriage = @object_'
start = text.index(marker)
pos = text.index('(', start)
depth = 0
while pos < len(text):
    char = text[pos]
    if char in '([':
        depth += 1
    elif char in ')]':
        depth -= 1
        if depth == 0:
            break
    pos += 1
end = pos + 1
while end < len(text) and text[end] in ' \t':
    end += 1
if end < len(text) and text[end] == '\r':
    end += 1
if end < len(text) and text[end] == '\n':
    end += 1
removed = text[start:end]
path.write_text(text[:start] + text[end:], encoding='utf8')
print('removed', len(removed), 'chars')
print(removed[:120])
