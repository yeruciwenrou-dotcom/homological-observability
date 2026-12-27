"""Recompute the equilibrium timing and exact-count probabilities in Eq. (F.46)."""

import subprocess
import sys
from argparse import ArgumentParser
from decimal import Decimal
from itertools import product
from math import cos, exp, pi
from pathlib import Path

import finite_spacing as fs
import protocol

# The last four entries are reference outputs only. N is independently derived
# from the population triple probability before the integrals are evaluated.
REFERENCE = (
    (3, 5, 1155, "5.7750", "0.445904", "0.448436"),
    (5, 5, 41348, "206.7400", "0.437547", "0.439292"),
    (3, 2.5, 4157, "10.3925", "0.456073", "0.457356"),
    (5, 2.5, 298434, "746.0850", "0.451399", "0.452269"),
)


def check_protocol():
    for g, ring in fs.RINGS.items():
        events = 0
        for states in product(fs.VERTICES, repeat=3):
            hit, _ = protocol.triples(states, g)
            valid = False
            if len(set(states)) == 3 and set(states) <= set(ring):
                a, b, c = sorted(ring.index(i) for i in states)
                valid = sorted((b - a, c - b, g + a - c)) == (
                    [1, 1, 1] if g == 3 else [1, 2, 2]
                )
            assert hit == valid, (g, states)
            events += hit
        assert events == (6 if g == 3 else 30)
        for (i, j), route in protocol.PATH.items():
            assert [i] + [v for _, v in route] == fs.PATHS[i][j]
            assert protocol.MARK[g, i, j] == -protocol.MARK[g, j, i]
        assert protocol.winding(ring + (0,), g) == (g, 1)
        assert protocol.winding(reversed(ring + (0,)), g, True) == (g, -1)
    assert protocol.triples([0, 1, 2, 0, 1, 0], 3) == (3, 4)
    assert protocol.triples([0, 3, 5, 0, 3], 5) == (3, 3)
    # The same snapshots can conceal a two-step detour before frame 2.
    assert protocol.winding([0, 1, 2, 2, 0], 3) == (4, 1)
    assert protocol.winding([0, 2, 1, 2, 2, 0], 3, True) == (5, 0)


def row(g, ms):
    s = 10 * ms / 1000
    p = fs.triple_probability(g, s, fs.taylor)
    n = protocol.plan(*p.as_integer_ratio(), g)
    assert abs(p - fs.triple_probability(g, s, fs.uniformize)) < 1e-12 * p
    a, b = fs.bounds(g, s, n, 128, fs.taylor)
    c, d = fs.bounds(g, s, n, 256, fs.uniformize)
    assert 0 <= a <= b <= 1 and 0 <= c <= d <= 1
    assert max(abs(c - a), abs(d - b)) < 2e-8, (g, ms, a, b, c, d)
    assert (f"{a:.6f}", f"{b:.6f}") == (f"{c:.6f}", f"{d:.6f}")
    seconds = Decimal(str(ms)) * n / 1000
    return (g, ms, n, f"{seconds:.4f}", f"{a:.6f}", f"{b:.6f}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Also check the three-frame law and two-ring expansions.",
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to enable the numerical checks.")
    check_protocol()
    print("PASS: 686 triple classifications and 98 directed path marks")
    print("Eq. (F.46)   q = 10/s")
    print("ring   h_ms         N       seconds    shortest       upper")
    for ref in REFERENCE:
        actual = row(*ref[:2])
        assert actual == ref, (actual, ref)
        print("{:4} {:6} {:9} {:13} {:11} {:11}".format(*actual))
    limit = sum(exp(cos(2 * pi * k / 128) - 1) for k in range(128)) / 128
    assert abs(limit - 0.46575960759364) < 1e-13
    print(f"PASS: four rows on 128 and 256 angles. Limiting F(1) = {limit:.10f}")
    if args.full:
        for filename in ("three_frames.py", "two_rings.py"):
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-S",
                    str(Path(__file__).resolve().with_name(filename)),
                ],
                check=True,
                stdout=subprocess.PIPE,
                text=True,
            )
            print(result.stdout.splitlines()[0])
            print(f"PASS: {filename}")


if __name__ == "__main__":
    main()
