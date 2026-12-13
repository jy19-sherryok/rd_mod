"""Audit completed bomb sequences, separating battles in one process log."""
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


def guided_events(log):
    active = {}
    results = []
    for event, uid, tick in re.findall(r'weapon-targets: guided bomb (\w+) entity=(\w+) tick=(\d+)', log):
        tick = int(tick)
        if event == 'launch':
            assert uid not in active, ('duplicate launch', uid)
            active[uid] = [tick, None, False]
        else:
            assert uid in active, ('unmatched guided event', uid, event)
            row = active[uid]
            assert tick >= row[0]
            if event == 'damage':
                row[1] = tick
            elif event == 'contact':
                row[2] = True
            elif event == 'destroy':
                results.append((uid, *active.pop(uid), tick))
            else:
                raise ValueError(event)
    assert not active, ('unfinished guided sequence', active)
    return results


def audit(log):
    # Shot numbers and entity IDs are reused after a new world starts.
    found = False
    for battle in re.split(r'(?m)^PLUGIN awacs: airborne providers=\d+ tick=0\r?$', log):
        assert 'cluster unpaired' not in battle and 'proxy spawn FAILED kind=6' not in battle
        if 'weapon-targets: proxy kind=6 ' in battle or 'weapon-targets: attached bomb ' in battle:
            check(battle)
            found = True
        for uid, start, damage, contact, end in guided_events(battle):
            print('Guided', uid, 'launch', start, 'damage', damage, 'contact', contact, 'destroy', end)
            found = True
    assert found, 'No completed bomb sequences'


if __name__ == '__main__':
    audit(Path(sys.argv[1]).read_text(encoding='utf-8', errors='replace'))
