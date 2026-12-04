# Homological Observability

**Homological observability is the recoverability of a system's accumulated
cycle history from observations with finite temporal resolution.**

Its physical origin lies in the fact that physical evolution unfolds in continuous time, while every real measurement is finite.

A detector can read the same state twice even though the system has completed a whole cycle between the two readings. In a real instrument, noisy frames and parallel transition channels can likewise hide different histories in the same record.

*Which part of that history can this instrument recover?*

`homological-observability` is a **general-purpose open-source research package for homological observability** in continuous-time Markov jump processes. It brings exact integer analysis and finite-time inference to your own networks, calibrated detectors, and measurement tables.

> **Paper:** Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026).
> *[Stochastic Histories at Finite Temporal Resolution: Homological Observability
> and Information Phase Diagrams in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)*

[Research questions](#research-questions) · [Install](#install) · [Python API](#python-api) · [Paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

## Physical interpretation

Even when transition rates are known
exactly, different routes between two snapshots can yield the same readings
while differing by a complete cycle.

Here the detector reads A and then B. Both the direct jump and the route through C fit those readings.

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](https://raw.githubusercontent.com/yeruciwenrou-dotcom/homological-observability/release/2.3-candidate/docs/snapshot_ambiguity.svg)

Now consider two readings at the **same** state. At thermal equilibrium under detailed balance, mean
currents and steady-state entropy production vanish, yet an individual run can
still accumulate net turns between snapshots. On a symmetric three-state ring
with each directed rate 1 s⁻¹, observing the same state one second apart leaves
a **15.83% probability of nonzero net winding**.

Longer observation provides more snapshots while lengthening the history to
recover. **The theory establishes an information phase diagram, sharp sampling
thresholds, and critical conditional laws** (for a known fixed generator on a
finite connected simple graph with positive bidirectional rates, stationary
preparation, regular noiseless snapshots, and exact integer counters). If the first hidden layer is m, its cumulative exposure scales as T × δ^(m−1). Changes in the slope of residual entropy growth reveal the hidden directions added at each layer.

On unit-rate symmetric rings at the shared critical scale Tδ → 1, optimal mean
integer-winding recovery is **46.58% on a three-state ring** versus **67.37% on
a four-state ring**, because opposite-vertex snapshots on the four-cycle reveal
when a route choice occurred. In the [35-state critical experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md)
at θ = 1/2, averaging over opportunity counts and readouts gives joint recovery
of **54.56%** with no auxiliary readout, **55.87%** with free winding alone,
and **97.66%** with torsion parity alone—a finite-order quotient factor that
ordinary real rank misses.

Real instruments add parallel physical channels and noisy detectors: on a
single-electron island, an electron entering through the source and leaving
through the drain produces the same empty–filled–empty charge trace and single
source click as the reverse transfer. The package carries the same
history-recovery logic to finite experiments with calibrated detectors and
candidate models.

<a id="research-tasks"></a>
<a id="user-content-research-tasks"></a>

<a id="what-you-can-do"></a>
<a id="user-content-what-you-can-do"></a>

## Research questions

**Hidden cycles.** Find which integer cycles the snapshots miss. On finite, connected simple graphs, compute the sampling thresholds under the [paper’s assumptions](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md#how-local-ambiguity-accumulates).

**Target and sensor choice.** Determine whether a graph readout fixes a target, or which parallel single events a sensor can distinguish. Inspect two histories that agree on the observations.

**One recorded trajectory.** Infer an accumulated count from calibrated detector frames. Change the target or the cost of a missed event on those same readings.

**The next experiment.** Compare an extra frame with an extra counter before acquiring another trajectory. Save a finite-record analysis or protocol comparison and replay it on another machine.

| Question | Where to investigate |
| --- | --- |
| Which cycles stay hidden as sampling changes? | [Analyze a network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) · [Compare counters](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) |
| Can two histories give the same readout but different target counts? | [Graph targets](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| Which counts fit this recorded trajectory? | [State snapshots](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#use-your-own-model) · [Noisy frames](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) |
| Would another frame or a different counter reduce error on the next run? | [Plan a measurement](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Score it on recordings](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings) |
| Which winding or parity values fit a critical observation? | [Critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) |
| Do my features determine a prediction target? | [Scientific ML](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml) |

To work with your own measurements, [import a table and replay the analysis](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md). To check the paper’s calculations, [reproduce the reference results](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#reproduce-the-paper-evidence).

## New in 2.3 (release candidate)

- **Parallel channels and noisy single-record inference.** Diagnose single-step
  substitutions without rates, estimate counts from irregular noisy detector
  frames and candidate models, and revise queries or missed-count costs on the
  same acquisition.
- **Prospective measurement design, table import, and replay.** Compare extra
  frames or sensors on a newly prepared trajectory before collecting data,
  import tables with exact clocks, track weight provenance across runs, and
  replay archives across machines.
- **Target-dependent sensor choice.** In the [unit-rate two-contact island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md), start with known charge and ideal charge readings at 0.1 and 0.2 s. For net drain transfer the charge-only error is 16.58%. Total source clicks lower it to 1.55%; exact signed source current fixes the answer (0%). For total crossings the same three errors are 17.27%, **1.08%**, and 1.65%.

See the [full changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md).

## Install

Use Python 3.11–3.13. Download the [candidate source](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/release/2.3-candidate)
using **Code → Download ZIP**, open the directory containing `pyproject.toml`,
and install in an activated virtual environment:

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. For earlier releases, see the
[2.2.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md),
[2.1.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install),
[2.0.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md),
and [format history](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md#reading-earlier-records).

## Try a finite record

Estimate the net electron count across the middle junction of a double quantum
dot (51 simulated frames, physical rates from [Singh et al.](https://doi.org/10.1103/PhysRevLett.122.230602),
three illustrative detector models), then compare adding a frame on a newly
prepared 20 ms trajectory using precomputed detector weights:

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

The best integer count is zero (52.77%); nonzero probability is 47.23% (report
zero under equal costs, nonzero when missing a nonzero count costs five false
alarms—run the first [Python example](#python-api) to inspect both decisions on
the same 51 frames). Adding a 5 ms frame on a new 20 ms run lowers predicted
wrong-count risk from 25.20% to 23.85%.

For your own model, export a template with
`homological-observability posterior --example triangle --save-template my-ring.json`,
edit it, run `homological-observability posterior my-ring.json --output-dir my-ring`,
and verify with `homological-observability replay my-ring --output-dir my-ring-replayed`.

## Worked examples across domains

These examples show how to formulate cumulative-count questions on finite-state jump networks ([full provenance and licenses](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)):

- **Air-table chiral spinners** (50,575 held-out 1 s windows, 30 Hz reference,
  Li et al., *Commun. Phys.* 2024): adding a midpoint frame reduces integer
  crossing error from 37.02% to 11.18% for the fitted model (prospective
  estimate: 20.56% → 9.98%) and from 32.75% to 8.08% for a same-information
  frequency baseline; thinning the scoring reference to 2 Hz reverses the
  apparent gain for the baseline ([spinner study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)).
- **Double dot and two-contact island.** The double dot uses published rates and simulated detector frames. The [island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md) is an illustrative unit-rate model with ideal charge readout.
- **MINFLUX kinesin & six-state motor** (measured K28C trace, Wirth et al.,
  *Commun. Biol.* 2024; Liepelt & Lipowsky, *PRL* 2007): [import the measured trace](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) to examine mechanical displacement (331 localizations from 1,202 source rows). A separate six-state model fixes one net ATP hydrolysis given endpoints 1 and 4, zero net mechanical steps, and zero net count on one chemical edge
  ([kinesin example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target)).
- **F₁-ATPase rotary catalysis** (972-state quotient, 8,856 channels, Chen &
  Grubmüller, *Nat. Commun.* 2026): compute an outward Fourier posterior
  enclosure on hypothetical masks ([Fourier enclosure](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Flashing ratchet (DFR)**: diagnose target sufficiency for `DeltaW = W_ON − W_OFF`
  (where `W_ON` and `W_OFF` count signed crossings of fixed cuts while ON and
  OFF), evaluate external ML predictions, and compare 8-snapshot protocols
  (39.95% → 15.42% → 0% mean risk) ([scientific ML guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md)).

## Try a counter comparison

Compare signed edge counters on a four-state ring and a seven-state ring joined
by a bridge:

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter x on the four-state ring | 4 | 1 |
| Counter y on the seven-state ring | 2 | 1 |

Counting the short ring postpones the first unresolved cycle direction to layer
four; the full study also exhibits a weighted counter that ties on scalar
metrics while retaining incomparable information, plus channel redundancy
([comparison guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md)).

## Analyze your own network and exact sampling requests

Use `homological-observability analyze my-model.json` or adapt
`bridge-study.json` with `compare` ([model guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md));
for dense graphs, pass `--backend generators --max-generators 1000`
([shortest-path generators](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CONVENTIONS.md#shortest-path-generators)).
Model and study format 2 accept exact fraction strings such as `"alpha": "1/3"`
for exact critical-layer classification.

## Python API

Use `ChannelExperiment` and `RecordStudy` to keep the acquisition fixed while
revising the query or missed-count cost:

```python
from homological_observability import ChannelExperiment, RecordStudy
from homological_observability.record_io import print_record_result, recording_example

request = recording_example("posterior", "noisy-double-dot")
device = ChannelExperiment.from_request(request)
study: RecordStudy = device.record(
    "double-dot-51",
    request["record"],
    target=request["target"],
    query=request["query"],
    weights=request["weights"],
)
integer = study.run()
event = study.revise(query={"kind": "nonzero"}).run()
costly_miss = study.revise(query={"kind": "nonzero", "false_negative": 5}).run()
print_record_result(event)
print_record_result(costly_miss)
```

Run the bundled bridge comparison directly in Python:

```python
import homological_observability as ho

study = ho.load_study_example("bridge")
comparison = ho.compare_configurations(study)
print(ho.render_comparison_text(comparison))
```

## Reproduce the paper evidence

```bash
homological-observability reproduce --check --output-dir generated_results
```

Successful verification prints `PASS: all calculation checks completed` and
`PASS: generated tables agree with frozen reference results`
([full verification guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#full-verification-from-source)).

## Documentation, theory, and citation

- [Overview and README](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md)
- [Paper map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md) · [Scientific scope](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md) · [Data sources](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)
- [Output contract](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md) · [Changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) · [Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues)

Cite the paper for theoretical results and the software for computations. For
full references and BibTeX, see the [citation guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#citation-and-license).
For computations made with version 2.2.0, cite its
[version DOI](https://doi.org/10.5281/zenodo.24422331); the
[software series DOI](https://doi.org/10.5281/zenodo.23329442) identifies all
releases.

Authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng. Code licensed
under MIT; bundled MINFLUX trace under CC BY 4.0 and F₁ channel export
includes MIT-licensed upstream material ([NOTICE](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/NOTICE)).
Paper licensed under CC BY 4.0.
