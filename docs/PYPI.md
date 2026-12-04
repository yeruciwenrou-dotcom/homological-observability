# Homological Observability

**Homological observability** is the recoverability of a system's accumulated cycle history from finite-resolution observations, arising because physical evolution unfolds in continuous time while every real measurement is finite.

This package provides a general-purpose, open-source toolkit for studying **homological observability** in Markov jump networks. With your own network and calibrated detector model, you can diagnose hidden cycles, infer accumulated counts from noisy records, and compare sensors or sampling schedules before the next run.

The toolkit is based on the framework introduced by Liu, Tian, Wu, and Cheng in *[Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)*, and extends it from idealized graphs to realistic, noisy experiments.

[Physical interpretation](#physical-interpretation) · [Research questions](#research-questions) · **[Install](#install)** · [Examples](#worked-examples-across-domains) · [Python API](#python-api) · [Paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

**Exact integer observability beyond real rank.** Compute integer cycle lattices, hidden directions, finite torsion quotients, asymptotic sampling thresholds, and critical-limit recovery on any connected graph. Capture trajectory ambiguities that persist even at thermal equilibrium and that real linear rank or scalar summaries miss ([analyze a network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) · [bridge study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) · [critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md)).

**Rate-free target auditing and parallel-channel separation** *(extended in 2.3)*. Before fitting transition rates or training an ML predictor, prove whether existing readouts fix an integer target or distinguish competing single-step mechanisms (such as an ATP-driven step and a thermal slip), inspect concrete ambiguity witnesses, and select the smallest separating sensor set ([target and sensor guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md) · [scientific ML](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml)).

**Count inference from realistic, noisy detectors** *(new in 2.3)*. Go beyond idealized noiseless snapshots to infer accumulated counts from irregular or missing frames, per-frame detector likelihoods, piecewise-constant rates, finite-efficiency dark-count counters, and candidate rate models. Keep one calibrated record fixed in `ChannelExperiment` and `RecordStudy` to test different targets or missed nonzero-count costs without acquiring new data ([try a finite record](#try-a-finite-record) · [Python API](#python-api)).

**Quantitative measurement design before the next run** *(new in 2.3)*. Predict how adding a frame, changing acquisition times, or choosing a different counter lowers expected error on a newly prepared trajectory. See how the winning sensor flips between net transport and total activity ([two-contact comparison](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#which-sensor-wins-depends-on-your-target)) or shifts with missed nonzero-count penalties ([six-time study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time)).

**Direct import of your own data and models, with replayable archives** *(new in 2.3)*. Start from raw CSV or NumPy tables with `onboard` for immediate displacement and plateau analysis, or set `goal` to `physical_count` for an editable `posterior_request` draft and `missing_inputs` calibration checklist without fabricating unobserved channels. Import [upstream fitted transition matrices or generators](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator), use `--save-template` and 22 versioned JSON schemas for manual or AI-assisted setup, and verify saved runs across machines with `replay` ([import and agent guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md)).

## Physical interpretation

**Knowing the dynamical law does not tell you which history actually occurred.** Even with exact transition rates and noiseless snapshots, a finite-time record maps distinct trajectories onto the same observation. Here a detector on a three-state ring records A and then B: both the direct jump and the detour A → C → B fit those readings while differing by one closed loop.

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](https://raw.githubusercontent.com/yeruciwenrou-dotcom/homological-observability/release/2.3-candidate/docs/snapshot_ambiguity.svg)

Across many sampling intervals these missed loop differences add as integers, so first integer homology emerges directly from finite temporal access. Even at thermal equilibrium under detailed balance, where mean currents and steady-state entropy production both vanish, two readings of state A one second apart at unit rate 1 s⁻¹ still leave a **15.83%** chance of nonzero net winding. Homological observability does not require nonequilibrium driving or dissipation.

Because longer observation also lengthens the history to recover, taking δ → 0 alone is not enough: resolution must sharpen fast enough to keep pace with the growing history. On its minimal idealized model (fixed bidirectional graph with known rates, regular noiseless snapshots, and exact integer counters), the [paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes) shows that the cumulative exposure Tδ<sup>m−1</sup> of the earliest hidden cycle layer m drives a sharp transition from asymptotic exact recovery, through a critical posterior law, to supercritical diffusion with logarithmic residual entropy growth. Because physical counts are integers, real linear rank misses essential structure: at the same critical scale Tδ → 1, optimal winding recovery is **46.58%** on a three-state ring versus **67.37%** on a four-state ring, and in the 35-state [critical experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) at θ = 1/2, a single **torsion parity** readout raises joint recovery from **54.56%** to **97.66%** (versus **55.87%** for free winding).

Real experiments add parallel physical channels sharing the same visible state transition (such as opposite electron transfers on a two-contact island or an ATP step versus a thermal slip) and imperfect, noisy, or irregularly timed detectors, which fold distinct trajectories into the same record in the same way. **Version 2.3 brings this framework out of the idealized model and directly into realistic, noisy experiments**, making it practical for real recordings and measurement design.

<a id="research-tasks"></a>
<a id="user-content-research-tasks"></a>
<a id="choose-a-task"></a>
<a id="user-content-choose-a-task"></a>
<a id="what-you-can-do"></a>
<a id="user-content-what-you-can-do"></a>
<a id="research-questions"></a>
<a id="user-content-research-questions"></a>

## Research questions

| Question | Start here |
| --- | --- |
| Which cycles stay hidden as sampling changes? | [Analyze a network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) · [Compare counters](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) |
| Can two histories give the same readout but different target counts? | [Graph targets](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| Which counts fit this recorded trajectory? | [State snapshots](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#use-your-own-model) · [Noisy frames](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) |
| Would another frame or a different counter lower error on the next run? | [Plan a measurement](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Score it on recordings](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings) |
| Which winding or parity values fit a critical observation? | [Critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) |
| Do my features determine a prediction target? | [Scientific ML](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml) |

To work with your own measurements, [import a table and replay the analysis](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md). To verify the paper's calculations, [reproduce the frozen reference results](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#reproduce-the-paper-evidence).

<a id="new-in-23"></a>
<a id="user-content-new-in-23"></a>
<a id="new-in-23-release-candidate"></a>
<a id="user-content-new-in-23-release-candidate"></a>

## New in 2.3 (release candidate)

Version 2.3 brings homological observability out of idealized noiseless snapshots into realistic, noisy experiments: adding rate-free parallel-channel diagnosis, imperfect and dark-count detector inference, prospective measurement planning, direct table and upstream-model import, and cross-machine replay verification. See the [full changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) for all user-visible changes.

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
alarms; run the first [Python example](#python-api) to inspect both decisions on
the same 51 frames). Adding a 5 ms frame on a new 20 ms run lowers predicted
wrong-count risk from 25.20% to 23.85%.

For your own model, import a raw table with `onboard` (use the `physical_count` goal
for an editable request draft and calibration checklist), or export a template with
`homological-observability posterior --example triangle --save-template my-ring.json`,
edit it, run `homological-observability posterior my-ring.json --output-dir my-ring`,
and verify with `homological-observability replay my-ring --output-dir my-ring-replayed`.

## Worked examples across domains

The package applies to any finite-state Markov jump network with cumulative
integer targets; bundled cases span active matter, mesoscopic transport,
single-molecule biophysics, and scientific ML ([full provenance and licenses](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)):

- **Air-table chiral spinners** (50,575 held-out 1 s windows, 30 Hz reference,
  Li et al., *Commun. Phys.* 2024): adding a midpoint frame reduces integer
  crossing error from 37.02% to 11.18% for the fitted model (prospective
  estimate: 20.56% → 9.98%) and from 32.75% to 8.08% for a same-information
  frequency baseline; thinning the scoring reference to 2 Hz changes 14,027
  labels and reverses the apparent gain for the baseline ([spinner study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)).
- **Double dot and two-contact island.** The double dot uses published rates and simulated detector frames. The [island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md) is an illustrative unit-rate model with ideal charge readout. For net drain transfer the signed source counter gives zero expected error. For total crossings, source clicks give the lowest error (1.08%).
- **MINFLUX kinesin & six-state motor** (measured K28C trace, Wirth et al.,
  *Commun. Biol.* 2024; Liepelt & Lipowsky, *PRL* 2007): [import the measured trace](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) to examine mechanical displacement (331 localizations from 1,202 source rows) without fabricating hidden chemical channels. A separate six-state model fixes one net ATP hydrolysis given endpoints 1 and 4, zero net mechanical steps, and zero net count on one chemical edge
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
revising the query or missed nonzero-count cost:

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
