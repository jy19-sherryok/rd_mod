"""Tracked conversions and wheeled family. Each transferred turret retains its own UVs."""

from batch47_rig import *

armor = {
    "Z96": (7, 19, [12, 13, 14, 19], (-0.07, 0, 1.4), (0.58, 0, 1.76), 6.19),
    "Z96A": (8, 19, [12, 13, 14, 18], (-0.07, 0, 1.4), (0.58, 0, 1.76), 6.19),
    "Z99": (8, 20, [11, 12, 13, 19], (-0.08, 0, 1.42), (0.54, 0, 1.54), 6.43),
    "ZBD04": (5, 8, [6, 11], (-0.96, 0.1, 1.94), (-0.41, 0.18, 2.16), 2.51),
    "PLZ05": (2, 17, [6, 7, 15], (-1.19, 0, 1.59), (-0.43, 0, 2.25), 7.04),
    "PLZ05B": (2, 17, [6, 7, 15], (-1.19, 0, 1.59), (-0.43, 0, 2.25), 7.04),
}
family = "Z09REC Z10CMD ZSL10 EWV PLL09".split()
personnel = "ZSD89 Z89LOG AFT8 PPZ10".split()
light = "MSAT MSCMD MSREC PCP001".split()
keys = [*armor, *family, *personnel, *light, "CLAW", "PGZ04", "ZBD86A", "PLL05"]


def aerial(r, x, y, z, h, bone=C):
    r.tube((x, y, z), (x, y, z + 0.19), 0.052, bone, -5)
    r.tube((x, y, z + 0.15), (x - 0.08, y, z + h), 0.014, bone, -3, 8)


def sight(r, x, y, z, bone=C, s=1):
    r.box((x, y, z), np.array([0.34, 0.32, 0.28]) * s, bone, -1)
    r.box((x + 0.17 * s, y, z), np.array([0.028, 0.25, 0.2]) * s, bone, -4)
    r.tube((x + 0.155 * s, y, z), (x + 0.196 * s, y, z), 0.082 * s, bone, -5)


def rcws(r, x, y, z, s=1, station=1):
    p = np.array([x, y, z])

    def at(a, b, c):
        return p + np.array([a, b, c]) * s

    turn, gun = r.pivot(p, at(0, 0, 0.42), at(1.36, 0, 0.42), station)
    r.tube(p, at(0, 0, 0.15), 0.34 * s, turn)
    r.box(at(0, 0, 0.24), np.array([0.53, 0.47, 0.21]) * s, turn)
    for side in [-1, 1]:
        r.box(at(0.025, side * 0.172, 0.394), np.array([0.26, 0.065, 0.26]) * s, turn)
    r.box(at(0.07, 0, 0.42), np.array([0.65, 0.16, 0.18]) * s, gun, -5)
    r.box(at(-0.07, -0.294, 0.41), np.array([0.42, 0.22, 0.29]) * s, turn)
    r.tube(at(0.34, 0, 0.42), at(1.33, 0, 0.42), 0.04 * s, gun, -3)
    r.tube(at(1.24, 0, 0.42), at(1.36, 0, 0.42), 0.056 * s, gun, -5)
    sight(r, *at(0.025, 0.27, 0.54), turn, s * 0.71)


def atgm(r, x, z):
    r.pivot((x, 0, z), (x, 0, z + 0.48), (x + 0.84, 0.42, z + 0.48))
    r.tube((x, 0, z - 0.07), (x, 0, z + 0.15), 0.47, T)
    r.box((x, 0, z + 0.3), (0.52, 0.62, 0.45), T)
    sight(r, x + 0.29, 0, z + 0.54, T)
    for sign in [-1, 1]:
        r.box((x, sign * 0.54, z + 0.48), (0.54, 0.64, 0.15), B, -5)
        for d in [0.42, 0.71]:
            for a, b, rad, col in [
                (-0.82, 0.84, 0.138, -1),
                (-0.84, -0.76, 0.148, -5),
                (0.78, 0.85, 0.15, -5),
                (0.84, 0.86, 0.117, -3),
            ]:
                r.tube((x + a, d * sign, z + 0.58), (x + b, d * sign, z + 0.58), rad, B, col)


def w09(r, gun=False):
    data = r.add("W09", length=8.0)
    v, t, g, m = data
    parts = groups(g)
    if gun:
        r.pivot((-1.26, 0, 2.08), (-0.4, 0, 2.46), (1.62, 0, 2.46))
        parts[g == 1] = T
        parts[g == 3] = B
        r.commit(data, parts)
    else:
        r.commit(data, parts, ~np.isin(g, [1, 3]))
    r.rolling = True


def turret05(r, x, y, z, short=1):
    data = r.add("PLL05", (-2, 1, 3), base=False, pick=lambda g, *_: g <= 51)
    v, t, g, m = data
    v += [x + 1.28, y, z - 2.24]
    parts = np.where(g == 49, B, T)
    if short != 1:
        v[g == 49, :, 0] = x + (v[g == 49, :, 0] - x) * short
    r.pivot((x, y, z), (x + 0.7, y, z + 0.36), (float(v[g == 49, :, 0].max()), y, z + 0.36))
    r.commit(data, parts)


def build(k):
    r = Rig(k)
    if k in armor:
        lo, hi, bar, p, a, tip = armor[k]
        data = r.add("PLZ05" if k == "PLZ05B" else k, base=False)
        v, t, g, m = data
        v[:, :, 2] -= v[:, :, 2].min()
        parts = groups(g)
        parts[(m >= lo) & (m <= hi)] = T
        parts[np.isin(m, bar)] = B
        if k == "Z99":
            parts[np.isin(m, [16, 17])] = C
        if k.startswith("PLZ"):
            # The roof optics belong to the turret and the front light guards
            # to the glacis. The canvas jacket is a separate barrel material.
            parts[np.isin(m, [11, 12, 13, 14])] = C
            assert (m == 15).any() and np.all(parts[m == 15] == B)
            a = (-.43, -.0035, 2.187)
            if k == "PLZ05B":
                # Extend the deck aft and fit a revised bustle and roof fittings.
                v[parts == C, :, 0] *= 1.086
                # Extend the actual aft armour and racks with their UVs.
                # Maintain the rear plate, welds, tool racks and hatch seams.
                tail = parts == T
                aft = v[tail, :, 0]
                v[tail, :, 0] -= .385 * np.clip((-aft - 1.97) / 1.11, 0, 1)
                sight(r, -0.65, -0.85, 3.1, T)
                aerial(r, -2.9, -0.88, 2.92, 1.49, T)
        r.pivot(p, a, (tip, a[1], a[2]))
        r.commit(data, parts)
    elif k == "PGZ04":
        data = r.add(k, base=False)
        v, t, g, m = data
        parts = groups(g)
        parts[m == 3] = T
        parts[m == 4] = B
        parts[m == 8] = T
        radar = (m == 3) & (v[:, :, 2].min(1) > 3.14)
        parts[radar] = R
        r.pivot((-1.22, 0, 1.77), (-1.3, 0, 2.5), (0.32, 0.65, 2.54))
        r.node(R, (-2, 0, 3.16), T)
        r.commit(data, parts)
    elif k in family:
        w09(r, k == "Z09REC")
        if k == "Z09REC":
            r.tube((-1.77, 0, 2.46), (-1.77, 0, 3.18), 0.112, T)
            sight(r, -1.77, 0, 3.25, T, 1.2)
        elif k == "PLL09":
            turret05(r, -1.31, 0, 2.11, 1.21)
            r.box((-3.42, 0, 2.03), (0.78, 2.4, 0.18))
        else:
            h = {"Z10CMD": 2.88, "EWV": 3.12, "ZSL10": 2.62}[k]
            r.hull(
                [
                    (-3.82, 1.32, 1.86, h - 0.03),
                    (-3.52, 1.43, 1.92, h),
                    (0.34, 1.38, 1.92, h),
                    (0.89, 1.28, 1.9, 2.19),
                ]
            )
            for side in (-1, 1):
                for i in range(3):
                    x = -2.82 + 1.04 * i
                    y = side * (1.43 - .05 * (x + 3.52) / 3.86)
                    r.box((x, y, h - 0.24), (0.62, 0.062, 0.18), C, -5)
                    r.box((x, y + side*.031, h - 0.225), (0.45, 0.028, 0.104), C, -4)
                    r.box((x, y + side*.035, h - 0.153), (.65,.053,.033))
                    for xx in (x-.17,x+.17):
                        r.box((xx,y+side*.061,h-.225),(.015,.043,.109))
                    r.box((x,side*1.27,h+.014),(.736,.062,.055))
            for y in (-.36,.36):
                r.box((-3.835,y,(h+1.91)/2),(.076,.682,h-2.01))
                r.box((-3.88,y*.46,h-.36),(.053,.135,.043),C,-5)
                for z in (2.07,h-.21):
                    r.box((-3.88,1.73*y,z),(.051,.131,.068),C,-5)
            if k == "EWV":
                for i, x in enumerate([-0.41, -1.6, -2.82]):
                    r.tube((x, 0, h - 0.14), (x, 0, h + 0.56), 0.13)
                    r.tube((x, 0, h + 0.28), (x, 0, h + 0.64), 0.45)
                    for y in (-0.94, 0.94):
                        aerial(r, x, y, h, 1.42 + 0.32 * i)
            else:
                rcws(r, -0.19, 0.44, h - 0.025, 0.85)
                for y in (-0.82, 0.82):
                    r.tube((-2.19, y, h - 0.05), (-2.19, y, h + 0.052), 0.394)
                    if k == "Z10CMD":
                        aerial(r, -3.27, y, h, 1.8)
                if k == "Z10CMD":
                    r.tube((-1.12, -0.55, h), (-1.12, -0.55, h + 0.43), 0.35)
    elif k == "ZBD86A":
        # Keep Type 86 hull and install the 30 mm turret in place of the original low mount.
        data = r.add(k, base=False)
        r.commit(data, keep=np.isin(data[3], [0, 1, 9, 10, 11]))
        d = r.add("W09", scale=0.264, base=False, pick=lambda g, *_: np.isin(g, [1, 3]))
        v, t, g, m = d
        v += [0.38, 0, 0.37]
        r.commit(d, np.where(g == 1, T, B))
        r.pivot((-0.48, 0, 1.72), (0.21, 0, 1.95), (1.98, 0, 1.95))
        r.tube((0.8, 0, 1.97), (1.98, 0, 1.97), 0.047, B, -3)
        r.tube((-0.91, 0.68, 2.25), (0.69, 0.68, 2.25), 0.139, B)
        r.tube((-0.47, 0, 1.53), (-0.47, 0, 1.78), 0.77, T)
    elif k in personnel:
        data = r.add("ZSD89", length=6.15)
        v, t, g, m = data
        m[:] = -1
        r.commit(data, keep=v[:, :, 2].mean(1) < 2.13)
        r.box((-0.53, 0, 2.02), (4.573, 2.866, 0.238))
        r.hull(
            [
                (-2.99, 1.42, 1.88, 2.11),
                (-2.8, 1.49, 1.88, 2.19),
                (1.38, 1.4, 1.85, 2.19),
                (2.41, 1.3, 1.7, 1.9),
            ]
        )
        for s in [-1, 1]:
            for j in range(4):
                x = -2.48 + j*.865
                y = s * (1.49 - (x+2.8)*.09/4.18)
                for dx in [-.231,.231]:
                    r.tube((x+dx,y,2.115),(x+dx,y+s*.071,2.115),.018,C,-5,7)
                r.tube((x-.25,y+s*.068,2.115),(x+.25,y+s*.068,2.115),.019,C,-5,7)
            r.box((-3.052,s*.38,1.647),(.088,.711,.87))
            for z in (1.369,1.963):
                r.box((-3.104,s*.682,z),(.054,.137,.061),C,-5)
            r.box((-3.117,s*.115,1.811),(.071,.142,.043),C,-3)
            r.box((.99,s*.878,2.194),(.579,.507,.054))
            for x in np.arange(.773,1.239,.059):
                r.box((x,s*.878,2.226),(.034,.401,.018),C,-3)
        if k == "ZSD89":
            for x in (-2.09,-1.204):
                for y in (-.531,.531):
                    r.box((x,y,2.199),(.805,.89,.068))
                    r.box((x-.25,y,2.24),(.053,.238,.049),C,-5)
            rcws(r, 0.36, 0.28, 2.18, 0.92)
        if k == "PPZ10":
            turret05(r, -1.03, 0, 2.12, 0.75)
        if k == "AFT8":
            atgm(r, -0.8, 2.16)
        if k == "Z89LOG":
            for i in range(3):
                for y in [-0.61, 0.61]:
                    r.box((-2.15 + i * 1.17, y, 2.39), (1.1, 1.12, 0.46))
                    for dx in [-0.33, 0.33]:
                        r.box((-2.15 + i * 1.17 + dx, y, 2.39), (0.047, 1.134, 0.48), C, -5)
        for y in (-1.32, 1.32):
            aerial(r, -2.65, y, 2.1, 1.24)
    elif k in light:
        data = r.add("MS", (-2, 1, 3), length=5.35)
        v, t, g, m = data
        x, y, z = v.mean(1).T
        m[g == 4] = -4
        m[g == 2] = -3
        keep = ~((g == 2) & (z > 1.956) & (abs(y) < 0.84))
        if k == "PCP001":
            keep &= ~((v[:, :, 0].min(1) < -0.37) & (v[:, :, 2].max(1) > 1.36))
            for side in (-1, 1):
                r.box((-1.47, side * 1.025, 1.42), (2.283, 0.107, 0.427))
                r.box((-1.47, side * 0.733, 1.594), (2.235, 0.247, 0.324))
            r.box((-2.531, 0, 1.41), (0.158, 1.99, 0.385))
            r.box((0.458, 0, 1.941), (1.392, 1.949, 0.12))
            r.box((-1.46, 0, 1.28), (2.28, 1.94, 0.23))
            r.box((-0.23, 0, 1.63), (0.15, 2.13, 0.68))
            r.pivot((-1.52, 0, 1.37), (-1.52, 0, 1.59), (-0.43, 0, 2.23))
            r.tube((-1.52, 0, 1.32), (-1.52, 0, 1.61), 0.39, T)
            r.tube((-1.68, 0, 1.59), (-0.43, 0, 2.23), 0.095, B, -5)
        else:
            r.tube((0.029, 0, 1.936), (0.029, 0, 2.023), 0.464)
        if k == "MSAT":
            atgm(r, -0.64, 1.982)
        elif k != "PCP001":
            rcws(r, -0.18, 0.02, 1.97, 0.81)
            if k == "MSCMD":
                for y in (-0.73, 0.73):
                    aerial(r, -1.97, y, 1.99, 1.51)
                r.tube((-1.53, 0, 1.89), (-1.53, 0, 2.3), 0.36)
            else:
                r.tube((-1.58, 0, 1.92), (-1.58, 0, 2.93), 0.108)
                sight(r, -1.58, 0, 3, C, 1.13)
        r.commit(data, keep=keep)
        r.rolling = True
    elif k == "CLAW":
        data = r.add("CLAW", (-2, 1, 3), length=1.71)
        v, t, g, m = data
        keep = v[:, :, 2].max(1) < 0.52
        r.commit(data, keep=keep)
        r.hull(
            [
                (-0.78, 0.38, 0.35, 0.47),
                (-0.61, 0.42, 0.37, 0.59),
                (0.38, 0.42, 0.37, 0.59),
                (0.82, 0.38, 0.33, 0.435),
            ]
        )
        rcws(r, -0.085, 0, 0.58, 0.66)
        sight(r, 0.633, 0, 0.506, C, 0.55)
        aerial(r, -0.61, 0.27, 0.557, 0.48)
    else:
        data = r.add("PLL05", (-2, 1, 3), base=False, pick=lambda g, *_: g > 51)
        r.commit(data)
        turret05(r, -1.28, 0, 2.24)
        r.rolling = True
    return r


if __name__ == "__main__":
    run(keys, build)
