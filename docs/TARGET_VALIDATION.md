# Target-task assessment

Target diagnosis helps decide whether existing records answer a research question.
Readout design finds minimum additions within a declared candidate pool and
returns exact reconstruction certificates. This assessment checks those tasks
against independent calculations, simple alternatives and paired DFR records.
It accompanies the [task guide](TARGET_TASKS.md),
[technical derivation](TARGET_THEORY.md) ([PDF](TARGET_THEORY.pdf)) and
[Scientific ML application](SCIENTIFIC_ML.md).

## Repeat the assessment

With the [development environment](../CONTRIBUTING.md#development-environment)
activated, run from the repository root:

```bash
python tools/assess_target_tasks.py --output-dir target-assessment
```

Use a new output directory. The script saves correctness, baseline and record
results separately, then an `assessment.json` containing all results, environment,
source SHA-256 and stage timings. The committed
[measurement record](../results/target_task_assessment.json) identifies the
source that produced this summary. The source digest covers Python files in
`src/`, `tools/` and `tests/`, in the script's documented traversal order.

## Correctness and simple alternatives

An independent `Fraction` elimination works directly on edge cochains modulo
gradients, without calling the product's cycle-basis or Smith routines. It
exhausts every candidate subset for 29 cases: two DFR tasks, the bridge, theta
and minimal example graphs, and 24 seeded integer-cochain cases. Two tree
orders agree on feasibility, minimum cardinality and every tied solution.
Edge-chain ambiguity witnesses and all returned decoders are checked against
the original cochains. Existing regression tests additionally exercise integer
image legality, saturated kernels, endpoints, distinct instrument IDs and limits.

The baseline comparison uses the same task and candidate pools. Deletion and
target-deficit greedy selection each run in forward, reverse and seeded orders.

| Task | Exact minimum additions | Minimum choices | Observed ordered baselines |
| --- | ---: | ---: | --- |
| DFR, W already recorded | 1 | 2 | All six runs also find one addition |
| DFR, no fixed counters | 2 | 3 | Deletion finds two; greedy finds two or five |
| DFR, W fixed and a direct target counter available | 1 | 3 | All runs find one addition, including direct recording |
| Constructed deletion-order example | 1 | 1 | Reverse deletion retains two; other deletion orders find one |

The final row uses a constructed cochain system to exhibit deletion-order
dependence. In the DFR cases, several ordered searches also attain the exact
minimum. A short rank/enumeration script can solve a fixed small problem;
the package combines that calculation with input validation, legal-record
evaluation, reconstruction certificates and replay.

The existing `compare` workflow independently identifies that adding DeltaW to
W strictly refines the full-history information. Native `analyze_target` answers
the focused sufficiency question directly. Their output responsibilities differ,
as do those of a rank-only script and certificate-producing design. The recorded
times describe each workflow with its own outputs.

## Paired records and reconstruction

The same 64 bundled natural trajectories, snapshots and split IDs are used for
each scheme. Both sufficient schemes reconstruct all 64 targets without error.
Storage totals cover all 64 trajectories. The compact JSON also includes
snapshots and trajectory IDs.

| Scheme | Counters per trajectory | Counter bytes (signed int64) | Compact JSON bytes |
| --- | ---: | ---: | ---: |
| W | 1 | 512 | 18,885 |
| W + W_ON | 2 | 1,024 | 19,466 |
| All candidates | 6 | 3,072 | 21,492 |

Using two instead of six counters reduces the counter payload by 66.7%, or the
whole JSON record by about 9.4% under this encoding. Snapshot storage remains.
W + S0 also uses two counters. Two trajectories give identical inputs but have
target counts of 0 and 2, so these counters do not determine the target. Channel choice matters as well as count.

A direct DeltaW accumulator, the two-counter scheme and the six-counter scheme
are timed on the same event trajectories. If all events are available and only
DeltaW is needed, direct accumulation is a natural choice. The design task is
useful when channels are restricted, records already exist, or measurements
must serve several questions. Instrument costs enter through the physical
recording design.

The [prediction tutorial](SCIENTIFIC_ML.md) reports results for the constructed ambiguity pair
separately from those for the natural trajectories. It accepts predictions from
a user's model.
The measurements here cover exact reconstruction and recording overhead.
A training comparison can use the paired observation schemes with the same
model, training procedure and evaluation split.

## Scale and budgets

Measurements use Linux x86-64, Python 3.12.14, SymPy 1.14.0 and NetworkX 3.6.1.
Each scale point runs in a fresh process on a shared host. The constructed
triangle families vary cycle rank beta, candidate count m, target count q and
integer size. They are reproducible resource probes, separate from the DFR case.

| beta / m / q | Subsets examined | Wall time, seconds | Result |
| --- | ---: | ---: | --- |
| 2 / 4 / 1 | 4 | 0.02 | Complete; minimum 1, 2 ties |
| 4 / 8 / 2 | 36 | 0.04 | Complete; minimum 2, 4 ties |
| 8 / 12 / 2 | 78 | 0.08 | Complete; minimum 2, 4 ties |
| 8 / 12 / 4 | 793 | 0.89 | Complete; minimum 4, 16 ties |
| 16 / 16 / 4 | 2,516 | 5.93 | Complete; minimum 4, 1 tie |
| 16 / 16 / 4, two-second budget | 967 | 2.00 | Search limited; partial result retained |

Peak process RSS is about 123–124 MiB in these probes, including Python and
imports. The raw record separates
coordinate preparation, rank decisions, certificates, optional explanation and
JSON encoding. Deterministic replay agrees for non-time-limited results.

Additional probes verify subset and output caps, a matrix-size rejection before
search, 1,024-bit coefficients, and an explanation limit that preserves a complete
core result. A discovered minimum, all ties, returned certificates and optional
explanation have separate completion fields. Each field records the work
completed before the limit.

The current defaults remain 10,000 subsets, 100 returned solutions, 100,000
matrix entries, 4,096-bit integers, 30 cooperative seconds and 10,000 explanation
cycles. The measured small pools are suitable starting examples. General subset
search is combinatorial, with cost depending on the candidate cochains, target
rank and integer sizes as well as pool size. Review
partial-result fields before raising a budget. `max_seconds` is checked between
exact operations, so one atomic operation can overrun it. Applications needing
a hard deadline should run the task in a separate process with an external timeout.
