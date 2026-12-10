"""Restore whole-map coarse navigation used by native reinforcement projection."""
from pathlib import Path
import struct

from edat_create import create
from scenario_io import Edat
from mapinfo import covers, nodes, path, replace_path


MAP = 'map_5b780e56019ce122d2d889afbcfa3a71'
WORLD = 1310720
DONOR = Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Maps/WarGame/PC/_2x2_Showroom_v2_v11.dat')
KEY = 'output\\mapinfo.win'


def prepare(source, output):
    """Write only a staged archive. Installation and game shutdown are separate."""
    assert source.resolve() != output.resolve()
    original = Edat(source)
    donor = path(Edat(DONOR).get(KEY), 0)
    assert struct.unpack_from('<f', donor.payload, 12)[0] == WORLD
    assert all(covers(donor.payload, (WORLD*x, WORLD*y))
               for x, y in [(0.62, 0.79), (0.79, 0.62), (0.62, 0.9885), (0.9885, 0.62)])
    data = original.get(KEY)
    result = replace_path(data, donor)
    create(output, {k: result if k == KEY else original.get(k) for k in original.entries}, source)
    return {'prepared_map': str(output), 'coarse_navigation_donor': str(DONOR),
            'valid_coarse_nodes': sum(n[2] > 0 for n in nodes(donor.payload)),
            'other_navigation_and_map_assets_preserved': True}
