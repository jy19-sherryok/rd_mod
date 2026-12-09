import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'development/tools/controller')
from formats import Edat


def digest(data):
    return hashlib.sha256(data).hexdigest()


def members(archive):
    pack = Edat(archive)
    buffer = memoryview(pack.data)
    return {name: (size, digest(buffer[offset:offset + size]))
            for name, (_, offset, size) in pack.entries.items()}


snapshot = Path(sys.argv[1])
original = snapshot / 'game/mods/ztz85iia_model_probe'
candidate = Path('development/build/modeling/toolkit-workspace/mods/ztz85iia_axis_probe/.dist')
old_files = {p.relative_to(original).as_posix() for p in original.rglob('*.dat')}
new_files = {p.relative_to(candidate).as_posix() for p in candidate.rglob('*.dat')}
result = {'missing_candidate': sorted(old_files - new_files), 'extra_candidate': sorted(new_files - old_files), 'archives': {}}
for name in sorted(old_files & new_files):
    old = members(original / name)
    new = members(candidate / name)
    delta = dict(removed=sorted(old.keys() - new.keys()), added=sorted(new.keys() - old.keys()),
                 changed={key: [old[key], new[key]] for key in sorted(old.keys() & new.keys()) if old[key] != new[key]})
    result['archives'][name] = delta
    print(name, 'removed', len(delta['removed']), 'added', len(delta['added']), 'changed', len(delta['changed']))
    if len(delta['changed']) < 30:
        for key in delta['changed']:
            print(' ', key, old[key][0], new[key][0])
(snapshot / 'archive-comparison.json').write_text(json.dumps(result, indent=2), encoding='utf8')
