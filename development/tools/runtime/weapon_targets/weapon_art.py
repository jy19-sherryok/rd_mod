"""Author small white-on-black interface sprites in the 132 x 50 retail grid."""

from math import sin, cos, pi
from PIL import Image, ImageDraw

# Body half-width, nose contour, fin stations (root, tip, chord end, root end,
# height from centre), panel breaks. Coordinates are pixels, not physical units.
MISSILES = {
    "PL-10": (
        3.7,
        [(106, 3.7), (116, 3), (121, 2), (123, 0)],
        [(6, 4, 16, 27, 14), (28, 28, 35, 83, 7)],
        (18, 91, 113),
    ),
    "PL-15": (
        3.4,
        [(104, 3.4), (118, 1.9), (128, 0)],
        [(5, 4, 11, 18, 10), (49, 51, 58, 68, 9)],
        (21, 77, 104),
    ),
    "PL-17": (
        2.8,
        [(105, 2.8), (119, 1.5), (129, 0)],
        [(5, 4, 11, 18, 8)],
        (23, 54, 96, 106),
    ),
    "TY-90": (
        4,
        [(108, 4), (115, 3), (118, 1)],
        [(14, 11, 22, 34, 12), (84, 91, 95, 101, 10)],
        (20, 52, 82, 106),
    ),
    "AKD-10": (
        6,
        [(108, 6), (116, 4.8), (121, 2.5), (122, 0)],
        [(11, 9, 22, 32, 16), (76, 79, 86, 92, 11)],
        (34, 73, 97, 110),
    ),
    "CM-502KG": (
        5.3,
        [(108, 5.3), (118, 4), (123, 1.5)],
        [(10, 8, 18, 27, 13), (42, 46, 50, 77, 10)],
        (29, 43, 80, 104),
    ),
    "AKD-20": (
        5.8,
        [(100, 5.8), (111, 5), (120, 3.2), (128, 0)],
        [(6, 5, 13, 25, 15), (48, 50, 56, 63, 19)],
        (25, 75, 99),
    ),
    "YJ-83K": (
        4.8,
        [(105, 4.8), (114, 4), (122, 2.4), (128, 0)],
        [(7, 6, 16, 25, 13), (46, 47, 54, 70, 18)],
        (28, 74, 99),
    ),
    "YJ-91": (
        4.5,
        [(92, 4.5), (103, 3.8), (128, 0)],
        [(5, 5, 14, 22, 14), (39, 40, 47, 63, 15)],
        (23, 67, 89),
    ),
    "HJ-73": (
        8,
        [(88, 8), (93, 6), (99, 3), (102, 2), (117, 2), (119, 0)],
        [(19, 17, 30, 51, 20)],
        (22, 55, 81, 94),
    ),
    "HJ-8B": (
        7.5,
        [(101, 7.5), (108, 6), (115, 2), (117, 0)],
        [(12, 9, 20, 37, 18), (43, 45, 49, 57, 11)],
        (38, 63, 87, 99),
    ),
    "HJ-9": (
        6,
        [(100, 6), (109, 4), (113, 1.5), (122, 1.5)],
        [(11, 10, 23, 33, 14), (73, 78, 81, 89, 12)],
        (35, 52, 71, 94),
    ),
    "HJ-10": (
        5,
        [(109, 5), (118, 4), (124, 1)],
        [(9, 8, 15, 30, 12), (44, 55, 61, 73, 17)],
        (33, 80, 94, 111),
    ),
    "CJ-100": (5.5, [(93,5.5),(108,4.8),(121,1.5),(127,0)],
               [(9,6,14,24,13),(56,42,48,74,18)], (21,36,79,104)),
    "CJ-1000": (6, [(97,6),(108,5.5),(117,3.4),(125,0)],
                [(10,8,14,26,13),(71,53,61,86,17)], (31,58,91,110)),
    "HQ-9": (5, [(103,5),(113,3.5),(126,0)], [(9,6,13,26,13)], (18,39,86,100)),
    "HQ-9B": (5, [(102,5),(115,3.1),(127,0)], [(10,8,13,24,12)], (15,29,37,84,105)),
    "HQ-12": (5.4, [(94,5.4),(115,3.8),(125,0)],
              [(10,7,15,31,15),(53,46,58,77,18)], (30,66,99)),
    "HQ-17": (6.4, [(89,6.4),(105,5),(122,1.4),(125,0)],
              [(10,6,14,25,14),(88,91,99,106,11)], (18,52,85,104)),
    "S-300PMU2": (5.7, [(91,5.7),(109,4.1),(124,0)], [(12,7,15,25,14)], (20,38,83,94)),
    "S-400": (5.2, [(95,5.2),(117,2.1),(126,0)], [(12,6,14,27,13)], (24,31,71,98)),
    "625E AA": (
        4,
        [(100, 4), (112, 3.4), (125, 0)],
        [(8, 6, 15, 23, 12), (78, 83, 89, 97, 10)],
        (25, 65, 102),
    ),
    "LGB": (
        7,
        [(36, 5), (56, 7), (82, 7), (96, 5), (108, 2.5), (119, 2.5)],
        [(11, 6, 22, 32, 17), (102, 103, 110, 113, 11)],
        (29, 51, 91, 110),
    ),
    "CLU": (
        9,
        [(99, 9), (112, 7), (119, 4), (122, 0)],
        [(9, 8, 24, 34, 14)],
        (29, 39, 88, 102),
    ),
    "FAB 500": (
        10,
        [(38, 6), (55, 10), (98, 10), (110, 8), (117, 5), (120, 0)],
        [(12, 10, 25, 43, 15)],
        (27, 52, 101),
    ),
}


# Compact side profiles. Variants sharing a round use one binding in weapon_icons.
MISSILES.update({
    "HJ-8": (7, [(92,7),(114,6),(125,3),(126,0)], [(8,12,17,27,19),(67,72,78,90,13)], (21,43,91,114)),
    "HQ-6A": (5, [(93,5),(115,3),(126,0)], [(6,11,17,23,14),(46,61,70,91,19)], (25,44,87)),
    "HQ-7B": (6, [(98,6),(117,4),(126,0)], [(7,14,19,31,16),(89,96,100,108,11)], (25,38,84,115)),
    "HHQ-10": (4.3, [(110,4.3),(120,3.4),(124,2),(125,0)],
               [(7,5,17,28,15),(88,88,94,104,10)], (15,32,77,107,118)),
    "HQ-11": (5, [(91,5),(105,4),(126,0)], [(5,10,17,24,13),(73,82,84,90,9)], (22,39,68,92)),
    "HQ-16A": (5.8, [(94,5.8),(109,4),(126,0)], [(7,11,19,25,16),(40,58,75,84,12)], (24,38,85,103)),
    "HQ-16B": (5.5, [(95,5.5),(113,3.6),(127,0)], [(6,10,17,22,15),(41,54,74,82,11)], (23,36,86,105)),
    "HQ-16FE": (5.1, [(90,5.1),(112,3.3),(127,0)], [(6,9,16,21,14),(52,64,80,86,10)], (21,38,87,102)),
    "QW-2": (4.5, [(108,4.5),(123,3.8),(126,0)], [(7,10,17,23,13),(91,95,101,104,10)], (20,28,84,115)),
    "R-27R1": (5.3, [(66,5.3),(69,4),(107,4),(127,0)], [(6,12,23,30,19),(60,55,75,68,20),(96,99,102,104,8)], (29,46,84,108)),
    "R-73M1": (4.8, [(104,4.8),(122,4),(126,0)], [(6,10,22,31,17),(81,87,91,95,13),(100,104,106,110,9)], (31,53,70,109)),
    "YJ-7": (7, [(92,7),(111,6),(125,2),(127,0)], [(6,12,18,28,14),(40,54,63,79,21)], (24,40,80,104)),
    "DF-17": (6, [(71,6),(75,4),(89,6),(102,5),(128,0)], [(5,7,12,18,12),(76,78,85,120,16)], (19,52,68,76)),
})


def draw(key):
    from weapon_targets import wujing
    if key == wujing.SHIELD:
        with Image.open(wujing.ART / "shield.png") as sprite:
            assert sprite.mode == "L" and sprite.size == (132, 50)
            return sprite.copy()
    s = 6
    img = Image.new("L", (132 * s, 50 * s))
    g = ImageDraw.Draw(img)

    def xy(a):
        return tuple(round(v * s) for v in a)

    def rect(x, y, x2, y2, c=255):
        g.rectangle(xy((x, y, x2, y2)), fill=c)

    def poly(*a, c=255):
        g.polygon(xy(a), fill=c)

    def line(*a, w=1.15, c=0):
        g.line(xy(a), fill=c, width=round(w * s), joint="curve")

    def oval(x, y, r, h=None, c=255):
        h = r if h is None else h
        g.ellipse(xy((x - r, y - h, x + r, y + h)), fill=c)

    def scope(x, y, length=25):
        rect(x, y - 2, x + length, y + 2)
        rect(x, y - 2.7, x + 5, y + 2.7)
        poly(
            x + length - 9,
            y - 2,
            x + length - 6,
            y - 3.4,
            x + length,
            y - 3.4,
            x + length,
            y + 3.4,
            x + length - 6,
            y + 3.4,
            x + length - 9,
            y + 2,
        )
        rect(x + 9, y - 4, x + 13, y)
        rect(x + 6, y + 2, x + 16, y + 6)
        line(x + 5, y - 3, x + 5, y + 2)
        line(x + length - 5, y - 4, x + length - 5, y + 4)

    def handle(x, y, h=12):
        poly(x, y, x + 7, y, x + 3, y + h, x - 4, y + h - 1)
        line(x + 4, y + 5, x + 12, y + 5, x + 14, y, w=1.7, c=255)

    def bipod(x, y=23):
        for end in (x - 6, x + 5):
            line(x, y, end, 43, end + 2, 43, w=1.9, c=255)

    def vents(x, y, n=5):
        for i in range(n):
            rect(x + 4 * i, y, x + 4 * i + 2.3, y + 1.4, 0)

    def brake(x, y, w=13, h=3):
        rect(x, y - h, x + w, y + h)
        for i in (3, 7):
            rect(x + i, y - h + 1, x + i + 1.7, y + h - 1, 0)

    def stock(x, y, length=29):
        poly(
            x,
            y - 4,
            x + length * 0.64,
            y - 4,
            x + length * 0.78,
            y - 2,
            x + length,
            y - 2,
            x + length,
            y + 3,
            x + length * 0.64,
            y + 3,
            x + 4,
            y + 11,
            x,
            y + 11,
        )
        line(x + 3, y - 4, x + 3, y + 11)
        line(x + 9, y + 2, x + 17, y + 2)

    def machine(x, y):
        poly(
            x,
            y - 5,
            x + 26,
            y - 5,
            x + 29,
            y - 2,
            x + 34,
            y - 2,
            x + 34,
            y + 4,
            x,
            y + 4,
        )
        rect(x + 2, y - 7, x + 24, y - 5)
        line(x + 1, y - 3, x + 27, y - 3)
        rect(x + 17, y + 4, x + 32, y + 16)
        line(x + 17, y + 6, x + 32, y + 6)
        line(x + 15, y + 4, x + 15, y + 16)
        handle(x + 4, y + 4)

    from weapon_targets.strait_icons import FAMILIES, profile
    if key in FAMILIES:
        profile(key,rect,poly,line,oval,scope,handle,bipod,vents,brake,stock)
    elif key in MISSILES:
        r, nose, fins, seams = MISSILES[key]
        x0 = fins[0][0]
        if key in ("LGB", "FAB 500"):
            r = 3.5
        for sign in (-1, 1):

            def y(h):
                return 25 + sign * h

            poly(
                x0,
                25,
                x0,
                y(r),
                *[v for x, h in nose for v in (x, y(h))],
                nose[-1][0],
                25,
            )
            for a, b, c, d, h in fins:
                poly(a, y(2), b, y(h), c, y(h), d, y(2))
                line(a, y(r), d, y(r), w=0.95)
        rect(x0 - 1, 25 - r * 0.7, x0 + 1, 25 + r * 0.7)
        for x in seams:
            line(x, 25 - r, x, 25 + r)
        if key in ("YJ-83K", "AKD-20", "CJ-100", "CJ-1000"):
            poly(17, 28, 50, 28, 51, 34, 40, 34, 25, 32)
            line(18, 30, 50, 30)
        if key == "YJ-91":
            for y in (19, 31):
                poly(10, y - 1.8, 78, y - 1.8, 74, y + 1.8, 10, y + 1.8)
                line(10, y, 74, y)
        if key == "CM-502KG":
            rect(30, 20, 69, 23)
            line(34, 21, 69, 21)
            line(42, 26, 71, 26)
        if key == "HJ-73":
            rect(13, 21, 21, 29)
            line(19, 25, 49, 25, w=2)
            rect(113, 22, 118, 28)
        if key in ("LGB", "FAB 500"):
            rect(117, 22, 123, 28)
        if key == "PL-10":
            line(32, 25, 80, 25)
        if key == "PL-17":
            rect(17, 27, 89, 28.6)
    elif key in ("QBZ-191", "QBZ-192", "QBU-191", "QCQ-171"):
        short = key in ("QBZ-192", "QCQ-171")
        sub = key == "QCQ-171"
        x = 13 if short else 4
        a = x + 29
        b = a + 43 if sub else a + 49 if short else a + 60
        end = 115 if sub else 118 if short else 129 if key == "QBU-191" else 124
        stock(x, 21)
        rect(a, 15, b, 24)
        rect(a, 24, a + 27, 27)
        rect(a + 4, 13.7, b - 2, 15)
        rect(b, 19, end, 21.6)
        rect(end - 8, 18, end, 22.6)
        rect(b - 4, 11, b - 2, 16)
        rect(a + 4, 11, a + 8, 15)
        if sub:
            rect(b - 1, 16, end - 1, 24)
            line(b + 4, 16, b + 4, 24)
        elif key == "QBU-191":
            scope(a + 3, 8, 33)
            bipod(b - 4)
        else:
            rect(a + 10, 8, a + 23, 13)
            rect(a + 15, 12, a + 20, 15)
            line(a + 14, 8, a + 14, 12)
        handle(a + 4, 26)
        x = a + 19
        if sub:
            poly(x, 26, x + 6, 26, x + 8, 43, x + 2, 43)
        else:
            poly(x, 26, x + 8, 26, x + 10, 34, x + 16, 41, x + 9, 45, x + 3, 37)
        line(x, 28, x + 9, 28)
        line(a, 15, a, 24)
        line(a + 28, 15, a + 28, 24)
        line(a + 5, 18, a + 18, 18, w=1.5)
        line(a + 20, 22, b, 22)
        vents(a + 31, 17, int((b - a - 30) / 4))
    elif key == "QBZ-95":
        poly(
            4,
            18,
            23,
            16,
            39,
            19,
            89,
            19,
            91,
            26,
            80,
            27,
            77,
            31,
            62,
            30,
            55,
            26,
            23,
            26,
            8,
            33,
            4,
            33,
        )
        line(5, 18, 7, 33)
        line(45, 20, 48, 11, 75, 11, 79, 20, w=4, c=255)
        rect(40, 10, 49, 13)
        rect(90, 21, 126, 24)
        rect(117, 20, 127, 25)
        poly(98, 22, 102, 13, 105, 13, 105, 22)
        poly(26, 25, 35, 25, 37, 33, 43, 41, 35, 44, 29, 36)
        handle(57, 26, 15)
        line(58, 35, 68, 35, 73, 28, w=2, c=255)
        line(23, 21, 50, 21)
        line(61, 19, 61, 26)
        vents(67, 21)
    elif key == "QBU-202":
        stock(3, 23, 24)
        rect(6, 15, 22, 18)
        rect(26, 17, 80, 25)
        scope(29, 10, 34)
        handle(30, 25)
        rect(45, 25, 57, 35)
        rect(80, 20, 119, 23)
        brake(115, 21.5)
        bipod(76)
        line(26, 17, 26, 25)
        line(33, 20, 51, 20, w=1.8)
        line(53, 16, 53, 25)
        vents(58, 19)
    elif key == "Twin 7.62 mm":
        for y in (13, 27):
            rect(12, y, 53, y + 8)
            rect(47, y + 1, 86, y + 7)
            rect(86, y + 2, 122, y + 5)
            rect(118, y + 1, 128, y + 6)
            vents(57, y + 3, 5)
        rect(28, 18, 36, 33)
        rect(34, 32, 47, 44)
        rect(23, 43, 58, 46)
    elif key in ("QJB-201", "QJY-201", "GPMG", "7.62mm", "7.62mm GPMG", "7.62 mm Coax"):
        heavy = key in ("QJY-201", "GPMG", "7.62mm GPMG")
        door = key == "7.62mm"
        if door:
            line(12, 16, 12, 29, 17, 29, 17, 17, 24, 17, w=3, c=255)
        else:
            stock(4, 21, 24)
        x = 22 if door else 28
        machine(x, 21)
        b = 91 if heavy else 86
        rect(x + 33, 18, b, 24)
        rect(b, 19, 125 if heavy else 117, 21)
        rect(b + 3, 22, b + 10, 24)
        rect(b + 6, 16, b + 8, 23)
        rect(116 if heavy else 110, 18, 127 if heavy else 119, 22)
        vents(x + 37, 20, 6 if heavy else 5)
        if key.startswith("QJ"):
            scope(x + 3, 8, 24 if heavy else 19)
            bipod(b)
        else:
            rect(x + 2, 11, x + 5, 15)
            line(x + 23, 16, x + 26, 10, x + 35, 10, w=2, c=255)
        if heavy:
            line(x + 38, 23, b + 6, 23, w=1.2)
            rect(69, 25, 73, 34)
        if key == "7.62 mm Coax":
            rect(0, 0, 29, 49, 0)
            rect(20, 16, 33, 27)
            rect(15, 20, 24, 25)
            rect(30, 24, 69, 48, 0)
            rect(32, 23, 81, 26)
        if key == "7.62mm GPMG":
            rect(0, 0, 27, 49, 0)
            rect(14, 17, 31, 26)
            rect(9, 19, 16, 24)
            rect(8, 16, 11, 29)
        if door:
            poly(45, 36, 52, 36, 47, 44, 41, 44)
    elif key in ("QJZ-89", "QJC-89", "12.7 mm RWS"):
        rect(13, 14, 57, 24)
        rect(18, 12, 42, 14)
        rect(55, 16, 77, 22)
        rect(74, 17.5, 119, 20.5)
        brake(115, 19)
        line(7, 12, 7, 27, 11, 26, 11, 17, 14, 17, w=3, c=255)
        line(16, 16, 45, 16)
        line(48, 14, 48, 24)
        vents(56, 18)
        rect(26, 9, 29, 13)
        rect(75, 13, 77, 18)
        rect(23, 21, 37, 30)
        line(23, 22, 37, 22)
        if key == "QJZ-89":
            line(15, 40, 37, 29, 54, 26, 75, 40, w=3, c=255)
            line(52, 23, 53, 29, 48, 42, w=3, c=255)
        else:
            rect(42, 24, 55, 29)
            rect(45, 29, 51, 33)
            rect(37, 33, 59, 36)
            if key == "12.7 mm RWS":
                rect(18, 28, 39, 36)
                rect(20, 36, 61, 39)
    elif key in ("QLU-11", "QLZ-87B"):
        sniper = key == "QLU-11"
        stock(4, 22, 28)
        rect(30, 17, 76, 26)
        rect(76, 19, 117, 23)
        brake(115, 21, 13, 5)
        handle(35, 26)
        scope(34, 10, 30 if sniper else 19)
        if sniper:
            rect(69, 18, 90, 24)
            vents(70, 20)
            bipod(87)
        else:
            rect(36, 16, 67, 27)
            bipod(74)
            rect(90, 15, 93, 20)
        line(32, 19, 52, 19)
        line(64, 16, 64, 26)
        r = 8 if sniper else 11
        oval(58, 32, r + 1, c=0)
        oval(58, 32, r)
        oval(58, 32, r - 3, c=0)
        oval(58, 32, r - 4.4)
    elif key in ("AGL", "QLZ-04"):
        rect(23, 12, 78, 28)
        rect(27, 9, 61, 12)
        rect(76, 16, 119, 22)
        rect(108, 15, 120, 23)
        line(14, 14, 14, 30, 20, 30, 20, 16, 24, 16, w=3, c=255)
        rect(40, 7, 54, 10)
        rect(33, 19, 60, 34)
        line(22, 15, 66, 15)
        line(32, 18, 61, 18, 61, 34)
        line(32, 20, 32, 33)
        line(69, 12, 69, 28)
        vents(80, 18)
        if key == "AGL":
            rect(47, 35, 64, 39)
            rect(62, 27, 69, 39)
            rect(38, 39, 78, 42)
        else:
            rect(57, 28, 65, 32)
    elif key in ("PF-89", "PF-89A", "PF-98A", "HJ-12", "HN-6", "Type 69"):
        if key == "Type 69":
            poly(4, 18, 15, 22, 82, 22, 82, 28, 15, 28, 4, 32)
            rect(17, 20, 51, 30)
            rect(82, 23, 125, 27)
            poly(87, 24, 96, 17, 105, 17, 124, 24, 124, 26, 105, 33, 96, 33, 87, 26)
            line(96, 17, 96, 33)
            line(107, 17, 107, 33)
            handle(66, 28, 14)
            rect(71, 12, 73, 23)
            scope(44, 16, 20)
            line(17, 22, 51, 22)
        elif key == "HN-6":
            rect(7, 16, 114, 26)
            rect(5, 14, 10, 28)
            rect(111, 13, 116, 29)
            poly(117, 16, 128, 20, 128, 22, 117, 26)
            rect(51, 25, 90, 31)
            handle(67, 30)
            rect(88, 29, 96, 42)
            rect(80, 7, 91, 16)
            rect(68, 10, 83, 14)
            line(11, 16, 11, 26)
            line(109, 16, 109, 26)
            line(91, 37, 96, 37)
            line(35, 16, 35, 26)
            line(56, 26, 90, 26)
        elif key == "HJ-12":
            rect(16, 14, 115, 29)
            for x in (7, 105):
                rect(x, 8, x + 17, 35)
                line(x + 3, 8, x + 3, 35)
                line(x + 14, 8, x + 14, 35)
            rect(61, 22, 94, 38)
            rect(81, 18, 99, 35)
            rect(78, 6, 94, 14)
            line(59, 38, 59, 21, 79, 21, 79, 17, 100, 17, 100, 35, w=1.6)
            oval(89, 26, 7, c=0)
            oval(89, 26, 5)
            rect(64, 38, 70, 44)
            rect(85, 38, 91, 44)
            for x in (25, 39, 49, 103):
                line(x, 14, x, 29)
        elif key == "PF-98A":
            rect(8, 16, 123, 28)
            rect(5, 13, 12, 31)
            rect(119, 14, 125, 30)
            scope(66, 10, 28)
            rect(58, 23, 85, 32)
            handle(73, 31)
            line(13, 16, 13, 28)
            line(117, 16, 117, 28)
            line(55, 28, 55, 16)
            line(58, 32, 58, 22, 85, 22, 85, 32)
            line(41, 28, 41, 32, 53, 32, 53, 28, w=2, c=255)
            for x in (24, 26, 28, 30, 32, 34):
                line(x, 16, x, 28, w=0.8)
        else:
            rect(13, 17, 117, 28)
            rect(10, 14, 16, 31)
            rect(115, 14, 121, 31)
            rect(53, 16, 96, 29)
            rect(68, 10, 87, 15)
            rect(77, 8, 90, 17)
            handle(74, 28, 14)
            rect(87, 27, 94, 31)
            for x in (17, 51, 64, 97, 113):
                line(x, 16, x, 29)
            if key == "PF-89A":
                rect(26, 15, 33, 30)
                line(30, 15, 30, 30)
                line(73, 21, 92, 21)
    elif key in ("H/PJ-38 130mm", "H/PJ-87 100mm", "H/PJ-100 100mm", "H/PJ-26 76mm"):
        # One elevated tube per ship, with a stepped sleeve at the trunnion.
        # Keep the muzzle clear of the shield even at the native HUD scale.
        if key == "H/PJ-38 130mm":
            poly(6,32,14,12,38,9,53,11,64,25,61,37,14,37)
            line(6,32,46,28,53,11)
            line(46,28,53,37)
            line(14,12,22,30)
            rect(27,16,36,18,0)
            x, y, length, rise, width = 58, 24, 69, 15, 4.8
        elif key == "H/PJ-87 100mm":
            poly(8,36,8,23,17,12,44,12,61,18,70,29,67,37,12,37)
            rect(20,9,34,13)
            line(9,23,43,23,44,12)
            line(43,23,49,37)
            line(17,34,17,26,27,26,27,34)
            x, y, length, rise, width = 63, 25, 59, 13, 4
        elif key == "H/PJ-100 100mm":
            poly(7,30,20,10,46,8,61,18,68,31,61,37,14,37)
            line(8,30,41,26,46,8)
            line(41,26,61,37)
            line(20,10,28,27)
            vents(28,15,3)
            x, y, length, rise, width = 60, 23, 64, 12, 4.1
        else:
            poly(12,29,19,17,32,12,51,12,65,19,73,31,67,37,16,37)
            line(12,29,53,29,65,19)
            line(53,29,57,37)
            line(32,12,26,28)
            rect(36,17,45,19,0)
            x, y, length, rise, width = 65, 26, 55, 16, 3.3
        rect(19,37,x,40)
        rect(13,40,x+6,43)
        line(16,37,x+3,37)
        line(x,y,x+length,y-rise,w=width,c=255)
        line(x,y,x+length*.25,y-rise*.25,w=width+2.4,c=255)
        line(x,y-5,x+2,y+5)
    elif key in (
        "100mm",
        "105mm ZTD-05",
        "105mm ZTL-11",
        "105mm ZTQ-15",
        "105mm ZTZ-100",
        "125mm ZPT-98",
        "125mm ZTZ-96",
        "125mm ZTZ-96A",
        "125mm ZTZ-99",
        "125mm ZTZ-96B",
        "125mm ZTZ-99B",
    ):
        big = key.startswith("125")
        naval = key in ("105mm ZTD-05", "105mm ZTL-11")
        a, b, h, end = {
            "100mm": (32, 53, 4, 100),
            "105mm ZTD-05": (43, 61, 3.1, 115),
            "105mm ZTL-11": (51, 71, 3, 116),
            "105mm ZTQ-15": (46, 68, 3.2, 124),
            "105mm ZTZ-100": (56, 76, 3.7, 122),
            "125mm ZPT-98": (51, 73, 4, 127),
            "125mm ZTZ-96": (40, 61, 3.7, 117),
            "125mm ZTZ-96A": (44, 67, 4, 120),
            "125mm ZTZ-99": (53, 75, 4, 124),
            "125mm ZTZ-96B": (47, 67, 4, 121),
            "125mm ZTZ-99B": (55, 77, 4, 127),
        }[key]
        poly(4, 9, 14, 15, 21, 20, 21, 30, 14, 35, 4, 41)
        rect(14, 19, a, 31)
        rect(19, 25 - h, end, 25 + h)
        if key != "100mm":
            rect(a, 17, b, 30 if not big else 32)
            for x in (a, b):
                line(x, 17, x, 33)
        if naval:
            brake(end - 3, 25, 14, 5)
        if key in ("105mm ZTQ-15", "125mm ZPT-98", "125mm ZTZ-99B"):
            rect(end - 8, 18, end - 3, 23)
            rect(end - 3, 20, end, 30)
        for x in range(23, a, 9):
            line(x, 19, x, 31, w=0.95)
        for x in range(b + 6, end - 6, 17):
            line(x, 25 - h, x, 25 + h, w=0.95)
        if key == "125mm ZTZ-99B":
            rect(16, 14, 43, 17)
    elif key == "Twin 35":
        for y in (17,33):
            rect(6,y-5,44,y+5)
            rect(14,y-7,31,y+7)
            vents(17,y-4,4)
            rect(42,y-3,83,y+3)
            rect(80,y-1.5,120,y+1.5)
            brake(112,y)
        rect(33,19,39,31)
    elif key in ("ZBL30", "ZBD30", "SCV30", "Z20-30", "CANNON", "625E GUN"):
        if key == "625E GUN":
            poly(5, 14, 12, 11, 30, 11, 41, 18, 41, 32, 30, 39, 12, 39, 5, 35)
            for y in (18, 23, 28, 33):
                rect(36, y - 1.6, 125, y + 1.6)
            for x in (45, 81, 114):
                rect(x, 14, x + 5, 37)
            for x in (11, 27):
                line(x, 11, x, 39)
        else:
            if key == "Z20-30":
                poly(15, 5, 49, 5, 45, 13, 23, 13, 23, 34, 16, 38, 9, 30, 14, 17)
                rect(35, 13, 41, 30)
                oval(29, 28, 11)
                oval(29, 28, 7, c=0)
                oval(29, 28, 4)
            elif key == "CANNON":
                rect(6, 19, 54, 31)
                rect(13, 16, 39, 34)
                rect(8, 15, 11, 35)
                vents(16, 19)
                line(14, 26, 49, 26)
            else:
                poly(5, 11, 22, 17, 32, 19, 32, 31, 22, 33, 5, 39)
                if key == "SCV30":
                    rect(4, 9, 32, 17)
                    rect(28, 13, 47, 16)
                if key == "ZBD30":
                    rect(30, 19, 61, 31)
                    vents(33, 22, 6)
            rect(30, 22, 82, 28)
            rect(68, 23.3, 123, 26.7)
            if key == "ZBL30":
                rect(26, 20, 93, 30)
                vents(32, 22, 14)
                line(27, 27, 92, 27)
            if key != "CANNON":
                brake(113, 25, 12, 4)
            for x in (45, 66, 80):
                line(x, 22, x, 28)
    elif key in ("HMG", "PLA 25", "USV 30"):
        rect(6,17,47,30)
        rect(12,14,38,17)
        line(10,24,42,24)
        rect(35,20,69,28)
        rect(64,22,120,26)
        if key == "HMG":
            handle(10,30)
            rect(22,29,40,40)
            line(22,33,40,33)
            vents(49,22,4)
            brake(115,24,9,3)
        else:
            rect(5,30,44,34)
            rect(46,18,68,29)
            vents(48,21,5)
            brake(113,24,13,5)
            if key == "USV 30":
                poly(6,35,16,10,44,10,51,35,36,39,18,39)
                rect(21,6,34,11)
                line(20,16,44,16)
                line(18,21,45,21)
    elif key in ("PHL-03", "PHL-03 CLU", "PHL-11", "PHL-16", "PHL-16 P",
                 "PHL-16 CLU", "PHL-16 LINK", "PHZ-89"):
        n, h, start = {"PHL-03":(3,9,19), "PHL-11":(4,7,30),
                       "PHL-16":(2,14,13), "PHZ-89":(4,7,39)}[key.split()[0]]
        for i in range(n):
            y = 25+(i-(n-1)/2)*h
            rect(start, y-h*.41, 100, y+h*.41)
            for x in (start+7, 78, 96):
                line(x,y-h*.41,x,y+h*.41)
            if i == 0:
                poly(100,y-h*.27,116,y-h*.27,125,y,116,y+h*.27,100,y+h*.27)
        if key.endswith(" CLU"):
            for x,y in ((109,27),(117,31),(109,36)):
                oval(x,y,2.6)
        if key.endswith(" LINK"):
            for chevron in ((108,29,115,23,122,29),(108,35,115,29,122,35)):
                line(*chevron,w=2.2,c=255)
        if key.endswith(" P"):
            poly(103,24,119,24,126,28,119,32,103,32)
    elif key in ("PCP-001", "PPZ-10", "PLL-05", "PLL-09", "PLZ-05", "PLZ-05B",
                 "PLZ-07", "PLZ-89", "PCL-171", "PCL-181", "100mm HE"):
        start, base, end, width = {
            "PCP-001":(27,49,88,9), "PPZ-10":(25,46,93,11),
            "PLL-05":(20,49,103,9), "PLL-09":(21,54,106,8),
            "PLZ-05":(6,46,122,6), "PLZ-05B":(5,50,123,6),
            "PLZ-07":(12,50,112,6), "PLZ-89":(13,44,109,7),
            "PCL-171":(10,47,116,6), "PCL-181":(7,51,125,6), "100mm HE":(15,48,111,5)
        }[key]
        line(start,37,end,12,c=255,w=width)
        line(start,37,base,37-25*(base-start)/(end-start),c=255,w=width+7)
        for x in (start+7,base-3):
            y=37-25*(x-start)/(end-start)
            line(x-2,y-8,x+2,y+8)
        if key.startswith(("PLZ","PCL")):
            line(end-15,15,end,12,c=255,w=width+5)
            for x in range(end-12,end,4):
                line(x,9,x+2,19,w=1.65)
            line(start+9,27,base+16,16,c=255,w=3)
        elif key.startswith(("PCP","PPZ")):
            line(base,32,base+15,42,c=255,w=4)
            rect(start-6,39,start+11,43)
        else:
            line(base+10,22,base+24,19,c=255,w=7)
    elif key == "155mm HE":
        poly(6, 32, 17, 29, 20, 41, 9, 44)
        line(14, 36, 116, 10, w=6, c=255)
        line(19, 34, 53, 25, w=10, c=255)
        line(28, 27, 66, 17, w=2, c=255)
        line(107, 12, 125, 7, w=11, c=255)
        for x, y in ((110, 11), (115, 10), (120, 8)):
            line(x, y - 3, x + 1.5, y + 3, w=2)
        line(22, 30, 25, 40)
        line(42, 23, 45, 35)
    elif key in ("Rockets", "2x7 Rockets", "2x18 Rockets"):
        count = {"Rockets": 19, "2x7 Rockets": 7, "2x18 Rockets": 18}[key]
        for x in (40, 92):
            oval(x, 25, 21)
            oval(x, 25, 19, c=0)
            oval(x, 25, 18)
            for n, r in [(6, 10.8 if count == 7 else 7)] + (
                [(12, 14)] if count > 7 else []
            ):
                for i in range(n):
                    a = 2 * pi * i / n
                    oval(
                        x + r * cos(a),
                        25 + r * sin(a),
                        4.4 if count == 7 else 2.68,
                        c=0,
                    )
            if count != 18:
                oval(x, 25, 4.4 if count == 7 else 2.68, c=0)
            else:
                oval(x, 25, 1.5, c=0)
                oval(x, 25, 1.1)
    elif key in ("FPV", "DATALINK FPV"):
        for x in (31, 101):
            oval(x, 12, 21, 1.45)
            rect(x - 4, 10, x + 4, 21)
            line(x, 19, 66, 28, w=4, c=255)
        poly(49, 18, 83, 18, 80, 31, 52, 31)
        rect(60, 14, 72, 18)
        oval(66, 24, 6, c=0)
        oval(66, 24, 4)
        oval(66, 24, 2, c=0)
        for x in (56, 76):
            line(x, 30, x, 40, w=2, c=255)
        rect(51, 34, 80, 39)
        poly(80, 34, 89, 36.5, 80, 39)
        rect(48, 33, 52, 40)
        if key == "DATALINK FPV":
            for x in (21, 111):
                for radius in (6, 11):
                    start = 135 if x < 60 else -45
                    g.arc(
                        xy((x - radius, 32 - radius, x + radius, 32 + radius)),
                        start,
                        start + 90,
                        255,
                        2 * s,
                    )
    elif key == "LOITERING":
        poly(13, 23, 107, 21, 121, 25, 107, 29, 13, 27)
        poly(51, 23, 40, 5, 51, 5, 75, 23, 75, 27, 51, 45, 40, 45, 51, 27)
        poly(18, 24, 13, 14, 21, 14, 33, 24, 33, 26, 21, 36, 13, 36, 18, 26)
        oval(11, 25, 1.4, 9)
        line(95, 21, 95, 29)
    elif key in ("FLASH ILLUM", "Smoke"):
        if key == "FLASH ILLUM":
            poly(14, 29, 23, 21, 67, 21, 75, 25, 67, 29)
            rect(12, 18, 22, 32)
            line(25, 21, 25, 29)
            line(57, 21, 57, 29)
            oval(98, 25, 7)
            for i in range(12):
                a = pi * i / 6
                line(
                    98 + 10 * cos(a),
                    25 + 10 * sin(a),
                    98 + 19 * cos(a),
                    25 + 19 * sin(a),
                    w=2.5,
                    c=255,
                )
        else:
            for x, y, r in [
                (34, 30, 10),
                (48, 24, 15),
                (63, 30, 10),
                (77, 21, 16),
                (95, 29, 11),
            ]:
                oval(x, y, r)
            rect(33, 31, 97, 40)
    elif key == "engineer tools":
        line(45, 7, 86, 42, w=5, c=255)
        line(85, 7, 44, 42, w=5, c=255)
        poly(31, 16, 43, 4, 52, 5, 57, 10, 41, 25)
        poly(70, 8, 81, 4, 94, 9, 101, 20, 89, 14, 85, 18, 77, 11)
    elif key == "radar":
        line(46, 41, 83, 41, w=4, c=255)
        poly(57, 41, 62, 27, 70, 27, 76, 41)
        g.pieslice(xy((37, -12, 83, 34)), 36, 144, 255)
        line(60, 19, 60, 6, w=2, c=255)
        oval(60, 6, 3)
        for r in (8, 15, 22):
            g.arc(xy((80 - r, 11 - r, 80 + r, 11 + r)), -15, 47, 255, round(2.5 * s))
    elif key == "ZTZ-99A APS":
        poly(49, 6, 81, 6, 81, 27, 75, 37, 65, 45, 55, 37, 49, 27)
        poly(53, 10, 77, 10, 77, 26, 72, 34, 65, 39, 58, 34, 53, 26, c=0)
        line(58, 22, 64, 28, 73, 16, w=3, c=255)
        for x, dx in ((44, -1), (86, 1)):
            poly(
                x,
                22,
                x + 10 * dx,
                18,
                x + 26 * dx,
                18,
                x + 26 * dx,
                26,
                x + 10 * dx,
                26,
            )
    else:
        raise KeyError(key)
    return img.resize((132, 50), Image.Resampling.LANCZOS)

# Separate retail-grid profiles for the new missile families. Closely related
# versions share an icon. Dimensions here are graphic coordinates only.
BLUE_STORES = {}
def blue_store(names, width, tip, rear, mid=(), seams=(37,86)):
    key=names.split('|')[0]
    for n in names.split('|'):
        BLUE_STORES[n]=key
    MISSILES[key]=(width,[(tip,width),((tip+122)/2,width*.65),(122,.75)],
                   [rear]+list(mid),list(seams))

blue_store('AIM-120D AMRAAM|AIM-120C-7 AMRAAM|NASAMS AIM-120C',3.2,103,(9,10,18,26,11),[(55,61,67,73,9)])
blue_store('AIM-9X|AIM-9X Sidewinder',3,114,(10,8,21,29,14),[(93,94,99,107,9)],(38,68,111))
blue_store('AGM-158 JASSM',6,98,(10,16,28,37,14),[(41,54,68,72,10)])
blue_store('AGM-179 JAGM|AGM-114L Longbow Hellfire|AGM-114C Hellfire|AGM-114K Hellfire II',5.2,112,(10,9,17,24,12),[(62,70,76,84,11)],(34,96,111))
blue_store('AGM-65G Maverick',6.5,108,(9,10,19,31,12),[(40,45,53,83,16)])
blue_store('AGM-84D Harpoon|RGM-84 Harpoon',5.1,104,(8,12,21,30,11),[(45,59,65,80,14)])
blue_store('AGM-88 HARM',4.2,97,(7,8,16,26,12),[(42,52,63,80,15)])
blue_store('BGM-109 TOMAHAWK',5,107,(9,11,20,29,12),[(51,54,61,67,10)],(36,65,96))
blue_store('BGM-71E TOW-2A|BGM-71F TOW-2B',6,96,(10,13,22,27,14),[(54,57,65,69,13)])
blue_store('FGM-148 Javelin',6.4,109,(8,7,16,19,14),[(54,56,68,79,14)],(34,74,100))
blue_store('FIM-92 Stinger|FIM-92',3.4,115,(9,10,16,26,11),[(92,99,102,109,8)],(39,88))
blue_store('HF-II',5.5,107,(7,12,23,30,12),[(39,51,64,82,14)])
blue_store('HF-III',6.3,94,(7,8,23,34,12),[(35,37,56,78,11)],(34,88))
blue_store('MIM-104C|Patriot PAC-3|PAC-3 CRI|Patriot PAC-3 MSE',5.6,93,(7,9,17,34,14),(),(44,66,89))
blue_store('MICA EM',4,104,(7,10,18,29,12),[(29,73,81,94,8)])
blue_store('NSM',5.3,94,(9,11,23,34,14),[(50,54,65,79,12)])
blue_store('RIM-116 RAM',3.5,110,(9,12,22,31,15),[(90,95,100,104,9)])
blue_store('RIM-162 ESSM',4.8,94,(10,9,20,30,13),[(30,79,82,88,7)])
blue_store('SM-1MR|SM-2',4.8,97,(9,10,17,28,11),[(32,71,77,89,8)])
blue_store('SM-6',4.1,100,(7,6,16,23,13),[(32,36,41,48,10),(47,74,82,86,7)],(26,43,92))
blue_store('TC-1',3.1,112,(10,10,20,29,14),[(94,102,105,112,9)])
blue_store('TC-2|TC-2N',4,98,(9,9,24,30,12),[(43,54,59,69,10)])
blue_store('TK-II|TK-III',5,94,(10,11,22,35,14),[(53,61,69,78,9)])
blue_store('THAAD',4.9,106,(8,8,14,25,9),(),(45,86,104))
blue_store('M57 ATACMS',6.8,87,(7,11,25,38,15),(),(39,76,85))
blue_store('PrSM',4.7,98,(8,11,18,29,10),(),(43,68,95))
blue_store('LRHW',6,88,(7,10,23,32,11),(),(52,82,92))
blue_store('GBU-12|GBU-12 Paveway II',6.7,88,(10,9,29,35,15),[(89,98,103,110,10)])
blue_store('GBU-32 JDAM',8.8,85,(10,9,24,38,16),[(40,59,64,84,11)])
blue_store('GBU-39/B SDB',5.4,103,(9,7,22,30,11),[(32,34,76,84,8)])
blue_store('Hydra 70',3.8,101,(7,10,19,28,10),(),(35,82,101))
blue_store('M31A2 GMLRS 227mm',3.4,104,(9,12,17,27,12),[(88,93,97,104,6)])
# Thunderbolt 2000 rocket families, distinct from similarly named naval guns.
blue_store('Thunderbolt MK15|MK15',2.2,104,(9,11,15,20,8),(),(32,91))
blue_store('Thunderbolt MK30|MK30',3.5,104,(9,11,17,23,11),(),(31,83,94))
blue_store('Thunderbolt MK45|MK45',4.4,102,(9,11,17,24,12),(),(34,80,93))
blue_store('M26',3.1,102,(9,11,17,24,10),(),(22,41,94))
blue_store('MIM-72|Sea Chaparral',3.7,112,(8,10,22,26,14),[(90,97,100,106,9)])
blue_store('Magic II',3.4,113,(9,11,23,31,14),[(80,82,88,94,8),(96,102,104,108,10)])
blue_store('Mk 82',8.2,79,(12,10,27,41,14),(),(31,49,90))
from weapon_targets.strait_icons import ICONS
BLUE_STORES.update(ICONS)
