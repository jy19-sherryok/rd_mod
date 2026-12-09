from pathlib import Path
p = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/_effect_bindings.card.wsd')
text = p.read_text(encoding='utf8')
marker = '"target" "Type_85_III_CHI"'
idx = text.index(marker)
start = text.rindex('(', 0, idx)
depth = 0; pos = start
while True:
    c = text[pos]
    if c in '([': depth += 1
    elif c in ')]':
        depth -= 1
        if depth == 0: break
    pos += 1
end = pos + 1
while end < len(text) and text[end] in ' \t\r\n,': end += 1
p.write_text(text[:start] + text[end:], encoding='utf8')
print('removed', end - start)
