import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_game_closed():
    processes = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'],
                               check=True, capture_output=True, text=True)
    if 'wargame3.exe' in processes.stdout.casefold():
        raise RuntimeError('Wargame is running')


snapshot = Path(sys.argv[1]).resolve()
game = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
candidate = Path('development/build/modeling/toolkit-workspace/mods/ztz85iia_axis_probe/.dist')
profile = Path('controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml')
profile_before = (snapshot / profile.name).read_bytes()
manifest = json.loads((snapshot / 'snapshot.json').read_text())
diff = json.loads((snapshot / 'archive-comparison.json').read_text())
pack_prefix = 'mods/ztz85iia_model_probe/'
allowed = {
    '116084/130278/ZZ_1.dat': {'skeleton_common.spk', 'skeleton_ger.spk'},
    '130278/131544/ZZ_1.dat': {'mesh_all.spk', 'skeleton_all.spk', 'skeleton_us.spk'},
}

require_game_closed()
assert profile.read_bytes() == profile_before
assert not diff['missing_candidate'] and not diff['extra_candidate']
for name, entries in diff['archives'].items():
    assert not entries['removed'] and not entries['added'], name
    if name.endswith('NDF_Win.dat'):
        continue
    changed = {member.rsplit('\\', 1)[-1] for member in entries['changed']}
    assert changed == allowed.get(name, set()), name

for name, expected in manifest.items():
    assert digest(game / name) == digest(snapshot / 'game' / name) == expected, name

result = dict(manifest)
new_profile = profile_before
updates = {}
for name in allowed:
    rel = pack_prefix + name
    src = candidate / name
    dst = game / rel
    digest_new = digest(src)
    digest_old = manifest[rel]
    assert digest_new != digest_old and new_profile.count(digest_old.encode()) == 1
    new_profile = new_profile.replace(digest_old.encode(), digest_new.encode())
    result[rel] = digest_new
    updates[dst] = (src, snapshot / 'game' / rel, digest_new)

parsed = ET.fromstring(new_profile)
for item in parsed:
    assert result[item.get('path')] == item.get('sha256'), item.get('path')

staged = {}
changed_paths = []
try:
    for target, (src, backup, expected) in updates.items():
        staging = target.with_name(target.name + '.axis-stage')
        if staging.exists():
            raise FileExistsError(staging)
        staged[target] = staging
        shutil.copy2(src, staging)
        assert digest(staging) == expected, staging

    staged[profile] = profile.with_name(profile.name + '.axis-stage')
    with staged[profile].open('xb') as stream:
        stream.write(new_profile)

    require_game_closed()
    for target, staging in staged.items():
        os.replace(staging, target)
        changed_paths.append(target)

    for rel, expected in result.items():
        assert digest(game / rel) == expected, rel
    assert profile.read_bytes() == new_profile
    (snapshot / 'installed-axis.json').write_text(json.dumps(result, indent=2), encoding='utf8')
except BaseException:
    for target in reversed(changed_paths):
        backup = updates[target][1] if target in updates else snapshot / profile.name
        shutil.copy2(backup, staged[target])
        os.replace(staged[target], target)
    raise
finally:
    for staging in staged.values():
        staging.unlink(missing_ok=True)

print('Installed and verified:', ', '.join(allowed))
print('Retained NDF, launcher, plugins and load order; updated controller resource hashes')
