"""Compose the two native alternative-1 event graphs, starting from UB's turn loop."""
import struct
import zlib

import business as ub
import korea_events as ke
from day0_build import entry

# This donor line and the acknowledgement belong to the UB-local dialog dictionary.
LINE = 895626759508906641
BUTTON = 467816224556812988


def build(member,p):
    retail = zlib.decompress(member[28:])
    code,constants,names = ke.unpack(retail)[4:7]
    source = ub.launch_script(member)
    raw = zlib.decompress(source[28:])
    main = ke.unpack(raw)[4]
    assert len(main)==646 and main[489:507]==code[25254:25272]
    groups = {g["id"]:g for g in p["groups"]}
    extra = []
    def op(kind,num):
        return struct.pack("<BH",kind,num)
    def text(value):
        data = value.encode("ascii")
        extra.append(b"s"+ub.integer(len(data))+data)
        return op(100,len(constants)+len(extra)-1)
    def actions(seq,items,out):
        header = code[25254:25272] if seq else code[25191:25209]
        return header+b"".join(op(101,x) for x in items)+op(103,len(items))+op(131,512)+op(90,out)
    slots = iter(i for i,k in enumerate(names) if k.startswith(b"IR_") and 184<=i<410 and i not in (281,282))
    opening, locked = [], []
    # Keep the native single-line acknowledgement, dropping donor-specific portraits.
    definitions = code[5850:5871]+code[13053:13122]+op(100,719)+code[13125:13128]+op(100,719)+code[13131:13143]
    for offer in p["shop"]:
        slot = next(slots)
        pawn = entry(groups[offer["group"]])
        definitions += code[5904:5928]+text(pawn)+op(131,512)+op(90,slot)
        (opening if offer["state"]=="open" else locked).append(slot)
    watch, = {event["watch"] for event in p["events"] if event["action"]=="unlock"}
    cond,wait,unlock,when,initial = [next(slots) for _ in range(5)]
    definitions += code[9465:9477]+text(entry(groups[watch]))+op(131,256)+op(90,cond)
    definitions += code[13872:13884]+op(101,cond)+op(131,256)+op(90,wait)
    definitions += actions(False,locked,unlock)+actions(True,[wait,unlock],when)
    definitions += actions(False,opening,initial)
    definitions += actions(False,[663,when],755)
    alert = [434] if any(e["action"]=="message" for e in p["events"]) else []
    definitions += actions(True,[417,initial,*alert,755],756)
    result = main[:489]+definitions+main[522:]
    tail = raw[22+len(main):]
    assert tail[:5]==b"("+ub.integer(len(constants))
    at = tail.index(b"("+ub.integer(len(names))+b"s"+ub.integer(len(names[0]))+names[0])
    updated = (raw[:18]+ub.integer(len(result))+result+b"("+ub.integer(len(constants)+len(extra))
               +tail[5:at]+b"".join(extra)+tail[at:])
    packed = source[:8]+struct.pack(">I",len(updated))+source[12:28]+zlib.compress(updated,9)
    graph = ke.descriptors(packed)
    assert graph["ER_537"]["EffetMap"]=="IR_536"
    assert graph["IR_2"]["Line"]==LINE and graph["IR_227"]["Button1Text"]==BUTTON
    assert graph[names[cond].decode()]["Pawn"]==entry(groups[watch])
    for slot,state in ((initial,"open"),(unlock,"locked")):
        events = graph[names[slot].decode()]["SubActions"]
        assert [graph[k]["BattleGroupName"] for k in events]==[
            entry(groups[o["group"]]) for o in p["shop"] if o["state"]==state]
    return packed
