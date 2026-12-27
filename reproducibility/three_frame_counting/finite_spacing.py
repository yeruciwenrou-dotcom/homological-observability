"""Equilibrium triangle and pentagon, Appendix F.7.

The only step sizes used here are s = qh = 0.05 and 0.025. At those sizes
the Taylor and uniformization sums converge rapidly. Each computes the
characteristic matrix of the error relative to shortest completion.
"""

from cmath import exp
from collections import deque
from itertools import combinations, permutations
from math import pi

VERTICES = range(7)
RINGS = {3: (0, 1, 2), 5: (0, 3, 4, 5, 6)}
NEIGHBORS = [[] for _ in VERTICES]
for ring in RINGS.values():
    for i, j in zip(ring, ring[1:] + ring[:1]):
        NEIGHBORS[i].append(j)
        NEIGHBORS[j].append(i)


def path(start, end):
    """The two odd rings share just one vertex, so the shortest path is unique."""
    queue = deque([[start]])
    while queue:
        route = queue.popleft()
        if route[-1] == end:
            return route
        for k in NEIGHBORS[route[-1]]:
            if k not in route:
                queue.append(route + [k])
    raise ValueError("Unreachable endpoint")


PATHS = [[path(i, j) for j in VERTICES] for i in VERTICES]
IDENTITY = [[int(i == j) for j in VERTICES] for i in VERTICES]


def multiply(a, b):
    cols = list(zip(*b))
    return [[sum(x * y for x, y in zip(row, col)) for col in cols] for row in a]


def taylor(generator, s):
    """Horner evaluation of the degree-18 Taylor polynomial of exp(sQ)."""
    matrix = IDENTITY
    for k in range(18, 0, -1):
        matrix = [
            [IDENTITY[i][j] + value * (s / k) for j, value in enumerate(row)]
            for i, row in enumerate(multiply(generator, matrix))
        ]
    return matrix


def uniformize(generator, s):
    """Poisson expansion using the largest escape rate, 4 in units of q."""
    step = [[IDENTITY[i][j] + generator[i][j] / 4 for j in VERTICES] for i in VERTICES]
    power = IDENTITY
    total = [[0j for _ in VERTICES] for _ in VERTICES]
    weight = exp(-4 * s)
    for n in range(24):
        for i in VERTICES:
            for j in VERTICES:
                total[i][j] += weight * power[i][j]
        power = multiply(power, step)
        weight *= 4 * s / (n + 1)
    return total


def kernel(g, s, angle, method):
    """Tilt jumps, exponentiate, then subtract the shortest-path increment.

    Moving the counting edge shifts both increments by the same endpoint
    term. We use a different edge for each exponential as a check.
    """
    ring = RINGS[g]
    edge = ring[1:3] if method is taylor else (ring[-1], 0)

    def mark(i, j):
        return int((i, j) == edge) - int((j, i) == edge)

    generator = [
        [
            (
                -len(NEIGHBORS[i])
                if i == j
                else (j in NEIGHBORS[i]) * exp(1j * angle * mark(i, j))
            )
            for j in VERTICES
        ]
        for i in VERTICES
    ]
    matrix = method(generator, s)
    for i in VERTICES:
        for j in VERTICES:
            route = PATHS[i][j]
            shortest = sum(mark(u, v) for u, v in zip(route, route[1:]))
            matrix[i][j] *= exp(-1j * angle * shortest)
    return matrix


def average(matrix, n):
    """Uniform initial distribution, summed final states: 1^T M^n 1 / 7."""
    vector = [1] * 7
    while n:
        if n & 1:
            vector = [sum(x * y for x, y in zip(row, vector)) for row in matrix]
        n //= 2
        if n:
            matrix = multiply(matrix, matrix)
    return sum(vector).real / 7


def triple_probability(g, s, method):
    """Unconditional frequency per sliding window at equilibrium."""
    ring = RINGS[g]
    matrix = kernel(g, s, 0, method)
    p = 0.0
    for a, b, c in combinations(range(g), 3):
        if sorted((b - a, c - b, g + a - c)) == ([1, 1, 1] if g == 3 else [1, 2, 2]):
            for i, j, k in permutations((ring[a], ring[b], ring[c])):
                p += (matrix[i][j] * matrix[j][k]).real / 7
    return p


def bounds(g, s, n, points, method):
    """Eq. (F.41). Use conjugacy to evaluate half the periodic grid."""
    if points <= 0 or points % 2 or n <= 0:
        raise ValueError("Use a positive interval count and a positive even grid size.")
    shortest = upper = 0.0
    for k in range(points // 2 + 1):
        matrix = kernel(g, s, 2 * pi * k / points, method)
        weight = (1 if k in (0, points // 2) else 2) / points
        shortest += weight * average(matrix, n)
        # Elementwise moduli before the product bound any record-wise decision.
        upper += weight * average([[abs(x) for x in row] for row in matrix], n)
    return shortest, upper
