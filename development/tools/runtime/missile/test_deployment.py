"""Exercise checkpoint restore and failure rollback entirely in a temporary folder."""
import tempfile
from pathlib import Path
import json
import deploy


def main():
    with tempfile.TemporaryDirectory(prefix='rd-hj9-transaction-') as temporary:
        folder = Path(temporary)
        deploy.STATE = folder/'state.json'
        a, b, source = folder/'a', folder/'b', folder/'source'
        a.write_bytes(b'original-a'); b.write_bytes(b'original-b'); source.write_bytes(b'candidate')
        mapping = {a:source, b:source}
        checkpoint = folder/'install'; checkpoint.mkdir()
        state = deploy.apply_transaction(mapping, checkpoint)
        assert a.read_bytes() == b.read_bytes() == b'candidate'
        assert json.loads(deploy.STATE.read_text())['status'] == 'installed'
        restore = folder/'restore'; restore.mkdir()
        deploy.apply_transaction({Path(p):Path(i['backup']) for p,i in state['files'].items()}, restore, 'restored')
        assert a.read_bytes() == b'original-a' and b.read_bytes() == b'original-b'
        assert json.loads(deploy.STATE.read_text())['status'] == 'restored'
        original_replace = deploy.replace
        def fail_second(source_path, target):
            if target == b and source_path == source:
                raise OSError('injected second-file failure')
            original_replace(source_path, target)
        deploy.replace = fail_second
        failed = folder/'failed'; failed.mkdir()
        previous_state = deploy.STATE.read_bytes()
        try:
            deploy.apply_transaction(mapping, failed)
        except OSError as error:
            assert 'injected' in str(error)
        else:
            raise AssertionError('Expected injected failure')
        assert a.read_bytes() == b'original-a' and b.read_bytes() == b'original-b'
        assert deploy.STATE.read_bytes() == previous_state
        deploy.replace = original_replace
    print('HJ-9 deployment passed: checkpointed install/restore and rollback after second-file failure; no game files touched')


if __name__ == '__main__':
    main()
