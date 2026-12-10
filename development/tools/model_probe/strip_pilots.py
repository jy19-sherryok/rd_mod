"""Remove donor pilot subdepictions from an injected model's WSD source."""
import argparse
import re
from pathlib import Path


def strip_pilots(text):
    original = text
    spans = []
    for match in re.finditer(r'@object_\d+\s+TSubDepiction(?:\s+toplevel)?\s*\(', text):
        depth, quoted, escaped = 1, False, False
        stop = match.end()
        for stop in range(stop, len(text)):
            char = text[stop]
            if quoted:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == "'":
                    quoted = False
            elif char == "'":
                quoted = True
            elif char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
                if depth == 0:
                    stop += 1
                    break
        else:
            raise ValueError('Unclosed TSubDepiction')
        block = text[match.start():stop]
        if not (re.search(r"Anchor\s*:\s*t07\s*=\s*'(?:Pilot|Pilote)'", block, re.I)
                or re.search(r'/Pilote?\.Ase2NdfBin', block, re.I)):
            continue
        spans.append((match.start(), stop))
    for start, stop in reversed(spans):
        # Consume one list separator, preserving the surrounding objects.
        next_item = stop
        while next_item < len(text) and text[next_item].isspace():
            next_item += 1
        if next_item < len(text) and text[next_item] == ',':
            stop = next_item + 1
        else:
            previous = start
            while previous > 0 and text[previous - 1].isspace():
                previous -= 1
            if previous > 0 and text[previous - 1] == ',':
                start = previous - 1
        text = text[:start] + text[stop:]
    # A donor may first declare a shared LOD/material inside the pilot branch.
    # Promote any such declaration at its first surviving reference instead of
    # leaving dangling object links elsewhere in the aircraft appearance.
    while True:
        declared = set(re.findall(r'@(object_\d+)\b', text))
        missing = set(re.findall(r'&(object_\d+)\b', text)) - declared
        if not missing:
            break
        key = sorted(missing)[0]
        match = re.search(r'@' + key + r'\s+\w+(?:\s+toplevel)?\s*\(', original)
        if not match:
            raise ValueError(f'Unresolved WSD reference: {key}')
        depth, quoted = 1, False
        for stop in range(match.end(), len(original)):
            char = original[stop]
            if char == "'" and (stop == 0 or original[stop-1] != '\\'):
                quoted = not quoted
            elif not quoted:
                depth += (char == '(') - (char == ')')
                if depth == 0:
                    break
        else:
            raise ValueError(f'Unclosed WSD declaration: {key}')
        text = re.sub(r'&' + key + r'\b', lambda _: original[match.start():stop+1], text, count=1)
    return text, len(spans)


def clean_file(path):
    original = path.read_text(encoding='utf8')
    cleaned, count = strip_pilots(original)
    if count:
        path.write_text(cleaned, encoding='utf8')
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(f'Removed {clean_file(args.source)} pilot subdepictions: {args.source}')
