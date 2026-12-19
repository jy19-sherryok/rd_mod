"""Regression checks for MP045 peer and replay comparisons."""
import tempfile
import unittest
import zipfile
from pathlib import Path

from compare_steps import compare, lines, sessions


def state(tick, digest='11', count=1):
    return f'PLUGIN mp-state: tick={tick} count={count} units=a poses=b combat={digest}'


class Steps(unittest.TestCase):
    def test_splits_and_excludes_empty_menu(self):
        trace = [state(1, count=0), state(2, count=0), state(1), state(2), state(1)]
        self.assertEqual([len(s) for s, _, _ in sessions(trace)], [2, 1])
        with self.assertRaises(ValueError):
            sessions([state(1), state(1)])

    def test_first_divergences(self):
        action = 'PLUGIN mp: commit tick=2 owner=0 serial=1 op=1 accepted=1'
        event = 'PLUGIN mp-event: tick=1 emit hj8'
        a = sessions([state(1), event, action, state(2), state(3)])[0]
        b = sessions([state(1), action.replace('accepted=1', 'accepted=0'), state(2,'22')])[0]
        self.assertEqual(compare(a, a), [])
        self.assertEqual([(k, t) for k, _, t, *_ in compare(a, b)],
                         [('state', 2), ('orders', 2), ('events', 1), ('coverage', 3)])
        with self.assertRaises(ValueError):
            compare(a, sessions([state(4)])[0])

    def test_log_and_collector_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'local.log'
            p.write_text(state(1), encoding='utf-8-sig')
            z = p.with_suffix('.zip')
            with zipfile.ZipFile(z, 'w') as arc:
                arc.write(p, 'game/mods/patcher.log')
            self.assertEqual(lines(z), lines(p))


if __name__ == '__main__':
    unittest.main()
