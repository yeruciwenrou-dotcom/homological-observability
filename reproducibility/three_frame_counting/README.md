# Exact counts from three-frame frequencies

How often can an observer count all turns on one ring from snapshots alone?
Consider a triangle (0–1–2–0) and a pentagon (0–3–4–5–6–0) sharing vertex 0.
Both directions of every edge have rate $q$. Start at equilibrium, with
probability $1/7$ on each vertex. The target is the signed winding of a
designated ring in one run.

## Reproduce the finite-spacing table

From this directory, with Python 3.11–3.13 and its standard library, run

```sh
python3 reproduce.py
```

The script computes the triple probabilities, chooses the number of intervals
and checks every row of Eq. (F.46) in *Stochastic Histories at Finite Temporal
Resolution: Homological Observability in Markov Jump Processes*. The time
unit here is the second and $q=10$ per second.

| Ring | Frame spacing (ms) | Intervals | Duration (s) | Shortest-path success | Upper bound on optimal success |
| --- | ---: | ---: | ---: | ---: | ---: |
| Triangle | 5 | 1,155 | 5.7750 | 0.445904 | 0.448436 |
| Pentagon | 5 | 41,348 | 206.7400 | 0.437547 | 0.439292 |
| Triangle | 2.5 | 4,157 | 10.3925 | 0.456073 | 0.457356 |
| Pentagon | 2.5 | 298,434 | 746.0850 | 0.451399 | 0.452269 |

Joining each pair of successive readings by the unique shortest path gives a
decision rule. Missed turns of opposite sign can cancel. The first probability
counts all cases in which the total is correct. The last column bounds the
success of **any** decision rule from the same snapshots. At finite spacing
the optimal success probability can lie between the two columns.

[The integrals](finite_spacing.py) average over possible records, using the
characteristic matrix of the counting error in Eq. (F.41). The calculation
uses a Taylor exponential on 128 angles and a Poisson expansion on 256
angles, with a different counting edge in each implementation. Both results
must agree at the displayed precision. These are numerical model predictions.
No experimental observations or Monte Carlo frequencies enter the table.

## Measure, predict and score a fresh run

Use a long, separate equilibrium recording at the **same** frame spacing $h$.
The denominator for both frequencies is the number of all overlapping
three-frame windows, including repeats and visits to the other ring.

- For $p_3$, count windows containing all three triangle vertices.
- For $p_5$, count three distinct pentagon vertices dividing the pentagon
  into arcs of lengths 1, 2 and 2 in cyclic order, up to rotation.
  All temporal orders count.

For the target $z_g$ near one in Eq. (8.4), round $2/p_3$ or $6/p_5$ to
the nearest integer $N$. A fresh trial needs $N+1$ snapshots. Neither this
choice of duration nor the shortest-path decision requires fitting $q$.
With sufficiently precise calibration and fine sampling the predicted
success probability approaches $F(1)=e^{-1}I_0(1)=0.4657596076$ on either
ring. The finite-spacing table uses population frequencies for the stated
model. Sampling error in a measured calibration adds uncertainty.

[The protocol](protocol.py) reads whitespace-separated integer labels.
The following tiny example illustrates the order of operations. It has just
one qualifying calibration window, far too little for statistical inference.
For the pentagon use `5` in place of `3`.

```sh
python3 protocol.py calibrate 3 example/calibration.txt
python3 protocol.py report 3 example/snapshots.txt
python3 protocol.py reference 3 example/jumps.txt
```

The example chooses four intervals. The snapshots give one turn, but the
jump-resolved record gives zero. A backward detour occurred before the second
frame. The positive counting edges are 2 → 0 and 6 → 0. Keep the signed
count fixed before inspecting the matching jump-resolved trace. That trace
must cover the same time span with the same endpoints. Its initial state
and every jump must be recorded. State labels alone cannot establish that
no jumps were missed. Repeat with independent trials to estimate success.

## Check the three-frame law and the critical limits

```sh
python3 reproduce.py --full
```

This also checks the variational law in Proposition 4.4 and the two-ring
expansions. [Three-frame coefficients](three_frames.py) compare path pairs
with the minimized three-frame statistic on all 770 connected labelled
simple graphs of orders 3 to 5, with 37,728 exact identities by starting
state and split. [The two-ring calculation](two_rings.py) uses outer span
$H=2h$ for equally spaced triples. Its expansions use $qH$, while the
finite-spacing integrals use $qh$. Run either script directly for details.
Run with assertions enabled.

For the critical limits, install [Homological Observability 2.3.0](https://doi.org/10.5281/zenodo.24876755)
in a Python 3.11–3.13 environment and run

```sh
python3 -m pip install homological-observability==2.3.0
python3 critical_limits.py
```

[The public API example](critical_limits.py) sets the rate to one in
dimensionless time. The first two rows use the two observation times from
Eq. (8.6). The last two ask for **both** counts at the same time, as in Fig. 5.

| Target | Extra readout | Layer | Critical parameter | Limiting success |
| --- | --- | ---: | ---: | ---: |
| Triangle | None | 2 | 7/3 | 0.4657596076 |
| Pentagon | None | 3 | 21/5 | 0.4657596076 |
| Both | x + y | 3 | 1 | 0.7993368742 |
| Both | 2x + y | 3 | 1 | 0.8938280218 |

At layer 3, $x+y$ leaves no further information about the pentagon
winding $y$. The second readout reveals its parity. With either readout,
knowing $y$ determines $x$. The example checks both ends of the software's
analytic truncation range at the precision shown. Floating-point rounding
is outside this range's error model.

The scripts here run from the repository. The 2.3.0 distribution retains
its original [finite-cycle benchmarks](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.3.0/PAPER_MAP.md#frozen-finite-cycle-evidence).
