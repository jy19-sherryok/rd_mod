import sys, struct
from pathlib import Path
sys.path[:0]=['development/tools/controller']
from formats import Edat
a=Edat(Path('development/build/modeling/ztq15/deploy/commoninterface-original.ppk'))
print('index',a.index,'size',a.index_size,'start',a.start,'align',a.align)
def walk(pos,end,depth=0,prefix=''):
    while pos<end:
        head,span=struct.unpack_from('<II',a.data,pos)
        stop=pos+span if span else end
        if head:
            name=a.data[pos+8:pos+head].split(b'\0')[0].decode('latin1')
            if depth<=2 or 'otan' in prefix+name: print('  '*depth,'DIR',repr(prefix+name),'pos',pos,'head',head,'span',span)
            if 'otan' in name or 'pact' in name:
                # print children
                cp=pos+head
                while cp<stop:
                    h2,s2=struct.unpack_from('<II',a.data,cp)
                    if h2==0:
                        nm=a.data[cp+40:cp+40+60].split(b'\0')[0]
                        print('  '*(depth+1),'LEAF',nm[:50], 'pos',cp,'span',s2)
                        cp=cp+(s2 or (stop-cp))
                    else:
                        nm=a.data[cp+8:cp+h2].split(b'\0')[0]
                        print('  '*(depth+1),'SUB',nm[:50],'span',s2)
                        cp=cp+(s2 or (stop-cp))
            walk(pos+head,stop,depth+1,prefix+name+'\\')
        pos=stop
walk(a.index,a.index+a.index_size)
