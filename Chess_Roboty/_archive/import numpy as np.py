import numpy as np

# Datele tale măsurate
ANCHOR_ANGLES = {
    "d8":   (100, 45, 130),
    "g7":   (135, 47, 115),
    "d7":   (100, 47, 120),
    "e7":   (112, 47, 120),
    "a6":   (74, 45, 100),
    "d6":   (100, 50, 110),
    "c5":   (90, 50, 105),
    "a5":   (75, 45, 90),
    "d4":   (100, 38, 80),
    "c3":   (95, 40, 70),
    "f2":   (115, 32, 50),
    "a1":   (88, 15, 10),
    "f1":   (110, 25, 35),
    "b1":   (95, 20, 25),
    "d2":   (102, 33, 53),
    "b2":   (90, 30, 45),
    "h3":   (130, 32, 60),
    "e3":   (110, 38, 70),
    "g4":   (125, 42, 81),
    "a4":   (80, 40, 73),
    "f5":   (119, 45, 97),
    "h8":   (152, 50, 120),
    "e8":   (110, 45, 130),
    "a8":   (60, 50, 120),
}

def square_to_xy(sq):
    col = ord(sq[0].lower()) - ord('a')
    row = int(sq[1]) - 1
    return col, row

def interpolate_angles(target, anchor_dict, k_neigh=4, p=2):
    tx, ty = square_to_xy(target)
    dists, angles = [], []
    for sq, vals in anchor_dict.items():
        x, y = square_to_xy(sq)
        dist = np.hypot(tx - x, ty - y)
        if dist == 0:
            return vals  # Exact anchor, nu mai trebuie interpolate
        dists.append(dist)
        angles.append(vals)
    idx_sorted = np.argsort(dists)
    weights = []
    for i in idx_sorted[:k_neigh]:
        weights.append(1 / (dists[i] ** p) if dists[i] > 0 else 1e9)
    weights = np.array(weights)
    weights = weights / weights.sum()
    res = np.zeros(3)
    for j, i in enumerate(idx_sorted[:k_neigh]):
        res += weights[j] * np.array(angles[i])
    return tuple(int(round(x)) for x in res)

# Exemplu: calculează unghiurile pentru c1 (sau orice altă poziție)
pozitia = "c1"
result = interpolate_angles(pozitia, ANCHOR_ANGLES)  # (base, shoulder, elbow)
print(f"Pentru {pozitia.upper()} -> Baza {result[0]}, Umar {result[1]}, Cot {result[2]}")