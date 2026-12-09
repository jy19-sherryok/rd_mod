"""Run a frozen Toolkit session script with the original repository imports."""
import os
from pathlib import Path
import runpy
import sys

ARCHIVE = Path(__file__).resolve().parent
PROBE = ARCHIVE.parent
ROOT = PROBE.parents[2]


def main():
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python development/tools/model_probe/archive/run_session.py SCRIPT.py [args]')
    target = (ARCHIVE / 'toolkit_sessions' / sys.argv[1]).resolve()
    if target.parent != ARCHIVE / 'toolkit_sessions' or target.suffix != '.py' or not target.is_file():
        raise SystemExit('Choose a Python script directly inside archive/toolkit_sessions.')
    sys.path.insert(0, str(PROBE))
    os.chdir(target.parent if target.name == 'reports.py' else ROOT)
    sys.argv = [str(target), *sys.argv[2:]]
    runpy.run_path(str(target), run_name='__main__')


if __name__ == '__main__':
    main()
