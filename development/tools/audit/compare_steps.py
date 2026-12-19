"""Find first differing simulation step and accepted custom order in two traces."""
import argparse
import re
import zipfile
from pathlib import Path
from collections import defaultdict


def lines(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            content = z.read('game/mods/patcher.log')
    else:
        content = path.read_bytes()
    return content.decode('utf-8-sig', 'replace').splitlines()


def sessions(trace):
    results = []
    states, orders, events = {}, defaultdict(list), defaultdict(list)
    prev = -1
    for line in trace:
        if line.startswith('PLUGIN mp-state: '):
            tick = int(re.search(r'tick=(\d+)', line)[1])
            if tick < prev:
                if states:
                    results.append((states, dict(orders), dict(events)))
                states, orders, events = {}, defaultdict(list), defaultdict(list)
            if tick in states:
                raise ValueError(f'Duplicate step {tick}')
            states[tick] = line.split('count=', 1)[1]
            prev = tick
        elif line.startswith(('PLUGIN mp-event: ', 'PLUGIN mp: missing actor ')):
            tick = int(re.search(r'tick=(\d+)', line)[1])
            events[tick].append(line.removeprefix("PLUGIN "))
        elif line.startswith('PLUGIN mp: commit '):
            tick = int(re.search(r'tick=(\d+)', line)[1])
            orders[tick].append(line.split('owner=', 1)[1])
    if states:
        results.append((states, dict(orders), dict(events)))
    return [(s, o, e) for s, o, e in results if o or any(not v.startswith('0 ') for v in s.values())]


def compare(a, b):
    sa, oa, ea = a
    sb, ob, eb = b
    ticks = sorted(sa.keys() & sb.keys())
    if not ticks:
        raise ValueError('No overlapping steps')
    out = []
    for name, x, y in [('state', sa, sb), ('orders', oa, ob), ('events', ea, eb)]:
        mismatch = [t for t in sorted(x.keys() | y.keys())
                    if ticks[0] <= t <= ticks[-1] and x.get(t) != y.get(t)]
        if mismatch:
            t = mismatch[0]
            out.append((name, len(mismatch), t, x.get(t), y.get(t)))
    if set(sa) != set(sb):
        out.append(('coverage', len(set(sa) ^ set(sb)), min(set(sa) ^ set(sb)),
                    (min(sa), max(sa)), (min(sb), max(sb))))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('left', type=Path)
    parser.add_argument('right', type=Path)
    parser.add_argument('--match', type=int, default=1)
    parser.add_argument('--right-match', type=int)
    args = parser.parse_args()
    matches = []
    for path, index in [(args.left, args.match), (args.right, args.right_match or args.match)]:
        games = sessions(lines(path))
        if index < 1 or index > len(games):
            parser.error(f'{path.name} contains {len(games)} nonempty runs, requested {index}')
        state, orders, events = games[index-1]
        print(path.name, min(state), max(state), len(state), 'steps,', sum(map(len, orders.values())), 'actions,',
              sum(map(len, events.values())), 'events')
        if max(state) - min(state) + 1 != len(state):
            parser.error('Trace has gaps')
        matches.append((state, orders, events))
    mismatch = compare(*matches)
    for fields in mismatch:
        print(*fields)
    if not mismatch:
        print('Recorded fields match. Check that map, players and input stream match separately.')
    return int(bool(mismatch))


if __name__ == '__main__':
    raise SystemExit(main())
