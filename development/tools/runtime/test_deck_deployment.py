"""Exercise checkpoint rollback without touching the game installation."""
import json
from pathlib import Path
import tempfile
import stat
import unittest
from unittest.mock import patch

import deck_layout as deployment
from snapshot_store import snapshot, stage_copy


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.stage = self.root/'stage'
        self.stage.mkdir()
        self.state = self.stage/'deployment.json'
        self.patches = patch.multiple(deployment, STAGE=self.stage, STATE=self.state)
        self.patches.start()
        self.addCleanup(self.patches.stop)

    def file(self, name, text):
        path = self.root/name
        path.write_text(text, encoding='utf8')
        return path

    def test_restore_removes_new_override_and_restores_original(self):
        target = self.file('existing.dat', 'original')
        added = self.root/'new.dat'
        source = self.file('candidate.dat', 'new')
        deployment.transaction({target:source, added:source}, 'installed')
        state = json.loads(self.state.read_text(encoding='utf8'))
        self.assertIsNone(state['files'][str(added)]['original'])
        self.assertEqual(added.read_text(), 'new')
        deployment.transaction({Path(p):Path(r['backup']) if r['backup'] else None
                                for p,r in state['files'].items()}, 'restored')
        self.assertEqual(target.read_text(), 'original')
        self.assertFalse(added.exists())

    def test_failed_install_rolls_back_existing_and_new_targets(self):
        existing = self.file('existing.dat', 'original')
        added = self.root/'new.dat'
        last = self.file('last.dat', 'last-original')
        source = self.file('candidate.dat', 'new')
        failing_source = self.file('failure.dat', 'fail')
        replace = deployment.fpv_deploy.replace

        def fail_last(candidate, target):
            if candidate == failing_source:
                raise OSError('simulated replacement failure')
            replace(candidate, target)

        with patch.object(deployment.fpv_deploy, 'replace', side_effect=fail_last):
            with self.assertRaises(OSError):
                deployment.transaction({existing:source, added:source, last:failing_source}, 'installed')
        self.assertEqual(existing.read_text(), 'original')
        self.assertEqual(last.read_text(), 'last-original')
        self.assertFalse(added.exists())
        self.assertFalse(self.state.exists())

    def test_repeated_snapshots_share_only_immutable_backups(self):
        live = self.file('live.dat', 'same')
        old = self.stage/'checkpoints/a/copy'
        later = self.stage/'checkpoints/b/copy'
        for path in (old, later):
            path.parent.mkdir(parents=True)
            self.assertEqual(snapshot(live, path), deployment.digest(live))
        self.assertTrue(old.samefile(later))
        self.assertFalse(live.samefile(old))
        self.assertFalse(old.stat().st_mode & stat.S_IWRITE)
        stage_copy(old, self.root/'restored')
        (self.root/'restored').write_bytes(b'edited')
        live.write_bytes(b'changed')
        self.assertEqual(later.read_bytes(), b'same')
        third = old.with_name('next')
        snapshot(live, third)
        self.assertFalse(old.samefile(third))
        with self.assertRaises(FileExistsError):
            snapshot(live, old)
        self.assertEqual(old.read_bytes(), b'same')

    def test_corrupt_shared_object_blocks_deployment(self):
        live = self.file('live.dat', 'original')
        key = deployment.digest(live)
        damaged = self.root/'.snapshot-store'/key[:2]/key
        damaged.parent.mkdir(parents=True)
        damaged.write_bytes(b'damaged')
        with self.assertRaisesRegex(RuntimeError, 'Damaged backup'):
            deployment.transaction({live:self.file('next.dat', 'new')}, 'installed')
        self.assertEqual(live.read_bytes(), b'original')
        self.assertFalse(self.state.exists())

    def test_missing_candidate_cannot_be_treated_as_deletion(self):
        existing = self.file('existing.dat', 'original')
        with self.assertRaises(FileNotFoundError):
            deployment.transaction({existing:self.root/'missing.dat'}, 'installed')
        self.assertEqual(existing.read_text(), 'original')


if __name__ == '__main__':
    unittest.main()
