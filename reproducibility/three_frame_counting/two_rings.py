"""Seven-state two-ring test in a single equilibrium system.
Python 3.11+ standard library. Independent rational Taylor expansions
of event probabilities, plus finite-interval marked CTMC calculations.
"""

from fractions import Fraction as F
from itertools import product
from math import factorial

from three_frames import D, marked, score, stationary

A = (0, 1, 2)
B = (0, 3, 4, 5, 6)
V = range(7)
q = {}
for ring in [A, B]:
    for x, y in zip(ring, ring[1:] + ring[:1]):
        q[x, y] = q[y, x] = 1
marks = [{ij: int(ij == (x, 0)) - int(ij == (0, x)) for ij in q} for x in [2, 6]]
mu = stationary(7, q)
assert all(abs(7 * u - 1) < D("1e-52") for u in mu)
E3 = [s for s in product(A, repeat=3) if len(set(s)) == 3]


def encircles(s):
    a, b, c = sorted(B.index(x) for x in s)
    return sorted([b - a, c - b, 5 + a - c]) == [1, 2, 2]


E5 = [s for s in product(B, repeat=3) if encircles(s)]
assert len(E3) == 6 and len(E5) == 30


def series():
    Q = {
        (i, j): q.get((i, j), 0) if i != j else -sum(q.get((i, k), 0) for k in V)
        for i, j in product(V, repeat=2)
    }
    J = [{(i, j): int(i == j) for i, j in product(V, repeat=2)}]
    for k in range(6):
        J.append(
            {
                (i, j): sum(J[-1][i, mid] * Q[mid, j] for mid in V)
                for i, j in product(V, repeat=2)
            }
        )

    def prob(E, k):
        return sum(
            F(J[i][x, y] * J[k - i][y, z], 7 * 2**k * factorial(i) * factorial(k - i))
            for x, y, z in E
            for i in range(k + 1)
        )

    a = [prob(E3, k) for k in range(7)]
    b = [prob(E5, k) for k in range(7)]
    p = [
        sum(F(J[k][x, z], 7 * factorial(k)) for x, z in product(V, repeat=2) if x != z)
        for k in range(7)
    ]
    for name, series in (("P3", a), ("P5", b), ("Pdiff", p)):
        print(name, "coefficients in powers 0 to 6 of qH:", *series)
    den = [sum(a[i] * p[k - i] for i in range(k + 1)) for k in range(7)]
    R = []
    for k in range(3, 7):
        R.append((b[k] - sum(R[i] * den[k - i] for i in range(k - 3))) / den[3])
    print("ratio coefficients in powers 0 to 3:", *R)
    assert a[:3] == [0, 0, F(3, 14)] and b[:4] == [0, 0, 0, F(5, 28)]
    assert p[:2] == [0, F(16, 7)] and R[0] == F(35, 96)


def finite():
    print(
        "qH   P3   P5   Pdiff   P5/(P3 Pdiff)  2P3/(H L3)  4P5/(3H L5)  2B3/L3  4B5/(3L5)"
    )
    for H in map(
        D, (".1", ".05", ".025", ".02", ".0125", ".01", ".001", ".00001", ".0000001")
    ):
        ph, _ = marked(7, q, marks[0], H / 2, mu)
        p, L3 = marked(7, q, marks[0], H, mu)
        _, L5 = marked(7, q, marks[1], H, mu)
        tri = {
            (x, y, z): mu[x] * ph[x, y] * ph[y, z] for x, y, z in product(V, repeat=3)
        }
        a = sum(tri[s] for s in E3)
        b = sum(tri[s] for s in E5)
        f = sum(mu[x] * p[x, z] for x, z in product(V, repeat=2) if x != z)
        r = b / (a * f)
        B3, B5 = (score(7, e, tri, H) for e in marks)
        print(
            H,
            *[
                "%.10g" % w
                for w in (
                    a,
                    b,
                    f,
                    r,
                    2 * a / (H * L3),
                    4 * b / (3 * H * L5),
                    2 * B3 / L3,
                    4 * B5 / (3 * L5),
                )
            ],
        )
        if H == D(".0000001"):
            assert all(
                abs(x - 1) < D("1e-5")
                for x in [
                    r * 96 / 35,
                    2 * a / (H * L3),
                    4 * b / (3 * H * L5),
                    2 * B3 / L3,
                    4 * B5 / (3 * L5),
                    7 * L3 / (3 * H),
                    21 * L5 / (5 * H**2),
                ]
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the numerical checks.")
    series()
    finite()
