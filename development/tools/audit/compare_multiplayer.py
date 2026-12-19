"""Compare two-player RD 131545 replays and patcher traces offline.

Only the observed ESAV record layouts are accepted. No game files are written.
A recorded input is not proof of execution. IDs in plugin traces are process-local.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import struct
import sys
import zipfile
from collections import Counter, defaultdict, deque
from pathlib import Path


def u32(data, offset=0):
    return struct.unpack_from('<I', data, offset)[0]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay(data):
    require(data[:4] == b'ESAV' and int.from_bytes(data[8:12], 'big') == len(data), 'Invalid ESAV length')
    pos = 40
    groups = []
    while pos < len(data):
        require(pos + 16 <= len(data), 'Truncated chunk header')
        tag, _, size, _ = struct.unpack_from('>4sIII', data, pos)
        pos += 16
        require(pos + size <= len(data), 'Truncated chunk')
        groups.append((tag, data[pos:pos+size]))
        pos += size
    require(len(groups) >= 5 and groups[0][0] == b'rply' and len(groups) % 4 == 1, 'Expected 2-player replay')
    head = json.loads(groups[0][1])
    frames = []
    for n in range((len(groups)-1)//4):
        group = groups[1+4*n:5+4*n]
        require([tag for tag, _ in group] == [b'star', b'pact', b'pact', b'endt'], f'Unexpected frame {n}')
        require(all(len(buf) >= 4 and u32(buf) == n for _, buf in group), f'Wrong frame number {n}')
        for slot, (_, buf) in enumerate(group[1:3]):
            require(len(buf) >= 14 and u32(buf, 4) == slot and len(buf) == 14+struct.unpack_from('<H', buf, 12)[0],
                    f'Bad pact at {n}/{slot}')
        frames.append(tuple(b for _, b in group))
    return head, frames


def mp045_command(raw):
    """Decode only the exact single-source 07 extension layout."""
    if len(raw) != 91 or raw[0] != 7 or raw[61:69] != b'RMD1RMP1':
        return ''
    serial, action, first, second = struct.unpack_from('<4I', raw, 69)
    actions = ('', 'smoke', 'fpv', 'engineer-on', 'release', 'deck',
               'engineer-off', 'add', 'refund', 'board')
    if (not serial or not 0 < action < len(actions) or u32(raw, 1) != 1
            or u32(raw, 25) or raw[49:58] != bytes(9) or raw[85] != 1):
        return 'invalid extension'
    return f'{actions[action]} #{serial} args={first:08x},{second:08x}'


def commands(packet):
    body = packet[14:]
    for index in range(u32(packet, 8)):
        require(body, 'Declared action missing')
        op = body[0]
        source, target = [], []
        x = y = token = kind = ''
        if op == 7:
            require(len(body) >= 9, 'Missing tactical counts')
            count = u32(body, 1)
            q = 5+20*count
            require(q + 4 <= len(body), 'Truncated tactical source')
            count2 = u32(body, q)
            off = q+4+20*count2
            size = off+62
            require(size <= len(body), 'Truncated tactical order')
            for entities, start, k in [(source, 5, count), (target, q+4, count2)]:
                for j in range(start, start+k*20, 20):
                    entities.append((f'{u32(body,j):08x}', body[j+4:j+20].hex()))
            x, y = [round(v, 2) for v in struct.unpack_from('<ff', body, off)]
            kind, token = f'{u32(body,off+36):02x}', f'{u32(body,off+40):02x}'
        elif op == 13:
            require(len(body) >= 18, 'Missing deployment length')
            size = 18+u32(body, 14)
            require(size >= 58, 'Short deployment')
            source.append(('', body[42:58].hex()))
        elif op == 23:
            require(len(body) >= 9, 'Missing group size')
            size = 10+8*u32(body, 5)
            source.append((f'{u32(body,1):08x}', ''))
        else:
            require(op in (2, 4, 12, 14, 19), f'Unknown record {op}')
            size = {2:22, 4:25, 12:105, 14:25, 19:13}[op]
        require(size <= len(body), f'Frame {u32(packet)} short op {op}')
        yield index+1, op, source, target, kind, token, x, y, body[:size]
        body = body[size:]
    require(not body, f'Unparsed bytes at frame {u32(packet)}')


def units(path):
    # reader validates its retail baseline separately from the active Mod.
    os.environ.setdefault('WGRD_GAME_DIR', str(Path(__file__).resolve().parents[2]/'build/source-game'))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'controller'))
    from formats import Edat, unpack_ndf
    from reader import DB
    blob = Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin')
    raw, sections = unpack_ndf(blob)
    db = DB({k: bytes(raw[p:p+n]) for k, (p, n) in sections.items()})
    results = {}
    for i in range(len(db.o)):
        if db.cls(i) not in ('TUniteAuSolDescriptor', 'TUniteDescriptor'):
            continue
        unit = db.read(i)
        if 'DescriptorId' in unit:
            label = unit.get('AliasName') or unit.get('ClassNameForDebug') or unit.get('_ShortDatabaseName')
            results[unit['DescriptorId']] = f'{i} {label}'
    return results


def table(out, name, header, rows):
    with (out/name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header.split())
        writer.writerows(rows)


TRACE_ID = re.compile(
    r'(\b(?:munition|heli|target|entity|source|unit|root|button|scanner|ship|spawn|selected|parked|cargo|'
    r'company|front|aft|parent|view|old|new|sortie|carrier|missile|canopy|passenger|id|craft|aircraft|'
    r'APC|attached|drone|ptr|ui|hunter)=| -> )([0-9a-fA-F]{8})\b')


def signature(line):
    # Preserve command words, counters, and null references. Keep original rows too.
    return TRACE_ID.sub(lambda m: m[1] + ('none' if m[2].lower() == 'ffffffff' else '#'), line)


def events(lines):
    session = 0
    for n, line in enumerate(lines, 1):
        if line.startswith('PLUGIN air-command: attached 4 tabs'):
            session += 1
        if line.startswith('PLUGIN '):
            s = line[7:]
            tick = re.search(r'\btick=(\d+)', s)
            yield session, s.split(':', 1)[0], n, tick[1] if tick else '', s
    require(session == 2, 'Expected two battle starts in each trace')


def compare_events(out, a, b):
    left = list(events(a))
    right = list(events(b))
    matches = defaultdict(deque)
    for k, (session, _, _, _, text) in enumerate(right):
        matches[session, signature(text)].append(k)
    paired = []
    used = set()
    for session, label, n, t, text in left:
        candidates = matches[session, signature(text)]
        if candidates:
            k = candidates.popleft()
            used.add(k)
            other = right[k]
            paired.append([session, label, t, n, other[2], '相同' if text == other[-1] else '忽略编号后相同', text, other[-1]])
        else:
            paired.append([session, label, t, n, '', '本地未配对', text, ''])
    for k, (session, label, n, t, text) in enumerate(right):
        if k not in used:
            paired.append([session, label, t, '', n, '朋友未配对', '', text])
    table(out, 'events.csv', '局 模块 明示tick 本地行 朋友行 字段比对 本地原文 朋友原文', sorted(paired, key=lambda p:p[0]))
    stats = defaultdict(Counter)
    for s, label, _, n1, n2, result, *_ in paired:
        row = stats[s, label]
        row['left'] += bool(n1)
        row['right'] += bool(n2)
        row[result] += 1
    table(out, 'modules.csv', '局 模块 本地 朋友 逐字一致 忽略编号后相同 本地未配对 朋友未配对',
          ([s, label, c['left'], c['right'], c['相同'], c['忽略编号后相同'], c['本地未配对'], c['朋友未配对']]
           for (s, label), c in sorted(stats.items())))
    return len(left), len(right), len(used)


def compare_replays(out, inputs, names):
    records, packets = [], []
    totals = []
    for match, (a, b) in enumerate(inputs, 1):
        header, frames = replay(a.read_bytes())
        other = None
        if b:
            head2, other = replay(b.read_bytes())
            require(head2 == header and len(other) == len(frames), 'Not the same match')
        count = Counter()
        mismatches = 0
        for tick, frame in enumerate(frames):
            if other and frame != other[tick]:
                mismatches += 1
            for slot, packet in enumerate(frame[1:3]):
                peer = other[tick][slot+1] if other else None
                result = ('一致' if packet == peer else '不同') if peer else '仅朋友录像'
                packets.append([match, tick, slot, u32(packet, 8), len(packet), result,
                                hashlib.sha256(packet).hexdigest(), hashlib.sha256(peer).hexdigest() if peer else ''])
                for j, op, src, tgt, kind, token, x, y, raw in commands(packet):
                    def describe(items):
                        return ' | '.join(f'{id_} {names.get(guid, guid)}'.strip() for id_, guid in items)
                    count[slot] += 1
                    records.append([match, tick, slot, j, f'{op:02x}', kind, token, describe(src), describe(tgt),
                                    x, y, result, raw.hex(), mp045_command(raw)])
        totals.append(dict(match=match, map=header['game']['Map'], frames=len(frames), actions=dict(count),
                           different_frames=mismatches if other else None))
    table(out, 'actions.csv', '局 帧 槽 帧内序号 主码HEX 子码HEX tokenHEX 来源或购买描述 目标描述 X Y 输入对照 动作原始HEX MP045', records)
    table(out, 'frames.csv', '局 帧 槽 动作数 包字节 输入对照 基准包SHA256 对照包SHA256', packets)
    return totals


def check_files(rc, game, portable):
    report = []
    for row in rc['files']:
        rel = row['path']
        src = (game/rel).resolve()
        require(src.is_relative_to(game.resolve()), 'Invalid inventory path')
        with src.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        status = '一致' if row['actual'] == actual else '不同'
        if status == '不同' and rel.endswith('/weapon_targets.json'):
            # Match the packaging step, removing only developer paths.
            def prune(obj):
                return {k:v for k,v in obj.items() if k not in ('source_path','runtime_source_path')}
            if (hashlib.sha256(portable.read_bytes()).hexdigest() == row['actual'] and
                    json.loads(src.read_bytes(), object_hook=prune) == json.loads(portable.read_bytes())):
                status = '去开发路径后等价'
        report.append([rel, status, row['actual'] == row['expected'], actual, row['actual']])
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ['game', 'local-log', 'friend-zip', 'portable', 'local1', 'friend1', 'friend2', 'out']:
        p.add_argument('--'+arg, type=Path, required=True)
    p.add_argument('--local2', type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(a.friend_zip) as z:
        rc = json.loads(z.read('resource-checks.json'))
        peer = z.read('game/mods/patcher.log').decode('utf-8-sig', errors='replace').splitlines()
    local = a.local_log.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    data = check_files(rc, a.game, a.portable)
    table(a.out, 'resources.csv', '文件 双端 朋友符合分发清单 本地SHA256 朋友SHA256', data)
    names = units(a.game/'mods/ztz85iia_model_probe/131544/NDF_Win.dat')
    results = compare_replays(a.out, [(a.local1, a.friend1), (a.local2 or a.friend2, a.friend2 if a.local2 else None)], names)
    logs = compare_events(a.out, local, peer)
    print(json.dumps(dict(matches=results, trace_lines=logs, resources=Counter(x[1] for x in data)), ensure_ascii=False))


if __name__ == '__main__':
    main()
