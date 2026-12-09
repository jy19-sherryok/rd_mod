from pathlib import Path
from collections import Counter
import sys
from io_scene_fbx import parse_fbx
p=Path(sys.argv[-1]); root,version=parse_fbx.parse(str(p)); objs=next(e for e in root.elems if e.id==b'Objects')
print(Counter(e.id.decode() for e in objs.elems)); print([e.props[1].split(b'\0\1')[0].decode() for e in objs.elems if e.id in {b'Material',b'Texture'}])
