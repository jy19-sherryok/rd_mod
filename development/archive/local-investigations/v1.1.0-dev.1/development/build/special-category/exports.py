import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'development/tools/runtime'))
from fpv.build_data import *
from fpv.deploy import ACTIVE
from reader import names
e=Editor(Edat(ACTIVE/'131544/NDF_Win.dat').get(MEMBER))
strings=names(e.raw[e.sections['TRAN'][0]:sum(e.sections['TRAN'])]);tree=e.raw[e.sections['EXPR'][0]:sum(e.sections['EXPR'])]
def visit(offset,prefix):
 token,oid,count=struct.unpack_from('<III',tree,offset);path=prefix+[strings[token]]
 if oid in [18889,18739,48594,47887,126387,126643,126813]:print(oid,path)
 for rel in struct.unpack_from('<'+'I'*count,tree,offset+12):visit(offset+12+rel,path)
visit(0,[])
