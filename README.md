# Homological Observability

[![PyPI v2.2.0](https://img.shields.io/badge/PyPI-v2.2.0-007ec6?logo=pypi)](https://pypi.org/project/homological-observability/2.2.0/)
[![Software DOI: 10.5281/zenodo.24422331](docs/zenodo-doi.svg)](https://doi.org/10.5281/zenodo.24422331)
[![alphaXiv Paper](docs/alphaxiv-badge.svg)](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

**Homological observability is the recoverability of a system's accumulated
cycle history from observations with finite temporal resolution.**

Its physical origin lies in the fact that physical evolution unfolds in continuous time, while every real measurement is finite.

A detector can read the same state twice even though the system has completed a whole cycle between the two readings. In a real instrument, noisy frames and parallel transition channels can likewise hide different histories in the same record.

*Which part of that history can this instrument recover?*

For research on **homological observability in continuous-time Markov jump processes**, `homological-observability` provides a general-purpose, open-source toolkit. With your own network and detector model, you can identify hidden cycles, infer accumulated counts from noisy records, and compare designs for your next measurement.

> **Paper:** Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026).<br>
> *Stochastic Histories at Finite Temporal Resolution: Homological Observability
> and Information Phase Diagrams in Markov Jump Processes*.<br>
> [Read and discuss the paper on alphaXiv](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

**[Research questions](#research-questions)** · [New in 2.3](#new-in-23) · [Physical interpretation](#physical-interpretation) · [Install](#install) · **[Quick start](#quick-start)** · [Python API](#python-api) · [Docs](#documentation-and-feedback)

<a id="research-tasks"></a>
<a id="choose-a-task"></a>
<a id="what-you-can-do"></a>

## Research questions

| Question | Start here |
| --- | --- |
| Which cycles stay hidden as sampling changes? | [Analyze a network](#analyze-your-own-network) · [Compare counters](#compare-counter-configurations) |
| Can two histories give the same readout but different target counts? | [Graph targets](docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| Which counts fit this recorded trajectory? | [State snapshots](docs/FINITE_RECORDS.md#use-your-own-model) · [Noisy frames](docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) |
| Would another frame or a different counter lower error on the next run? | [Plan a measurement](docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Score it on recordings](docs/FINITE_RECORDS.md#real-spinner-recordings) |
| Which winding or parity values fit a critical observation? | [Critical experiments](docs/CRITICAL_EXPERIMENT.md) |
| Do my features determine a prediction target? | [Scientific ML](#target-analysis-and-scientific-ml) |

To work with your own measurements, [import a table and replay the analysis](docs/AGENT_GUIDE.md). To verify the paper's calculations, [reproduce the frozen reference results](#reproduce-the-paper-evidence).

<a id="new-in-23"></a>

## New in 2.3 (release candidate)

While earlier releases focused on ideal noiseless snapshots, **version 2.3 makes homological observability practical for realistic, noisy experiments**—supporting directed parallel channels, irregular or missing frames, per-frame detector likelihoods, piecewise-constant rates, finite-efficiency counters with Poisson dark counts, and candidate-model uncertainty.

**The best sensor depends on the history you want to recover.**

On a two-contact electron island, an electron can enter at one contact and leave at the other, while a charge detector only sees the island fill and empty. For a newly prepared trial, how often does each recording scheme give the wrong drain count?

| Target at the drain | Charge only | + total source clicks | + signed source current |
| --- | ---: | ---: | ---: |
| Net transfer | 16.58% | 1.55% | **0%** |
| Total crossings | 17.27% | **1.08%** | 1.65% |

*Expected wrong-count probabilities in the [unit-rate island model](docs/TWO_CONTACT.md), with known initial charge and ideal charge frames at 0.1 and 0.2 s.* Given the final charge, an exact signed source count fixes net drain transfer by charge conservation. For total activity, crossings in either direction add up; total clicks then give the lower error.

- **A different decision on the same record.**<br>
  Use a calibrated noisy detector to infer a channel count. Keep the measured frames fixed and change the target or the loss for missing a nonzero count.

- **A different time for the next measurement.**<br>
  In a double-dot model, compare six candidate times for a third frame alongside the 10 and 20 ms readings. For the question "was the net count nonzero?", 5 ms gives the lowest expected loss at equal costs. When missing a nonzero count costs five times a false alarm, 15 ms wins. [Reproduce the six-time comparison](docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time).

- **A lower barrier to modeling your own data.**<br>
  Import raw CSV or NumPy tables with `onboard` to inspect measured displacements immediately and emit an editable `posterior_request` draft alongside a structured `missing_inputs` calibration checklist, import upstream fitted transition matrices or generators directly, or pair `--save-template` and the 22 versioned JSON schemas with an AI assistant and verify every run with `replay`.

[Full changelog](CHANGELOG.md)

<a id="physical-interpretation"></a>

## Physical interpretation

<a id="continuous-time-evolution-meets-finite-physical-access"></a>

**Knowing the dynamical law does not tell you which history actually occurred.**
Transition rates govern the probability of each path, yet even with exact rates and noiseless snapshots, a finite-time record maps distinct trajectories onto the same observation. Suppose a detector on a three-state ring records A and then B: the system could have jumped directly from A to B or detoured through C.

<p align="center">
  <img src="docs/snapshot_ambiguity.svg" width="460" alt="Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.">
</p>

Because both routes share the same endpoints, following one and returning along the other closes a loop—precisely the difference between their cycle histories. Across many sampling intervals these missed differences add as integers, so the first integer homology of the network emerges directly from finite temporal access rather than from an arbitrary choice of coordinates.

**Now take two readings one second apart, both at A.** With unit rate 1 s⁻¹ along every directed edge, there is still a **15.83%** chance that this single trajectory accumulated nonzero net winding. At thermal equilibrium under detailed balance, mean currents and steady-state entropy production both vanish—yet individual trajectories still wind, and finite temporal resolution still hides them. Homological observability does not require nonequilibrium driving or dissipation.

<a id="integer-homology-separates-what-real-rank-and-scalar-thresholds-miss"></a>
<a id="what-changes-as-the-observation-gets-longer"></a>

### Growing histories, sharp thresholds, and integer homology

In ordinary parameter estimation, longer observation simply supplies more data. Here, longer observation also lengthens the history to recover, creating more windows in which rare detours can occur. Taking the sampling interval $\delta \to 0$ is therefore not enough: **resolution must sharpen fast enough to keep pace with the growing history.**

To let this exact structure stand out cleanly, the [paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes) analyzes a minimal idealized model (fixed bidirectional graph with known rates, regular noiseless snapshots, and exact integer counters). Finite sampling neither alters the underlying graph nor erases the realized trajectory; instead, it induces a hierarchy of distinguishable history sectors governed by the cumulative exposure $T\delta^{m-1}$ of the earliest hidden cycle layer $m$.

As $T\delta^{m-1}$ crosses from $0$ through a finite critical constant to $\infty$, the recovery problem passes sharply from asymptotic exact recovery, through a universal critical posterior law, to supercritical diffusion where residual history entropy grows logarithmically and exact integer recovery fails. Slopes of that entropy curve reveal how many independent hidden directions enter at each scale.

Because physical counts are integers, real linear rank misses essential structure that still controls recovery:

- **Same rank and threshold, different critical recovery.** On unit-rate
  symmetric rings at the shared critical scale $T\delta \to 1$ with snapshots
  alone, optimal mean integer-winding recovery is **46.58% on a three-state
  ring** versus **67.37% on a four-state ring**: opposite-vertex snapshots on
  the four-cycle signal that a route choice occurred, whereas triangle detours
  hide inside ordinary adjacent jumps.
- **Torsion invisible to real rank.** In the 35-state
  [critical experiment](docs/CRITICAL_EXPERIMENT.md) at $\theta = 1/2$, joint
  recovery is **54.56%** with no auxiliary counter and rises only to **55.87%**
  with free winding alone, yet jumps to **97.66%** with **torsion parity**
  alone—a finite-order quotient factor that ordinary real rank cannot see.
- **Counters reshape thresholds and hidden directions.** On the
  [wedge of a triangle and five-cycle](docs/END_TO_END_EXAMPLE.md), adding the
  weighted readout $2n_3 + n_5$ flips asymptotic exact recovery at
  $\delta = T^{-3/4}$ from $0$ to $1$. In the
  [bridge study](#compare-counter-configurations), two counters can tie on every
  scalar summary while each hides an integer cycle the other resolves.

<a id="from-ideal-thresholds-to-parallel-channels-and-calibrated-experiments"></a>
<a id="what-can-a-charge-detector-distinguish"></a>

### From minimal ideal models to realistic noisy experiments

The paper's minimal model isolates the exact topological mechanism in an idealized limit. Real experiments introduce two further physical sources of ambiguity: **parallel physical channels** that produce the same visible state transition (such as source-to-drain versus drain-to-source tunneling across a single-electron island, or an ATP-driven motor step versus a thermal slip), and **finite-bandwidth, noisy, or irregularly timed detectors**. Both fold distinct trajectories into the same physical record in the same fundamental way.

**Version 2.3 brings this homological history-recovery framework out of the idealized theoretical model and directly into realistic, noisy experiments**—turning it into a practical tool for inferring hidden counts from real recordings and deciding which frame or sensor improves the next measurement.

See [Scope and interpretation](#scope-and-interpretation) for exact theorem assumptions and solver guarantees, and [scientific scope](docs/SCIENTIFIC_SCOPE.md) for the physical boundaries.

## Install

Download and unpack the [2.3 candidate source ZIP](https://github.com/yeruciwenrou-dotcom/homological-observability/archive/refs/heads/release/2.3-candidate.zip).
Open the directory containing `pyproject.toml`. With Python 3.11–3.13, create
and activate a virtual environment there.

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

From the 2.3 candidate source directory, install and check the version.

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. Run the [quick start](#quick-start) from any
working directory. Examples that refer to files in `examples/` and the full
verification script require a [source checkout](#full-verification-from-source).

<details>
<summary>Install a downloaded wheel or source distribution on Windows</summary>

If you have downloaded the wheel, open PowerShell in the directory containing it.
With 64-bit Python 3.12 installed, use an isolated environment and call its executable directly.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\homological_observability-2.3.0rc14-py3-none-any.whl
.\.venv\Scripts\homological-observability.exe --version
.\.venv\Scripts\homological-observability.exe posterior --example noisy-double-dot --output-dir dot-run
```

The source distribution installs with the same command using the local
`homological_observability-2.3.0rc14.tar.gz` in place of the wheel. pip resolves
the scientific dependencies for the chosen Python. The saved report uses UTF-8.

</details>

<a id="new-in-22"></a>

<details>
<summary>Using an earlier version</summary>

For the published [2.2.0 installation and examples](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md), use the versioned guide.
Follow the [2.1.0 usage guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install)
for an existing 2.1.0 installation. To reproduce work with version 2.0.0, install
`homological-observability==2.0.0` in a separate environment and follow its
[versioned guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md).
For upgrades from 1.x, see the [format and API changes](docs/OUTPUT_CONTRACT.md#reading-earlier-records).

</details>

## Quick start

### 1. Infer a noisy record and plan the next measurement

On a double quantum dot with physical rates from [Singh et al.](https://doi.org/10.1103/PhysRevLett.122.230602)
and three illustrative detector response models, estimate the net electron
count across the middle junction from 51 simulated frames, then compare adding
an extra frame on a newly prepared 20 ms trajectory. The second command uses
detector-model weights precomputed for this example, so either command runs on
its own:

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

| Question | What the calculation says |
| --- | --- |
| Net electrons in this record? | Best integer estimate is 0 (52.77%); all three detector models select 0. |
| If only a nonzero transfer matters? | Nonzero probability is 47.23%. Report zero under equal costs; report nonzero if missing a nonzero count costs five times a false alarm. |
| How should the next 20 ms run be recorded? | Adding one frame at 5 ms lowers predicted wrong-count risk from 25.20% to 23.85%. |

Open `dd-record/report.txt` and `dd-study/report.txt` to inspect the full
verdicts. To print both nonzero-count decisions on the same 51 frames, run the
first [Python API example](#python-api). To carry model weights from your own
record into planning, see [Using a numerical posterior for planning](docs/FINITE_RECORDS.md#using-a-numerical-posterior-for-planning).

### 2. Check channel ambiguity without transition rates

When the same observed motor step can be ATP-driven or a thermal slip, find
competing histories and select a minimal separating sensor from a supplied pool
using only allowed transitions and exact counter rules:

```sh
homological-observability target --example parallel-channel --output-dir motor-check
homological-observability design --example parallel-channel --output-dir motor-design
```

### Use your own measurements

Starting from raw experimental data no longer requires writing a full model JSON by hand:

- **Import a raw CSV or NumPy table with `onboard`.** Even before transition rates or detector calibration are known, a position trace yields the measured displacement and, if requested, a plateau fit. Set the goal to `physical_count` to obtain an editable `posterior_request` draft and a `missing_inputs` checklist for the channel model and calibration.
- **Reuse an upstream fitted model.** Already have a fitted transition matrix or generator from another tool? Import it with its state labels and time units. For a physical channel count, supply the channel identities and their count increments separately.
- **Edit templates manually or with an AI assistant.** Export any bundled template with `--save-template`, edit it yourself or pass your table and the package's versioned JSON schemas to an AI assistant using the [table import and agent guide](docs/AGENT_GUIDE.md), then run into a fresh directory and verify with `replay`:

```sh
homological-observability posterior --example triangle --save-template my-ring.json
homological-observability posterior my-ring.json --output-dir my-ring
homological-observability replay my-ring --output-dir my-ring-replayed
```

Keep saved run directories unchanged; edit the independent input file and write
revisions to a new directory. See the [finite-record guide](docs/FINITE_RECORDS.md)
for input fields, numerical precision, and protocol comparisons.

## Worked examples across domains

The package applies to any finite-state Markov jump network with cumulative
integer targets. These worked examples span active matter, mesoscopic
transport, single-molecule biophysics, and scientific ML; the origin of the data
determines what each example can establish. [Data sources and licenses](docs/DATA_SOURCES.md)

| System | What can be recovered or tested? |
| --- | --- |
| [Air-table spinners](docs/FINITE_RECORDS.md#real-spinner-recordings) | Compare a predicted benefit with the change observed on held-out rotor recordings. Results below. |
| [Double dot](docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) · [Two-contact island](docs/TWO_CONTACT.md) | The double dot uses [published rates](https://doi.org/10.1103/PhysRevLett.122.230602) and simulated detector frames. The island uses illustrative unit rates and ideal charge readings. |
| [MINFLUX kinesin](docs/AGENT_GUIDE.md) · [Six-state motor](docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target) | Onboard a real single-molecule trace (331 localizations from 1,202 source rows) to examine mechanical displacement without fabricating hidden chemical channels. In a separate six-state model, endpoints 1 and 4 and two zero net counts (mechanical and one chemical edge) determine one net ATP hydrolysis. |
| [F₁-ATPase](docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation) | Bound a posterior for hypothetical observations on a published rotary mechanism with 972 states and 8,856 directed channels. |
| [Flashing ratchet](docs/SCIENTIFIC_ML.md) · [35-state graph](docs/CRITICAL_EXPERIMENT.md) | Test whether a predictor's inputs determine its target, or how much a parity readout improves critical recovery. |

### Does one more frame help on real rotor recordings?

Fit on one recording and hold out three. Score the net integer crossing count over 50,575 one-second windows, weighting each held-out recording equally.

| Wrong-count probability | Endpoints | Add midpoint |
| --- | ---: | ---: |
| Model prediction for a new run | 20.56% | 9.98% |
| Fitted model on held-out data | 37.02% | 11.18% |
| Frequency baseline on the same data | 32.75% | 8.08% |

The last two rows use the same observations and the same 30 Hz reference from [Li et al.](https://doi.org/10.1038/s42005-024-01619-4). Thinning only the scoring reference to 2 Hz changes 14,027 labels and reverses the apparent midpoint advantage for the frequency baseline. [Reproduce the rotor comparison](docs/FINITE_RECORDS.md#real-spinner-recordings).

Working on chemical kinetics, ion channels, enzymatic cycles, or another jump
network? Start from the [model input guide](docs/MODEL_GUIDE.md) or
[import your own measurement table](docs/AGENT_GUIDE.md).

### Target analysis and scientific ML

Suppose you want to train a predictor for `DeltaW = W_ON − W_OFF` on a
six-state discrete flashing ratchet (DFR), where `W_ON` and `W_OFF` count
signed crossings of fixed cuts while the potential is ON and OFF, and
`W = W_ON + W_OFF`. Can 50 snapshots and total count `W` determine `DeltaW` for
every history, and how well does a predictor use that information on held-out
paths?

Run the bundled CPU case ([model and data provenance](docs/SCIENTIFIC_ML.md#model-and-data-provenance)):

```bash
python -m homological_observability.applications.dfr run --output-dir dfr-case
```

Open **`dfr-case/report.txt`**:

| Recorded information | Can it determine DeltaW? | Next step |
| --- | --- | --- |
| Snapshots and W | No: distinct histories share the same record | Add a counter for W_ON or W_OFF |
| Snapshots, W and W_ON | Yes: DeltaW = 2 W_ON − W | Reconstruct from the recorded values |
| Snapshots, W and W_OFF | Yes: DeltaW = W − 2 W_OFF | An equally small alternative |

The search proves that **one extra scalar channel is sufficient and necessary
within the supplied pool**. The `w-on` and `all` schemes recover `DeltaW`
exactly on all 64 bundled trajectories. With snapshots and `W` alone, the
training-median baseline matches `DeltaW` on 7 of 13 held-out paths; a separate
constructed ambiguity pair tests what identical visible inputs leave
unresolved. On 8-snapshot protocols across the same 64 paths, finite-record
comparison (`compare-protocols --example dfr`) lowers mean conditional
wrong-count risk from 39.95% (snapshots alone) to 15.42% (with `W`) and 0%
(with `W` and `W_ON`).

The [scientific ML guide](docs/SCIENTIFIC_ML.md#supply-your-models-predictions)
shows how to evaluate your own model's predictions on the same paths. To run
only the structural calculations from a [source checkout](#full-verification-from-source),
use [examples/dfr_target.json](examples/dfr_target.json) and
[examples/dfr_design.json](examples/dfr_design.json):

```bash
homological-observability target examples/dfr_target.json
homological-observability design examples/dfr_design.json --output-dir dfr-design
```

The [target guide](docs/TARGET_TASKS.md#use-your-own-target) shows how to use
your own graph, fixed records, targets, and candidate channels.

## Compare counter configurations

Suppose your model has a four-state ring and a seven-state ring joined by a
bridge. State snapshots leave some circulation between observations unknown.
You can add a counter on either ring: **which choice postpones the earliest
remaining cycle ambiguity?**

Call the signed edge counter on the short ring $x$, and the one on the long
ring $y$. A forward crossing adds one and a reverse crossing subtracts one.
The built-in study compares these choices with snapshots alone and with
weighted combinations of the same counters.

### Run the bridge study

Create the study input, then run it into a new results directory:

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

The terminal output begins:

```text
Connected rings: select a counter and detect redundancy - COMPLETE
With one channel, which candidate delays the first hidden free layer?
```

Open **`bridge-results/comparison.md`** for the findings and their exact
witnesses. Start with these three configurations:

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter $x$ on the four-state ring | 4 | 1 |
| Counter $y$ on the seven-state ring | 2 | 1 |

The first hidden layer identifies the earliest short-time order at which a
free cycle-history direction remains unresolved. A layer $m$ has accumulated
scale $T\delta^{m-1}$, where $T$ is observation time and $\delta$ is the
sampling interval, both in fixed reference-rate units. Counting the short ring
moves that first unresolved direction from layer two to layer four; counting
the long ring leaves the earlier ambiguity in place.

Both choices leave one hidden direction, but they hide different directions.
The full study also shows that a weighted counter $z=2x+y$ ties $x$ on the
first-hidden-layer objective while retaining different information; adding $2z$
alongside $z$ is redundant. This is why the report compares exact information
relations as well as scalar summaries.

`COMPLETE` means all six configurations were analyzed over the full integer
cycle group. To recompute this structural comparison, run
`homological-observability compare bridge-results/study.json --output-dir bridge-again`.
The study uses the sampling law $\delta=T^{-3/8}$. The
[comparison guide](docs/COMPARISON_GUIDE.md) explains all six choices, replay
bundles (`README.md`, `study.json`, `comparison.json`), and sampling
interpretation.

## Analyze your own network

Use `analyze` for one observation scheme, or `compare` for a study of several
counter configurations. Both take a graph and optional counter rules; sampling
parameters are optional. For a specific trajectory target, use
[`target` and `design`](docs/TARGET_TASKS.md#use-your-own-target) with the same
graph and cochain conventions.

### Analyze one configuration

Prepare `my-model.json` using the [model input guide](docs/MODEL_GUIDE.md),
then run:

```bash
homological-observability analyze my-model.json
```

Each exported study also includes a model file for every candidate (such as
`bridge-results/models/config-x.json`). The [worked two-loop example](docs/END_TO_END_EXAMPLE.md)
explains a single analysis and its integer results.

### Compare your own configurations

Save a copy of `bridge-study.json` as `my-study.json` and adapt it:

1. Set the study `name`, its `question`, and `model.name` for your task.
2. Replace `model.vertices` and `model.edges` with your graph.
3. Give each candidate an `id` and `label`, then define its signed edge
   increments in `readouts` (an empty list represents snapshots alone).
4. Replace `alpha: 0.375` with your own sampling exponent, remove it to compare
   graph and counter structure alone, or set both `observation_time` and
   `sampling_interval` for finite-scale exposure.
5. Set `analysis.max_cycles` to bound default cycle enumeration, then run into
   a new directory:

```bash
homological-observability compare my-study.json --output-dir my-results
```

For dense graphs, both `analyze` and `compare` accept
`--backend generators --max-generators 1000` to compute each integer layer from
[shortest-path cycle generators](docs/CONVENTIONS.md#shortest-path-generators)
within the chosen budget (on $K_8$, 56 generators recover the same layers as
all 8,018 simple cycles). `LIMIT_REACHED` identifies an exhausted limit and
`PARTIAL_HORIZON` restricts conclusions to computed layers; see the
[status guide](docs/COMPARISON_GUIDE.md#check-completeness-and-recover-from-errors).

## Python API

Use `ChannelExperiment` to keep physical channels and calibration together;
`RecordStudy` retains the acquisition while you change the target or error
costs. Here the integer estimate and both nonzero-count decisions use the exact
same 51 frames:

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

For structural studies, run the bundled bridge comparison directly in Python:

```python
import homological_observability as ho

study = ho.load_study_example("bridge")
comparison = ho.compare_configurations(study)
print(ho.render_comparison_text(comparison))
```

Use `ho.load_study("my-study.json")` and `ho.load_model(path)` for your own
inputs.

| Research area | Primary Python entry points |
| --- | --- |
| [Network & counter analysis](docs/MODEL_GUIDE.md) | `analyze_model`, `compare_configurations` |
| [Target diagnosis & readout design](docs/TARGET_TASKS.md#three-calculation-interfaces) | `analyze_target`, `design_readouts`, `evaluate_target` |
| [Critical limits & group recovery](docs/CRITICAL_EXPERIMENT.md) | `analyze_critical_model`, `run_critical_request` |
| [Finite records & prospective planning](docs/FINITE_RECORDS.md) | `ChannelExperiment`, `RecordStudy`, `infer_target_posterior`, `compare_recording_protocols` |
| [Table import, weights & replay](docs/AGENT_GUIDE.md) | `onboard_data`, `adopt_current_weights`, `replay_run` |
| [Scientific ML evaluation](docs/SCIENTIFIC_ML.md#supply-your-models-predictions) | `applications.dfr.evaluate_predictions` |

See the [output contract](docs/OUTPUT_CONTRACT.md) for structured result
schemas and exit codes.

## Scope and interpretation

Integer cycle lattices, hidden kernels, finite quotients, and counter-inclusion
certificates are exact on their reported scope. Long-time sampling thresholds
and entropy coefficients apply under the paper's asymptotic assumptions (a
known, fixed generator on a finite connected simple graph, positive
bidirectional rates, stationary preparation, regular noiseless snapshots, and
exact integer readouts). At critical sampling, the limiting experiment has a common
form. Its conditional probabilities depend on the network, rates and readout.
The logarithmic entropy slopes refer to power-law sampling in observation time.

On a regular noiseless grid, `posterior` conditions on the first state and
estimates one scalar integer target at effective joint target-and-counter rank
one or two (determined targets decode at any rank). For finite marked records,
specify directed physical channels, preparation, and a detector model;
prescribed irregular or missing frames, per-frame likelihoods,
piecewise-constant rates, finite-efficiency and Poisson dark-count counters,
and multiple candidate rate models are supported, and unit-mark ideal-mask
models also admit an outward Fourier enclosure. Estimating an unknown graph or
fitting transition rates from raw data belongs upstream; see
[scientific scope](docs/SCIENTIFIC_SCOPE.md) and the [paper map](PAPER_MAP.md).

### Exact sampling requests

In Python, use `Fraction("1/3")` for an exact sampling exponent; model and
study format 2 accept `"alpha": "1/3"`, giving an exactly critical fourth layer
(whereas JSON `0.3333333333333333` keeps its binary floating-point value).
Reports match the request: structure alone reports hidden directions and
counter relations; an exponent adds asymptotic phases and entropy coefficients;
finite $(T, \delta)$ adds exposure scales alongside each graded quotient.

## Reproduce the paper evidence

After [installing the package](#install), regenerate the paper's finite-cycle
calculations and compare them against the frozen reference tables:

```bash
homological-observability reproduce --check --output-dir generated_results
```

Successful verification prints:

```text
PASS: all calculation checks completed
PASS: generated tables agree with frozen reference results
```

Open `generated_results/REPORT.md` to inspect your run, or browse the
repository's frozen references directly:

| What to inspect | Reference files |
| --- | --- |
| Interpretation of the checks | [Computational report](results/REPORT.md) · [Data sources](docs/DATA_SOURCES.md) |
| Three numerical checks in one figure | [PNG preview](results/companion_summary.png) · [Scalable SVG](results/companion_summary.svg) |
| Numerical values | [Appendix checks](results/selected_appendix_checks.csv) · [Critical kernels](results/critical_kernel_results.csv) |

The checks cover finite-cycle bridge posteriors, critical kernels, a
Poisson-averaged MAP identity, and reciprocal-lattice peak suppression (see
[reproduction output guide](docs/OUTPUT_CONTRACT.md#paper-reproduction)).

### Full verification from source

From the unpacked candidate source directory containing `quickstart.py`, use
the same source revision for tests and paper reference calculations. Run
`python3 quickstart.py` on macOS or Linux, or `py -3.12 quickstart.py` on
Windows (or `python -m pip install .` in an existing activated environment).

The script installs pinned dependencies in the repository's `.venv`, runs the
reader-side test suite, and reproduces the frozen paper calculations.

<details>
<summary>Verification environment and earlier releases</summary>

`quickstart.py` reuses `.venv` for the same Python version and recreates it
when the interpreter's major or minor version changes. Keep any separately
managed environment in another directory. Installation needs internet access.
Fresh outputs are kept separate from the reference files in `results/`.

For historical reproduction, the
[2.0.0 source archive](https://zenodo.org/records/23618828) includes that
release's code, documentation, tests, dependency pins, and reference results.
Unpack `homological-observability-2.0.0-source.zip` into a separate directory
and run the same script from its root.

</details>

### Finite-ring bridges

To inspect winding probabilities between opposite-vertex snapshots on a
symmetric four-state ring, run from the source directory:

```bash
.venv/bin/python explore_cycles.py --cycle 4 --residue 2 --delta 0.1
```

On Windows:

```powershell
.venv\Scripts\python.exe explore_cycles.py --cycle 4 --residue 2 --delta 0.1
```

## Documentation and feedback

| What you need | Guides and references |
| --- | --- |
| Prepare inputs and compare counters | [Model inputs](docs/MODEL_GUIDE.md) · [Counter comparisons](docs/COMPARISON_GUIDE.md) · [Table import and replay](docs/AGENT_GUIDE.md) |
| Analyze records or design measurements | [Finite records and protocols](docs/FINITE_RECORDS.md) · [Target and readout design](docs/TARGET_TASKS.md) · [Two-contact island](docs/TWO_CONTACT.md) |
| Connect calculations to theory | [Paper map](PAPER_MAP.md) · [Scientific scope](docs/SCIENTIFIC_SCOPE.md) · [Critical experiments](docs/CRITICAL_EXPERIMENT.md) |
| Check target derivations and validation | [Technical note](docs/TARGET_THEORY.md) · [Printable PDF](docs/TARGET_THEORY.pdf) · [Validation results](docs/TARGET_VALIDATION.md) |
| Inspect output contracts and methods | [Output contract](docs/OUTPUT_CONTRACT.md) · [Conventions](docs/CONVENTIONS.md) · [Numerical methods](docs/NUMERICS.md) |
| Verify paper evidence and data provenance | [Reproduction commands](#reproduce-the-paper-evidence) · [Computational report](results/REPORT.md) · [Data and mechanisms](docs/DATA_SOURCES.md) |

For version history, see the [changelog](CHANGELOG.md). The
[contributing guide](CONTRIBUTING.md) explains how to propose changes. Use
[Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues/new/choose)
to report a problem or discuss a research use.

## Citation and license

Cite the paper for theoretical results and the software for computations. When
your work uses both, cite them separately.

### Paper

> Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026). *Stochastic Histories at Finite
> Temporal Resolution: Homological Observability and Information Phase Diagrams
> in Markov Jump Processes*. Zenodo. https://doi.org/10.5281/zenodo.23424849

<details>
<summary>Copy the paper citation as BibTeX</summary>

```bibtex
@misc{liu2026stochastic_histories,
  author = {Liu, HongZheng and Tian, YiNuo and Wu, Zhiyue and Cheng, Jianqun},
  title = {{Stochastic Histories at Finite Temporal Resolution:
            Homological Observability and Information Phase Diagrams
            in Markov Jump Processes}},
  year = {2026},
  howpublished = {Zenodo},
  doi = {10.5281/zenodo.23424849},
  url = {https://doi.org/10.5281/zenodo.23424849},
  note = {Preprint, version 1}
}
```

</details>

### Software

For work using this candidate, record the package version (`2.3.0rc14`) and
the Git commit used alongside the [software series DOI](https://doi.org/10.5281/zenodo.23329442).

For computations made with [version 2.2.0](https://github.com/yeruciwenrou-dotcom/homological-observability/releases/tag/v2.2.0), cite:

> Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026). *Homological Observability:
> Cycle Histories and Sampling Thresholds in Markov Jump Processes* (Version 2.2.0) [Computer
> software]. https://doi.org/10.5281/zenodo.24422331

GitHub's citation menu and [`CITATION.cff`](CITATION.cff) provide the software
citation. Software authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun
Cheng.

The code is licensed under MIT. The bundled MINFLUX trace is licensed under CC
BY 4.0, and the F₁ channel export includes MIT-licensed upstream material; see
[NOTICE](NOTICE). The archived paper is licensed under CC BY 4.0.
