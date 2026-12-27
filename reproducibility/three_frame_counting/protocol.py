"""Calibration, prediction and scoring on the two rings (Section VIII C).

Labels follow 0-1-2-0 and 0-3-4-5-6-0. Net crossings 2->0 and
6->0 fix the same convention for the estimate and the reference.
Use an independent calibration trace at the same spacing as the
test trace. A reference must resolve every jump of the test trace.
"""

from argparse import ArgumentParser
from collections import deque
from fractions import Fraction
from itertools import product
from math import floor

RINGS = {3: (0, 1, 2), 5: (0, 3, 4, 5, 6)}
SETS = {
    3: {frozenset(RINGS[3])},
    5: {
        frozenset(row[i % 5] for i in (j, j + 1, j + 3))
        for row in [RINGS[5]]
        for j in range(5)
    },
}
NB = [set() for _ in range(7)]
for row in RINGS.values():
    for x, y in zip(row, row[1:] + row[:1]):
        NB[x].add(y)
        NB[y].add(x)


def frames(filename):
    with open(filename, encoding="utf-8") as f:
        for line in f:
            for token in line.split():
                x = int(token)
                if x not in range(7):
                    raise ValueError("Labels must be integers from 0 to 6.")
                yield x


def steps(a, b):
    queue = deque([(a, ())])
    seen = {a}
    while queue:
        x, edges = queue.popleft()
        if x == b:
            return edges
        for y in sorted(NB[x] - seen):
            seen.add(y)
            queue.append((y, edges + ((x, y),)))
    raise ValueError("Disconnected graph")


PATH = {(i, j): steps(i, j) for i, j in product(range(7), repeat=2)}


def increment(g, i, j):
    edge = RINGS[g][-1]
    return int(i == edge and j == 0) - int(i == 0 and j == edge)


MARK = {
    (g, a, b): sum(increment(g, i, j) for i, j in path)
    for (a, b), path in PATH.items()
    for g in RINGS
}


def triples(states, g):
    """Count overlapping triples. The denominator includes every window."""
    window = deque(maxlen=3)
    total = hits = 0
    for x in states:
        window.append(x)
        if len(window) == 3:
            total += 1
            hits += frozenset(window) in SETS[g]
    if total == 0:
        raise ValueError("At least three frames are needed.")
    return hits, total


def plan(hits, total, g):
    """Choose N for z_g close to one (8.4), rounding half up."""
    if not 0 <= hits <= total or g not in RINGS:
        raise ValueError("Invalid calibration counts or ring.")
    if hits <= 0:
        raise ValueError("No qualifying triples. Use a longer calibration trace.")
    c = 2 if g == 3 else 6
    return floor(Fraction(total * c, hits) + Fraction(1, 2))


def winding(states, g, resolved=False):
    """Return the number of intervals and the signed count on the selected ring."""
    it = iter(states)
    a = next(it, None)
    n = value = 0
    for b in it:
        if resolved and b != a and b not in NB[a]:
            raise ValueError("Reference contains a non-edge transition.")
        value += MARK[g, a, b]
        n += 1
        a = b
    if n == 0:
        raise ValueError("At least two entries are required.")
    return n, value


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["calibrate", "report", "reference"])
    parser.add_argument("ring", type=int, choices=[3, 5])
    parser.add_argument(
        "file", help="Whitespace-separated state labels in chronological order"
    )
    args = parser.parse_args()
    try:
        states = frames(args.file)
        if args.mode == "calibrate":
            hits, total = triples(states, args.ring)
            n = plan(hits, total, args.ring)
            print("hits", hits, "windows", total, "p", hits / total)
            print("intervals", n, "frames", n + 1)
        else:
            n, x = winding(states, args.ring, args.mode == "reference")
            print(args.mode, "entries", n + 1, "winding", x)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
