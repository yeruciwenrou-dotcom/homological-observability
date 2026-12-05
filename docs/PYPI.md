# Homological Observability

> **Homological observability** is the recoverability of a system's accumulated cycle history from observations at finite temporal resolution. Its physical origin is that evolution unfolds continuously in time while every real measurement is finite, so a detector can read the same state twice and still miss a complete turn between readings. See [Physical interpretation](#physical-interpretation) for the physical picture.

This package provides an open-source, **general-purpose research toolkit for homological observability**. With your own network, fitted model, or measured records, you can identify which loops and net counts (such as ATP hydrolyzed, electrons transferred, or turns completed) your measurements hide, test whether your sensors or machine-learning features determine a target, infer counts from noisy data, and compare measurement schemes before the next experiment.

The theoretical framework was introduced by Liu, Tian, Wu, and Cheng in *[Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)* (2026). The toolkit reproduces the paper's finite-model calculations and extends computational analysis to parallel physical channels, calibrated noisy detectors, and prospective measurement design.

---

**[Install & try a finite record](#install)** · Infer a noisy count and plan the next frame in two commands.  
[Use your own data](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) · [Research tasks](#research-tasks) · [Worked examples](#worked-examples-across-domains) · [Python API](#python-api) · [Paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes)

- **Hidden cycles and discrete parities, even at equilibrium.** Even at zero dissipation, finite sampling still hides integer loops and discrete parities missed by real linear rank; find exact sampling thresholds and compare counters (see the [bridged-ring study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) and [35-state critical example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts)).
- **Rate-free identifiability for targets and parallel steps.** `extended in 2.3` From structure alone, prove whether readouts fix a target, separate identical-looking parallel steps (ATP step vs. thermal slip), and select minimum candidate sensors for those single-step alternatives (see the [parallel-channel example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events)).
- **Noisy-record inference and certified error bounds.** `extended in 2.3` From irregular, noisy frames with calibrated detectors, compute count posteriors and error risk, test decision-cost sensitivity on the same record, and certify numerical bounds on supported ideal-mask models (see the [double quantum dot](#try-a-finite-record) and [F₁-ATPase example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Measurement planning before the next run.** `extended in 2.3` Compare sampling schedules and extra counters on the same trajectories to see which upgrade actually cuts decision error (see the [chiral-spinner recordings](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)).
- **Scientific ML feature audits and exact coset projection.** `extended in 2.3` Before training, the toolkit determines whether the input features uniquely specify the target count. It can show two trajectories with identical features but different target counts. It also projects model predictions onto the integer values compatible with each record (see the [flashing-ratchet example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml)).
- **Import your own data tables and fitted models.** `new in 2.3` Read displacement directly from raw CSV/NumPy traces (inferring physical counts when calibrated, or listing missing calibration without fabricating unobserved channels), plug in [upstream transition matrices](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator), and verify runs with `replay` (see the [MINFLUX kinesin trace](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md)).

<a id="choose-a-task"></a>
<a id="what-you-can-do"></a>
<a id="research-questions"></a>

## Research tasks

| Research task | Start here |
| --- | --- |
| **Analyze hidden cycles and asymptotic sampling thresholds** | [Analyze a network](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#analyze-your-own-network) · [Model guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md) |
| **Compare counter configurations for containment, incomparability, and redundancy** | [Bridge study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#compare-counter-configurations) · [Comparison guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md) |
| **Build a critical-limit experiment and compute conditional group recovery** `extended in 2.3` | [Critical experiments](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md) · [35-state recovery](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CRITICAL_EXPERIMENT.md#recover-a-target-from-known-opportunities-and-readouts) |
| **Test if readouts fix a target, decode counts, or separate parallel steps** `extended in 2.3` | [Graph targets](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#use-your-own-target) · [Parallel events](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TARGET_TASKS.md#distinguish-parallel-physical-events) |
| **Infer counts from noisy records and revise queries or decision costs** `new in 2.3` | [Try a finite record](#try-a-finite-record) · [Noisy records](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count) · [Revise a record](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#reuse-one-calibrated-experiment) |
| **Certify a posterior with a rigorous numerical error enclosure** `new in 2.3` | [Fourier enclosure (F₁-ATPase)](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation) · [Enclosure methods](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/NUMERICS.md#fourier-enclosure-for-ideal-observation-masks) |
| **Compare recording protocols and plan the next measurement** `extended in 2.3` | [Compare protocols](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#compare-recording-protocols) · [Plan a measurement](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#choose-a-sensor-or-acquisition-time) · [Rotor study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings) |
| **Audit ML features, project onto legal integer cosets, and score models** `extended in 2.3` | [Scientific ML example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#target-analysis-and-scientific-ml) · [Evaluate predictions](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md#supply-your-models-predictions) · [Legal coset action](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md#choose-an-action-in-the-observed-integer-coset) |
| **Import your own table or fitted model, qualify weights, and replay runs** `new in 2.3` | [Import table](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-your-own-measurement-table) · [Import model](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#import-an-upstream-transition-matrix-or-generator) · [Qualify weights](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#carrying-current-weights-to-an-independent-acquisition) · [Replay](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md#revise-a-saved-task-and-replay) |
| **Reproduce the paper's frozen reference calculations** | [Reproduce evidence](#reproduce-the-paper-evidence) · [Paper-to-code map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md) |

<a id="new-in-23"></a>
<a id="user-content-new-in-23"></a>
<a id="new-in-23-release-candidate"></a>
<a id="user-content-new-in-23-release-candidate"></a>

Running the `2.3` release candidate? See the [full changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) for all user-visible updates.

## Physical interpretation

**Knowing the dynamical law does not make the realized history transparent.** A physical system evolves continuously in time, whereas any real recorder belongs to the physical world and accesses that motion only through finite temporal shutters and finite resources. Time accumulates the history, while finite physical access organizes what remains distinguishable. Not every microscopic detail omitted by the shutter affects the full history in the same way: an unresolved local back-and-forth leaves net transport unchanged, whereas an unresolved winding shifts the net cycle count by an integer that accumulates under time concatenation. This mechanism already appears on the simplest cycle, a three-state ring: the direct jump A→B and the two-step detour A→C→B produce identical snapshots while differing by one closed loop.

![Three-state ring: the blue direct A-to-B path and orange A-to-C-to-B path give the same snapshots but differ by one circulation.](https://raw.githubusercontent.com/yeruciwenrou-dotcom/homological-observability/release/2.3-candidate/docs/snapshot_ambiguity.svg)

### Temporal resolution must race a growing history

Across concatenated observation windows, unresolved cycle differences add as integers and are organized naturally by first integer homology. Extending the observation duration *T* brings more snapshots, yet it also lengthens the history to recover and multiplies the windows (roughly *T*/δ) in which rare detours pass undetected. On the paper's minimal ideal model (a finite connected simple graph with known positive bidirectional rates, stationary preparation, regular noiseless snapshots, and exact integer counters), whenever hidden cycles remain, the earliest hidden layer *m* accumulates on the exposure scale λ<sub>*m*</sub> = *T*δ<sup>*m*−1</sup>. The graph topology is fixed; the distinguishability boundary is set jointly by the system and the recording protocol. Recovering the complete integer history as *T* grows requires a superlinear snapshot budget (*N*<sub>*T*</sub> / *T*<sup>*m*/(*m*−1)</sup> → ∞), or the system crosses a sharp information phase transition into critical competition and logarithmic entropy growth.

### Even at zero-dissipation equilibrium, exact history recovery can still fail

**Even under detailed balance with zero mean current and zero trajectory entropy production, this observability boundary persists.** Entropy production reads time-reversal asymmetry, whereas history recovery reads differences between path branches compatible with the same record. Even on this simplest symmetric three-state ring with unit rates (1 s⁻¹ in each direction), two readings of state A one second apart still leave a **15.83%** chance of nonzero net winding. Even when a record tracks macroscopic transport fluctuations accurately on the √*T* scale, the optimal probability of recovering the exact integer cycle count can still vanish as *T* grows. Likewise, two readouts with the same hidden free rank and leading entropy slope can still achieve strictly different critical recovery once discrete integer parity (finite torsion) is retained.

### From recovery hierarchies to instrument design

The short-time occurrence laws and concatenation relations of unresolved path substitutions organize identifiable history information into a hierarchy of recovery scales. Practically, this shifts measurement design from brute-force faster sampling to targeted observation: adding a counter that resolves all hidden directions in the earliest remaining layer lowers the required snapshot scaling. Real experiments also introduce parallel physical channels (such as an electron entering a two-contact island from either lead, or an ATP step versus a thermal slip, which denser vertex snapshots alone cannot separate) and detector noise. This toolkit combines the paper's exact ideal-model calculations with quantitative inference and measurement design for calibrated noisy instruments. For full assumptions and derivations, see [Physical interpretation and scientific scope](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md) and [the paper](https://www.alphaxiv.org/abs/2610.homological-observability-markov-jump-processes).

## Install

Use Python 3.11–3.13. Download the [candidate source](https://github.com/yeruciwenrou-dotcom/homological-observability/tree/release/2.3-candidate) using **Code → Download ZIP**, open the directory containing `pyproject.toml`, and install in an activated virtual environment:

```sh
python -m pip install .
homological-observability --version
```

The candidate reports `2.3.0rc14`. For earlier releases, see the [2.2.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.2.0/README.md), [2.1.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.1.0/README.md#install), [2.0.0 guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/v2.0.0/README.md), and [format history](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md#reading-earlier-records).

## Try a finite record

Estimate the net electron count across the middle junction of a double quantum dot (51 simulated frames, physical rates from [Singh et al.](https://doi.org/10.1103/PhysRevLett.122.230602), three illustrative detector models), then compare adding a frame on a newly prepared 20 ms trajectory using precomputed detector weights:

```sh
homological-observability posterior --example noisy-double-dot --output-dir dd-record
homological-observability compare-protocols --example noisy-double-dot --output-dir dd-study
```

The best integer count is **0** (52.77%), leaving a **47.23%** chance of a wrong integer call; nonzero probability is 47.23% (report zero under equal costs, or nonzero on the same 51 frames when missing a nonzero count costs five false alarms; run the first [Python example](#python-api) to inspect both decisions). Adding a 5 ms frame on a new 20 ms run lowers predicted wrong-count risk from **25.20%** to **23.85%**.

For your own model, import a raw table with `onboard` (use the `physical_count` goal for an editable request draft and calibration checklist), qualify model weights with `qualify-weights`, or export a template with `homological-observability posterior --example triangle --save-template my-ring.json`, edit it, run `homological-observability posterior my-ring.json --output-dir my-ring`, and verify with `homological-observability replay my-ring --output-dir my-ring-replayed`.

## Worked examples across domains

The package applies to any finite-state Markov jump network with cumulative integer targets; bundled cases span active matter, mesoscopic transport, single-molecule biophysics, and scientific machine learning ([full provenance and licenses](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)):

- **Air-table chiral spinners** (50,575 held-out 1 s windows, 30 Hz reference, Li et al., *Commun. Phys.* 2024): adding a midpoint frame reduces integer crossing error from 37.02% to 11.18% for the fitted model (prospective estimate: 20.56% → 9.98%) and from 32.75% to 8.08% for a same-information frequency baseline; thinning only the scoring reference to 2 Hz changes 14,027 labels (27.74%) and reverses the apparent gain for the baseline ([spinner study](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#real-spinner-recordings)).
- **Double dot and two-contact island.** The double dot uses published rates and simulated detector frames. The [island](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/TWO_CONTACT.md) is an illustrative unit-rate model with ideal charge readout: for net drain transfer the signed source counter gives zero expected error, while for total crossings source clicks give the lowest error (1.08%).
- **MINFLUX kinesin & six-state motor** (measured K28C trace, Wirth et al., *Commun. Biol.* 2024; Liepelt & Lipowsky, *PRL* 2007): [import the measured trace](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/AGENT_GUIDE.md) to examine mechanical displacement (331 localizations from 1,202 source rows) without fabricating hidden chemical channels. A separate six-state model fixes one net ATP hydrolysis given endpoints 1 and 4, zero net mechanical steps, and zero net count on one chemical edge ([kinesin example](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#a-mechanical-and-chemical-target)).
- **F₁-ATPase rotary catalysis** (972 reduced states, 8,856 channels, Chen & Grubmüller, *Nat. Commun.* 2026): compute an outward Fourier posterior enclosure (`--certify enclosure`) on hypothetical masks: the most likely net count is certified as 0, while its probability (~45.88%) stays well below a 95% recovery threshold, confirming tight numerical precision while physical uncertainty remains large ([Fourier enclosure](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/FINITE_RECORDS.md#certify-an-ideal-mask-observation)).
- **Flashing ratchet (DFR, scientific machine learning)**: diagnose target sufficiency for `DeltaW = W_ON − W_OFF` (where `W_ON` and `W_OFF` count signed crossings of fixed cuts while ON and OFF), check integer-coset legality and optional coset projection, evaluate external ML predictions (7/13 natural held-out baseline, constructed ambiguity pair, 64/64 exact recovery with `W_ON`), and compare 8-snapshot protocols (39.95% → 15.42% → 0% mean risk) ([scientific ML guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_ML.md)).

## Try a counter comparison

Compare signed edge counters on a four-state ring and a seven-state ring joined by a bridge:

```bash
homological-observability study-example bridge --output bridge-study.json
homological-observability compare bridge-study.json --output-dir bridge-results
```

| Configuration | First hidden layer | Remaining hidden rank |
| --- | ---: | ---: |
| Snapshots only | 2 | 2 |
| Counter x on the four-state ring | 4 | 1 |
| Counter y on the seven-state ring | 2 | 1 |

Counting the short ring postpones the first unresolved cycle direction to layer four; the full study also exhibits a weighted counter that ties on scalar metrics while retaining incomparable information, plus channel redundancy ([comparison guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/COMPARISON_GUIDE.md)).

## Analyze your own network and exact sampling requests

Use `homological-observability analyze my-model.json` or adapt `bridge-study.json` with `compare` ([model guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/MODEL_GUIDE.md)); for dense graphs, pass `--backend generators --max-generators 1000` ([shortest-path generators](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/CONVENTIONS.md#shortest-path-generators)). Model and study format 2 accept exact fraction strings such as `"alpha": "1/3"` for exact critical-layer classification.

## Python API

Use `ChannelExperiment` and `RecordStudy` to keep the acquisition fixed while revising the query or missed nonzero-count cost:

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

Successful verification prints `PASS: all calculation checks completed` and `PASS: generated tables agree with frozen reference results` ([full verification guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#full-verification-from-source)).

## Documentation, theory, and citation

- [Overview and README](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md)
- [Paper map](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/PAPER_MAP.md) · [Scientific scope](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/SCIENTIFIC_SCOPE.md) · [Data sources](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/DATA_SOURCES.md)
- [Output contract](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/docs/OUTPUT_CONTRACT.md) · [Changelog](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/CHANGELOG.md) · [Issues](https://github.com/yeruciwenrou-dotcom/homological-observability/issues)

Cite the paper for theoretical results and the software for computations. For full references and BibTeX, see the [citation guide](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/README.md#citation-and-license). For computations made with version 2.2.0, cite its [version DOI](https://doi.org/10.5281/zenodo.24422331); the [software series DOI](https://doi.org/10.5281/zenodo.23329442) identifies all releases.

Authors: HongZheng Liu, YiNuo Tian, Zhiyue Wu, and Jianqun Cheng. Code licensed under MIT; bundled MINFLUX trace under CC BY 4.0 and F₁ channel export includes MIT-licensed upstream material ([NOTICE](https://github.com/yeruciwenrou-dotcom/homological-observability/blob/release/2.3-candidate/NOTICE)). Paper licensed under CC BY 4.0.
