"""Original 42 x 26 alpha masks for the game's identified company labels."""
import struct
import zlib
from PIL import Image, ImageDraw, ImageFont

# Vector coordinates are measured in final pixels, with the origin at the top left.
S = 8
SIZE = (42, 26)


class Mask:
    def __init__(self):
        self.im = Image.new('L', tuple(v*S for v in SIZE))
        self.d = ImageDraw.Draw(self.im)

    def poly(self, *xy, fill=255):
        self.d.polygon([round(v*S) for v in xy], fill)

    def oval(self, *xy, fill=255):
        self.d.ellipse([round(v*S) for v in xy], fill)

    def line(self, *xy, width=1.4, fill=255):
        self.d.line([round(v*S) for v in xy], fill, width=round(width*S), joint='curve')

    def rect(self, *xy, r=0, fill=255):
        self.d.rounded_rectangle([round(v*S) for v in xy], round(r*S), fill)

    def text(self, x, y, label, h=9):
        font = ImageFont.truetype('arialbd.ttf', round(h*1.38*S))
        box = font.getbbox(label)
        self.d.text((round(x*S-(box[0]+box[2])/2), round(y*S-(box[1]+box[3])/2)),
                    label, 255, font)

    def finish(self):
        return self.im.resize(SIZE, Image.Resampling.LANCZOS).point(
            lambda a: 0 if a < 12 else 255 if a > 245 else a)


def rts(key):
    m = Mask()
    p, o, l, r = m.poly, m.oval, m.line, m.rect
    if key == 'fpv':
        # Front view, paired propellers, camera gimbal and landing legs.
        for x in (10, 32):
            o(x-6.5,6.4,x+6.5,8.2)
            r(x-.8,5.9,x+.8,10)
            r(x-1.8,9,x+1.8,14,r=1.5)
        p(8,10.4,15,10.4,21,8.3,27,10.4,34,10.4,33,12.7,25,14,17,14,9,12.7)
        l(14,20,15,16,17,13,width=1.6)
        l(28,20,27,16,25,13,width=1.6)
        o(17.8,12,24.2,18)
        o(19.7,14,22.3,16.5,fill=0)
    elif key == 'pilot':
        for x in (10,32):
            l(x,10,x,5,width=1.8)
            o(x-1.4,3.4,x+1.4,6.6)
        r(5,11,37,17,r=2)
        r(17.5,6.3,24.5,10,r=1.4)
        r(7,8,35,21,r=4)
        r(9,10,33,19,r=2.8,fill=0)
        p(16,20,19.6,15,22.4,15,26,20)
        l(10.7,16.8,10.7,13,12,11.8,18.5,11.8,20,13,22,13,23.5,11.8,30,11.8,31.2,13,31.2,16.8,width=1)
        p(18,22,20.5,17.3,21.5,17.3,24,22,fill=0)
    elif key == 'uas':
        p(4,14,7,11,10,10,28,10,33,11,36,8,39,8,35,13,32,14,30,17,29,17,29,14,8,16)
        p(28,10,27,4,29,4,32,10)
        p(15,10,9,6,11,6,21,10,22,14,38,21,35,21,16,15)
        l(3,14,8,14,width=1)
        o(8,13,11.5,17.6)
        l(33,11,33,16,width=1)
    elif key in ('aew','cargo','tanker'):
        p(3,14,7,11,11,10.5,28,11,33,10,35,6,38,6,37,12,30,14,24,15,7,15.6,4,15)
        p(14,11,27,6.5,29,6.5,21,12,32,20,29,20,14,15)
        l(31,11,39,9.5,width=1.4)
        r(19,15.7,24,18,r=.9)
        if key == 'aew':
            r(19,6,21,11)
            o(12,4,28,7.8)
        elif key == 'tanker':
            l(31,13,37,18,39,18,width=1.4)
        else:
            r(25,17.5,29,20,r=.9)
            r(17,8,21,10,r=1)
            p(7,12,10,11.5,10,12.8,6,13,fill=0)
    elif key == 'jam':
        p(3,14,10,11,14,9,17,9,20,10.5,26,10,29,5,31,5,30,11,32,14,23,14,28,20,24,20,14,15,7,15)
        p(14,11,24,5,27,5,23,11)
        for x in (31,35):
            l(x,7,x+2.1,10,x+2.1,14,x,17,width=1.55)
        r(22,17,30,18.6,r=.7)
    elif key == 'bm':
        p(5,17,23,7,31,5,25,10,9,20)
        p(6,16,5,12,12,14,14,20,11,20,9,18)
        l(19,20,30,14,34,14,width=1.5)
        r(26,15,38,18)
        p(32,16,32,11,36,11,38,15,38,17)
        r(33.3,12,35.5,13.4,fill=0)
        for x in (19,23,28,34):
            o(x-1.8,17,x+1.8,21)
    elif key == 'cm':
        p(3,13,9,11,32,11,35,7,38,7,36,12,38,17,35,17,32,14,10,14)
        p(15,11,24,5,27,5,22,11,22,14,27,20,24,20,15,14)
        r(23,13,30,15.7,r=1)
    elif key in ('dd','lpd','agi','usv','lc'):
        p(3,14,14,14,17,15,39,15,37,19,8,19)
        if key == 'dd':
            p(11,15,14,9,20,9,22,13,25,13,26,10,28,10,29,13,33,13,34,16)
            p(15,10,17,4,18,4,20,10)
            l(14,7,21,7,width=1)
            r(7,12,10,15)
            l(4,11,9,13,width=1)
            r(14,10,17,11,fill=0)
        elif key == 'lpd':
            r(7,12,39,17)
            r(11,8,22,14)
            l(15,8,15,4,16,4,16,8)
            r(12,9,19,10.2,fill=0)
            l(27,10,31,10,33,12)
            l(25,8,33,8,width=1)
            l(29,8,29,11,width=1)
            r(35,15,39,17,fill=0)
        elif key == 'agi':
            r(8,12,35,16)
            for x in (12,29):
                o(x-3.6,5,x+3.6,12.8)
            l(20,14,20,4)
            l(17,7,23,7)
            o(18,10,22,14)
        elif key == 'usv':
            p(11,15,16,11,25,11,29,16)
            r(18,8,23,12)
            l(21,10,21,6)
            for x in (26,30):
                l(x,5,x+1.5,7,x,9,width=1.25)
            l(4,20.8,14,20.8,17,19.6,21,21,24,20,37,20,width=1)
        else:
            r(8,11,16,16)
            r(11,8,15,12)
            r(32,10,36,16)
            l(37,15,39,8,width=2)
    elif key in ('advanced','next','fsv'):
        p(4,15,9,12,32,12,38,15,36,17,7,17)
        if key == 'fsv':
            r(16,8,25,13,r=1.5)
            l(5,8,18,10)
            for x in (10,17,25,32):
                o(x-2.6,15.5,x+2.6,20.7)
        else:
            r(7,15,36,21,r=3)
            r(9,17,34,19,r=1,fill=0)
            for x in range(11,34,4):
                o(x-1.2,16.5,x+1.2,19.4)
            if key == 'advanced':
                p(12,12,17,7,29,7,33,10,31,13)
                r(21,5,26,8)
                l(3,8,19,10,width=1.9)
            else:
                p(10,12,18,9,30,9,35,13)
                r(19,7,25,10)
                l(3,7,21,10,width=1.8)
                l(22,6,30,6,30,8,width=1.5)
                l(32,10,34,4,width=1)
    elif key == 'ugv':
        r(6,13,36,21,r=4)
        r(8,15,34,19,r=2,fill=0)
        for x in range(10,34,5):
            o(x-1.45,15.5,x+1.45,18.5)
        p(5,14,9,10,29,10,35,14)
        r(14,7,24,12,r=1)
        r(4,7,18,8.6)
        r(18,5,23,8)
        l(29,11,31,4,width=1)
    else:
        raise KeyError(key)
    m.d.rectangle((S,S,41*S-1,25*S-1),outline=255,width=S)
    return m.finish()


# APP-06 E main icons. The engine supplies affiliation tint at runtime.
AIR = {'AEW','C','J','EA','K','R','P','A','B','F','F/B','SEAD','ASUW','UAV','VT','UCAV'}
SEA = {'CG','DD','FF','FS','LPD','LS','LC','AGI','USV'}


def nato(key):
    m = Mask()
    if key in AIR:
        m.d.arc((9*S,2*S,33*S,32*S),180,360,fill=255,width=12)
        for x in (9.75,32.25):
            m.line(x,17,x,24,width=1.5)
    elif key in SEA:
        m.d.ellipse((9*S,S,33*S-1,25*S-1),outline=255,width=12)
    else:
        m.d.rectangle((4*S,2*S,38*S-1,24*S-1),outline=255,width=12)
    y = 15 if key in AIR else 13
    if key in ('UAV','USV','UGV','pilot','UCAV','VT'):
        m.poly(14,y-3,21,y+.3,28,y-3,28,y-1,21,y+3,14,y-1)
        if key == 'VT':
            m.poly(15,16,21,18,27,16,27,21,21,19.5,15,21)
        elif key == 'UCAV':
            m.text(21,9,'A',4.5)
        elif key == 'UGV':
            m.text(21,7,'R',4)
    elif key in ('BM','CM','SSM'):
        m.line(12,19,12,10,13,8,15,7,17,8,18,10,18,19,12,19,width=1.35)
        m.line(15,7,15,19,width=1.3)
        m.text(27,13,key,5.7 if key=='SSM' else 6.5)
    elif key == 'armor':
        m.d.rounded_rectangle((10*S,8*S,32*S,18*S),5*S,outline=255,width=13)
    elif key == 'infAT':
        m.line(5,3,37,23,5,23,37,3,width=1.2)
        m.line(5,23,21,3,37,23,width=1.35)
    elif key == 'EW':
        m.text(21,13,'EW',8)
    else:
        m.text(21,y,key,{1:10,2:7.5,3:5.6,4:4.6}.get(len(key),6))
    return m.finish()


def encode(mask):
    # Premultiplied white A8R8G8B8_LIN with a transparent one-pixel guard band.
    pixels = Image.merge('RGBA', [mask]*4).tobytes()
    z = zlib.compressobj(9)
    stream = b'ZIPO' + struct.pack('<I', len(pixels)) + z.compress(pixels) + z.flush(zlib.Z_SYNC_FLUSH)
    header = struct.pack('<6I2H12s16sII', 2, 1, *SIZE, *SIZE, 1, 12, b'A8R8G8B8_LIN',
                         bytes.fromhex('3f25f3c6f935dc99dc96b1f01b9de7e4'), 64, len(stream))
    return header+stream+bytes(-len(stream)%4)
