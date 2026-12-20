"""Small relief on low-detail donor bodies. All fittings follow their own joint."""

import numpy as np

C, T = "Chassis", "Tourelle_01"


def eq_cab(r):
    # EQ2102 has a separate sloping bonnet ahead of the two windscreen panes.
    r.hull([(0.83, 1.14, 1.27, 2.96), (2.08, 1.16, 1.25, 2.96), (2.32, 1.16, 1.27, 2.14)])
    r.box((1.45, 0, 2.967), (1.36, 2.38, 0.074))
    r.hull([(2.25, 0.88, 1.27, 2.16), (3.64, 0.83, 1.31, 1.999), (3.87, 0.787, 1.31, 1.88)])
    r.box((3.871, 0, 1.586), (0.056, 1.51, 0.489), C, -3)
    for j in range(19):
        r.box((3.91, (j - 9) * 0.075, 1.586), (0.041, 0.021, 0.449))
    r.box((3.929, 0, 1.622), (0.044, 1.487, 0.044))
    r.box((3.962, 0, 1.113), (0.238, 2.54, 0.22))
    r.box((4.084, 0, 1.109), (0.026, 0.391, 0.141), C, -3)
    for s in [-1, 1]:

        def at(x, y, z):
            return x, s * y, z

        # Glazing follows the raked cowl and has a physical rubber surround.
        r.box(at(2.204, 0.565, 2.579), (0.044, 1.09, 0.679), C, -3, -16.31)
        r.box(at(2.223, 0.565, 2.579), (0.023, 1.021, 0.617), C, -4, -16.31)
        r.tube(at(2.344, 0.22, 2.248), at(2.254, 0.743, 2.445), 0.014, C, -3, 7)
        r.tube(at(2.263, 0.438, 2.408), at(2.233, 0.988, 2.489), 0.016, C, -3, 7)
        r.box(at(1.525, 1.16, 2.562), (0.986, 0.046, 0.727), C, -3)
        r.box(at(1.525, 1.184, 2.568), (0.914, 0.019, 0.651), C, -4)
        r.box(at(1.815, 1.2, 2.575), (0.036, 0.015, 0.67))
        r.box(at(1.506, 1.164, 1.82), (1.05, 0.047, 0.66))
        r.box(at(1.158, 1.192, 2.042), (0.216, 0.038, 0.043), C, -3)
        for z in (1.61, 2.05):
            r.box(at(1.995, 1.189, z), (0.088, 0.04, 0.071), C, -5)
        r.tube(at(2.013, 1.17, 2.865), at(2.178, 1.416, 2.713), 0.023, C, -3, 8)
        r.tube(at(2.082, 1.17, 2.15), at(2.178, 1.416, 2.35), 0.021, C, -3, 8)
        r.box(at(2.175, 1.411, 2.527), (0.091, 0.186, 0.405), C, -3)
        r.box(at(2.125, 1.411, 2.527), (0.021, 0.151, 0.363), C, -4)
        r.box(at(2.911, 1.044, 1.483), (1.62, 0.483, 0.183))
        r.box(at(3.649, 1.051, 1.349), (0.412, 0.458, 0.34))
        for xx in [2.119, 3.637]:
            r.box(at(xx, 1.05, 1.274), (0.142, 0.444, 0.449), C, -5, -19 if xx < 3 else 19)
        for z in (1.315, 1.422):
            r.box(at(3.877, 1.04, z), (0.079, 0.296, 0.083), C, -6)
        r.box(at(3.787, 1.021, 1.584), (0.123, 0.275, 0.078), C, -8)
        for x in np.arange(2.56, 3.45, 0.099):
            r.box(at(x, 0.87 - (x - 2.25) * 0.036, 1.803), (0.034, 0.05, 0.208), C, -3, 12)
        for z in (0.751, 1.124):
            r.box(at(1.527, 1.192, z), (0.911, 0.303, 0.067), C, -5)
        for x in (1.123, 1.914):
            r.box(at(x, 1.178, 0.964), (0.059, 0.082, 0.481))
        r.box(at(0.084, 1.091, 0.97), (1.169, 0.39, 0.558))
        for x in (-0.362, 0.532):
            r.box(at(x, 1.094, 0.965), (0.052, 0.419, 0.595), C, -5)
        for i in range(3):
            r.tube(at(4.025, 0.79, 1.287 + i * 0.17), at(4.025, 1.227, 1.287 + i * 0.17), 0.018, C, -5, 8)
        for y in (0.79, 1.227):
            r.tube(at(4.025, y, 1.174), at(4.025, y, 1.636), 0.024, C, -5, 8)


def truck_fittings(r, axles, w, radius, length):
    for side, label in ((1, "G"), (-1, "D")):
        y = side * (w / 2 + 0.012)
        for i, x in enumerate(axles):
            wheel = "Roue_" + label + str(i + 1)
            for j in range(26):
                a = np.pi * j / 13
                for sign in (-1, 1):
                    p = np.array([x + radius * np.cos(a), y - side * 0.245, radius * (1 + np.sin(a))])
                    q = p + [radius * 0.104 * np.sin(a), sign * 0.188, -radius * 0.104 * np.cos(a)]
                    r.tube(p, q, 0.025, wheel, -3, 5)
            r.tube((x, y + 0.042 * side, radius), (x, y + 0.077 * side, radius), radius * 0.215, wheel, -5, 14)
        for x in axles[1:]:
            r.box((x - 0.674, y * 0.828, 0.79), (0.051, 0.494, 0.691), C, -3)
        rear = -length / 2
        r.box((rear - 0.03, side * 0.851, 1.022), (0.114, 0.361, 0.213), C, -3)
        r.box((rear - 0.1, side * 0.79, 1.027), (0.055, 0.185, 0.124), C, -7)
        r.box((rear - 0.1, side * 0.933, 1.027), (0.054, 0.079, 0.127), C, -8)


def launcher_kit(r):
    for sign in (-1, 1):
        for x in (0.23, -0.61, -1.45, -2.29, -3.13, -3.97):
            r.box((x, sign * 1.403, 1.514), (0.79, 0.099, 0.363))
            r.box((x, sign * 1.467, 1.603), (0.196, 0.05, 0.047), C, -5)
        for x in (3.47, 4.99):
            r.box((x, sign * 1.36, 1.204), (0.612, 0.381, 0.092), C, -5)
        for z in (2.223, 2.371, 2.519, 2.667):
            r.box((2.29, sign * 1.23, z), (0.451, 0.063, 0.056), C, -3)
        for y in (-0.89, 0, 0.89):
            r.tube((5.47, y, 2.615), (5.526, y + 0.42 * sign, 2.861), 0.015, C, -3, 7)
        for x in (-4.77, 0.58):
            r.box((x, sign * 1.452, 1.469), (0.275, 0.237, 0.868))
            r.tube((x, sign * 1.451, 0.865), (x, sign * 1.451, 1.07), 0.092, C, -5)
            r.tube((x, sign * 1.451, 0.803), (x, sign * 1.451, 0.881), 0.176, C, -3)


def spg_kit(r):
    # Tie bars and lower tool fasteners. The asymmetric roof fittings on the
    # original print are retained. No paint decals sit above the armour.
    for side in (-1, 1):
        for x in np.linspace(-2.62, 2.63, 7):
            r.box((x, side * 1.56, 1.291), (0.062, 0.057, 0.308), C, -5)
            r.box((x, side * 1.543, 1.419), (0.186, 0.094, 0.061))
        for j in range(3):
            r.box((3.302, side * (0.702 + j * 0.176), 0.922), (0.069, 0.125, 0.097), C, -6 if j < 2 else -8)
        for x in (-2.635, -1.16, -0.487):
            r.box((x, side * 1.337, 2.214), (0.223, 0.115, 0.076), T)
