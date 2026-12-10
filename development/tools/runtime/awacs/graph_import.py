"""Transplant one Toolkit unit graph without replacing the installed mod graph."""
import struct
from fpv.build_data import Editor,unpack_ndf,pack_ndf,replace_sections

def import_unit(destination, source, name):
    target=Editor(destination);src=Editor(source);d=target.db;s=src.db
    # Both are overlays of the same retail archive; imported links retain their
    # names/order. Refuse any change of the underlying schema or import table.
    for key in ('CLAS','PROP','IMPR'):
        if key not in src.sections:continue
        a,n=target.sections[key];b,m=src.sections[key]
        assert target.raw[a:a+n]==src.raw[b:b+m],f'Incompatible {key}'
    uid=next(i for i in range(len(s.o)) if s.cls(i)=='TUniteAuSolDescriptor' and s.read(i).get('ClassNameForDebug')==name)
    mapping={};guid_to_id={}
    for i in range(len(d.o)):
        if d.cls(i) not in ('TUniteAuSolDescriptor','TUniteDescriptor','TAmmunition'):continue
        guid=d.read(i).get('DescriptorId')
        if guid:guid_to_id[(d.cls(i),guid)]=i
    widths={0:1,1:1,2:4,3:4,4:8,5:4,6:8,11:12,12:16,13:4,14:12,24:2,25:2,26:16,29:8,33:8}
    def node(oid):
        if oid in mapping:return mapping[oid]
        # The first 126019 object identities are the unchanged retail layout.
        # Their installed values win, preserving FPV and other existing edits.
        if oid<126019:
            assert s.cls(oid)==d.cls(oid);return oid
        row=s.read(oid)
        existing=guid_to_id.get((s.cls(oid),row.get('DescriptorId')))
        if existing is not None:mapping[oid]=existing;return existing
        new=len(target.objects);mapping[oid]=new;target.objects.append(b'')
        if oid in src.original_topo:target.topo.append(new)
        raw=s.o[oid];pos=4;out=bytearray(raw[:4])
        def value():
            nonlocal pos
            tag=struct.unpack_from('<I',raw,pos)[0];pos+=4;encoded=struct.pack('<I',tag)
            if tag in widths:
                n=widths[tag];encoded+=raw[pos:pos+n];pos+=n
            elif tag in (7,28):
                index=struct.unpack_from('<I',raw,pos)[0];pos+=4
                encoded+=struct.pack('<I',target.string_id(s.s[index]))
            elif tag==8:
                n=struct.unpack_from('<I',raw,pos)[0];encoded+=raw[pos:pos+4+n];pos+=4+n
            elif tag==9:
                mark,index=struct.unpack_from('<II',raw,pos);pos+=8
                if mark==0xbbbbbbbb:
                    cls=struct.unpack_from('<I',raw,pos)[0];pos+=4
                    encoded+=struct.pack('<III',mark,node(index),cls)
                else:
                    assert mark==0xaaaaaaaa;encoded+=struct.pack('<II',mark,index)
            elif tag in (17,18):
                n=struct.unpack_from('<I',raw,pos)[0];pos+=4;encoded+=struct.pack('<I',n)
                for _ in range(n):
                    encoded+=value()
                    if tag==18:encoded+=value()
            elif tag==34:encoded+=value()+value()
            else:raise ValueError((s.cls(oid),oid,tag))
            return encoded
        while pos<len(raw):
            out+=raw[pos:pos+4];pos+=4;out+=value()
        target.objects[new]=bytes(out)
        return new
    result=node(uid)
    packed,verified=target.finish()
    assert verified.read(result)['ClassNameForDebug']==name
    return packed,result,mapping
