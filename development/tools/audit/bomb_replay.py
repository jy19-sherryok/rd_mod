"""Audit one completed salvo or replay from the weapon-targets log."""
from collections import defaultdict
from pathlib import Path
import re
import sys


def check(log):
    assert 'cluster unpaired' not in log and 'proxy spawn FAILED kind=6' not in log
    def rows(pattern):
        return re.findall('weapon-targets: ' + pattern, log)
    spawned = rows(r'proxy kind=6 shot=(\d+) entity=(\w+)')
    bombs = dict(spawned)
    assert bombs and len(bombs) == len(spawned), 'Expected a single battle'
    assert sorted(rows(r'attached bomb shot=(\d+) entity=(\w+)')) == sorted(spawned)
    pairs = rows(r'cluster primary=(\d+) extra=(\d+)')
    extras = dict(pairs)
    assert len(extras) == len(pairs) == len(set(extras.values()))
    assert extras.keys() <= bombs.keys() and bombs.keys().isdisjoint(extras.values())
    lost = set(rows(r'proxy lost shot=(\d+) entity=(\w+) damaged=1'))
    events = defaultdict(list)
    for shot, uid, cancelled, primary in rows(r'impact shot=(\d+) proxy=(\w+) cancelled=(\d) primary=(\d+)'):
        if primary in bombs:
            assert uid == bombs[primary], (primary, uid)
            events[primary].append((shot, int(cancelled)))
    blocked = 0
    for primary, uid in bombs.items():
        stopped = int((primary, uid) in lost)
        expected = [(primary, stopped)]
        if primary in extras:
            expected.append((extras[primary], stopped))
        assert sorted(expected) == sorted(events[primary]), (primary, expected, events[primary])
        blocked += stopped
    print('Bombs', len(bombs), 'paired', len(pairs), 'intercepted', blocked,
          'passed', len(bombs)-blocked, 'callbacks', sum(map(len, events.values())))


if __name__ == '__main__':
    check(Path(sys.argv[1]).read_text(encoding='utf-8', errors='replace'))
