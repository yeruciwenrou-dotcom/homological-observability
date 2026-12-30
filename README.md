# Homological Observability

[![PyPI v2.3.0](https://img.shields.io/badge/PyPI-v2.3.0-007ec6?logo=pypi)](https://pypi.org/project/homological-observability/2.3.0/)
[![Software DOI v2.3.0: 10.5281/zenodo.24876755](docs/zenodo-doi.svg)](https://doi.org/10.5281/zenodo.24876755)
[![alphaXiv Paper](docs/alphaxiv-badge.svg)](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

> **Homological observability** is the recoverability of a system's accumulated cycle history from observations at finite temporal resolution. Its physical origin is that evolution unfolds continuously in time while every real measurement is finite, so a detector can read the same state twice and still miss a complete turn between readings. See [Physical interpretation](#physical-interpretation) for the physical picture.

This repository provides an open-source, **general-purpose research toolkit for homological observability**. With your own network, fitted model, or measured records, you can identify which loops and net counts (such as ATP hydrolyzed, electrons transferred, or turns completed) your measurements hide, test whether your sensors or machine-learning features determine a target, infer counts from noisy data, and compare measurement schemes before the next experiment.

Liu, Tian, Wu, and Cheng develop the theory in *[Stochastic Histories at Finite Temporal Resolution: Homological Observability in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)* ([version 2](https://doi.org/10.5281/zenodo.25685053), 2026). The toolkit reproduces the [original finite-cycle benchmarks](https://doi.org/10.5281/zenodo.23424849) and extends the analysis to parallel physical channels, calibrated noisy detectors, and prospective measurement design.

**Companion essay** · [Perrin’s Thirty Seconds — On the Knowability of the Past](https://yeruciwenrou-dotcom.github.io/essays/perrin/)

---

**[Install & quick start](#quick-start)** · Infer a noisy count and plan the next frame in two commands.<br>
[Use your own data](docs/AGENT_GUIDE.md) · [Research tasks](#research-tasks) · [Worked examples](#worked-examples-across-domains) · [Python API](#python-api) · [Docs](#documentation-and-feedback)

- **Residual history uncertainty, even at zero-dissipation equilibrium.** Finite sampling still hides integer loops and discrete parities missed by real linear rank; find exact sampling thresholds, locate hidden cycle directions, and compare counters (see the [bridged-ring study](#compare-counter-configurations) and [35-state critical example](docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts)).
- **Rate-free identifiability for targets and parallel steps.** From structure alone, prove whether readouts fix a target, separate identical-looking parallel steps (ATP step vs. thermal slip), and select minimum candidate sensors for those single-step alternatives (see the [parallel-channel example](#2-check-channel-ambiguity-without-transition-rates)).
- **Noisy-record inference and certified error bounds.** From irregular, noisy frames with calibrated detectors, compute count posteriors and error risk, test decision-cost sensitivity on the same record, and certify numerical bounds on supported ideal-mask models (see the [double quantum dot](#quick-start) and [F₁-ATPase example](docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Predict wrong-count risk before acquisition.** Given a system and detector model, estimate how changing the sampling times or adding a counter affects the probability of a wrong count (see the [double quantum dot example](#quick-start) and the [held-out chiral-spinner study](#does-one-more-frame-help-on-real-rotor-recordings)).
- **Scientific ML feature audits and exact coset projection.** Before training, the toolkit determines whether the input features uniquely specify the target count. It can show two trajectories with identical features but different target counts. It also projects model predictions onto the integer values compatible with each record (see the [flashing-ratchet example](#target-analysis-and-scientific-ml)).
- **Import your own data tables and fitted models.** Read displacement from CSV/NumPy position traces, such as the [MINFLUX kinesin trace](#3-bring-your-own-measurements). For physical counts, supply a calibrated model or use the report to identify missing inputs. Import [upstream transition matrices](docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator). Run the analysis yourself, or give your AI agent our [guide to preparing inputs and running calculations](docs/AGENT_GUIDE.md). Use `replay` to verify a saved run.

<a id="research-questions"></a>
<a id="choose-a-task"></a>
<a id="what-you-can-do"></a>

## Research tasks

| Research task | Start here |
| --- | --- |
| **Analyze hidden cycles and asymptotic sampling thresholds** | [Analyze a network](#analyze-your-own-network) · [Model guide](docs/MODEL_GUIDE.md) |
| **Compare counter configurations for containment, incomparability, and redundancy** | [Bridge study](#compare-counter-configurations) · [Comparison guide](docs/COMPARISON_GUIDE.md) |
| **Build a critical-limit experiment and compute conditional group recovery** `extended in 2.3` | [Critical experiments](docs/CRITICAL_EXPERIMENT.md) · [35-state recovery](docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts) |
| **Test if readouts fix a target, decode counts, or separate parallel steps** `extended in 2.3` | [Graph targets](docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| **Infer counts from noisy records and revise queries or decision costs** `new in 2.3` | [Quick start](#quick-start) · [Noisy records](docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) · [Revise a record](docs/FINITE_RECORDS.md#reuse-one-calibrated-experiment) |
| **Certify a posterior with a rigorous numerical error enclosure** `new in 2.3` | [Fourier enclosure (F₁-ATPase)](docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation) · [Enclosure methods](docs/NUMERICS.md#fourier-enclosure-for-ideal-observation-masks) |
| **Compare recording protocols and plan the next measurement** `extended in 2.3` | [Compare protocols](docs/FINITE_RECORDS.md#compare-recording-protocols) · [Plan a measurement](docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Rotor study](docs/FINITE_RECORDS.md#real-spinner-recordings) |
| **Audit ML features, project onto legal integer cosets, and score models** `extended in 2.3` | [Scientific ML example](#target-analysis-and-scientific-ml) · [Evaluate predictions](docs/SCIENTIFIC_ML.md#supply-your-models-predictions) · [Legal coset action](docs/SCIENTIFIC_ML.md#choose-an-action-in-the-observed-integer-coset) |
| **Import your own table or fitted model, qualify weights, and replay runs** `new in 2.3` | [Import table](docs/AGENT_GUIDE.md#import-your-own-measurement-table) · [Import model](docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator) · [Qualify weights](docs/FINITE_RECORDS.md#carrying-current-weights-to-an-independent-acquisition) · [Replay](docs/AGENT_GUIDE.md#revise-a-saved-task-and-replay) |
| **Reproduce the paper's frozen reference calculations** | [Reproduce evidence](#reproduce-the-paper-evidence) · [Paper-to-code map](PAPER_MAP.md) |
| **Predict the chance of an exact count from three-frame frequencies** | [Triangle and pentagon experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/main/reproducibility/three_frame_counting) · [Paper-to-code map](PAPER_MAP.md#three-frame-counting) |

<a id="new-in-23"></a>

For changes in version 2.3, see the [full changelog](CHANGELOG.md).

<a id="continuous-time-evolution-meets-finite-physical-access"></a>

## Physical interpretation

**Knowing the dynamical law does not make the realized history transparent.** An unresolved local back-and-forth leaves net transport unchanged, whereas an unresolved winding shifts the net cycle count by an integer that accumulates under time concatenation. This mechanism already appears on the simplest cycle, a three-state ring: the direct jump A→B and the two-step detour A→C→B produce identical snapshots while differing by one closed loop. “Time accumulates the history, while finite access organizes its distinguishable structure” ([paper v1, Sec. VIII, p. 26](https://zenodo.org/records/23424849/preview/Homological_Observability.pdf#page=26)).

<p align="center">
  <img src="docs/snapshot_ambiguity.svg" width="460" alt="Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.">
</p>

<a id="integer-homology-separates-what-real-rank-and-scalar-thresholds-miss"></a>
<a id="what-changes-as-the-observation-gets-longer"></a>

### Temporal resolution must race a growing history

Across concatenated observation windows, unresolved cycle differences add as integers and are organized naturally by first integer homology. Extending the observation duration $T$ brings more snapshots, yet it also lengthens the history to recover and multiplies the windows (roughly $T/\delta$) in which rare detours pass undetected. On the paper's minimal ideal model [1] (a finite connected simple graph with known positive bidirectional rates, stationary preparation, regular noiseless snapshots, and exact integer counters), whenever hidden cycles remain, the earliest hidden layer $m$ accumulates on the exposure scale $\lambda_m = T\delta^{m-1}$. The graph topology is fixed; the distinguishability boundary is set jointly by the system and the recording protocol. Recovering the complete integer history as $T$ grows requires a superlinear snapshot budget ($N_T / T^{m/(m-1)} \to \infty$). This threshold marks an information phase transition. At the critical scale, distinct histories compatible with the same record can retain nonzero limiting probabilities. Under coarser power-law sampling, unresolved free cycle directions contribute a term proportional to $\log T$ to the residual entropy.

### Even at zero-dissipation equilibrium, exact history recovery can still fail

**Even under detailed balance with zero mean current and zero trajectory entropy production, this observability boundary persists.** Entropy production reads time-reversal asymmetry, whereas history recovery reads differences between path branches compatible with the same record. Even on this simplest symmetric three-state ring with unit rates (1 s⁻¹ in each direction), two readings of state A one second apart still leave a **15.83%** chance of nonzero net winding. Even when a record tracks macroscopic transport fluctuations accurately on the $\sqrt{T}$ scale, the optimal probability of recovering the exact integer cycle count can still vanish as $T$ grows. Likewise, two readouts with the same hidden free rank and leading entropy slope can still achieve strictly different critical recovery once discrete integer parity (finite torsion) is retained.

<a id="from-ideal-thresholds-to-parallel-channels-and-calibrated-experiments"></a>
<a id="what-can-a-charge-detector-distinguish"></a>

### From recovery hierarchies to instrument design

The short-time occurrence laws and concatenation relations of unresolved path substitutions organize identifiable history information into a hierarchy of recovery scales. Practically, this shifts measurement design from brute-force faster sampling to targeted observation: adding a counter that resolves all hidden directions in the earliest remaining layer lowers the required snapshot scaling. Real experiments also introduce parallel physical channels (such as an electron entering a two-contact island from either lead, or an ATP step versus a thermal slip, which denser vertex snapshots alone cannot separate) and detector noise. This toolkit combines the paper's exact ideal-model calculations with quantitative inference and measurement design for calibrated noisy instruments. For full assumptions and derivations, see [Physical interpretation and scientific scope](docs/SCIENTIFIC_SCOPE.md) and the paper [1].

## Quick start

### Install

With Python 3.11–3.13, install the release in an activated virtual environment:

```sh
python -m pip install homological-observability==2.3.0
homological-observability --version
```

The version command reports `2.3.0`. Once installed, run the commands below from any working directory. Examples that reference files in `examples/` and the full verification script require a [source checkout](#full-verification-from-source).

<details>
<summary>Virtual environment setup (macOS, Linux, Windows), local wheels, and earlier versions</summary>

**Create and activate a virtual environment (macOS or Linux)**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**Create and activate a virtual environment (Windows PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Install a downloaded wheel or source distribution on Windows**

Open PowerShell in the directory containing the downloaded artifact, create an isolated 64-bit Python 3.12 environment, and invoke its executable directly:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\homological_observability-2.3.0-py3-none-any.whl
.\.venv\Scripts\homological-observability.exe --version
.\.venv\Scripts\homological-observability.exe posterior --example noisy-double-dot --output-dir dot-run
```

Replace the wheel filename with `homological_observability-2.3.0.tar.gz` to install from the source distribution. Saved reports use UTF-8.

<a id="new-in-22"></a>

**Using an earlier version**

For the published [2.2.0 installation and examples](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md), use the versioned guide. Follow the [2.1.0 usage guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install) for an existing 2.1.0 installation. To reproduce work with version 2.0.0, install `homological-observability==2.0.0` in a separate environment and follow its [versioned guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md). For upgrades from 1.x, see the [format and API changes](docs/OUTPUT_CONTRACT.md#reading-earlier-records).

</details>

### 1. Infer a noisy record and plan the next measurement

On a double quantum dot with physical rates from Singh et al. [2] and three illustrative detector response models, estimate the net electron count across the middle junction from 51 simulated frames, then compare adding an extra frame on a newly prepared 20 ms trajectory. The second command uses detector-model weights precomputed for this example, so either command runs on its own:

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

| Question | What the calculation tells you |
| --- | --- |
| Net electrons in this record? | Best integer estimate is **0** (52.77%); all three detector models select 0, leaving a **47.23%** chance of a wrong integer call. |
| What if only a nonzero transfer matters? | Nonzero probability is 47.23%. Report zero under equal costs; if missing a nonzero count costs five times a false alarm, the decision on the **same 51 frames** flips to nonzero (run the first [Python API example](#python-api)). |
| How should the next 20 ms run be recorded? | Adding one frame at 5 ms lowers predicted wrong-count risk on a newly prepared trajectory from **25.20%** to **23.85%**. |

Open `dd-record/report.txt` and `dd-study/report.txt` for the full verdicts. Run the first [Python API example](#python-api) to inspect both nonzero-count decisions on the same 51 frames, or see [Using a numerical posterior for planning](docs/FINITE_RECORDS.md#using-a-numerical-posterior-for-planning) and [Carrying current weights to an independent acquisition](docs/FINITE_RECORDS.md#carrying-current-weights-to-an-independent-acquisition) to pass weights safely into future planning.

### 2. Check channel ambiguity without transition rates

When the same observed motor step can be ATP-driven or a thermal slip, find competing histories and select a minimal separating sensor from a supplied pool using only allowed transitions and exact counter rules:

```sh
homological-observability target --example parallel-channel --output-dir motor-check
homological-observability design --example parallel-channel --output-dir motor-design
```

The report shows that the same 0→1 step can consume one ATP or none, and that adding one ATP counter from the supplied pool separates these single-step alternatives.

### 3. Bring your own measurements

Import a raw CSV or NumPy trace (`onboard`) for displacement analysis or a missing-calibration checklist, import an upstream fitted transition matrix, qualify model weights (`qualify-weights`), or export any bundled template and verify runs across machines with `replay`:

```sh
homological-observability onboard --example minflux --output-dir minflux-run
homological-observability posterior --example triangle --save-template my-ring.json
homological-observability posterior my-ring.json --output-dir my-ring
homological-observability replay my-ring --output-dir my-ring-replayed
```

Keep saved run directories unchanged; edit independent input files and write revisions into new directories. We designed these interfaces so researchers can delegate calculations to AI agents, with versioned JSON schemas for requests, checklists for missing inputs, and `replay` for verifying saved runs. See the [import and agent guide](docs/AGENT_GUIDE.md) and [finite-record guide](docs/FINITE_RECORDS.md) for custom tables, upstream models, and weight provenance.

## Worked examples across domains

The toolkit applies to any finite-state Markov jump network with cumulative integer targets. These worked examples span active matter, mesoscopic transport, single-molecule biophysics, and scientific machine learning; the origin of the data determines what each case can establish ([data sources and licenses](docs/DATA_SOURCES.md)):

| System | Data / model origin | What the tool tells you |
| --- | --- | --- |
| [Air-table spinners](docs/FINITE_RECORDS.md#real-spinner-recordings) | Air-table experiment [3] and deposited trajectories [4] (four files) | Compares predicted midpoint benefit against actual wrong-count reduction on three held-out recordings (results below). |
| [Double dot](docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) · [Two-contact island](docs/TWO_CONTACT.md) | Published rates [2] + simulated detector frames / unit-rate illustrative model | Quantifies finite-bandwidth count uncertainty and shows how the winning sensor switches with the target count. |
| [MINFLUX kinesin](docs/AGENT_GUIDE.md) · [Six-state motor](docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target) | MINFLUX experiment [5] and measured trace [6] (331 localizations from 1,202 source rows) / separate six-state mechanism [7] | The K28C trace gives the motor’s displacement. In the six-state model, endpoints 1 and 4, zero net steps and zero net count on one chemical edge imply one net ATP hydrolysis. |
| [F₁-ATPase](docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation) | Rotary mechanism [8] with archived parameters [9] (972 reduced states, 8,856 channels) and hypothetical masks | The most probable net hydrolysis count is certified as zero (`--certify enclosure`). Its posterior probability is about 45.88%, below the 95% recovery threshold. The certified total-variation error for the full posterior is below 0.000075. |
| [Flashing ratchet](docs/SCIENTIFIC_ML.md) · [35-state graph](docs/CRITICAL_EXPERIMENT.md) | Published ratchet model [10] and rates [11], simulated trajectories and a constructed ambiguity pair / ideal critical model | Proves before training whether ML features leave targets ambiguous and projects predictions onto legal integer cosets; quantifies how a single parity readout lifts critical joint recovery. |

### Which sensor wins depends on your target

On a two-contact electron island, an electron can enter or leave through either contact while a charge detector only sees the island fill and empty. For a newly prepared trial, how often does each recording scheme give the wrong drain count?

| Target at the drain | Charge only | + total source clicks | + signed source current |
| --- | ---: | ---: | ---: |
| Net transfer | 16.58% | 1.55% | **0%** |
| Total crossings | 17.27% | **1.08%** | 1.65% |

*Expected wrong-count probabilities in the [unit-rate island model](docs/TWO_CONTACT.md), with known initial charge and ideal charge frames at 0.1 and 0.2 s.* Given the final charge, an exact signed source count fixes net drain transfer by charge conservation. For total activity, crossings in either direction add up, so total clicks give the lower error.

### Does one more frame help on real rotor recordings?

Fit on one recording and hold out three. Score the net integer crossing count over 50,575 one-second windows, weighting each held-out recording equally:

| Wrong-count probability | Endpoints | Add midpoint |
| --- | ---: | ---: |
| Model prediction for a new run | 20.56% | 9.98% |
| Fitted model on held-out data | 37.02% | 11.18% |
| Frequency baseline on the same data | 32.75% | 8.08% |

The last two rows use the same observations and the same 30 Hz reference from Li’s deposited trajectories [4]. Thinning only the scoring reference to 2 Hz changes 14,027 labels (27.74%) and reverses the apparent midpoint advantage for the frequency baseline, showing that even the scoring reference depends on temporal resolution ([reproduce the rotor comparison](docs/FINITE_RECORDS.md#real-spinner-recordings)).

Working on chemical kinetics, ion channels, enzymatic cycles, or another jump network? Start from the [model input guide](docs/MODEL_GUIDE.md) or [import your own measurement table](docs/AGENT_GUIDE.md).

<a id="target-analysis-and-scientific-ml"></a>

### Target analysis and scientific machine learning

Suppose you want to train a predictor for `DeltaW = W_ON − W_OFF` on a six-state discrete flashing ratchet (DFR), where `W_ON` and `W_OFF` count signed crossings of fixed cuts while the potential is ON and OFF, and `W = W_ON + W_OFF`. Can 50 snapshots and total count `W` determine `DeltaW` for every history, and how well does a predictor use that information on held-out paths?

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

The search proves that **one extra scalar channel is sufficient and necessary within the supplied pool**. The `w-on` and `all` schemes recover `DeltaW` exactly on all 64 bundled trajectories. With snapshots and `W` alone, the training-median baseline matches `DeltaW` on 7 of 13 held-out natural paths, while a separate constructed ambiguity pair tests two histories with identical visible inputs (`1/2` accuracy ceiling for any deterministic predictor). On 8-snapshot protocols across the same 64 event paths, finite-record comparison (`compare-protocols --example dfr`) lowers mean conditional wrong-count risk from 39.95% (snapshots alone) to 15.42% (with `W`) and 0% (with `W` and `W_ON`).

The [scientific ML guide](docs/SCIENTIFIC_ML.md#supply-your-models-predictions) shows how to evaluate your own model's predictions on the same paths, check integer-coset legality, and optionally project continuous outputs onto the observed legal integer coset. To run only the structural calculations from a [source checkout](#full-verification-from-source), use [examples/dfr_target.json](examples/dfr_target.json) and [examples/dfr_design.json](examples/dfr_design.json):

```bash
homological-observability target examples/dfr_target.json
homological-observability design examples/dfr_design.json --output-dir dfr-design
```

The [target guide](docs/TARGET_TASKS.md#use-your-own-target) shows how to use your own graph, fixed records, targets, and candidate channels.

## Compare counter configurations

Suppose your model has a four-state ring and a seven-state ring joined by a bridge. State snapshots leave some circulation between observations unknown. You can add a counter on either ring: **which choice postpones the earliest remaining cycle ambiguity?**

Call the signed edge counter on the short ring $x$, and the one on the long ring $y$. A forward crossing adds one and a reverse crossing subtracts one. The built-in study compares these choices with snapshots alone and with weighted combinations of the same counters.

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

Open **`bridge-results/comparison.md`** for the findings and their exact witnesses. Start with these three configurations:

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter $x$ on the four-state ring | 4 | 1 |
| Counter $y$ on the seven-state ring | 2 | 1 |

The first hidden layer identifies the earliest short-time order at which a free cycle-history direction remains unresolved. A layer $m$ has accumulated scale $T\delta^{m-1}$, where $T$ is observation time and $\delta$ is the sampling interval, both in fixed reference-rate units. Counting the short ring moves that first unresolved direction from layer two to layer four; counting the long ring leaves the earlier ambiguity in place.

Both choices leave one hidden direction, but they hide different directions. The full study also shows that a weighted counter $z=2x+y$ ties $x$ on the first-hidden-layer objective while retaining different information; adding $2z$ alongside $z$ is redundant. This is why the report compares exact information relations as well as scalar summaries.

`COMPLETE` means all six configurations were analyzed over the full integer cycle group. To recompute this structural comparison, run `homological-observability compare bridge-results/study.json --output-dir bridge-again`. The study uses the sampling law $\delta=T^{-3/8}$. The [comparison guide](docs/COMPARISON_GUIDE.md) explains all six choices, replay bundles (`README.md`, `study.json`, `comparison.json`), and sampling interpretation.

## Analyze your own network

Use `analyze` for one observation scheme, or `compare` for a study of several counter configurations. Both take a graph and optional counter rules; sampling parameters are optional. For a specific trajectory target, use [`target` and `design`](docs/TARGET_TASKS.md#use-your-own-target) with the same graph and cochain conventions.

### Analyze one configuration

Prepare `my-model.json` using the [model input guide](docs/MODEL_GUIDE.md), then run:

```bash
homological-observability analyze my-model.json
```

Each exported study also includes a model file for every candidate (such as `bridge-results/models/config-x.json`). The [worked two-loop example](docs/END_TO_END_EXAMPLE.md) explains a single analysis and its integer results.

### Compare your own configurations

Save a copy of `bridge-study.json` as `my-study.json` and adapt it:

1. Set the study `name`, its `question`, and `model.name` for your task.
2. Replace `model.vertices` and `model.edges` with your graph.
3. Give each candidate an `id` and `label`, then define its signed edge increments in `readouts` (an empty list represents snapshots alone).
4. Replace `alpha: 0.375` with your own sampling exponent, remove it to compare graph and counter structure alone, or set both `observation_time` and `sampling_interval` for finite-scale exposure.
5. Set `analysis.max_cycles` to bound default cycle enumeration, then run into a new directory:

```bash
homological-observability compare my-study.json --output-dir my-results
```

For dense graphs, both `analyze` and `compare` accept `--backend generators --max-generators 1000` to compute each integer layer from [shortest-path cycle generators](docs/CONVENTIONS.md#shortest-path-generators) within the chosen budget (on $K_8$, 56 generators recover the same layers as all 8,018 simple cycles). `LIMIT_REACHED` identifies an exhausted limit and `PARTIAL_HORIZON` restricts conclusions to computed layers; see the [status guide](docs/COMPARISON_GUIDE.md#check-completeness-and-recover-from-errors).

## Python API

Use `ChannelExperiment` to keep physical channels and calibration together; `RecordStudy` retains the acquisition while you change the target or error costs. Here the integer estimate and both nonzero-count decisions use the exact same 51 frames:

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

Use `ho.load_study("my-study.json")` and `ho.load_model(path)` for your own inputs.

| Research area | Primary Python entry points |
| --- | --- |
| [Network & counter analysis](docs/MODEL_GUIDE.md) | `analyze_model`, `compare_configurations` |
| [Target diagnosis & readout design](docs/TARGET_TASKS.md#three-calculation-interfaces) | `analyze_target`, `design_readouts`, `evaluate_target` |
| [Critical limits & group recovery](docs/CRITICAL_EXPERIMENT.md) | `analyze_critical_model`, `run_critical_request` |
| [Finite records & prospective planning](docs/FINITE_RECORDS.md) | `ChannelExperiment`, `RecordStudy`, `infer_target_posterior`, `compare_recording_protocols` |
| [Table import, weights & replay](docs/AGENT_GUIDE.md) | `onboard_data`, `declare_current_weights`, `adopt_current_weights`, `verify_current_weights`, `replay_run` |
| [Scientific ML evaluation](docs/SCIENTIFIC_ML.md#supply-your-models-predictions) | `applications.dfr.evaluate_predictions` |

See the [output contract](docs/OUTPUT_CONTRACT.md) for structured result schemas and exit codes.

## Scope and interpretation

Integer cycle lattices, hidden kernels, finite quotients, and counter-inclusion certificates are exact on their reported scope. Long-time sampling thresholds and entropy coefficients apply under the paper's asymptotic assumptions (a known, fixed generator on a finite connected simple graph, positive bidirectional rates, stationary preparation, regular noiseless snapshots, and exact integer readouts). At critical sampling, the limiting experiment has a common form. Its conditional probabilities depend on the network, rates, and readout. The logarithmic entropy slopes refer to power-law sampling in observation time.

On a regular noiseless grid, `posterior` conditions on the first state and estimates one scalar integer target at effective joint target-and-counter rank one or two (determined targets decode at any rank). For finite marked records, specify directed physical channels, preparation, and a detector model; prescribed irregular or missing frames, per-frame likelihoods, piecewise-constant rates, finite-efficiency and Poisson dark-count counters, and multiple candidate rate models are supported, and unit-mark ideal-mask models also admit an outward Fourier enclosure. Estimating an unknown graph or fitting transition rates from raw data belongs upstream; see [scientific scope](docs/SCIENTIFIC_SCOPE.md) and the [paper map](PAPER_MAP.md).

### Exact sampling requests

In Python, use `Fraction("1/3")` for an exact sampling exponent; model and study format 2 accept `"alpha": "1/3"`, giving an exactly critical fourth layer (whereas JSON `0.3333333333333333` keeps its binary floating-point value). Reports match the request: structure alone reports hidden directions and counter relations; an exponent adds asymptotic phases and entropy coefficients; finite $(T, \delta)$ adds exposure scales alongside each graded quotient.

## Reproduce the paper evidence

For the [three-frame counting experiment](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/743dea6ae8ee31ce58a71935a3942d2028773a23/reproducibility/three_frame_counting) in [paper v2](https://doi.org/10.5281/zenodo.25685053), run `python3 reproduce.py` in the linked directory. It computes the finite-spacing success probabilities and upper bounds in Eq. (F.46) using only the Python standard library.

For the [original finite-cycle calculations (v1)](https://doi.org/10.5281/zenodo.23424849), [install the package](#install) and compare the generated tables against the frozen references:

```bash
homological-observability reproduce --check --output-dir generated_results
```

Successful verification prints:

```text
PASS: all calculation checks completed
PASS: generated tables agree with frozen reference results
```

Open `generated_results/REPORT.md` to inspect your run, or browse the repository's frozen references directly:

| What to inspect | Reference files |
| --- | --- |
| Interpretation of the checks | [Computational report](results/REPORT.md) · [Data sources](docs/DATA_SOURCES.md) |
| Three numerical checks in one figure | [PNG preview](results/companion_summary.png) · [Scalable SVG](results/companion_summary.svg) |
| Numerical values | [Appendix checks](results/selected_appendix_checks.csv) · [Critical kernels](results/critical_kernel_results.csv) |

The checks cover finite-cycle bridge posteriors, critical kernels, a Poisson-averaged MAP identity, and reciprocal-lattice peak suppression (see [reproduction output guide](docs/OUTPUT_CONTRACT.md#paper-reproduction)).

### Full verification from source

Download and unpack the [2.3.0 source ZIP](https://github.com/yeruciwenrou-dotcom/homological-observability/releases/download/v2.3.0/homological-observability-2.3.0-source.zip), then open the directory containing `quickstart.py`. Run `python3 quickstart.py` on macOS or Linux, or `py -3.12 quickstart.py` on Windows.

The script installs pinned dependencies in the repository's `.venv`, runs the reader-side test suite, and reproduces the frozen paper calculations. To run individual test and verification commands in your own already-configured environment, see [CONTRIBUTING.md](CONTRIBUTING.md#verification).

<details>
<summary>Verification environment and earlier releases</summary>

`quickstart.py` reuses `.venv` for the same Python version and recreates it when the interpreter's major or minor version changes. Keep any separately managed environment in another directory. Installation needs internet access. Fresh outputs are kept separate from the reference files in `results/`.

For historical reproduction, the [2.0.0 source archive](https://zenodo.org/records/23618828) includes that release's code, documentation, tests, dependency pins, and reference results. Unpack `homological-observability-2.0.0-source.zip` into a separate directory and run the same script from its root.

</details>

### Finite-ring bridges

To inspect winding probabilities between opposite-vertex snapshots on a symmetric four-state ring, run from the source directory:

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
| Prepare inputs and compare counters | [Model inputs](docs/MODEL_GUIDE.md) · [Worked two-loop example](docs/END_TO_END_EXAMPLE.md) · [Counter comparisons](docs/COMPARISON_GUIDE.md) · [Table import and replay](docs/AGENT_GUIDE.md) |
| Analyze records, ML features, or design measurements | [Finite records and protocols](docs/FINITE_RECORDS.md) · [Target and readout design](docs/TARGET_TASKS.md) · [Scientific ML (DFR)](docs/SCIENTIFIC_ML.md) · [Two-contact island](docs/TWO_CONTACT.md) |
| Connect calculations to theory | [Paper map](PAPER_MAP.md) · [Scientific scope](docs/SCIENTIFIC_SCOPE.md) · [Critical experiments](docs/CRITICAL_EXPERIMENT.md) · [Count inference and measurement design with noisy records](docs/NOISY_RECORDS_AND_MEASUREMENT_DESIGN.md) |
| Check target derivations and validation | [Technical note](docs/TARGET_THEORY.md) · [Printable PDF](docs/TARGET_THEORY.pdf) · [Validation results](docs/TARGET_VALIDATION.md) |
| Inspect output contracts and methods | [Output contract](docs/OUTPUT_CONTRACT.md) · [Conventions](docs/CONVENTIONS.md) · [Numerical methods](docs/NUMERICS.md) |
| Verify paper evidence and data provenance | [Reproduction commands](#reproduce-the-paper-evidence) · [Computational report](results/REPORT.md) · [Data and mechanisms](docs/DATA_SOURCES.md) |

For version history, see the [changelog](CHANGELOG.md). The [contributing guide](CONTRIBUTING.md) explains how to propose changes. Use [Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues/new/choose) to report a problem or discuss a research use.

## References

1. H. Liu, Y. Tian, Z. Wu and J. Cheng. **Stochastic Histories at Finite Temporal Resolution: Homological Observability in Markov Jump Processes.** Zenodo, preprint v2 (2026). [doi:10.5281/zenodo.25685053](https://doi.org/10.5281/zenodo.25685053).
2. S. Singh et al. **Universal First-Passage-Time Distribution of Non-Gaussian Currents.** *Physical Review Letters* **122**, 230602 (2019). [doi:10.1103/PhysRevLett.122.230602](https://doi.org/10.1103/PhysRevLett.122.230602).
3. S. Li et al. **Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners.** *Communications Physics* **7**, 136 (2024). [doi:10.1038/s42005-024-01619-4](https://doi.org/10.1038/s42005-024-01619-4).
4. Shengkai Li. **Data for “Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners”.** Trajectory dataset, Zenodo, v1 (2024). [doi:10.5281/zenodo.10899899](https://doi.org/10.5281/zenodo.10899899).
5. J. O. Wirth et al. **Uncovering kinesin dynamics in neurites with MINFLUX.** *Communications Biology* **7**, 661 (2024). [doi:10.1038/s42003-024-06358-4](https://doi.org/10.1038/s42003-024-06358-4).
6. Jan Otto Wirth. **Uncovering kinesin dynamics in neurites with MINFLUX – Repository.** Dataset and analysis code, Zenodo, v1 (2024). [doi:10.5281/zenodo.10718784](https://doi.org/10.5281/zenodo.10718784).
7. S. Liepelt and R. Lipowsky. **Kinesin’s Network of Chemomechanical Motor Cycles.** *Physical Review Letters* **98**, 258102 (2007). [doi:10.1103/PhysRevLett.98.258102](https://doi.org/10.1103/PhysRevLett.98.258102).
8. Y. Chen and H. Grubmüller. **A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase.** *Nature Communications* **17**, 5310 (2026). [doi:10.1038/s41467-026-73844-0](https://doi.org/10.1038/s41467-026-73844-0).
9. Yixin Chen. **MarkovianF1: Custom codes for “A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase”.** Software, Zenodo, v1.0 (2026). [doi:10.5281/zenodo.19133448](https://doi.org/10.5281/zenodo.19133448).
10. É. Roldán and J. M. R. Parrondo. **Estimating Dissipation from Single Stationary Trajectories.** *Physical Review Letters* **105**, 150607 (2010). [doi:10.1103/PhysRevLett.105.150607](https://doi.org/10.1103/PhysRevLett.105.150607).
11. P. Seifner and R. J. Sánchez. **Neural Markov Jump Processes.** *Proceedings of the 40th International Conference on Machine Learning*, PMLR **202**, 30523–30552 (2023), Appendix J. [Paper and PDF](https://proceedings.mlr.press/v202/seifner23a.html).

<a id="citation-and-license"></a>

## How to cite this project

Cite the paper [1] for theoretical results and the software for computations. When your work uses both, cite them separately.

### Paper

<details>
<summary>Copy the paper citation as BibTeX</summary>

```bibtex
@misc{liu2026stochastic_histories,
  author = {Liu, HongZheng and Tian, YiNuo and Wu, Zhiyue and Cheng, Jianqun},
  title = {{Stochastic Histories at Finite Temporal Resolution:
            Homological Observability in Markov Jump Processes}},
  year = {2026},
  howpublished = {Zenodo},
  version = {2},
  doi = {10.5281/zenodo.25685053},
  url = {https://doi.org/10.5281/zenodo.25685053},
  note = {Preprint, version 2}
}
```

</details>

### Software

For computations made with this version, cite:

> Liu, H., Tian, Y., Wu, Z., & Cheng, J. (2026). *Homological Observability:
> Cycle Histories and Sampling Thresholds in Markov Jump Processes* (Version 2.3.0) [Computer
> software]. https://doi.org/10.5281/zenodo.24876755

For computations with version 2.2.0, cite its [version DOI](https://doi.org/10.5281/zenodo.24422331). The [series DOI](https://doi.org/10.5281/zenodo.23329442) covers all versions.

GitHub's citation menu and [`CITATION.cff`](CITATION.cff) provide the software citation. Software authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng.

The code is licensed under MIT. The bundled MINFLUX trace is licensed under CC BY 4.0, and the F₁ channel export includes MIT-licensed upstream material; see [NOTICE](NOTICE). The archived paper is licensed under CC BY 4.0.

## Acknowledgments

We acknowledge OpenAI's GPT and Google's Gemini for assistance with software engineering, documentation, and independent cross-checking. The authors take full responsibility for the software and its results.
