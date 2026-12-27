"""Independent checks of the three-frame variational law. Python 3.11+, standard library.
Run: python3 three_frames.py
H is the OUTER span; theta is the relative time of the intermediate observation.
No jump rates, distances, cycle lengths or shortest paths enter score().
The checks use model probabilities throughout.
"""

from collections import Counter, defaultdict, deque
from decimal import Decimal as D
from decimal import getcontext
from fractions import Fraction as F
from itertools import combinations, product
from math import factorial

getcontext().prec = 57
ZERO, ONE = D(0), D(1)


def solve(A, b):
    """Gaussian elimination with pivoting. Free components for singular data set to zero."""
    n = len(b)
    M = [list(a) + [v] for a, v in zip(A, b)]
    pivots = []
    scale = max([abs(x) for a in A for x in a] + [ZERO])
    for j in range(n):
        i = len(pivots)
        r = max(range(i, n), key=lambda k: abs(M[k][j]))
        if abs(M[r][j]) <= scale * D("1e-48"):
            continue
        pivots.append(j)
        M[i], M[r] = M[r], M[i]
        for k in range(i + 1, n):
            a = M[k][j] / M[i][j]
            for col in range(j, n + 1):
                M[k][col] -= a * M[i][col]
    out = [ZERO] * n
    for i in range(len(pivots) - 1, -1, -1):
        j = pivots[i]
        out[j] = (M[i][-1] - sum(M[i][k] * out[k] for k in range(j + 1, n))) / M[i][j]
    return out


def score(n, edge, triples, H):
    """Triples may be counts or probabilities, with integer states 0,...,n-1.
    edge gives the signed increment on EVERY directed edge including zero increments.
    Population value or empirical statistic. With sparse data a zero minimum is
    inconclusive. Fit nonedge values separately for the two orientations.
    """
    assert all(x != y and edge[y, x] == -a for (x, y), a in edge.items())
    fixed = {ij: D(v) for ij, v in edge.items()}
    fixed.update({(i, i): ZERO for i in range(n)})
    free = [ij for ij in product(range(n), repeat=2) if ij not in fixed]
    idx = {ij: j for j, ij in enumerate(free)}
    A = [[ZERO] * len(free) for _ in free]
    b = [ZERO] * len(free)
    p = {ijk: D(w) for ijk, w in triples.items() if w > 0}
    for (x, y, z), w in p.items():
        coef = defaultdict(int)
        rhs = ZERO
        for ij, sgn in (((x, y), 1), ((y, z), 1), ((x, z), -1)):
            if ij in fixed:
                rhs -= fixed[ij] * sgn
            else:
                coef[idx[ij]] += sgn
        for i, u in coef.items():
            b[i] += w * u * rhs
            for j, v in coef.items():
                A[i][j] += w * u * v
    fixed.update(zip(free, solve(A, b)))
    val = sum(
        w * (fixed[x, y] + fixed[y, z] - fixed[x, z]) ** 2 for (x, y, z), w in p.items()
    )
    return val / (D(H) * sum(p.values()))


def record_score(n, edge, states, outer_steps, middle_step, frame_dt):
    """Example interface for a single regular record with no missing or noisy labels."""
    assert 0 < middle_step < outer_steps < len(states)
    counts = Counter(
        (states[i], states[i + middle_step], states[i + outer_steps])
        for i in range(0, len(states) - outer_steps, outer_steps)
    )
    return score(n, edge, counts, D(str(frame_dt)) * outer_steps)


def stationary(n, q):
    vec = [[D(q.get((j, i), 0)) for j in range(n)] for i in range(n)]
    for i in range(n):
        vec[i][i] = -sum(D(q.get((i, j), 0)) for j in range(n))
    return solve(vec[:-1] + [[ONE] * n], [ZERO] * (n - 1) + [ONE])


def marked(n, q, edge, t, mu):
    """Endpoint and actual transport law by uniformization, independent of score."""
    rate = [sum(q.get((i, j), 0) for j in range(n)) for i in range(n)]
    nu = max(rate)
    adj = {
        i: [(j, edge[i, j], D(q[i, j]) / nu) for j in range(n) if (i, j) in q]
        + ([(i, 0, ONE - D(rate[i]) / nu)] if rate[i] != nu else [])
        for i in range(n)
    }
    lam = nu * t
    assert lam <= D(".50")
    P = {}
    risk = ZERO
    for x in range(n):
        dp = {(x, 0): ONE}
        uncond = [defaultdict(D) for j in range(n)]
        pois = (-lam).exp()
        for k in range(45):
            new = defaultdict(D)
            for (i, r), w in dp.items():
                uncond[i][r] += pois * w
                for j, mark, p in adj[i]:
                    new[j, r + mark] += w * p
            dp = new
            pois *= lam / (k + 1)
        for z, u in enumerate(uncond):
            P[x, z] = sum(u.values())
            avg = sum(r * w for r, w in u.items()) / P[x, z]
            risk += mu[x] * sum((r - avg) ** 2 * w for r, w in u.items())
        assert abs(sum(P[x, z] for z in range(n)) - 1) < D("1e-50")
    return P, risk / t


def scan(n, q, edge, name, m, known=None):
    mu = stationary(n, q)
    print(name, "m =", m, "  theta   H   B/H^(m-1)    L/H^(m-1)   B/(c_m L)   B/gain")
    for theta in (D(".5"), D(".25")):
        c = 1 - theta**m - (1 - theta) ** m
        for H in map(D, (".01", ".0001", ".000001")):
            pa, la = marked(n, q, edge, theta * H, mu)
            pb, lb = (
                (pa, la)
                if theta == D(".5")
                else marked(n, q, edge, (1 - theta) * H, mu)
            )
            _, L = marked(n, q, edge, H, mu)
            triples = {
                (x, y, z): mu[x] * pa[x, y] * pb[y, z]
                for x, y, z in product(range(n), repeat=3)
            }
            B = score(n, edge, triples, H)
            gain = L - theta * la - (1 - theta) * lb
            if H == D(".000001"):
                assert abs(B / (c * L) - 1) < D("0.0001") and abs(B / gain - 1) < D(
                    "0.0001"
                )
                if known is not None:
                    assert abs(L / H ** (m - 1) / known - 1) < D(".0001")
                potential = {ij: w + ij[1] ** 2 - ij[0] ** 2 for ij, w in edge.items()}
                assert abs(score(n, potential, triples, H) / B - 1) < D("1e-30")
            if name == "C3" and theta == D(".5"):
                assert abs(B - 2 / H * ((1 - (-3 * H / 2).exp()) / 3) ** 2) < D("1e-49")
            print(
                "  ",
                theta,
                H,
                *[
                    "%.10g" % v
                    for v in (B / H ** (m - 1), L / H ** (m - 1), B / (c * L), B / gain)
                ],
            )


def ring(n, forward=1, backward=1):
    q, e = {}, {}
    for x in range(n):
        y = (x + 1) % n
        q[x, y], q[y, x] = forward, backward
        e[x, y] = int(y == 0)
        e[y, x] = -e[x, y]
    return q, e


def other_cases():
    for n in range(3, 10):
        m = (n + 1) // 2
        k = (D(2) if n % 2 else D(".5")) / factorial(m)
        scan(n, *ring(n), "C" + str(n), m, k)
    q, e = ring(4)
    for x in (0, 1):
        q[x, x + 1] = q[x + 1, x] = 2
    scan(4, q, e, "C4 unequal reversible", 2, D(".45"))
    for n in (4, 5, 6):
        m = (n + 1) // 2
        k = (D(2**m + 1) if n % 2 else D(2**m) / (2**m + 1)) / factorial(m)
        scan(n, *ring(n, 2, 1), "C%d driven" % n, m, k)
    q, e = ring(5, 2, 1)
    for x, y in ((0, 5), (5, 6), (6, 0)):
        q[x, y], q[y, x] = 1, 3
        e[x, y] = e[y, x] = 0
    scan(7, q, e, "triangle + pentagon, pentagon winding", 3)
    q, e = ring(6, 2, 1)
    q[0, 3], q[3, 0] = 3, 2
    e[0, 3], e[3, 0] = 2, -2
    scan(6, q, e, "chorded C6 mixed transport", 2)
    q = {}
    e = {}
    for i in range(1, 5):
        for j in (0, 5):
            q[i, j], q[j, i] = i, 1 + (j + i) % 3
            e[i, j] = i if j == 5 else 0
            e[j, i] = -e[i, j]
    scan(6, q, e, "K2,4 multiple ties", 2)


def check_graph(n, links):
    """Exact coefficients computed separately for every starting state.
    Route pair side: leading term from all ordered path pairs.
    Triple side: shortest segment weights plus minimizing over length-m endpoints.
    """
    adj = [[] for _ in range(n)]
    for i, j in links:
        adj[i].append(j)
        adj[j].append(i)
    dist = {}
    for i in range(n):
        todo = deque([i])
        dist[i, i] = 0
        while todo:
            a = todo.popleft()
            for b in adj[a]:
                if (i, b) not in dist:
                    dist[i, b] = dist[i, a] + 1
                    todo.append(b)
        if any((i, j) not in dist for j in range(n)):
            return None
    if len(links) == n - 1:
        return []
    q = {(a, b): 1 + (3 * a + b + a * b + n) % 5 for a in range(n) for b in adj[a]}
    upto = (n + 1) // 2
    paths = defaultdict(list)

    def walk(x, y, links_so_far, k, p):
        paths[x, y].append((k, links_so_far, F(p, factorial(k))))
        if k < upto:
            for z in adj[y]:
                walk(x, z, links_so_far + [(y, z)], k + 1, p * q[y, z])

    for x in range(n):
        walk(x, x, [], 0, 1)
    checks = []
    targets = [{(x, y): ((x + 2) * (y + 3) + 1) % 7 - 2 for x, y in links}]
    targets.extend([{ij: 1} for ij in links])
    for target in targets:

        def add(edge):
            i, j = edge
            return target.get((i, j), 0) - target.get((j, i), 0)

        rows = {
            ij: [(d, sum(map(add, seq)), w) for d, seq, w in ll]
            for ij, ll in paths.items()
        }
        m = upto + 1
        A = {}
        b = {}
        for ij, w in rows.items():
            s = dist[ij]
            if s > upto:
                continue
            A[ij] = sum(p for k, r, p in w if k == s)
            b[ij] = next(r for k, r, p in w if k == s)
            for k, r, p in w:
                if b[ij] != r:
                    m = min(m, k)
        if m > upto:
            continue
        kp = [F(0)] * n
        for (x, z), w in rows.items():
            d = dist[x, z]
            if d > m:
                continue
            for k, r, p in w:
                if k > m:
                    continue
                for j, s, v in w:
                    if k + j == d + m and r != s:
                        kp[x] += p * v * (r - s) ** 2 / (2 * A[x, z])
        assert sum(kp) > 0
        for theta in (F(1, 2), F(1, 4)):
            observed = [F(0)] * n
            for x, z in product(range(n), repeat=2):
                d = dist[x, z]
                if d > m:
                    continue
                w = []
                for y in range(n):
                    i, j = dist[x, y], dist[y, z]
                    if i * j == 0 or i + j != m:
                        continue
                    w.append(
                        (
                            A[x, y] * A[y, z] * theta**i * (1 - theta) ** j,
                            b[x, y] + b[y, z],
                        )
                    )
                if not w:
                    continue
                pred = (
                    b[x, z]
                    if d < m
                    else sum(p * r for p, r in w) / sum(p for p, r in w)
                )
                observed[x] += sum(p * (r - pred) ** 2 for p, r in w)
            c = 1 - theta**m - (1 - theta) ** m
            assert observed == [c * v for v in kp], (links, theta, observed, kp)
        checks.append(m)
    return checks


def exhaustive():
    graphs = cyclic = by_start = 0
    orders = Counter()
    for n in (3, 4, 5):
        edges = list(combinations(range(n), 2))
        for mask in range(1 << len(edges)):
            links = [e for j, e in enumerate(edges) if mask >> j & 1]
            out = check_graph(n, links)
            if out is None:
                continue
            graphs += 1
            cyclic += bool(out)
            orders.update(out)
            by_start += 2 * n * len(out)
    print(
        "Connected graphs",
        graphs,
        "cyclic",
        cyclic,
        "nonzero graph-target pairs by order",
        dict(orders),
        "exact equalities by start and split",
        by_start,
    )
    assert graphs == 770 and cyclic == 626 and by_start == 37728


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable the numerical checks.")
    exhaustive()
    other_cases()
