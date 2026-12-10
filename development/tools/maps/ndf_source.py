"""Decode game-owned CNDF source saves; no Toolkit executable inspection."""
import struct
import sys
from pathlib import Path
import zlib


def lz4_block(data):
    result=bytearray();pos=0
    def length(value):
        nonlocal pos
        if value==15:
            while True:
                extra=data[pos];pos+=1;value+=extra
                if extra!=255:break
        return value
    while pos<len(data):
        token=data[pos];pos+=1
        size=length(token>>4)
        result.extend(data[pos:pos+size]);pos+=size
        if pos==len(data):break
        offset=struct.unpack_from('<H',data,pos)[0];pos+=2
        if not 0<offset<=len(result):raise ValueError('Invalid LZ4 match')
        size=length(token&15)+4
        for _ in range(size):result.append(result[-offset])
    return bytes(result)


def unpack(data):
    if data[:12]!=b'EUG0\x01\0\0\0CNDF':raise ValueError('Not a CNDF source')
    mode=struct.unpack_from('<I',data,12)[0]
    if mode==0:return data
    if mode==1:body=lz4_block(data[44:])
    elif mode==2:
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'build/shoreline-lab/python-deps'))
        import zstandard
        body=zstandard.ZstdDecompressor().decompress(data[44:])
    elif mode in [3,128]:body=zlib.decompress(data[44:])
    else:raise ValueError(f'Unknown CNDF compression {mode}')
    result=bytearray(data[:40]+body)
    if len(body)!=struct.unpack_from('<I',data,40)[0]:raise ValueError('CNDF length mismatch')
    if len(result)!=struct.unpack_from('<Q',result,32)[0]:raise ValueError('CNDF declared size mismatch')
    struct.pack_into('<I',result,12,0)
    return bytes(result)


class Builder:
    """Emit a new CNDF object graph using an existing game's property schema."""
    def __init__(self,template):
        self.template=template
        self.classes=list(template.classes)
        self.properties=list(template.properties)
        self.strings=list(template.strings)
        self.objects=[]
        self.props={(self.classes[owner],name):i for i,(name,owner) in enumerate(template.properties)}

    def ensure_class(self,cls,names):
        if cls not in self.classes:self.classes.append(cls)
        owner=self.classes.index(cls)
        for name in names:
            if (cls,name) not in self.props:
                self.props[(cls,name)]=len(self.properties)
                self.properties.append((name,owner))

    def string(self,text,kind=7):
        if text not in self.strings:self.strings.append(text)
        return (kind,self.strings.index(text))

    def ref(self,index,cls):return (9,(index,self.classes.index(cls)))

    def encode(self,value):
        kind,v=value
        out=struct.pack('<I',kind)
        formats={0:'?',1:'B',2:'i',3:'I',4:'Q',5:'f',6:'d',11:'3f',14:'3i',26:'16s',29:'8s',31:'2i',33:'2f'}
        if kind in formats:
            if kind in [26,29] and isinstance(v,str):v=bytes.fromhex(v)
            return out+struct.pack('<'+formats[kind],*(v if isinstance(v,list) else [v]))
        if kind in [7,28]:return out+struct.pack('<I',v)
        if kind==9:
            if isinstance(v,dict) and 'import' in v:return out+struct.pack('<II',0xaaaaaaaa,v['import'])
            return out+struct.pack('<III',0xbbbbbbbb,*v)
        if kind==17:return out+struct.pack('<I',len(v))+b''.join(self.encode(x) for x in v)
        if kind==34:return out+b''.join(self.encode(x) for x in v)
        raise ValueError(f'Unsupported emitter type {kind}')

    def add(self,cls,fields):
        def prop(name):
            if (cls,name) in self.props:return self.props[(cls,name)]
            matches=[i for (_,n),i in self.props.items() if n==name]
            if len(matches)!=1:raise ValueError(f'Ambiguous inherited property {cls}.{name}')
            return matches[0]
        result=struct.pack('<I',self.classes.index(cls))
        result+=b''.join(struct.pack('<I',prop(name))+self.encode(value) for name,value in fields.items())
        self.objects.append(result)
        return len(self.objects)-1

    def emit(self):
        def old(name):
            offset,size=self.template.sections[name]
            return self.template.data[offset:offset+size]
        sections={name:old(name) for name in self.template.sections}
        sections['OBJE']=b''.join(o+b'\xab'*4 for o in self.objects)
        sections['CLAS']=b''.join(struct.pack('<I',len(s.encode('latin1')))+s.encode('latin1') for s in self.classes)
        sections['PROP']=b''.join(struct.pack('<I',len(s.encode('latin1')))+s.encode('latin1')+struct.pack('<I',owner) for s,owner in self.properties)
        sections['STRG']=b''.join(struct.pack('<I',len(s.encode('latin1')))+s.encode('latin1') for s in self.strings)
        sections['TOPO']=b''.join(struct.pack('<I',i) for i in getattr(self,'topos',[0]))
        chunk=bytearray(sections['CHNK']);struct.pack_into('<I',chunk,4,len(self.objects));sections['CHNK']=chunk
        header=bytearray(self.template.data[:40]);struct.pack_into('<I',header,12,0)
        toc=[]
        for name,data in sections.items():
            toc.append((name,len(header),len(data)));header.extend(data)
        struct.pack_into('<Q',header,16,len(header))
        header.extend(b'TOC0'+struct.pack('<I',len(toc)))
        for name,offset,size in toc:header.extend(struct.pack('<8sQQ',name.encode(),offset,size))
        struct.pack_into('<Q',header,32,len(header))
        return bytes(header)
